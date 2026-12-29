"""Check the PC-88VA 2HD product and disposable emulator disks on Linux."""
import json
import stat
import struct
import subprocess

from media import BASE, BLOCK, KCS, SECTORS, d88, layout
from i86_disk import readfs

OUT = BASE/"build/va"


def unpack_disk(data):
    """Accept the canonical single-image 2HD layout emitted by media.d88."""
    expected = 0x2b0 + (16 + BLOCK) * SECTORS
    if (len(data) != expected or data[0x1b] != 0x20 or
            struct.unpack_from("<I", data, 0x1c)[0] != expected):
        raise ValueError("Invalid D88 length or media type")
    raw = bytearray()
    for track in range(SECTORS // 8):
        pos = struct.unpack_from("<I", data, 0x20 + 4 * track)[0]
        if pos != 0x2b0 + 8 * track * (16 + BLOCK):
            raise ValueError(f"Track {track} offset")
        for sector in range(1, 9):
            fields = struct.unpack_from("<BBBBHBBB5xH", data, pos)
            if fields != (track//2, track%2, sector, 3, 8, 0, 0, 0, BLOCK):
                raise ValueError(f"Track {track} sector {sector} bad header {fields}")
            raw += data[pos+16:pos+16+BLOCK]
            pos += 16 + BLOCK
    return bytes(raw)


def check_disk(disk):
    raw = unpack_disk(disk.read_bytes())
    image = disk.with_suffix(".img")
    if image.exists():
        if raw != image.read_bytes():
            raise ValueError(f"{image} does not match {disk}")
    else:
        image.write_bytes(raw)
    subprocess.run(["fsck.minix", "-f", image], check=True)
    return readfs(raw)


def check_executables(files):
    """The two true/false shell scripts are the only non-a.out commands."""
    binaries = set()
    for path, node in files.items():
        if not stat.S_ISREG(node.mode) or not node.mode & 0o111:
            continue
        data = node.data
        if path in ("bin/true", "bin/false") and data.startswith(b"case $0 in\n"):
            continue
        if len(data) < 32 or data[:2] != b"\x01\x03" or data[3] != 4:
            raise ValueError(f"Invalid i86 executable {path}")
        binaries.add(path)
    required = {"bin/sh", "usr/bin/getty", "usr/bin/login", "usr/lib/pwdauth", "usr/bin/ps"}
    if required - binaries:
        raise ValueError(f"Missing commands: {sorted(required - binaries)}")
    return len(binaries)


def check_system():
    disk = OUT/"minix.d88"
    raw = disk.with_suffix(".img").read_bytes()
    files = check_disk(disk)
    ipl = disk.with_suffix(".ipl").read_bytes()
    if ipl != raw[:BLOCK] or ipl[510:512] != b"\x55\xaa" or ipl[-2:] != b"\x55\xaa":
        raise ValueError("IPL mismatch")
    info = json.loads(disk.with_suffix(".json").read_text())
    boot = info["boot"]
    start = boot["FIRST"] * BLOCK
    payload, procs = layout((OUT/"cross/image").read_bytes())
    stored = raw[start:start+boot["BLOCKS"]*BLOCK]
    if (stored != payload or files["boot.va"].data != payload or
            info["processes"] != procs or boot["KCS"] != KCS or
            boot["KDS"] != procs["kernel"]["ds"] or "PROBE" in boot or
            (sum(x for x, in struct.iter_unpack("<H", stored)) & 65535) != boot["CHECKSUM"]):
        raise ValueError("Installed boot payload mismatch")
    for path, dev in {"dev/fd0": 0x0200, "dev/fd1": 0x0201, "dev/console": 0x0400}.items():
        if files[path].dev != dev:
            raise ValueError(f"Wrong device number for {path}")
    count = check_executables(files)
    if b":co#80:li#20:" not in files["etc/termcap"].data.split(b"\n\n")[0]:
        raise ValueError("Expected the 80 x 20 console in termcap")
    if d88(raw) != disk.read_bytes():
        raise ValueError("D88 round trip mismatch")
    print(f"{disk.name}: V1 filesystem, IPL, {len(payload)//BLOCK} KiB i86 payload, "
          f"{count} i86 executable paths OK")
    return files


if __name__ == "__main__":
    check_system()
