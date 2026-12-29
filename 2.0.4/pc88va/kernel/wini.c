/* PC-88VA SASI target 0.  The 40 MB disk holds one file system.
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

PRIVATE struct device disk;
PRIVATE volatile int waiting, completed;

PRIVATE irq_hook_t hook;

PRIVATE int hd_irq(irq_hook_t *hp)
{
  unsigned status = inb(CONTROL);
  if (waiting && (status & 1)) {
	waiting = 0;
	completed = 1;
	interrupt(CTRLR(0));
  }
  return 1;
}

PRIVATE timer_t timer;

PRIVATE void expired(timer_t *tp)
{
  if (waiting) {
	waiting = 0;
	interrupt(CTRLR(0));
  }
}

PRIVATE int ready(unsigned mask, unsigned expected)
{
  unsigned i;

  for (i = 0; i < 10000; i++) {
	if ((inb(CONTROL) & mask) == expected) return OK;
  }
  return EIO;
}

PRIVATE void dma(int write, unsigned bytes)
{
  unsigned count = bytes - 1;

  outb(DMA_MASK, inb(DMA_MASK) | DMA_BIT);
  outb(DMA_SELECT, 0);
  outb(DMA_MODE, write ? 8 : 4);
  outb(DMA_COUNT, count);
  outb(DMA_COUNT+1, count >> 8);
  outb(DMA_ADDR, (unsigned)tmp_phys);
  outb(DMA_ADDR+1, (unsigned)(tmp_phys >> 8));
  outb(DMA_ADDR+2, (unsigned)(tmp_phys >> 16));
  outb(DMA_MASK, inb(DMA_MASK) & ~DMA_BIT);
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

  outb(CONTROL, CONNECTED);
  if (ready(BUSY, 0) != OK) return EIO;
  outb(DATA, 1);
  outb(CONTROL, CONNECTED | SELECT);
  if (ready(BUSY, BUSY) != OK) return EIO;
  outb(CONTROL, CONNECTED);
  dma(write, bytes);
  tmr_settimer(&timer, CLOCK, get_uptime() + 2 * HZ, expired);
  completed = 0;
  waiting = 1;
  for (i = 0; i < 6; i++) {
	if (ready(PHASE, CMD_OUT) != OK) return EIO;
	if (i == 5) outb(CONTROL, CONNECTED | DMA_ENABLE | IRQ_ENABLE);
	outb(DATA, cmd[i]);
  }
  do {
	receive(HARDWARE, &m);
  } while (waiting);
  outb(DMA_MASK, inb(DMA_MASK) | DMA_BIT);
  outb(CONTROL, CONNECTED);
  if (!completed || ready(PHASE, STATUS_IN) != OK) return EIO;
  status = inb(DATA);
  if (ready(PHASE, MESSAGE_IN) != OK || inb(DATA) || status) return EIO;
  if (!(inb(DMA_STATUS) & DMA_BIT)) return EIO;
  return ready(BUSY, 0);
}

PRIVATE int transact(int write, unsigned long sector, unsigned bytes)
{
  int r, tries;

  for (tries = 0; tries < 3; tries++) {
	r = transfer(write, sector, bytes);
	if (r != EIO) return r;
	waiting = 0;
	outb(DMA_MASK, inb(DMA_MASK) | DMA_BIT);
	outb(CONTROL, CONNECTED | RESET_BUS);
	outb(CONTROL, CONNECTED);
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
  outb(CONTROL, SASI_ENABLE);
  type = (inb(CONTROL) >> 3) & 7;
  outb(CONTROL, CONNECTED);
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

#define VA_CAPACITY CAPACITY
#define VA_SECTOR SECSIZE
#define VA_LIMIT(lba) DMA_BUF_SIZE
#define VA_IO(w, lba, size) transact(w, lba, size)
#include "va_transfer.h"

PRIVATE struct driver sasi = {
  no_name, hd_open, do_nop, hd_ioctl, hd_prepare, va_transfer,
  nop_cleanup, hd_geometry
};

PUBLIC void winchester_task()
{
  tmr_inittimer(&timer);
  disk.dv_size = cvul64(CAPACITY);
  put_irq_handler(&hook, SASI_IRQ, hd_irq);
  enable_irq(&hook);
  driver_task(&sasi);
}
