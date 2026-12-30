"""Check the 1.7.5 HOSTDRV seed and optional native kernel installation."""
import argparse
import stat
import subprocess
import tempfile
from pathlib import Path

from media import BASE
from check_sasi import check_disk, i86, metadata
from test_system import symbols


OUT = BASE / "build/host"


def check_header(payload):
    info = metadata(OUT)
    data = 16 * (info["processes"]["fs"]["ds"] - info["boot"]["KCS"])
    # The monitor writes the init layout to DS:4..9 before FS starts.
    if payload[data+10:data+14] != b"HDR1":
        raise ValueError("Missing HOSTDRV signature following the 1.7.5 init words")


def check(disk, active=False):
    files = check_disk(disk, active=active, pristine=not active, out=OUT)
    check_header(files["boot.va"].data)
    device = files["dev/host"]
    if not stat.S_ISBLK(device.mode) or device.dev != 0x0f00 or not stat.S_ISDIR(files["host"].mode):
        raise ValueError("Incorrect HOSTDRV device or mount point")
    for path in ("bin/mount", "usr/bin/mount", "usr/bin/cc"):
        i86(files, path)
    for path in ("usr/src/fs/hostfs.c", "usr/src/fs/hostio.s", "usr/src/fs/hostpad.s",
                 "usr/src/fs/Makefile",
                 "usr/include/minix/config.h"):
        if files[path].data != (OUT / "cross/root" / path).read_bytes():
            raise ValueError("Source mismatch in " + path)
    print(disk, "HOSTDRV disk OK")


def rebuild():
    with tempfile.TemporaryDirectory(dir=OUT) as work:
        image = Path(work) / "self.hdi"
        subprocess.run([BASE / "build/va/sasi/machine", OUT / "minix.hdi", image,
                        "cd /usr/src && make installkernel", "--m5", symbols(OUT)["_va_put"]],
                       check=True, timeout=3600)
        check(image, True)
        image.replace(OUT / "self.hdi")


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--install", action="store_true")
    parser.add_argument("--active", action="store_true")
    args = parser.parse_args()
    check(OUT / ("self.hdi" if args.active else "minix.hdi"), args.active)
    if args.install:
        rebuild()
