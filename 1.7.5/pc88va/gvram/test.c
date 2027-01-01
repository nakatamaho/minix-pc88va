/* Destructive data test for disposable VAEG sessions only. No MM changes.
 * 2.TXT MemMode, 0510h, 0518h and 4.TXT independent graphics access.
 * The direct console owns the aperture. Run only under _vabusy in TTY
 * context and do not touch TVRAM until the bank is restored.
 */
#include "kernel.h"
#include "driver.h"

_PROTOTYPE(void vatty, (int c));
_PROTOTYPE(void vashift, (unsigned src, unsigned dst, unsigned count));
_PROTOTYPE(void vafill, (unsigned off, unsigned word, unsigned count));
extern volatile unsigned vastage;
_PROTOTYPE(unsigned gflags, (void));
_PROTOTYPE(void gread, (void));
_PROTOTYPE(void gdone, (void));
_PROTOTYPE(void gafter, (void));
_PROTOTYPE(void gcopy, (unsigned seg, unsigned off, unsigned *buf, int mode));

#define MAP 0x153
#define TEXT 0x41
#define GRAPH 0x44
#define RAMSIZE 512
#define BLOCKS 512
#define WORDS 256

PRIVATE unsigned want[WORDS], got[WORDS], screen[4000], rsa;
PRIVATE volatile unsigned guard[16];
PRIVATE unsigned phase, probes, scrolls, ramtime, grtime, vrtime, fail;
PRIVATE unsigned badseg, badoff, actual, expected;
PUBLIC volatile unsigned gstate, gmap, gowned;
PRIVATE unsigned shtime;

PRIVATE void say(char *s)
{
  while (*s) vatty(*s++);
}

PRIVATE void hexnum(unsigned n)
{
  int i;
  for (i = 12; i >= 0; i -= 4) vatty("0123456789ABCDEF"[(n >> i) & 15]);
}

PRIVATE void screen_copy(int save)
{
  unsigned b;
  int i;
  phys_bytes src;
  /* Save or check the 25 visible rows of both planes. */
  for (b = 0; b < 2; ++b) {
	src = (b ? 0xa8000L : 0xa0000L) + rsa;
	for (i = 0; i < 2000; i += 80) {
		phys_copy(src + 2*i, vir2phys(got), 160L);
		if (save) memcpy(screen+2000*b+i, got, 160);
		else if (memcmp(screen+2000*b+i, got, 160)) fail = 6;
	}
  }
}

/* Do not change SMM, GMSP or the ROM selector. No register writes
 * unless V3 multi-plane independent access is already active. */
PRIVATE int enter(void)
{
  gmap = in_byte(MAP);
  if (gmap != TEXT || low_memsize != RAMSIZE || !(gflags() & 0x200)
      || !tmp_phys || tmp_phys > 0x80000L - DMA_BUF_SIZE)
	return 1;
  if ((in_byte(0x518) & 128) || (in_byte(0x510) & 1)) return 2;
  gowned = 1;
  out_byte(MAP, GRAPH);
  if (in_byte(MAP) != GRAPH) return 3;
  return 0;
}

PUBLIC void gleave(void)
{
  if (gowned) {
	out_byte(MAP, TEXT);
	gowned = 0;
  }
  if (in_byte(MAP) != TEXT) {
	fail = 4;
	vastage |= 0x8000;
  }
}

/* Block numbers include the plane index. No 16-bit length reaches 64K. */
PRIVATE void block(unsigned b, int read)
{
  unsigned i, seed, seg, off, v;
  seg = 0xa000 + ((b >> 7) << 12);
  off = (b & 127) << 9;
#ifdef G_ALIAS
  if (seg == 0xd000) seg = 0xa000;
#endif
  seed = (b >> 7)*0x1111;
  if (phase == 2) {
	seed ^= off;
	for (i = 0; i < WORDS; ++i) want[i] = seed ^ (2*i);
  } else {
	v = seed ^ (phase ? 0x5555 : 0xaaaa);
	for (i = 0; i < WORDS; ++i) want[i] = v;
  }
  /* Cross-check byte stores by word reads and vice versa. */
  gcopy(seg, off, read ? got : want, read | (((phase ^ read) & 1) << 1));
  if (!read) return;
  for (i = 0; i < WORDS; ++i) {
	if (got[i] == want[i]) continue;
	fail = 5;
	badseg = 0xa000 + ((b >> 7) << 12);
	badoff = off + 2*i + (((got[i] ^ want[i]) & 255) == 0);
	actual = got[i];
	expected = want[i];
	break;
  }
}

