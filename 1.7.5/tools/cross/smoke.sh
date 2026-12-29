#!/usr/bin/env bash
# Exercise ACK, AS, LD, CV, the MINIX libc and the Linux user-mode adapter.
set -euo pipefail
cd -- "$(dirname -- "$0")/../../build/cross"
runner=$PWD/i86-run
root=$PWD/root
test -x "$runner"
tmp=$(mktemp -d "$root/usr/src/test.XXXXXX")
trap 'rm -rf -- "$tmp"' EXIT
cd "$tmp"
cat >test.c <<'C'
#include <stdio.h>
#include <string.h>
int main(int argc, char **argv)
{
    long x;
    if (argc != 2 || strcmp(argv[1], "OK") != 0) return 1;
    if (sizeof(int) != 2 || sizeof(void *) != 2 || sizeof(long) != 4) return 2;
    x = 1234567L * argc;
    printf("%s %ld %ld\n", argv[1], x / 13L, x % 13L);
    return 0;
}
C
"$runner" "$root" /usr/bin/cc -i -o test test.c
test "$("$runner" "$root" ./test OK)" = "OK 189933 5"
if "$runner" "$root" ./test BAD; then exit 1; fi
echo 'int f(void) { return ; broken }' >bad.c
if "$runner" "$root" /usr/bin/cc -c bad.c 2>err; then exit 1; fi
grep -q bad.c err
echo 'i86 ACK smoke test passed'
