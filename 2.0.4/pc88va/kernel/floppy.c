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

PRIVATE struct device disk;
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

#define VA_CAPACITY DISKSIZE
#define VA_SECTOR VA_SECSIZE
#define VA_LIMIT(lba) ((VA_SPT - (unsigned)(lba) % VA_SPT) * VA_SECSIZE)
#define VA_IO(w, lba, size) va_fd_transfer(drive, w, (unsigned)(lba), (size) / VA_SECSIZE)
#include "va_transfer.h"

PRIVATE struct driver va_floppy = {
  no_name, fd_open, do_nop, fd_ioctl, fd_prepare, va_transfer,
  va_fd_cleanup, fd_geometry
};

PUBLIC void floppy_task()
{
  disk.dv_size = cvul64(DISKSIZE);
  va_fd_init();
  driver_task(&va_floppy);
}
