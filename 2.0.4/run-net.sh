#!/usr/bin/env bash
# Boot a fresh network pair. Keep each session in its own private directory.
set -euo pipefail
cd "$(dirname "$0")"
: "${VAEG_ROMS:?Set VAEG_ROMS to your local VAEG ROM directory}"
if [[ ! -f build/net/minix.hdi || ! -f build/net/peer.hdi ]]; then
    make net
fi
if [[ ! -x build/vaeg-net/build/linux-ci-gcc/sdl2/vaeg ]]; then
    make vaeg-net
fi
exec python3 tools/netpair.py
