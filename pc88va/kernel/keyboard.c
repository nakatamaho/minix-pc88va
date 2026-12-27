/* The VA keyboard interrupt fills the ROM input queue. Drain from TTY,
 * never from the timer interrupt while another ROM call may be active. */
#include "kernel.h"
#include <termios.h>
#include <minix/com.h>
#include "tty.h"
#include "va.h"

PRIVATE tty_t *console;

PRIVATE void va_read(tty_t *tp)
{
  int key;
  char ch;

  while (tp->tty_incount < TTY_IN_BYTES && (key = va_key()) >= 0) {
	if (key > 127) continue;
	ch = key;
	in_process(tp, &ch, 1);
  }
}

PUBLIC void kb_init(tp)
tty_t *tp;
{
  tp->tty_devread = va_read;
  console = tp;
}

PUBLIC void va_kbd_tick()
{
  if (console != 0 && !console->tty_events) {
	console->tty_events = 1;
	interrupt(TTY);
  }
}

PUBLIC int kbd_loadmap(user_phys)
phys_bytes user_phys;
{
  return ENOTTY;
}

PUBLIC void wreboot(how)
int how;
{
  printf("\nPC-88VA halted.\n");
  va_halt();
}
