#!/usr/bin/env bash
# Persistent HDD. Unlike run-i86.sh, never discard guest changes.
set -euo pipefail
cd -- "$(dirname -- "$0")"
mkdir -p build
exec 9>build/ref.lock
flock -n 9 || { echo 'The reference HDD is busy.' >&2; exit 1; }
case ${1:-run} in
    run|create|check) ;;
    *) echo "Usage: $0 [create|run|check]" >&2; exit 2 ;;
esac
if [[ ${1:-run} == check ]]; then
    python3 tools/check_i86.py build/ref.img
    exit
fi
if [[ ! -e build/ref.img ]]; then
    work=$(mktemp -d build/new.XXXXXX)
    trap 'rm -rf -- "$work"' EXIT
    python3 tools/i86_disk.py "${MINIX_DIR:-../../minix}/1.7.5/MINIX" "$work/ref.img"
    ln "$work/ref.img" build/ref.img
fi
if [[ ${1:-run} == create ]]; then
    echo 'Ready: build/ref.img'
    exit
fi
cd build
dosbox -c 'cycles 30000' -c 'imgmount 2 ref.img -size 512,63,16,128 -t hdd -fs none' -c 'boot -l c'
