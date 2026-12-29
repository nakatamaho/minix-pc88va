"""Select the base kernel on a new copy of a stopped PC-88VA HDI."""
import argparse
from pathlib import Path
import struct

from media import BLOCK, HDI_BLOCKS, HDI_GEOMETRY, HDI_HEADER, SLOT_BLOCKS, SLOT_MAGIC
from i86_disk import readfs


def restore(source, destination):
    """Disable the guest slot without relying on a particular build's LBAs."""
    data = source.read_bytes()
    raw = bytearray(data[HDI_HEADER:])
    if (len(raw) != HDI_BLOCKS*BLOCK or
            struct.unpack_from("<6I", data, 8) != (HDI_HEADER, len(raw), *HDI_GEOMETRY)
            or b"rootdev=768\0" not in raw[:BLOCK]):
        raise ValueError("Expected a PC-88VA 40 MB SASI system disk")
    files = readfs(raw)
    if "boot.next" not in files or "boot.va" not in files:
        raise ValueError("Missing boot files")
    slot = files["boot.next"].data
    if not slot.startswith(SLOT_MAGIC) or len(slot) != (1+SLOT_BLOCKS)*BLOCK:
        raise ValueError("Invalid boot slot")
    if slot[8:10] == b"\0\0":
        raise ValueError("Base kernel already selected")
    pos = raw.find(slot)
    if pos < BLOCK or pos % BLOCK or raw.find(slot,pos+1) != -1:
        raise ValueError("Cannot identify a unique contiguous boot slot")
    raw[pos+8:pos+10] = b"\0\0"
    if readfs(raw)["boot.next"].data != slot[:8] + b"\0\0" + slot[10:]:
        raise ValueError("Slot does not match the filesystem")
    with destination.open("xb") as out:
        out.write(data[:HDI_HEADER])
        out.write(raw)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source", type=Path)
    parser.add_argument("destination", type=Path)
    args = parser.parse_args()
    try:
        restore(args.source,args.destination)
    except (OSError,ValueError) as exc:
        parser.error(str(exc))
    print("Base kernel selected on",args.destination)
