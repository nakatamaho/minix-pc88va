/* Native PC-88VA 80x20 console. BNN sections 4.1-4.4, IDP status p.31. */
#include "kernel.h"

#define CMD 0x142
#define PARAM 0x146
#define FAILED 0x8000
#define READY 0x4000

_PROTOTYPE(void vafill, (unsigned off, unsigned word, unsigned count));
_PROTOTYPE(void vashift, (void));

PUBLIC volatile unsigned vastage, vastat, vacmd;
PRIVATE unsigned row, column;

/* The selected 640x400 scan timing is the measured VA and VA2 IPL mode.
 * Each record has a parameter count, command byte and parameter bytes.
 * Keep the inherited TVRAM bank, font ROM, clock and palette contents.
 */
PRIVATE unsigned char setup[] = {
  0, 0x13,                                  /* DSPOFF, including sprites */
  14, 0x10, 1,87,16,0,159,0,16,15,25,0,144,64,7,8, /* SYNC */
  6, 0x14, 0,128,32,19,17,32,              /* DSPDEF, 2 bytes, 20 rasters */
  1, 0x16, 0,                               /* ACTSCR, first split */
  1, 0x15, 0xfa,                            /* CURDEF, sprite 31, steady */
  3, 0x82, 0x7e,0,2,                        /* SPRON, double height */
  3, 0x12, 0x7f,0,0,                        /* DSPON */
  4, 0x1e, 0,0,0,0                          /* CURS, home */
};

/* BUSY stays high until the last parameter. Wait only for IBF between
 * bytes. Bound every wait independently of clock ticks and interrupts.
 */
PRIVATE int ready(unsigned mask)
{
  unsigned n = 4096;
  ++vastage;
  do {
	vastat = in_byte(CMD);
	if (vastat & 0x10) break;
	if (!(vastat & mask)) return 1;
  } while (--n);
  vastage |= FAILED;
  return 0;
}

PRIVATE void clear_screen(void)
{
  vafill(0, ' ', 1600);
  vafill(0x8000, 0x70, 1600);
  row = column = 0;
}

PRIVATE void tables(void)
{
  /* Sprite and screen tables. Active split covers 640x400, pitch 160. */
  vafill(0x7e00, 0, 256);
  vafill(0x7f04, 25, 1);
  vafill(0x7f08, 160, 1);
  vafill(0x7f0a, 0x7001, 1);
  vafill(0x7f14, 400, 1);
  vafill(0x7f16, 640, 1);
  /* Sprite 31. TSP word BF80 corresponds to CPU offset FF00.
   * Draw an 8-dot underline in a 32 by 12 monochrome pattern. */
  vafill(0x7ef8, 0x0800, 1);
  vafill(0x7efa, 0x0400, 1);
  vafill(0x7efc, 0xbf80, 1);
  vafill(0x7efe, 0xf0, 1);
  vafill(0xff00, 0, 24);
  vafill(0xff20, 0xff, 1);
  clear_screen();
  /* Sprite over text. Disable both graphics sources without clearing. */
  out_word(0x106, 0x0089);
  out_word(0x108, 0);
}

PRIVATE int initialize(void)
{
  unsigned char *p = setup;
  unsigned count;
  while (p < setup + sizeof(setup)) {
	count = *p++;
	vacmd = *p++;
	if (!ready(5)) return 0;
	out_byte(CMD, vacmd);
	while (count--) {
		if (!ready(1)) return 0;
		out_byte(PARAM, *p++);
	}
	if (!ready(5)) return 0;
	if (vacmd == 0x13) tables();
  }
  vastage = READY;
  return 1;
}

#ifdef G_TEST
_PROTOTYPE(void gtest, (int c));
_PROTOTYPE(void gsample, (void));
#endif

PUBLIC unsigned vacol(void)
{
  return column;
}

PUBLIC void vatty(int c)
{
  if (vastage & FAILED) return;
  if (!vastage && !initialize()) return;
  switch (c) {
#ifdef G_TEST
  case 29: case 30: gtest(c); return;
#endif
  case '\r': column = 0; break;
  case '\n': ++row; break;
  case '\b':
	/* TTY erase echoes BS, space, BS even across automatic wraps. */
	if (column) --column;
	else if (row) {
		--row;
		column = 79;
	}
	break;
  case '\f': clear_screen(); break;
  case '\t': column = (column + 8) & ~7; break;
  default:
	if (c < ' ' || c == 127) return;
	vafill(160*row + 2*column, c & 255, 1);
	++column;
  }
  if (column >= 80) {
	column = 0;
	++row;
  }
  if (row >= 20) {
	vashift();
#ifdef G_TEST
	gsample();
	if (vastage & FAILED) return;
#endif
	row = 19;
  }
  /* The sprite uses double-height rasters, so one row is ten units. */
  vafill(0x7ef8, 0x800 + 10*row, 1);
  vafill(0x7efa, 0x400 + 8*column, 1);
}
