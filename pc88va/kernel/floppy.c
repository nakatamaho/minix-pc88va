/* PC-88VA 2HD. Logical byte ranges over the VA controller in va_fdc.c.
 * Batch requests on the same track into the generic MINIX DMA buffer.
 */
#include "kernel.h"
#include "driver.h"
#include "va.h"
#include <sys/ioctl.h>

#define DISKSIZE ((long) VA_BLOCKS * VA_SECSIZE)

#if DMA_BUF_SIZE < VA_SECSIZE * VA_SPT
#error DMA buffer must hold one track
#endif

PRIVATE struct {
  struct iorequest_s *req;
  phys_bytes user;
} batch[VA_SPT];
PRIVATE unsigned first, queued, writing;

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
  return va_fd_open(drive, mp->COUNT & W_BIT);
}

PRIVATE void fd_geometry(struct partition *p)
{
  p->cylinders = VA_CYL;
  p->heads = VA_HEADS;
  p->sectors = VA_SPT;
}

PRIVATE int fd_ioctl(struct driver *dp, message *mp)
{
  if (mp->REQUEST != DIOCGETP) return ENOTTY;
  return do_diocntl(dp, mp);
}

/* A vector may contain disjoint physical user buffers. Only the on-disk
 * sectors have to be consecutive. Mark requests done after DMA completion.
 */
PRIVATE int fd_finish(void)
{
  unsigned i;
  int r;

  if (!queued) return OK;
  r = va_fd_transfer(drive, writing, first, queued);
  for (i = 0; i < queued; i++) {
	if (!writing && r == OK)
		phys_copy(tmp_phys + i * VA_SECSIZE, batch[i].user,
			(phys_bytes) VA_SECSIZE);
	batch[i].req->io_nbytes = r;
  }
  queued = 0;
  return r;
}

PRIVATE int fd_schedule(int proc_nr, struct iorequest_s *req)
{
  phys_bytes user;
  unsigned long pos = req->io_position;
  unsigned lba, off, n;
  int r;
  int op = req->io_request & ~OPTIONAL_IO;

  /* The FS normally sends 1 KiB blocks. Finish a run before a gap,
   * a direction change, a different track, or a partial request.
   */
  if (queued && (req->io_nbytes != VA_SECSIZE ||
		op != (writing ? DEV_WRITE : DEV_READ) ||
		pos != (long) (first + queued) * VA_SECSIZE ||
		(first + queued) % VA_SPT == 0)) {
	if ((r = fd_finish()) != OK) return r;
  }
  if ((op != DEV_READ && op != DEV_WRITE) || req->io_nbytes <= 0)
	return req->io_nbytes = EINVAL;
  user = numap(proc_nr, (vir_bytes) req->io_buf, (vir_bytes) req->io_nbytes);
  if (!user) {
	(void) fd_finish();
	return req->io_nbytes = EINVAL;
  }
  if (req->io_nbytes == VA_SECSIZE && pos < DISKSIZE &&
		pos % VA_SECSIZE == 0) {
	if (!queued) {
		first = pos / VA_SECSIZE;
		writing = op == DEV_WRITE;
	}
	batch[queued].user = user;
	batch[queued].req = req;
	if (writing)
		phys_copy(user, tmp_phys + queued * VA_SECSIZE,
			(phys_bytes) VA_SECSIZE);
	queued++;
	return OK;
  }

  /* Unaligned writes must preserve the rest of each 1 KiB sector. */

  while (req->io_nbytes && pos < DISKSIZE) {
	lba = pos / VA_SECSIZE;
	off = pos % VA_SECSIZE;
	n = VA_SECSIZE - off;
	if (n > req->io_nbytes) n = req->io_nbytes;
	if (op == DEV_READ || n < VA_SECSIZE) {
		r = va_fd_transfer(drive, 0, lba, 1);
		if (r != OK) return req->io_nbytes = r;
	}
	if (op == DEV_WRITE) {
		phys_copy(user, tmp_phys + off, (phys_bytes) n);
		r = va_fd_transfer(drive, 1, lba, 1);
		if (r != OK) return req->io_nbytes = r;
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
  no_name, fd_open, do_nop, fd_ioctl, fd_prepare, fd_schedule, fd_finish,
  va_fd_cleanup, fd_geometry
};

PUBLIC void floppy_task()
{
  va_fd_init();
  driver_task(&va_floppy);
}
