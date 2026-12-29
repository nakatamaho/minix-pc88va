/* One 80-column console. The selected backend owns layout and scrolling. */
#include "kernel.h"
#include <termios.h>
#include <minix/com.h>
#include "tty.h"
#include "proc.h"
#include "va.h"

/* klib88.s references these even when the IBM display routines are unused. */
PUBLIC unsigned vid_seg, vid_size, vid_mask, blank_color;

#ifdef VA_DIRECT
_PROTOTYPE(unsigned vacol, (void));
#endif

PRIVATE void va_echo(tty_t *tp, int c)
{
#ifdef VA_DIRECT
  tp->tty_position = vacol();
#endif
  if ((tp->tty_termios.c_oflag & OPOST) != 0) {
	if (c == '\n' && (tp->tty_termios.c_oflag & ONLCR)) {
		va_put('\r');
		tp->tty_position = 0;
	}
	if (c == '\t') {
		do {
			va_put(' ');
		} while (++tp->tty_position & TAB_MASK);
#ifdef VA_DIRECT
		tp->tty_position = vacol();
#endif
		return;
	}
  }
#ifndef VA_DIRECT
  if (c == '\r') tp->tty_position = 0;
  if (c == '\b' && tp->tty_position > 0) tp->tty_position--;
  if (c >= ' ') tp->tty_position = (tp->tty_position + 1) % 80;
#endif
  va_put(c & 255);
#ifdef VA_DIRECT
  tp->tty_position = vacol();
#endif
}

PRIVATE void va_write(tty_t *tp)
{
  char buf[64];
  int n, i;
  phys_bytes user;

  if (!tp->tty_outleft || tp->tty_inhibited) return;
  while ((n = tp->tty_outleft) != 0) {
	if (n > sizeof(buf)) n = sizeof(buf);
	user = proc_vir2phys(proc_addr(tp->tty_outproc), tp->tty_out_vir);
	phys_copy(user, vir2phys(buf), (phys_bytes) n);
	tp->tty_out_vir += n;
	tp->tty_outcum += n;
	tp->tty_outleft -= n;
	for (i = 0; i < n; i++) va_echo(tp, buf[i] & 255);
  }
  tty_reply(tp->tty_outrepcode, tp->tty_outcaller, tp->tty_outproc,
		tp->tty_outcum);
  tp->tty_outcum = 0;
}

PUBLIC void scr_init(tp)
tty_t *tp;
{
  kb_init(tp);
  tp->tty_devwrite = va_write;
  tp->tty_echo = va_echo;
}

PUBLIC void putk(c)
int c;
{
  if (c == '\n') va_put('\r');
  if (c != 0) va_put(c & 255);
}

PUBLIC int con_loadfont(user_phys)
phys_bytes user_phys;
{
  return ENOTTY;
}
