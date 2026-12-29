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
#define AT(n) ram[0x4000+(n)]
void vafill(unsigned off, unsigned word, unsigned count)
{
  assert(!(off & 1) && off/2+count <= 32768);
  while (count--) { ram[off/2] = word; off += 2; }
}
void vashift(unsigned src, unsigned dst, unsigned count)
{
  assert(count && (src >= dst || src+2*count <= dst));
  assert((src%32768)/2+count <= 1600 && (dst%32768)/2+count <= 1600);
  while (count--) { ram[dst/2] = ram[src/2]; dst += 2; src += 2; }
}
static void emit(const char *p)
{
  while (*p) vatty(*p++);
  assert(row < 20 && column < 80);
}
int main(void)
{
  emit("\033[0m\033[H\033[0J\033[7m\033[19;1H\033[K\033[0m\033[7mELLE\033[0m\033[1;1H");
  assert(!row && !column && ram[1440]=='E' && AT(1440)==0x74 && AT(1519)==0x74);
  emit("ABC\033[2D\033[@Z");
  assert(ram[1]=='Z' && ram[2]=='B' && ram[3]=='C' && AT(1)==0x70);
  emit("\033[1D\033[P");
  assert(ram[1]=='B' && ram[2]=='C' && ram[3]==' ');
  emit("\033[H\033M");
  assert(ram[80]=='A' && ram[1520]=='E' && AT(1520)==0x74);
  emit("\033[M");
  assert(ram[0]=='A' && ram[1440]=='E' && AT(1440)==0x74);
  emit("\033[20;80HX");
  assert(ram[1360]=='E' && AT(1360)==0x74 && ram[1519]=='X');
  emit("\033[99999999;9999999H\033[99999L\033[99999@\033[?25h");
  assert(row==19 && column==79);
  emit("\033[2J\033[H");
  assert(ram[1360]==' ' && AT(1360)==0x70 && !row && !column);
  return 0;
}
TEST
cc -std=c99 -I"$tmp" -Ipc88va/tsp "$tmp/check.c" -o "$tmp/check"
"$tmp/check"
echo "CSI tests passed"
