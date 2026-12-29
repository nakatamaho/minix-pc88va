"""Build and run a disposable 896 KiB MM pressure test after make va-m5mm."""
import argparse
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path

import sasi
import test_m5
from media import BASE, Node, build
from m5guest import ROWS

CROSS = BASE/"build/va-m5mm/cross"

# 256-byte clicks. With the M5 MM shell running, CS starts at 5090h.
# 2295 clicks remain. Two text copies, 21 waiting data segments
# and the final two data segments consume 60 + 2037 + 198 clicks.
# The transient child's 97 clicks leave a separate 131-click hole,
# enough for the 129 clicks demanded by new_mem before it frees the child.
TEXT, HOLD, EXEC = 30, 97, 99
LOW = 0x5090
HIGH = LOW + 16 * (TEXT + 21 * HOLD)


def fixture(out):
    with tempfile.TemporaryDirectory(dir=CROSS/"root/usr/src") as tmp:
        shutil.copyfile(BASE/"pc88va/m6/pressure.c", Path(tmp)/"pressure.c")
        shutil.copyfile(BASE/"pc88va/m5/segments.s", Path(tmp)/"segments.s")
        subprocess.run([CROSS/"i86-run", CROSS/"root", "/usr/bin/cc", "-i",
                        "-o", "pressure", "pressure.c", "segments.s"], cwd=tmp, check=True)
        image = bytearray((Path(tmp)/"pressure").read_bytes())
    text, data, bss = struct.unpack_from("<III", image, 8)
    clicks = (text + 255) // 256
    if clicks != TEXT or image[:4] != bytes.fromhex("01032004"):
        raise ValueError("Unexpected separate I&D text size or header")
    sasi.CROSS = CROSS
    files = sasi.development()
    for name, size in (("m6", HOLD), ("m6run", EXEC)):
        if data + bss + 6144 > size * 256:
            raise ValueError("Insufficient stack space")
        struct.pack_into("<I", image, 24, size * 256)
        files[name] = Node(0o100755, 0, 0, 840000000, bytes(image))
    files["rows"] = Node(0o100444, 0, 0, 840000000, ROWS)
    build((CROSS/"image").read_bytes(), out/"minix", files, sasi=True)
    (out/"cross").symlink_to(CROSS)


def verify(files):
    for name, size in (("m6", HOLD), ("m6run", EXEC)):
        image = files[name].data
        text, = struct.unpack_from("<I", image, 8)
        total, = struct.unpack_from("<I", image, 24)
        if ((text + 255) // 256 != TEXT or total != size * 256 or
                image[:4] != bytes.fromhex("01032004")):
            raise ValueError(f"Unexpected {name} allocation")

    # Exact DS progression rules out both overlaps and gaps. The child
    # immediately before exec is replaced and must not be counted twice.
    held = [(LOW, LOW + 16 * (TEXT + i * HOLD)) for i in range(21)]
    parent = (HIGH, HIGH + 16 * TEXT)
    child = (HIGH, parent[1] + 16 * EXEC)
    if HIGH < 0xd000 or child[1] + 16 * EXEC != 0xe000:
        raise ValueError("Expected D-plane text and final byte DFFFFh")
    expected = [("HOLD", *pair) for pair in held]
    expected += [("CHILD", LOW, HIGH), ("EXEC", *parent)]
    expected += [(phase, *child) for phase in ("ENOMEM", "FULL", "DONE", "OK")]
    expected += [("FREE", *pair) for pair in reversed(held + [parent])]
    rows = files["m6log"].data.decode().splitlines()
    if len(rows) != 2 * len(expected):
        raise ValueError("Expected two complete runs")
    for row, record in zip(rows, expected * 2):
        phase, *numbers = row.split()
        cs, ds, ss, local = (int(field, 16) for field in numbers)
        top = (HOLD if cs == LOW else EXEC) * 256
        if ((phase, cs, ds) != record or ds != ss or
                not top - 2048 <= local < top):
            raise ValueError(f"Unexpected guest record: {row}")
        print(row)
    print("Two runs with contiguous allocations through DFFFFh")
    return HIGH


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=("va", "va2"), required=True)
    args = parser.parse_args()
    # Keep independent images, metadata and captures for parallel runs.
    out = Path(tempfile.mkdtemp(prefix=f"va-m6-{args.model}-", dir=BASE/"build"))
    fixture(out)
    test_m5.exercise(args.model, True, variant=out.name, command="/m6 high",
                     verify=verify, finish=11000)