PRIVATE unsigned bench(phys_bytes src, phys_bytes dst)
{
  int i;
  clock_t start = get_uptime();
  for (i = 0; i < 2048; i++) phys_copy(src, dst, 512L);
  return (unsigned) (get_uptime() - start);
}

PRIVATE void report(void)
{
  if (vastage & 0x8000) return;
  say("\r\nGVRAM ");
  if (fail) {
	say("FAIL "); hexnum(fail);
	say(" SEG "); hexnum(badseg);
	say(" OFF "); hexnum(badoff);
	say(" WANT "); hexnum(expected);
	say(" GOT "); hexnum(actual);
  } else {
	say("OK 256 KiB TICKS RAM/W/R ");
	hexnum(ramtime); vatty('/'); hexnum(grtime); vatty('/'); hexnum(vrtime);
	say(" SCR128 "); hexnum(shtime);
	say(" PROBES "); hexnum(probes);
  }
  say("\r\n");
}

PUBLIC void gtest(int c)
{
  unsigned i, b;
  clock_t start;
  if (c == 29 ? gstate != 0 : gstate != 2) return;
  if (fail) {
	report();
	gafter();
	return;
  }
  gstate = 1;
  if (!(gflags() & 0x200) || in_byte(MAP) != TEXT) {
	fail = 1;
	gleave();
	if (c == 29) gdone();
	else gafter();
	return;
  }
  if (c == 29) {
	for (i = 0; i < 16; i++) guard[i] = i ^ 0xa55a;
	ramtime = bench(vir2phys(want), vir2phys(got));
  }
  phys_copy(0xa7f10L, vir2phys(&rsa), 2L);
  screen_copy(1);
  if (c == 29) {
	/* Restore the saved screen after timing 128 complete scrolls. */
	start = get_uptime();
	for (i = 0; i < 128; ++i) {
		vashift(rsa+160, rsa, 1920);
		vashift(0x80a0+rsa, 0x8000+rsa, 1920);
		vafill(rsa+3840, 32, 80);
		vafill(0x8000+rsa+3840, 0x70, 80);
	}
	shtime = (unsigned) (get_uptime() - start);
	phys_copy(vir2phys(screen), 0xa0000L+rsa, 4000L);
	phys_copy(vir2phys(screen+2000), 0xa8000L+rsa, 4000L);
  }
  fail = enter();
  if (!fail && c == 29) {
	grtime = bench(vir2phys(want), 0xa0000L);
	vrtime = bench(0xa0000L, vir2phys(got));
  }
  for (phase = c == 29 ? 0 : 2; !fail && phase < 3; ++phase) {
	if (c == 29) for (b = 0; b < BLOCKS; ++b) block(b, 0);
	gread();
	for (b = 0; !fail && b < BLOCKS; ++b) block(b, 1);
  }
  gleave();
  if (!fail) screen_copy(0);
  for (i = 0; i < 16; i++) if (guard[i] != (i ^ 0xa55a)) fail = 7;
  report();
  phase = 2;
  gstate = fail ? 4 : c == 29 ? 2 : 3;
  if (c == 29) gdone();
  else gafter();
}

PUBLIC void gsample(void)
{
  if (gstate != 2 || fail || (++scrolls & 7) != 0) return;
  fail = enter();
  if (!fail) block((probes++ * 131) & 511, 1);
  gleave();
}
