/* Native PC-88VA 80x25 console. BNN sections 4.1-4.4, IDP status p.31. */
#include "kernel.h"

#define CMD 0x142
#define PARAM 0x146
#define FAILED 0x8000
#define READY 0x4000

_PROTOTYPE(void vafill, (unsigned off, unsigned word, unsigned count));
_PROTOTYPE(void vashift, (unsigned src, unsigned dst, unsigned count));

PUBLIC volatile unsigned vastage, vastat, vacmd;
/* 201 complete 160-byte rows fit below the sprite table at 0x7e00.
 * Keep the origin in cells. The TSP RSA field uses byte offsets. */
#define ROWS 25
#define LAST_ROW (ROWS-1)
#define FB_ROWS 201
#define RSA 0x7f10
PRIVATE unsigned row, column, origin;

/* The selected 640x400 scan timing is the measured VA and VA2 IPL mode.
 * Each record has a parameter count, command byte and parameter bytes.
 * Keep the inherited TVRAM bank, font ROM, clock and palette contents.
 */
PRIVATE unsigned char setup[] = {
  0, 0x13,                                  /* DSPOFF, including sprites */
  14, 0x10, 1,87,16,0,159,0,16,15,25,0,144,64,7,8, /* SYNC */
  6, 0x14, 0,128,32,15,15,32,              /* DSPDEF, 2 bytes, 16 rasters */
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
  vafill(0, ' ', (80*ROWS));
  vafill(0x8000, 0x70, (80*ROWS));
  row = column = origin = 0;
  vafill(RSA, 0, 1);
}

