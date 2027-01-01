#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")/../.."
base=$PWD/tools/cross
case ${1:-reference} in
    reference) out=$PWD/build/cross ;;
    va) out=$PWD/build/va/cross ;;
    va-probe|va-direct|va-graphics|va-alias|va-m5|va-m5mm|host|va-memopt) out=$PWD/build/$1/cross ;;
    sasi) out=$PWD/build/va/sasi/cross ;;
    *) echo "Usage: $0 [reference|va|va-probe|va-direct|va-graphics|va-alias|va-m5|va-m5mm|host|va-memopt|sasi]" >&2; exit 2 ;;
esac
mkdir -p "$out/bin"
exec 9>"$out/lock"
flock -n 9 || { echo "Another cross build is in progress" >&2; exit 1; }
export I86_ROOT=$out/root I86_RUN=$out/i86-run
"${HOSTCC:-cc}" -std=c11 -O3 -Wall -Wextra "$base/i86.c" "$base/minix.c" -o "$I86_RUN"
if [[ ${1:-reference} == host && -n ${VA175_SEED:-} ]]; then
    PYTHONPATH="$base" python3 tools/va/host_seed.py "$I86_ROOT"
else
    python3 "$base/sysroot.py" "$I86_ROOT"
fi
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
    m5=false
    if [[ $1 == va-m5* || $1 == va-memopt || $1 == host ]]; then m5=true; fi
    if [[ $1 == va-probe || $1 == va-direct || $1 == va-graphics || $1 == va-alias || $m5 == true ]]; then
        patch -s -d "$stage" -p1 --fuzz=0 < pc88va/tsp.patch
        if [[ $1 == va-probe ]]; then
            cp pc88va/tsp/probe.s "$stage/src/kernel/va.s"
        else
            sed -i '1i #define VA_DIRECT 1' "$stage/src/kernel/console.c"
            sed -i 's/winsize_defaults = { 20, 80,/winsize_defaults = { 25, 80,/' "$stage/src/kernel/tty.c"
            cp pc88va/tsp/direct.s "$stage/src/kernel/va.s"
            cp pc88va/tsp/direct.c "$stage/src/kernel/"
            if [[ $1 == va-graphics || $1 == va-alias ]]; then
                sed -i '/^_va_halt:$/a\	call	_gleave' "$stage/src/kernel/va.s"
                cp pc88va/gvram/test.c "$stage/src/kernel/gtest.c"
                cp pc88va/gvram/test.s "$stage/src/kernel/gcopy.s"
                sed -i 's/va_fdc\.o start\.o/va_fdc.o gtest.o gcopy.o start.o/' "$stage/src/kernel/Makefile"
                sed -i '1i #define G_TEST 1' "$stage/src/kernel/direct.c"
                if [[ $1 == va-alias ]]; then
                    sed -i '1i #define G_ALIAS 1' "$stage/src/kernel/gtest.c"
                fi
            fi
            sed -i 's/va\.o va_fdc\.o/va.o direct.o va_fdc.o/' "$stage/src/kernel/Makefile"
        fi
    fi
    if $m5; then
        patch -s -d "$stage" -p1 --fuzz=0 < pc88va/m5.patch
        cp pc88va/m5/m5.c "$stage/src/kernel/"
        sed -i '/^! vafill(/,/^_va_halt:/{ /^_va_halt:/!d; }' "$stage/src/kernel/va.s"
        sed -i 's/direct.o va_fdc.o/direct.o m5.o va_fdc.o/' "$stage/src/kernel/Makefile"
        cat pc88va/m5/window.s >> "$stage/src/kernel/va.s"
        if [[ $1 == va-memopt || $1 == host ]]; then
            patch -s -d "$stage" -p1 --fuzz=0 < pc88va/memopt.patch
        fi
        if [[ $1 == host || $1 == va-m5mm || $1 == va-memopt ]]; then
            sed -i '1i #define M5_RELEASE 1' "$stage/src/kernel/m5.c"
        fi
    fi
    if [[ $1 == host ]]; then
        # Reserve 16 KiB of the i86 FS data segment for HOSTDRV.
        sed -i -E 's/^(#define NR_BUFS +)40([[:space:]])/\124\2/' "$stage/include/minix/config.h"
        patch -s -d "$stage/src/fs" -p1 --fuzz=0 < pc88va/host.patch
        cp ../2.0.4/pc88va/host/host{fs.c,io.s} "$stage/src/fs/"
        cp pc88va/hostpad.s "$stage/src/fs/"
    fi
    if [[ $1 == sasi || $m5 == true ]]; then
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
