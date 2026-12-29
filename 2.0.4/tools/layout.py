"""Convert a MINIX 2.0.4 i86 installboot image to a PC-88VA IPL payload."""
import struct

if __package__:
    from .ipl import KCS, LIMIT
else:
    from ipl import KCS, LIMIT

CLICK = 1024
SECTOR = 512
A_SEP = 0x20


def align(size, unit):
    return (size + unit - 1) // unit * unit


def layout(image: bytes):
    """Lay out processes and the boot monitor's a.out table for kernel/main.c."""
    payload = bytearray()
    headers = bytearray()
    procs = {}
    offset = 0

    def segment(size, allocated):
        nonlocal offset
        end = offset + align(size, SECTOR)
        if end > len(image):
            raise ValueError(f"Truncated segment in {name}")
        payload.extend(image[offset:offset+size])
        payload.extend(bytes(align(allocated, CLICK) - size))
        offset = end

    for expected in ("kernel", "mm", "fs", "init"):
        if offset + SECTOR > len(image):
            raise ValueError(f"Missing header for {expected}")
        name = image[offset:offset+64].split(b"\0")[0].decode("ascii")
        header = image[offset+64:offset+96]
        magic, flags, cpu, hlen, text, data, bss, entry, total = struct.unpack_from(
            "<2sBBB3x5I", header)
        if (name != expected or magic != b"\x01\x03" or cpu != 4 or
                flags & ~0x30 or hlen != 32 or entry != 0):
            raise ValueError(f"Expected a MINIX 2.0.4 i86 executable for {expected}")
        offset += SECTOR
        if not flags & A_SEP:
            data += text
        if not 0 < text <= 65536 or not 0 < total <= 65536 or data + bss > total:
            raise ValueError(f"Invalid segment sizes in {name}")

        cs = len(payload)
        # boot/bootimage.c replaces a_syms with the physical load address.
        headers.extend(header[:28] + struct.pack("<I", KCS*16 + cs))
        if flags & A_SEP:
            segment(text, text)
        ds = len(payload)
        segment(data, total)
        procs[name] = dict(cs=KCS + cs//16, ds=KCS + ds//16,
                           text_clicks=(ds-cs)//CLICK, data_clicks=(len(payload)-ds)//CLICK)
        if name == "kernel":
            if payload[2:6] != struct.pack("<HH", 10, 0x01B4):
                raise ValueError("Unexpected kernel click shift or monitor flags")
            if payload[ds:ds+2] != b"\x6f\x52":
                raise ValueError("Missing kernel magic")

    if offset != len(image):
        raise ValueError("Unexpected data after init")
    # boot.asm passes the start of the final block to mpx88.s. This block
    # becomes free memory after the process maps have been initialized.
    payload.extend(headers.ljust(CLICK, b"\0"))
    if KCS*16 + len(payload) > LIMIT:
        raise ValueError("Payload overlaps relocated IPL")
    return bytes(payload), procs
