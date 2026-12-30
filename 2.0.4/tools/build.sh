#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/.."
base=$(realpath ../1.7.5/tools/cross)
dist=$(realpath "${MINIX204_DIR:-build/dist}")
(cd "$dist" && sha256sum -c "$OLDPWD/media.sha256")
variant=${1:-reference}
case $variant in reference|sasi|memopt|net|host|fd) ;; *) exit 2 ;; esac
out=$PWD/build/$variant
mkdir -p "$out/bin"
exec 9>"$out/lock"
flock -n 9
export I86_ROOT=$out/root I86_RUN=$out/i86-run
cc -O3 -std=c11 "$base"/{i86,minix}.c -o "$I86_RUN"
stage=$I86_ROOT/usr
mkdir -p "$stage" "$I86_ROOT/tmp"
gzip -dc "$dist/i86/USR.TAZ" | tar -xf - --no-same-owner -C "$stage" bin lib
for name in cc install installboot; do ln -sf "$base/tool" "$out/bin/$name"; done
export PATH=$out/bin:$PATH
rm -rf -- "$stage/include" "$stage/src/"{kernel,mm,fs,tools}
gzip -dc "$dist/src/SYS.TAZ" | tar -xf - --no-same-owner -C "$stage" include src/{kernel,mm,fs,tools}
grep -Eq '^#define OS_RELEASE +"2"' "$stage/include/minix/config.h"
grep -Eq '^#define OS_VERSION +"0.4"' "$stage/include/minix/config.h"
if [[ $variant != reference ]]; then bash tools/stage.sh "$stage" "$variant"; fi
cd "$stage/src"
for target in mm fs kernel; do
    flags=-I/usr/include
    make -C "$target" -rR -j "${JOBS:-4}" -f Makefile -f "$base/rules.mk" u=../.. CFLAGS="$flags" "$target"
done
make -C tools -rR -f Makefile image
if [[ $variant != reference ]]; then
    make -C tools -rR -o /usr/include/minix/config.h -o /usr/include/minix/const.h -f Makefile ps
fi
cp tools/image "$out/image"
sha256sum "$out/image"
if [[ $variant == net ]]; then
    cp "$out/../../pc88va/net/vatcp.c" "$I86_ROOT/tmp/"
    (cd "$I86_ROOT/tmp" && cc -i -o vatcp vatcp.c)
fi
