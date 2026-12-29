/* PC-88VA 2HD, direct mode. The ROM has already booted the first disk.
 * MINIX owns the FDC and DMA channel 2 from here until halt.
 */
#include "kernel.h"
#include "driver.h"
#include "va.h"

#define FDD_MODE    0x1B0
#define FDD_CTL     0x1B2
#define FDD_MOTOR   0x1B4
#define FDD_MISC    0x1B6
#define FDC_STATUS  0x1B8
#define FDC_DATA    0x1BA
#define RQM         0x80
#define DIO         0x40

#define DMA_SELECT  0x161
#define DMA_COUNT   0x162
#define DMA_ADDRESS 0x164
#define DMA_MODE    0x16A
#define DMA_STATUS  0x16B
#define DMA_MASK    0x16F
#define DMA_CH      2
#define DMA_BIT     (1 << DMA_CH)

#define IDLE_FDC    0
#define WAIT_FDC    1
#define DONE_FDC    2
#define TIMEOUT_FDC 3

PRIVATE volatile int state;
PRIVATE volatile unsigned motors;
PRIVATE int cylinder[2] = { -1, -1 };

PRIVATE irq_hook_t hook;

PRIVATE int fd_irq(irq_hook_t *hp)
{
  if (state == WAIT_FDC) {
	state = DONE_FDC;
	interrupt(FLOPPY);
  }
  return 1;
}

PRIVATE timer_t timer;

PRIVATE void timeout(timer_t *tp)
{
  if (state == WAIT_FDC) {
	state = TIMEOUT_FDC;
	interrupt(FLOPPY);
  }
}

PRIVATE void fd_delay(int ticks)
{
  message m;
  state = WAIT_FDC;
  tmr_settimer(&timer, CLOCK, get_uptime() + ticks, timeout);
  do receive(HARDWARE, &m); while (state == WAIT_FDC);
  state = IDLE_FDC;
}

PUBLIC void va_fd_stop(void)
{
  outb(FDD_MOTOR, 0);
  motors = 0;
}

PRIVATE void motor_off(timer_t *tp)
{
  va_fd_stop();
}

PUBLIC void va_fd_cleanup(void)
{
  if (motors) tmr_settimer(&timer, FLOPPY, get_uptime() + 3 * HZ, motor_off);
}

/* The 765 requires a new request-for-master and direction check for
 * each command byte and for each result byte. Always bound the wait.
 */
PRIVATE int ready(int direction)
{
  unsigned i;
  for (i = 0; i < 10000; i++) {
	if ((inb(FDC_STATUS) & (RQM | DIO)) == (RQM | direction)) return 1;
  }
  return 0;
}

PRIVATE int command(unsigned char *p, int n, int wait)
{
  message m;

  if (wait) {
	tmr_settimer(&timer, CLOCK, get_uptime() + 2 * HZ, timeout);
	state = WAIT_FDC;
  }
  while (n--) {
	if (!ready(0)) {
		state = IDLE_FDC;
		return EIO;
	}
	outb(FDC_DATA, *p++);
  }
  if (wait) {
	do {
		receive(HARDWARE, &m);
	} while (state == WAIT_FDC);
	if (state != DONE_FDC) return EIO;
	state = IDLE_FDC;
  }
  return OK;
}

PRIVATE int result(unsigned char *p, int n)
{
  while (n--) {
	if (!ready(DIO)) return EIO;
	*p++ = inb(FDC_DATA);
  }
  return OK;
}

PRIVATE int position(unsigned drive, int cyl)
{
  unsigned char cmd[3], status[2];
  int target = cyl < 0 ? 0 : cyl;

  cmd[0] = cyl < 0 ? 7 : 15;	/* recalibrate or seek */
  cmd[1] = drive;
  cmd[2] = target;
  if (command(cmd, cyl < 0 ? 2 : 3, 1) != OK) return EIO;
  cmd[0] = 8;			/* sense interrupt status */
  if (command(cmd, 1, 0) != OK || result(status, 2) != OK) return EIO;
  if ((status[0] & 0xF3) != (0x20 | drive) || status[1] != target)
	return EIO;
  cylinder[drive] = target;
  fd_delay(2);			/* head settle */
  return OK;
}

