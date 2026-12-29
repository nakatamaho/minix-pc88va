"""PC-88VA 2HD and SASI boot images using MINIX 1.7.5's i86 monitor ABI."""
import argparse
import json
import struct
import subprocess
import sys
from pathlib import Path

BASE = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(BASE/"tools"))
from i86_disk import BLOCK, Node, writefs

KCS = 0x1400          # reserve IVT, firmware work areas and fonts
LIMIT = 0x70000       # relocated IPL and its stack
CYLINDERS = 77
SECTORS = CYLINDERS*2*8
HDI_GEOMETRY = (256, 33, 8, 615)  # bytes/sector, sectors, heads, cylinders
HDI_BLOCKS = 615 * 8 * 33 // 4
HDI_HEADER = 4096
SLOT_BLOCKS = (LIMIT - 16*KCS) // BLOCK
SLOT_MAGIC = b"VA175HD\0"
CLICK = 256


def align(n, size):
    return (n + size - 1) // size * size


def layout(image):
    """Follow src/boot/bootimage.c, get_segment and patch_sizes, for i86."""
    offset = 0
    payload = bytearray()
    procs = {}
    sizes = []
    for expected in ("kernel", "mm", "fs", "init"):
        if len(image) - offset < 512:
            raise ValueError(f"Truncated header for {expected}")
        name = image[offset:offset+64].split(b"\0")[0].decode("ascii")
        magic, flags, cpu, hlen, text, data, bss, entry, total = struct.unpack_from(
            "<2sBBB3x5I", image, offset+64)
        if (name != expected or magic != b"\x01\x03" or cpu != 4 or
                flags & ~0x30 or hlen != 32 or entry != 0):
            raise ValueError(f"Not a 1.7.5 i86 executable: {name}")
        if text > 65536 or total > 65536 or not total:
            raise ValueError(f"Bad segment sizes: {name}")
        offset += 512
        length = align(text, 512) + align(data, 512) if flags & 32 else align(text + data, 512)
        if len(image) - offset < length:
            raise ValueError(f"Truncated executable: {name}")
        cs = len(payload)
        if flags & 32:  # separate I&D, text and data independently padded on disk
            payload.extend(image[offset:offset+text])
            offset += align(text,512)
            payload.extend(bytes(align(text,CLICK)-text))
        else:
            data += text
        ds = len(payload)
        if data + bss > total:
            raise ValueError(f"Bad segment sizes: {name}")
        payload.extend(image[offset:offset+data])
        offset += align(data,512)
        payload.extend(bytes(align(total,CLICK)-data))
        procs[name] = dict(cs=KCS+cs//16, ds=KCS+ds//16, text_clicks=(ds-cs)//CLICK,
                           data_clicks=(len(payload)-ds)//CLICK)
        sizes.extend([(ds-cs)//CLICK, (len(payload)-ds)//CLICK])
    if offset != len(image) or payload[2:6] != b"\x08\x00\x24\x00":
        raise ValueError("Unexpected monitor flags, click size or image length")
    kdata = (procs["kernel"]["ds"]-KCS)*16
    if payload[kdata:kdata+2] != b"\x6f\x52":
        raise ValueError("Missing kernel magic")
    struct.pack_into("<8H",payload,kdata,*sizes)
    fsdata = (procs["fs"]["ds"]-KCS)*16
    struct.pack_into("<3H",payload,fsdata+4,procs["init"]["cs"]//16,*sizes[-2:])
    payload.extend(bytes(align(len(payload),BLOCK)-len(payload)))
    if KCS*16+len(payload) > LIMIT:
        raise ValueError("Loader overlap")
    return bytes(payload), procs


def d88(raw):
    if len(raw) != SECTORS*BLOCK:
        raise ValueError("Expected 77 cylinders of 2HD")
    out = bytearray(0x2b0)
    out[:12] = b"MINIX 1.7.5 "
    out[0x1b] = 0x20
    for lba in range(SECTORS):
        track, sector = divmod(lba,8)
        if not sector:
            struct.pack_into("<I",out,0x20+4*track,len(out))
        out.extend(struct.pack("<BBBBH8xH",track//2,track%2,sector+1,3,8,BLOCK))
        out.extend(raw[lba*BLOCK:(lba+1)*BLOCK])
    struct.pack_into("<I",out,0x1c,len(out))
    return out


def hdi(raw):
    if len(raw) != HDI_BLOCKS * BLOCK:
        raise ValueError("Expected 40 MB PC-88VA SASI disk")
    header = bytearray(HDI_HEADER)
    struct.pack_into("<6I", header, 8, HDI_HEADER, len(raw), *HDI_GEOMETRY)
    return header + raw


def build(image, target, files=None, *, sasi=False):
    payload, procs = layout(image)
    probe = files is None
    if probe:
        files = {"": Node(0o40755,0,0,840000000)}
    files["boot.va"] = Node(0o100444,0,0,840000000,payload)
    if sasi:
        if probe:
            raise ValueError("SASI requires the installed system")
        slot = SLOT_MAGIC.ljust((1+SLOT_BLOCKS)*BLOCK, b"\0")
        files["boot.next"] = Node(0o100600,0,0,840000000,slot)
    raw, first = writefs(files, HDI_BLOCKS, 6144) if sasi else writefs(files,SECTORS,512)
    start = raw.index(payload, first*BLOCK)
    if start % BLOCK:
        raise ValueError("Unaligned payload")
    values = dict(KCS=KCS, KDS=procs["kernel"]["ds"], FIRST=start//BLOCK,
                  BLOCKS=len(payload)//BLOCK, CHECKSUM=sum(x[0] for x in struct.iter_unpack("<H",payload)) & 65535)
    if probe:
        values["PROBE"] = 1
    if sasi:
        pos = raw.index(slot, start+len(payload))
        if pos % BLOCK:
            raise ValueError("Unaligned kernel slot")
        values["SLOT"] = pos // BLOCK
        values["SASI"] = 1
    target.parent.mkdir(parents=True, exist_ok=True)
    boot = target.with_suffix(".ipl")
    subprocess.run(["nasm","-f","bin","-Werror",*(f"-D{k}={v}" for k,v in values.items()),
                    "-l",target.with_suffix(".lst"),"-o",boot,BASE/"pc88va/boot.asm"],check=True)
    if boot.stat().st_size != BLOCK:
        raise ValueError("Unexpected IPL size")
    raw[:BLOCK] = boot.read_bytes()
    target.with_suffix(".img").write_bytes(raw)
    if sasi:
        target.with_suffix(".hdi").write_bytes(hdi(raw))
    else:
        target.with_suffix(".d88").write_bytes(d88(raw))
    info = dict(boot=values, processes=procs)
    target.with_suffix(".json").write_text(json.dumps(info,indent=2)+"\n")
    print(target,values)
    return info


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("image",type=Path)
    parser.add_argument("target",type=Path)
    args = parser.parse_args()
    build(args.image.read_bytes(),args.target)
