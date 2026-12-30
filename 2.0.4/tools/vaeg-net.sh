#!/usr/bin/env bash
# Build a dedicated VAEG with live serial file input. Leave VAEG_SRC untouched.
set -euo pipefail
cd "$(dirname "$0")/.."
src=${VAEG_SRC:-$HOME/vaeg}
rev=11ec288dce072125b1959f3aac6c6d4d8ec6c380
mkdir -p build
out="$PWD/build/vaeg-net"
exec 9>build/vaeg-net.lock
flock -n 9
if [[ ! -d $out ]]; then
    tmp=$(mktemp -d "$PWD/build/vaeg-src.XXXXXXXX")
    trap 'rm -rf -- "$tmp"' EXIT
    git -C "$src" archive "$rev" | tar -xf - -C "$tmp"
    patch -s -d "$tmp" -p1 --fuzz=0 <pc88va/net/vaeg-follow.patch
    mv "$tmp" "$out"
fi
testdir=$(mktemp -d "$PWD/build/check-vaeg.XXXXXXXX")
trap 'rm -rf -- "$testdir"' EXIT
git -C "$src" show "$rev:sdl2/commng.c" >"$testdir/commng.c"
patch -s --fuzz=0 -o - "$testdir/commng.c" <pc88va/net/vaeg-follow.patch | cmp - "$out/sdl2/commng.c"
cd "$out"
cmake --preset linux-ci-gcc -DVAEG_ENABLE_ARCHIVE_DROP=OFF
cmake --build build/linux-ci-gcc --target vaeg -j "${JOBS:-4}"
