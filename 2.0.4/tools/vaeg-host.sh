#!/usr/bin/env bash
# Build VAEG in a separate directory without editing the user's checkout.
set -euo pipefail
cd "$(dirname "$0")/.."
src=${VAEG_SRC:-$HOME/work/vaeg}
rev=11ec288dce072125b1959f3aac6c6d4d8ec6c380
mkdir -p build
out=$PWD/build/vaeg-host
exec 9>build/vaeg-host.lock
flock -n 9
tmp=$(mktemp -d "$PWD/build/host-src.XXXXXXXX")
trap 'rm -rf -- "$tmp"' EXIT
git -C "$src" archive "$rev" | tar -xf - -C "$tmp"
patches=(pc88va/host/vaeg-{remount,minix}.patch)
for change in "${patches[@]}"; do
    patch -s -d "$tmp" -p1 --fuzz=0 <"$change"
done
if [[ ! -e $out ]]; then
    mv "$tmp" "$out"
else
    while read -r file; do
        cmp "$tmp/$file" "$out/$file" || {
            echo "Move aside the stale VAEG build at $out and rebuild." >&2
            exit 1
        }
    done < <(sed -n 's|^+++ b/||p' "${patches[@]}" | sort -u)
fi
cd "$out"
case ${1:-linux} in
linux)
    cmake --preset linux-ci-gcc -DVAEG_ENABLE_ARCHIVE_DROP=OFF
    cmake --build build/linux-ci-gcc --target vaeg_sdl2 vaeg_hostdrv_linux_service_test \
        vaeg_hostdrv_linux_write_test vaeg_hostdrv_wire_test -j "${JOBS:-4}"
    ctest --test-dir build/linux-ci-gcc --output-on-failure \
        -R '^vaeg_hostdrv_(linux_service|linux_write|wire|transport)$'
    ;;
windows)
    flags=()
    if [[ -n ${SDL2_SOURCE:-} ]]; then
        flags+=("-DFETCHCONTENT_SOURCE_DIR_SDL2=$SDL2_SOURCE")
    fi
    cmake --preset mingw-cross -DVAEG_STATIC_LIBRASHADER=OFF \
        -DVAEG_ENABLE_LIBRASHADER=OFF -DVAEG_FETCH_LIBARCHIVE=OFF \
        -DVAEG_ENABLE_ARCHIVE_DROP=OFF "${flags[@]}"
    cmake --build build/mingw-cross --target vaeg_sdl2 -j "${JOBS:-4}"
    ;;
*) echo "Usage: $0 [linux|windows]" >&2; exit 2 ;;
esac
