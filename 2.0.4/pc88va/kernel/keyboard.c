/* PC-88VA keyboard. IRQ1 delivers one make/break code on 01C1h.
 * The interrupt handler does no screen I/O. Translate keys in the TTY task.
 */
#include "kernel.h"
#include <termios.h>
#include <minix/com.h>
#include "tty.h"
#include "va.h"

#define KEY_DATA 0x1C1
#define MASK 63
PRIVATE unsigned char queue[MASK+1];
PRIVATE volatile unsigned head, tail;

PRIVATE irq_hook_t hook;

PRIVATE int keyboard_irq(irq_hook_t *hp)
{
  unsigned code = inb(KEY_DATA);
  unsigned next = (head + 1) & MASK;

  if (next != tail) {
	queue[head] = code;
	head = next;
	tty_table[0].tty_events = 1;
	force_timeout();
  }
  return 1;
}

/* Scan rows 00h..34h on a Japanese VA keyboard, in physical key order. */
PRIVATE char plain[] = {
  "\0331234567890-^\\\b\t"
  "qwertyuiop@[\rasd"
  "fghjkl;:]zxcvbnm"
  ",./_ "
};
PRIVATE char shifted[] = {
  "\033!\"#$%&'()0=~|\b\t"
  "QWERTYUIOP`{\rASD"
  "FGHJKL+*}ZXCVBNM"
  "<>?_ "
};

PRIVATE void va_read(tty_t *tp)
{
  static int left, right, caps, ctrl;
  int code, down, ch;
  char buf[3];

  while (tail != head) {
	code = queue[tail];
	tail = (tail + 1) & MASK;
	down = !(code & 0x80);
	code &= 0x7F;

	switch (code) {
	case 0x70: left = down; continue;
	case 0x78: right = down; continue;
	case 0x71: caps = down; continue;
	case 0x74: ctrl = down; continue;
	}
	if (!down) continue;
	if (code < sizeof(plain)-1) {
		ch = (left || right ? shifted : plain)[code];
		if (ctrl) {
			if (ch == '?') ch = 127;
			else if (ch == ' ' || (ch >= '@' && ch <= '~')) ch &= 31;
		} else if (caps && (ch | 32) >= 'a' && (ch | 32) <= 'z') {
			ch ^= 32;
		}
	} else if (code >= 0x3A && code <= 0x3E) {
		buf[0] = ESC;
		buf[1] = '[';
		buf[2] = "ADCBH"[code - 0x3A];
		(void) in_process(tp, buf, 3);
		continue;
	} else if (code >= 0x40 && code <= 0x50) {
		ch = "-/789*456+123=0,."[code - 0x40];
	} else if (code == 0x79) ch = '\r';
	else if (code == 0x39) ch = 127;
	else if (code == 0x60) ch = 3;
	else continue;
	buf[0] = ch;
	(void) in_process(tp, buf, 1);
  }
}

PUBLIC void kb_init(tp)
tty_t *tp;
{
  tp->tty_devread = va_read;
  put_irq_handler(&hook, KEYBOARD_IRQ, keyboard_irq);
  enable_irq(&hook);
}

PUBLIC int kbd_loadmap(user_phys)
phys_bytes user_phys;
{
  return ENOTTY;
}

PUBLIC void wreboot(how)
int how;
{
  va_fd_stop();
  printf("\nPC-88VA halted.\n");
  va_halt();
}