PRIVATE void dma(unsigned write, unsigned length)
{
  unsigned mask = inb(DMA_MASK);
  unsigned count = length - 1;

  outb(DMA_MASK, mask | DMA_BIT);
  outb(DMA_SELECT, DMA_CH);
  outb(DMA_MODE, write ? 8 : 4);
  outb(DMA_COUNT, count);
  outb(DMA_COUNT + 1, count >> 8);
  outb(DMA_ADDRESS, (unsigned) tmp_phys);
  outb(DMA_ADDRESS + 1, (unsigned) (tmp_phys >> 8));
  outb(DMA_ADDRESS + 2, (unsigned) (tmp_phys >> 16));
  outb(DMA_MASK, mask & ~DMA_BIT);
}

PRIVATE int transfer(unsigned drive, unsigned write, unsigned lba,
			unsigned count)
{
  unsigned char cmd[9], status[7];
  unsigned cyl = lba / (VA_SPT * VA_HEADS);
  unsigned head = (lba / VA_SPT) & 1;
  int r;

  if (cylinder[drive] < 0 && position(drive, -1) != OK) return EIO;
  if (cylinder[drive] != cyl && position(drive, cyl) != OK) return EIO;
  cmd[0] = write ? 0x45 : 0x46;
  cmd[1] = (head << 2) | drive;
  cmd[2] = cyl;
  cmd[3] = head;
  cmd[4] = (lba % VA_SPT) + 1;
  cmd[5] = 3;			/* 1024 bytes per sector */
  cmd[6] = VA_SPT;
  cmd[7] = 0x35;
  cmd[8] = 0xFF;
  dma(write, count * VA_SECSIZE);
  r = command(cmd, 9, 1);
  outb(DMA_MASK, inb(DMA_MASK) | DMA_BIT);
  if (r != OK || result(status, 7) != OK) return EIO;
  if (status[1] & 2) return EROFS;
  if ((status[0] & 0xC3) != drive || status[1] || status[2]) return EIO;
  if (!(inb(DMA_STATUS) & DMA_BIT)) return EIO; /* terminal count */
  return OK;
}

PRIVATE void start_motor(unsigned drive)
{
  unsigned motor = 1 << drive;

  /* Cancel pending motor-off before touching the controller. */
  tmr_clrtimer(&timer);
  if (!(motors & motor)) {
	motors |= motor;
	outb(FDD_MOTOR, motors);
	fd_delay(HZ * 6 / 10);
	cylinder[drive] = -1;
  }
}

/* Report missing media and the write-protect tab before FS modifies the
 * superblock or lets a process put dirty blocks in its cache.
 */
PUBLIC int va_fd_open(unsigned drive, int writing)
{
  unsigned char sense[2], st3;

  start_motor(drive);
  sense[0] = 4;             /* sense drive status */
  sense[1] = drive;
  if (command(sense, 2, 0) != OK || result(&st3, 1) != OK) return EIO;
  if (!(st3 & 0x20)) return ENXIO;
  if (writing && (st3 & 0x40)) return EROFS;
  return OK;
}

PUBLIC int va_fd_transfer(unsigned drive, unsigned write, unsigned lba,
			unsigned count)
{
  int tries, r;
  static unsigned char specify[3] = { 3, 0xDF, 0x30 };

  if (lba >= VA_BLOCKS || count == 0 || count > VA_SPT - (lba % VA_SPT))
	return EINVAL;

  start_motor(drive);
  for (tries = 0; tries < 3; tries++) {
	if (cylinder[drive] < 0 && command(specify, 3, 0) != OK) return EIO;
	r = transfer(drive, write, lba, count);
	if (r != EIO) return r;
	cylinder[drive] = -1;
  }
  return EIO;
}

PUBLIC void va_fd_init(void)
{
  tmr_inittimer(&timer);
  put_irq_handler(&hook, FLOPPY_IRQ, fd_irq);
  outb(FDD_MODE, 1);	/* direct, DMA */
  outb(FDD_CTL, 0x2F);	/* both drives 2HD, 96 TPI, 8 MHz */
  outb(FDD_MISC, 0);	/* no 100 ms timer interrupts */
  enable_irq(&hook);
}
