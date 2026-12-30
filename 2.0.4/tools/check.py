"""Verify SASI disk structure, IPL extents and native installation."""
import argparse
import json
from pathlib import Path
import struct
import subprocess
import tempfile

from ipl import ROOT, MAGIC, CAPACITY, media
from layout import layout
from i86_disk import readfs


def checksum(raw):
    return sum(x[0] for x in struct.iter_unpack("<H",raw)) & 65535


def check(disk, variant, active):
    out = ROOT/"build"/variant
    data = disk.read_bytes()
    raw = data[media.HDI_HEADER:]
    if (len(raw) != media.HDI_BLOCKS*1024 or struct.unpack_from("<6I", data, 8) !=
            (media.HDI_HEADER, len(raw), *media.HDI_GEOMETRY)):
        raise ValueError("Invalid HDI geometry")
    with tempfile.NamedTemporaryFile() as tmp:
        tmp.write(raw)
        tmp.flush()
        subprocess.run(["fsck.minix", "-f", tmp.name], check=True)
    files = readfs(raw)
    info = json.loads((out/"minix.json").read_text())
    b = info["boot"]
    payload, procs = layout((out/"image").read_bytes())
    start = b["FIRST"]*1024
    slot = files["boot.next"].data
    off = b["SLOT"]*1024
    if (raw[:1024] != (out/"minix.ipl").read_bytes() or files["dev/c0d0"].dev != 768 or
            files["boot.va"].data != payload or raw[start:start+len(payload)] != payload or
            procs != info["processes"] or b["CHECKSUM"] != checksum(payload) or
            not slot.startswith(MAGIC) or len(slot) != (1+CAPACITY)*1024 or
            raw[off:off+len(slot)] != slot):
        raise ValueError("Inconsistent boot layout")
    desc = struct.unpack_from("<9H", slot)
    if active:
        image = files["usr/src/tools/image"].data
        guest, processes = layout(image)
        if (sum(desc) & 65535 or desc[4:8] != (0x88ab, processes["kernel"]["ds"],
                len(guest)//1024, checksum(guest)) or slot[1024:1024+len(guest)] != guest):
            raise ValueError("Guest slot differs from the installed image")
        for path in ("kernel/kernel","mm/mm","fs/fs","tools/init","tools/image"):
            if files["usr/src/"+path].data != (out/"root/usr/src"/path).read_bytes():
                raise ValueError("Native build differs from cross build: "+path)
    elif desc[4]:
        raise ValueError("Expected inactive guest slot")
    print(disk, "SASI filesystem and boot layout OK")
    return files


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--variant", choices=("sasi","memopt","net","host"), default="sasi")
    parser.add_argument("--installed", type=Path)
    args = parser.parse_args()
    check(args.installed or ROOT/"build"/args.variant/"minix.hdi", args.variant,
          bool(args.installed))
