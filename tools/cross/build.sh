#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/../.."
base=$PWD/tools/cross
out=$PWD/build/cross
mkdir -p "$out/bin"
exec 9>"$out/lock"
flock -n 9 || { echo "Another cross build is in progress" >&2; exit 1; }
export I86_ROOT=$out/root I86_RUN=$out/i86-run
"${HOSTCC:-cc}" -std=c11 -O3 -Wall -Wextra "$base/i86.c" "$base/minix.c" -o "$I86_RUN"
python3 "$base/sysroot.py" "$I86_ROOT"
for name in cc install installboot; do
    ln -sf "$base/tool" "$out/bin/$name"
done
export PATH=$out/bin:$PATH
# Replace only the staging copies. Never compile into the original tree.
stage=$I86_ROOT/usr
mkdir -p "$stage/src"
rm -rf -- "$stage/include" "$stage/src/"{kernel,mm,fs,tools}
cp -R include "$stage/"
cp -R src/{kernel,mm,fs,tools} "$stage/src/"
cd "$stage/src"
for target in kernel mm fs; do
    flags=-I/usr/include
    if [[ $target == kernel ]]; then flags="-m $flags"; fi
    make -C "$target" -rR -j "${JOBS:-4}" -f Makefile -f "$base/rules.mk" \
        u=../.. CFLAGS="$flags" "$target"
done
make -C tools -rR -f Makefile image
cp tools/image "$out/image"
sha256sum "$out/image"
