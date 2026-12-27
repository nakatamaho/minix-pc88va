/* PC-88VA SASI target 0.  The 40 MB disk holds one V1 file system.
 * The IPL uses INT 81h.  After boot MINIX owns DMA channel 0 and IRQ9.
 */
#include "kernel.h"
#include "driver.h"
#include <sys/ioctl.h>

#define DATA        0x80
#define CONTROL     0x82
#define SASI_ENABLE      0x80
#define STATUS      0x40
#define SELECT      0x20
#define RESET_BUS   0x08
#define DMA_ENABLE  0x02
#define IRQ_ENABLE  0x01
#define CONNECTED   (SASI_ENABLE | STATUS)
#define BUSY        0x20
#define PHASE       0xBC
#define CMD_OUT     0xA8
#define STATUS_IN   0xAC
#define MESSAGE_IN  0xBC
#define SASI_IRQ    9
#define DMA_SELECT  0x161
#define DMA_COUNT   0x162
#define DMA_ADDR    0x164
#define DMA_MODE    0x16A
#define DMA_STATUS  0x16B
#define DMA_MASK    0x16F
#define DMA_BIT     1
#define SECSIZE     256
#define CAPACITY    (615L * 8 * 33 * SECSIZE)

PRIVATE struct device disk = { 0, CAPACITY };
PRIVATE volatile int waiting, completed;

PRIVATE int hd_irq(int irq)
{
  unsigned status = in_byte(CONTROL);
  if (waiting && (status & 1)) {
	waiting = 0;
	completed = 1;
	interrupt(WINCHESTER);
  }
  return 1;
}

PRIVATE void expired(void)
{
  if (waiting) {
	waiting = 0;
	interrupt(WINCHESTER);
  }
}

PRIVATE int ready(unsigned mask, unsigned expected)
{
  unsigned i;

  for (i = 0; i < 10000; i++) {
	if ((in_byte(CONTROL) & mask) == expected) return OK;
  }
  return EIO;
}

PRIVATE void dma(int write, unsigned bytes)
{
  unsigned count = bytes - 1;

  out_byte(DMA_MASK, in_byte(DMA_MASK) | DMA_BIT);
  out_byte(DMA_SELECT, 0);
  out_byte(DMA_MODE, write ? 8 : 4);
  out_byte(DMA_COUNT, count);
  out_byte(DMA_COUNT+1, count >> 8);
  out_byte(DMA_ADDR, (unsigned)tmp_phys);
  out_byte(DMA_ADDR+1, (unsigned)(tmp_phys >> 8));
  out_byte(DMA_ADDR+2, (unsigned)(tmp_phys >> 16));
  out_byte(DMA_MASK, in_byte(DMA_MASK) & ~DMA_BIT);
}

/* SASI six-byte READ/WRITE, logical block address in bytes 1..3. */
PRIVATE int transfer(int write, unsigned long sector, unsigned bytes)
{
  unsigned char cmd[6];
  int i, status;
  message m;

  if (!bytes || bytes > DMA_BUF_SIZE || bytes % SECSIZE ||
		sector + bytes / SECSIZE > CAPACITY / SECSIZE) return EINVAL;
  cmd[0] = write ? 0x0A : 0x08;
  cmd[1] = sector >> 16;
  cmd[2] = sector >> 8;
  cmd[3] = sector;
  cmd[4] = bytes / SECSIZE;
  cmd[5] = 0;

  out_byte(CONTROL, CONNECTED);
  if (ready(BUSY, 0) != OK) return EIO;
  out_byte(DATA, 1);
  out_byte(CONTROL, CONNECTED | SELECT);
  if (ready(BUSY, BUSY) != OK) return EIO;
  out_byte(CONTROL, CONNECTED);
  dma(write, bytes);
  clock_mess(2 * HZ, expired);
  completed = 0;
  waiting = 1;
  for (i = 0; i < 6; i++) {
	if (ready(PHASE, CMD_OUT) != OK) return EIO;
	if (i == 5) out_byte(CONTROL, CONNECTED | DMA_ENABLE | IRQ_ENABLE);
	out_byte(DATA, cmd[i]);
  }
  do {
	receive(HARDWARE, &m);
  } while (waiting);
  out_byte(DMA_MASK, in_byte(DMA_MASK) | DMA_BIT);
  out_byte(CONTROL, CONNECTED);
  if (!completed || ready(PHASE, STATUS_IN) != OK) return EIO;
  status = in_byte(DATA);
  if (ready(PHASE, MESSAGE_IN) != OK || in_byte(DATA) || status) return EIO;
  if (!(in_byte(DMA_STATUS) & DMA_BIT)) return EIO;
  return ready(BUSY, 0);
}

