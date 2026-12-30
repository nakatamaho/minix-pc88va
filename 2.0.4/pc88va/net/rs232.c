/* Fixed raw SLIP line for the VAEG PC-88VA 8251 and PIT channel 2. */
#include "kernel.h"
#include <termios.h>
#include <minix/com.h>
#include "tty.h"
#include "proc.h"

#define DATA_PORT 0x20
#define STATUS_PORT 0x21
#define MASK 2047

PRIVATE irq_hook_t rxhook;
PRIVATE volatile unsigned head, tail;
PRIVATE char rxbuf[MASK+1];
PUBLIC volatile unsigned vaover;

PRIVATE int rxirq(irq_hook_t *hp)
{
  unsigned next;
  char c;

  if (inb(STATUS_PORT) & 2) {
	c = inb(DATA_PORT);
	next = (head + 1) & MASK;
	if (next == tail) ++vaover;
	else {
		rxbuf[head] = c;
		head = next;
		tty_table[NR_CONS].tty_events = 1;
		force_timeout();
	}
  }
  return 1;
}

PRIVATE void rxread(tty_t *tp)
{
  int n;
  unsigned end;

  while ((end = head) != tail) {
	if (end < tail) end = MASK+1;
	n = in_process(tp, rxbuf+tail, end-tail);
	if (n == 0) break;
	tail = (tail+n) & MASK;
  }
}

PRIVATE void txwrite(tty_t *tp)
{
  char buf[64];
  int i, n, result;
  unsigned tries;
  phys_bytes src;

  if (!tp->tty_outleft || tp->tty_inhibited) return;
  while ((n = tp->tty_outleft) != 0) {
	if (n > sizeof(buf)) n = sizeof(buf);
	src = proc_vir2phys(proc_addr(tp->tty_outproc), tp->tty_out_vir);
	phys_copy(src, vir2phys(buf), (phys_bytes)n);
	for (i = 0; i < n; ++i) {
		tries = 4096;
		while (!(inb(STATUS_PORT) & 1)) {
			if (--tries == 0) {
				result = EIO;
				tp->tty_outleft = 0;
				goto done;
			}
		}
		outb(DATA_PORT, buf[i] & 255);
	}
	tp->tty_out_vir += n;
	tp->tty_outcum += n;
	tp->tty_outleft -= n;
  }
  result = tp->tty_outcum;
done:
  tty_reply(tp->tty_outrepcode, tp->tty_outcaller, tp->tty_outproc, result);
  tp->tty_outcum = 0;
}

/* Raw SLIP must not inject terminal echo or software flow control. */
PRIVATE void noecho(tty_t *tp, int c)
{
}

PRIVATE void rxflush(tty_t *tp)
{
  tail = head;
}

PRIVATE void rawline(tty_t *tp)
{
  tp->tty_termios.c_iflag = 0;
  tp->tty_termios.c_oflag = 0;
  tp->tty_termios.c_lflag = 0;
  tp->tty_termios.c_cc[VMIN] = 1;
  tp->tty_termios.c_cc[VTIME] = 0;
  tp->tty_min = 1;
}

PUBLIC void rs_init(tty_t *tp)
{
  tp->tty_devread = rxread;
  tp->tty_devwrite = txwrite;
  tp->tty_ioctl = rawline;
  tp->tty_icancel = rxflush;
  tp->tty_echo = noecho;
  rawline(tp);
  /* Mask RX/TX on the system PPI and reset the 8251. */
  outb(0x1cf, 0);
  outb(0x1cf, 4);
  outb(STATUS_PORT, 0);
  outb(STATUS_PORT, 0);
  outb(STATUS_PORT, 0);
  outb(STATUS_PORT, 0x40);
  /* 8N1, x16 clock. PIT channel 2 divides 1996800 Hz by 13. */
  outb(STATUS_PORT, 0x4e);
  outb(STATUS_PORT, 0x37);
  outb(0x1a6, 0xb4);
  outb(0x1a4, 13);
  outb(0x1a4, 0);
  put_irq_handler(&rxhook, 4, rxirq);
  enable_irq(&rxhook);
  outb(0x1cf, 1);
}