PRIVATE void tables(void)
{
  unsigned i;

  /* Sprite and screen tables. Active split covers 640x400, pitch 160. */
  vafill(0x7e00, 0, 256);
  vafill(0x7f04, FB_ROWS, 1);
  vafill(0x7f08, 160, 1);
  vafill(0x7f0a, 0x7001, 1);
  vafill(0x7f14, 400, 1);
  vafill(0x7f16, 640, 1);
  /* Sprite 31. TSP word BF80 corresponds to CPU offset FF00.
   * Double eight monochrome rows to cover one 8x16 text cell. */
  vafill(0x7ef8, 0x0400, 1);
  vafill(0x7efa, 0x0400, 1);
  vafill(0x7efc, 0xbf80, 1);
  vafill(0x7efe, 0xf0, 1);
  vafill(0xff00, 0, 16);
  for (i = 0; i < 8; ++i) vafill(0xff00 + 4*i, 0xff, 1);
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

/* Mode 1 uses bits 7..4 for foreground, bit 2 for reverse and bit 1
 * for blink. Use reverse for underline on this display. */
PRIVATE unsigned attr = 0x70;
PRIVATE unsigned state, arg[8], index_arg;

PRIVATE void cursor(void)
{
  vafill(0x7ef8, 0x400 + 8*row, 1);
  vafill(0x7efa, 0x400 + 8*column, 1);
}

PRIVATE void blank(unsigned pos, unsigned count)
{
  pos += origin;
  vafill(2*pos, ' ', count);
  vafill(0x8000 + 2*pos, attr, count);
}

/* All offsets here are cells. Copy backwards in forward-safe chunks
 * on insertion. The assembly bounds the time spent in the TVRAM map. */
PRIVATE void move(unsigned src, unsigned dst, unsigned count)
{
  unsigned n, off;

  src += origin;
  dst += origin;
  while (count) {
	n = count;
	if (dst > src && n > dst-src) n = dst-src;
	count -= n;
	off = dst > src ? count : 0;
	vashift(2*(src+off), 2*(dst+off), n);
	vashift(0x8000+2*(src+off), 0x8000+2*(dst+off), n);
  }
}

/* Prepare both planes before switching the display. At the last
 * origin the retained rows 177..200 are disjoint from rows 0..23. */
PRIVATE void scroll(void)
{
  if (origin < (FB_ROWS-ROWS)*80) {
	origin += 80;
  } else {
	origin = 0;
	move((FB_ROWS-LAST_ROW)*80, 0, LAST_ROW*80);
  }
  blank(LAST_ROW*80, 80);
  vafill(RSA, 2*origin, 1);
}

PRIVATE unsigned limit(unsigned value, unsigned max)
{
  return value > max ? max : value;
}

PRIVATE void csi(int c)
{
  unsigned n = arg[0] ? arg[0] : 1;
  unsigned pos = 80*row + column;
  unsigned end, begin, i;

  switch (c) {
  case 'H': case 'f':
	row = limit(n-1, LAST_ROW);
	column = arg[1] ? limit(arg[1]-1, 79) : 0;
	break;
  case 'A': row -= limit(n, row); break;
  case 'B': row = limit(row+n, LAST_ROW); break;
  case 'C': column = limit(column+n, 79); break;
  case 'D': column -= limit(n, column); break;
  case 'J': case 'K':
	begin = c == 'J' ? 0 : 80*row;
	end = c == 'J' ? (80*ROWS) : begin+80;
	if (!arg[0]) blank(pos, end-pos);
	if (arg[0] == 1) blank(begin, pos+1-begin);
	if (arg[0] == 2) blank(begin, end-begin);
	break;
  case 'L': case 'M': case '@': case 'P':
	if (c == 'L' || c == 'M') {
		pos = 80*row;
		end = (80*ROWS);
		n = 80*limit(n, ROWS-row);
	} else {
		end = 80*(row+1);
		n = limit(n, end-pos);
	}
	if (c == 'L' || c == '@') {
		move(pos, pos+n, end-pos-n);
		blank(pos, n);
	} else {
		move(pos+n, pos, end-pos-n);
		blank(end-n, n);
	}
	break;
  case 'm':
	for (i = 0; i <= index_arg; ++i) {
		switch (arg[i]) {
		case 0: attr = 0x70; break;
		case 1: attr |= 0x80; break;
		case 4: case 7: attr |= 4; break;
		case 5: attr |= 2; break;
		case 22: attr &= ~0x80; break;
		case 24: case 27: attr &= ~4; break;
		case 25: attr &= ~2; break;
		}
	}
	break;
  }
}

/* Preserve partial ESC/CSI sequences across writes. Discard unsupported
 * parameters through the final byte. Cap numbers before multiplying. */
PRIVATE int escape(int c)
{
  if (c == 27) {
	state = 1;
	return 1;
  }
  if (!state) return 0;
  if (c < 32 || c >= 127) {
	state = 0;
	return 0;
  }
  if (state == 1) {
	state = 0;
	if (c == '[') {
		state = 2;
		index_arg = arg[0] = arg[1] = 0;
	} else if (c == 'M') {
		if (row) --row;
		else {
			move(0, 80, LAST_ROW*80);
			blank(0, 80);
		}
		cursor();
	}
  } else if (c >= 64) {
	if (state == 2) {
		csi(c);
		cursor();
	}
	state = 0;
  } else if (state == 2) {
	if (c >= '0' && c <= '9')
		arg[index_arg] = limit(arg[index_arg]*10 + c-'0', 999);
	else if (c == ';' && index_arg < 7) arg[++index_arg] = 0;
	else state = 3;
  }
  return 1;
}

PUBLIC void vatty(int c)
{
  unsigned off;

  if (vastage & FAILED) return;
  if (!vastage && !initialize()) return;
  if (escape(c)) return;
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
	off = 2*(origin + 80*row + column);
	vafill(off, c & 255, 1);
	vafill(0x8000 + off, attr, 1);
	++column;
  }
  if (column >= 80) {
	column = 0;
	++row;
  }
  if (row >= ROWS) {
	scroll();
#ifdef G_TEST
	gsample();
	if (vastage & FAILED) return;
#endif
	row = LAST_ROW;
  }
  cursor();
}
