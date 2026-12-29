#!/usr/bin/env bash
set -euo pipefail
cd -- "$(dirname -- "$0")"
src=${MINIX_DIR:-../../minix}/1.7.5/MINIX/I86
mkdir -p build
# Each run boots a fresh copy of the installer. Changes are temporary.
work=$(mktemp -d "$PWD/build/i86.XXXXXX")
trap 'rm -rf -- "$work"' EXIT
python3 - "$src" "$work" <<'PY'
import gzip, struct, sys
from pathlib import Path
src, out = map(Path, sys.argv[1:])
root = gzip.decompress((src/'ROOT.gz').read_bytes())
usr = gzip.decompress((src/'USR.gz').read_bytes())
if (len(root), len(usr)) != (480*1024, 720*1024) or root[512:1024] != b'\n'*512:
    sys.exit('Unexpected MINIX 1.7.5 I86 media')
boot = bytearray(root.ljust(1440*1024, b'\0'))
params = b'processor=86;hd=bios;rootdev=hd1;boot\n'
boot[512:512+len(params)] = params
(out/'boot.img').write_bytes(boot)

# Keep the existing /etc/fstab inode and file size.
old = b"\n# Poor man's File System Table.\n\nroot=unknown\nusr=unknown\n"
if root.count(old) != 1:
    sys.exit('Unexpected /etc/fstab')
root = root.replace(old, b'root=/dev/hd1\nusr=/dev/hd2\n'.ljust(len(old), b'\n'))
# BIOS disk with two Minix partitions. The monitor still boots from A:.
def chs(lba):
    cylinder, track = divmod(lba, 16*63)
    head, sector = divmod(track, 63)
    return bytes([head, sector+1, cylinder])

disk = bytearray(32*16*63*512)
for index, (start, fs) in enumerate([(63, root), (1071, usr)]):
    count = len(fs)//512
    struct.pack_into('<B3sB3sII', disk, 446+16*index, 0, chs(start), 0x81,
                     chs(start+count-1), start, count)
    disk[start*512:(start+count)*512] = fs
disk[510:512] = b'\x55\xaa'
(out/'hd.img').write_bytes(disk)
PY
cd "$work"
dosbox -c 'cycles 9000' -c 'imgmount 2 hd.img -size 512,63,16,32 -t hdd -fs none' -c 'boot boot.img'
