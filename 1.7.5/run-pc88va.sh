#!/usr/bin/env bash
# Use an independent writable disk. A new build never overwrites guest data.
set -euo pipefail
model=${1:-va}
media=${2:-2hd}
share=()
if [[ $media == host ]]; then
    usage_host() {
        echo "Usage: $0 va|va2 host directory [--hostdrv-minix] [--write]" >&2
        exit 2
    }
    [[ $# -ge 3 && -d $3 ]] || usage_host
    share=(--hostdrv-dir "$(realpath -- "$3")")
    if [[ ${VAEG_REMOUNT:-0} == 1 ]]; then share+=(--hostdrv-remount); fi
    for flag in "${@:4}"; do
        case $flag in
            --hostdrv-minix) share+=(--hostdrv-minix) ;;
            --write) share+=(--hostdrv-write) ;;
            *) usage_host ;;
        esac
    done
    set -- "$model" "$media"
fi
if (( $# > 2 )) || [[ $model != va && $model != va2 ]] ||
        [[ $media != 2hd && $media != sasi && $media != host && $media != self ]]; then
    echo "Usage: $0 [va|va2] [2hd|sasi|self]" >&2
    echo "       $0 va|va2 host directory [--hostdrv-minix] [--write]" >&2
    exit 2
fi
: "${VAEG_ROMS:?Set VAEG_ROMS to your local ROM directory}"
vaeg=$(command -v "${VAEG:-vaeg}") || { echo 'Set VAEG to the VAEG SDL2 executable.' >&2; exit 1; }
here=$(cd -- "$(dirname -- "$0")" && pwd)
out=$here/build/va
case $media in
    2hd)  seed=minix.d88; disk=work-$model.d88; target=va ;;
    sasi) out=$out/sasi; seed=minix.hdi; disk=work-$model.hdi; target=sasi ;;
    host) out=$here/build/host; seed=minix.hdi; disk=work-$model.hdi; target=host ;;
    self) out=$out/sasi; seed=self.hdi; disk=self-$model.hdi; target=test-sasi ;;
esac
mkdir -p "$out"
disk=$out/$disk
exec 9>"$disk.lock"
flock -n 9 || { echo "Disk in use: $disk" >&2; exit 1; }
if [[ ! -e $disk ]]; then
    if [[ ! -e $out/$seed ]]; then make -C "$here" "$target"; fi
    tmp=$(mktemp "$out/new-$model.XXXXXXXX")
    trap 'rm -f -- "$tmp"' EXIT
    cp -- "$out/$seed" "$tmp"
    ln -- "$tmp" "$disk"
    rm -- "$tmp"
    trap - EXIT
fi
echo "Persistent $model disk: $disk"
if [[ $media == 2hd ]]; then
    args=(--no-cfg --no-bkupmem --fdd1 "$disk")
else
    # Use dedicated firmware settings. With --no-bkupmem VAEG does not
    # enable fixed-disk boot, even with a disk attached.
    cfg=$disk.ini
    if [[ ! -e $cfg ]]; then
        printf '%s\n' '[NekoProjectII]' Main_RAM=640 Main_RAM_Auto=true \
            Boot_FixedDisk=true calendar=false >"$cfg"
    fi
    args=(--cfg "$cfg" --bkupmem "$disk.dat" --fdd1 none --fdd2 none
          --sasi1 "$disk" --sasi2 none)
fi
"$vaeg" --model "$model" --roms "$VAEG_ROMS" "${args[@]}" "${share[@]}"
