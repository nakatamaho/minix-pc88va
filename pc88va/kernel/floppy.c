/* PC-88VA 2HD. Use the ROM's FDC service for real-mode DMA and IRQ waits.
 * The generic MINIX driver supplies a DMA-safe two-sector (1024 byte) buffer.
 */
#include "kernel.h"
#include "driver.h"
#include "va.h"
#include <sys/ioctl.h>

#define SECSIZE 1024
#define NSEC 8
#define NHEAD 2
#define NCYL 77
#define DISKSIZE (1024L * NSEC * NHEAD * NCYL)

#if DMA_BUF_SIZE < SECSIZE
#error DMA buffer too small
#endif

PRIVATE struct device disk = { 0, DISKSIZE };
PRIVATE unsigned drive;

PRIVATE struct device *fd_prepare(int minor)
{
  if (minor < 0 || minor >= 2) return NIL_DEV;
  drive = minor;
  return &disk;
}

PRIVATE int fd_open(struct driver *dp, message *mp)
{
  if (fd_prepare(mp->DEVICE) == NIL_DEV) return ENXIO;
  if (va_disk(0x0a23, 0, drive << 8, 0, 0)) return EIO;
  return OK;
}

PRIVATE void fd_geometry(struct partition *p)
{
  p->cylinders = NCYL;
  p->heads = NHEAD;
  p->sectors = NSEC;
}

PRIVATE int fd_ioctl(struct driver *dp, message *mp)
{
  if (mp->REQUEST != DIOCGETP) return ENOTTY;
  return do_diocntl(dp, mp);
}

PRIVATE int sector(unsigned op, unsigned lba)
{
  unsigned track = lba / NSEC;
  int tries;

  for (tries = 0; tries < 3; tries++) {
	if (!va_disk(op, (track / 2 << 8) | (track & 1), (drive << 8) | track,
		(((lba % NSEC) + 1) << 8) | 3, (unsigned) tmp_buf)) return OK;
  }
  return EIO;
}

PRIVATE int fd_schedule(int proc_nr, struct iorequest_s *req)
{
  phys_bytes user;
  unsigned long pos = req->io_position;
  unsigned lba, off, n;
  int op = req->io_request & ~OPTIONAL_IO;

  if ((op != DEV_READ && op != DEV_WRITE) || req->io_nbytes <= 0)
	return req->io_nbytes = EINVAL;
  user = numap(proc_nr, (vir_bytes) req->io_buf, (vir_bytes) req->io_nbytes);
  if (!user) return req->io_nbytes = EINVAL;

  while (req->io_nbytes && pos < DISKSIZE) {
	lba = pos / SECSIZE;
	off = pos % SECSIZE;
	n = SECSIZE - off;
	if (n > req->io_nbytes) n = req->io_nbytes;
	if (op == DEV_READ || n < SECSIZE) {
		if (sector(0x8101, lba) != OK) return req->io_nbytes = EIO;
	}
	if (op == DEV_WRITE) {
		phys_copy(user, tmp_phys + off, (phys_bytes) n);
		if (sector(0x8201, lba) != OK) return req->io_nbytes = EIO;
	} else {
		phys_copy(tmp_phys + off, user, (phys_bytes) n);
	}
	pos += n;
	user += n;
	req->io_nbytes -= n;
  }
  return OK;
}

PRIVATE struct driver va_floppy = {
  no_name, fd_open, do_nop, fd_ioctl, fd_prepare, fd_schedule, nop_finish,
  nop_cleanup, fd_geometry
};

PUBLIC void floppy_task()
{
  driver_task(&va_floppy);
}
