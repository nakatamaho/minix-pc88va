#!/usr/bin/env bash
# Use an independent writable disk. A new build never overwrites guest data.
set -euo pipefail
model=${1:-va}
if (( $# > 1 )) || [[ $model != va && $model != va2 ]]; then
    echo "Usage: $0 [va|va2]" >&2
    exit 2
fi
: "${VAEG_ROMS:?Set VAEG_ROMS to your local ROM directory}"
vaeg=$(command -v "${VAEG:-vaeg}") || { echo 'Set VAEG to the VAEG SDL2 executable.' >&2; exit 1; }
here=$(cd -- "$(dirname -- "$0")" && pwd)
out=$here/build/va
mkdir -p "$out"
disk=$out/work-$model.d88
exec 9>"$disk.lock"
flock -n 9 || { echo "Disk in use: $disk" >&2; exit 1; }
if [[ ! -e $disk ]]; then
    if [[ ! -e $out/minix.d88 ]]; then make -C "$here" va; fi
    tmp=$(mktemp "$out/new-$model.XXXXXXXX")
    trap 'rm -f -- "$tmp"' EXIT
    cp -- "$out/minix.d88" "$tmp"
    ln -- "$tmp" "$disk"
    rm -- "$tmp"
    trap - EXIT
fi
echo "Persistent $model disk: $disk"
"$vaeg" --model "$model" --roms "$VAEG_ROMS" --no-cfg --no-bkupmem --fdd1 "$disk"
