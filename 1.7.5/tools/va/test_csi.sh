#!/usr/bin/env bash
# Run the shared console against a checked TVRAM model.
set -eu
cd "$(dirname "$0")/../.."
tmp=$(mktemp -d)
trap 'rm -rf "$tmp"' EXIT
cat >"$tmp/kernel.h" <<'HEADER'
#include <assert.h>
#include <string.h>
#define PRIVATE static
#define PUBLIC
#define _PROTOTYPE(f,args) f args
#define in_byte(p) 0
#define out_byte(p,v) ((void)0)
#define out_word(p,v) ((void)0)
HEADER
cat >"$tmp/check.c" <<'TEST'
#include "direct.c"
static unsigned short ram[32768];
static unsigned words, windows;
#define START (ram[0x7f10/2]/2)
#define CH(n) ram[START+(n)]
#define AT(n) ram[0x4000+START+(n)]
void vafill(unsigned off, unsigned word, unsigned count)
{
  words += count;
  windows += (count+31)/32;
  assert(!(off & 1) && off/2+count <= 32768);
  while (count--) { ram[off/2] = word; off += 2; }
}
void vashift(unsigned src, unsigned dst, unsigned count)
{
  words += count;
  windows += (count+31)/32;
  assert(src < 65536 && dst < 65536 && src/32768 == dst/32768);
  assert(count && (src >= dst || src+2*count <= dst));
  assert((src%32768)/2+count <= 201*80 && (dst%32768)/2+count <= 201*80);
  while (count--) { ram[dst/2] = ram[src/2]; dst += 2; src += 2; }
}
static void emit(const char *p)
{
  while (*p) vatty(*p++);
  assert(row < 25 && column < 80);
}
int main(void)
{
  emit("\033[0m\033[H\033[0J\033[7m\033[24;1H\033[K\033[0m\033[7mELLE\033[0m\033[1;1H");
  assert(!row && !column && CH(1840)=='E' && AT(1840)==0x74 && AT(1919)==0x74);
  emit("ABC\033[2D\033[@Z");
  assert(CH(1)=='Z' && CH(2)=='B' && CH(3)=='C' && AT(1)==0x70);
  emit("\033[1D\033[P");
  assert(CH(1)=='B' && CH(2)=='C' && CH(3)==' ');
  emit("\033[H\033M");
  assert(CH(80)=='A' && CH(1920)=='E' && AT(1920)==0x74);
  emit("\033[M");
  assert(CH(0)=='A' && CH(1840)=='E' && AT(1840)==0x74);
  emit("\033[25;80HX");
  assert(CH(1760)=='E' && AT(1760)==0x74 && CH(1919)=='X');
  emit("\033[99999999;9999999H\033[99999L\033[99999@\033[?25h");
  assert(row==24 && column==79);
  emit("\033[2J\033[H");
  assert(CH(1760)==' ' && AT(1760)==0x70 && !row && !column);
  /* Edit both directions with a nonzero display origin. */
  assert(START == 80 && ram[0x7f04/2] == 201);
  emit("ABCD\033[3D\033[@Z\033[1D\033[P");
  assert(CH(0)=='A' && CH(1)=='B' && CH(3)=='D');
  emit("\033[H\033[L");
  assert(CH(0)==' ' && CH(80)=='A');
  emit("\033[M");
  assert(CH(0)=='A' && CH(80)==' ');
  emit("\f");
  assert(!START && !row && !column);
  /* Check every frame across five compactions, including reverse video. */
  for (int i=0; i<1000; ++i) {
    emit(i%2 ? "\033[7m" : "\033[0m");
    vatty('A'+i%26);
    emit("\033[0m\r");
    words = windows = 0;
    vatty('\n');
    int scrolls = i<24 ? 0 : i-23;
    int wrap = scrolls && !(scrolls%177);
    assert(START == 80*(scrolls%177));
    /* Exclude the two sprite position writes after each newline. */
    assert(words == 2u + (scrolls ? 161 : 0) + (wrap ? 3840 : 0));
    assert(windows == 2u + (scrolls ? 7 : 0) + (wrap ? 120 : 0));
    for (int j=0; j<24 && j<=i; ++j) {
      int line = scrolls+j;
      assert(CH(80*j)=='A'+line%26 && AT(80*j)==(line%2 ? 0x74 : 0x70));
    }
    for (int j=1920; j<2000; ++j) assert(CH(j)==' ' && AT(j)==0x70);
  }
  assert(ram[0x7e00/2]==0 && ram[0x7ef8/2]==0x400+24*8);
  for (int j=0; j<8; ++j) {
    assert(ram[0xff00/2+2*j]==0xff && ram[0xff00/2+2*j+1]==0);
  }
  emit("\f");
  assert(!START && CH(0)==' ' && AT(0)==0x70);
  return 0;
}
TEST
cc -std=c99 -I"$tmp" -Ipc88va/tsp "$tmp/check.c" -o "$tmp/check"
"$tmp/check"
echo "CSI tests passed"
