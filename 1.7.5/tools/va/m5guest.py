"""Install the M5 user-mode exercise on the experimental SASI disks."""
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

from media import BASE, Node

ROWS = b"".join(b"Row%04d\n" % n for n in range(1, 1001))


def install(files, cross):
    root = cross/"root"
    with tempfile.TemporaryDirectory(dir=root/"usr/src") as tmp:
        for name in ("exercise.c", "segments.s"):
            shutil.copyfile(BASE/"pc88va/m5"/name, Path(tmp)/name)
        subprocess.run([cross/"i86-run", root, "/usr/bin/cc", "-i", "-o",
                        "exercise", "exercise.c", "segments.s"], cwd=tmp, check=True)
        image = bytearray((Path(tmp)/"exercise").read_bytes())
    # A fixed 40 KiB data+stack allocation gives predictable fork pressure.
    data, bss = struct.unpack_from("<II", image, 12)
    if data + bss + 8192 > 40960:
        raise ValueError("Insufficient M5 stack space")
    struct.pack_into("<I", image, 24, 40960)
    # Distinct inodes prevent exec from sharing the low parent's text.
    for name in ("m5", "m5run"):
        files[name] = Node(0o100755, 0, 0, 840000000, bytes(image))
    files["rows"] = Node(0o100444, 0, 0, 840000000, ROWS)