PRIVATE int transact(int write, unsigned long sector, unsigned bytes)
{
  int r, tries;

  for (tries = 0; tries < 3; tries++) {
	r = transfer(write, sector, bytes);
	if (r != EIO) return r;
	waiting = 0;
	out_byte(DMA_MASK, in_byte(DMA_MASK) | DMA_BIT);
	out_byte(CONTROL, CONNECTED | RESET_BUS);
	out_byte(CONTROL, CONNECTED);
  }
  return EIO;
}

PRIVATE struct device *hd_prepare(int minor)
{
  return minor == 0 ? &disk : NIL_DEV;
}

PRIVATE int hd_open(struct driver *dp, message *mp)
{
  unsigned type;

  if (hd_prepare(mp->DEVICE) == NIL_DEV) return ENXIO;
  out_byte(CONTROL, SASI_ENABLE);
  type = (in_byte(CONTROL) >> 3) & 7;
  out_byte(CONTROL, CONNECTED);
  return type == 6 ? OK : ENXIO;
}

PRIVATE void hd_geometry(struct partition *p)
{
  p->cylinders = 615;
  p->heads = 8;
  p->sectors = 33;
}

PRIVATE int hd_ioctl(struct driver *dp, message *mp)
{
  if (mp->REQUEST != DIOCGETP) return ENOTTY;
  return do_diocntl(dp, mp);
}

PRIVATE int hd_schedule(int proc_nr, struct iorequest_s *req)
{
  unsigned long pos = req->io_position;
  unsigned n, off, size;
  int r, op = req->io_request & ~OPTIONAL_IO;
  phys_bytes user;

  if ((op != DEV_READ && op != DEV_WRITE) || req->io_nbytes <= 0)
	return req->io_nbytes = EINVAL;
  user = numap(proc_nr, (vir_bytes)req->io_buf, (vir_bytes)req->io_nbytes);
  if (!user) return req->io_nbytes = EINVAL;
  while (req->io_nbytes && pos < CAPACITY) {
	off = pos % SECSIZE;
	n = DMA_BUF_SIZE - off;
	if (n > req->io_nbytes) n = req->io_nbytes;
	if (n > CAPACITY - pos) n = CAPACITY - pos;
	size = (off + n + SECSIZE - 1) / SECSIZE * SECSIZE;
	if (op == DEV_READ || n != size) {
		r = transact(0, pos / SECSIZE, size);
		if (r != OK) return req->io_nbytes = r;
	}
	if (op == DEV_WRITE) {
		phys_copy(user, tmp_phys + off, (phys_bytes)n);
		r = transact(1, pos / SECSIZE, size);
		if (r != OK) return req->io_nbytes = r;
	} else {
		phys_copy(tmp_phys + off, user, (phys_bytes)n);
	}
	user += n;
	pos += n;
	req->io_nbytes -= n;
  }
  return OK;
}

PRIVATE struct driver sasi = {
  no_name, hd_open, do_nop, hd_ioctl, hd_prepare, hd_schedule, nop_finish,
  nop_cleanup, hd_geometry
};

PUBLIC void winchester_task()
{
  put_irq_handler(SASI_IRQ, hd_irq);
  enable_irq(CASCADE_IRQ);
  enable_irq(SASI_IRQ);
  driver_task(&sasi);
}
