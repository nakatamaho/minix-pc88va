#!/usr/bin/env bash
# Fetch only the i86 media and shared sources. Preserve existing files.
set -euo pipefail
cd "$(dirname "$0")"
mirrors=(https://download.minix3.org/previous-versions/Intel-2.0.4
         https://www.minix3.org/iso.previous/Intel-2.0.4
         https://minix1.woodhull.com/pub/minix.2.0/2.0.4)
if [[ -n ${MINIX204_URL:-} ]]; then mirrors=("$MINIX204_URL"); fi
checks=$PWD/media.sha256
dest=${MINIX204_DIR:-build/dist}
mkdir -p "$dest"/{src,i86}
cd "$dest"
tmp=$(mktemp -d .fetch.XXXXXXXX)
trap 'rm -rf -- "$tmp"' EXIT
files=(src/SYS.TAZ src/CMD.TAZ i86/USR.TAZ i86/ROOT.MNX i86/USR.MNX)
for f in "${files[@]}"; do
    if [[ ! -s "$f" ]]; then
        for base in "${mirrors[@]}"; do
            echo "Fetching $base/$f"
            curl -fL --connect-timeout 10 --max-time 120 -o "$tmp/file" "$base/$f" || continue
            case $f in
                *.TAZ) gzip -dc "$tmp/file" | tar -tf - >/dev/null || continue ;;
                *.MNX) test "$(wc -c < "$tmp/file")" -ge 2048 || continue ;;
            esac
            expected=$(awk -v file="$f" '$2==file {print $1}' "$checks")
            echo "$expected  $tmp/file" | sha256sum -c - || continue
            mv "$tmp/file" "$f"
            break
        done
        [[ -s "$f" ]] || { echo "Unable to download $f" >&2; exit 1; }
    fi
done
sha256sum -c "$checks"
