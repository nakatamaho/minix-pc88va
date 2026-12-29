#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/../.."
base=$PWD/tools/cross
case ${1:-reference} in
    reference) out=$PWD/build/cross ;;
    va) out=$PWD/build/va/cross ;;
    va-probe) out=$PWD/build/va-probe/cross ;;
    sasi) out=$PWD/build/va/sasi/cross ;;
    *) echo "Usage: $0 [reference|va|va-probe|sasi]" >&2; exit 2 ;;
esac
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
if [[ ${1:-reference} != reference ]]; then
    patch -s -d "$stage" -p1 --fuzz=0 < pc88va/va.patch
    cp pc88va/kernel/* "$stage/src/kernel/"
    if [[ $1 == va-probe ]]; then
        patch -s -d "$stage" -p1 --fuzz=0 < pc88va/tsp.patch
        cp pc88va/tsp/probe.s "$stage/src/kernel/va.s"
    fi
    if [[ $1 == sasi ]]; then
        patch -s -d "$stage" -p1 --fuzz=0 < pc88va/sasi.patch
        cp pc88va/sasi/wini.c "$stage/src/kernel/"
    fi
fi
cd "$stage/src"
for target in kernel mm fs; do
    flags=-I/usr/include
    if [[ $target == kernel ]]; then flags="-m $flags"; fi
    make -C "$target" -rR -j "${JOBS:-4}" -f Makefile -f "$base/rules.mk" \
        u=../.. CFLAGS="$flags" "$target"
done
make -C tools -rR -f Makefile image
if [[ ${1:-reference} != reference ]]; then
    make -C tools -rR -o /usr/include/minix/config.h -f Makefile ps
fi
cp tools/image "$out/image"
sha256sum "$out/image"
