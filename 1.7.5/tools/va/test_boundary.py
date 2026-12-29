"""Write and read the last 512 bytes of a disposable 2HD with MINIX dd."""
import argparse
import tempfile
from pathlib import Path

from check_media import OUT, check_disk, check_system, unpack_disk
from data_disk import data_disk
from emulate import run
from media import BLOCK, SECTORS, d88
from test_system import expect

HALF = BLOCK // 2
LAST = 2 * SECTORS - 1
SCRIPT = f"""debug-script 1
limit-frame 6760
wait-frame 1900
input-line root
wait-frame 2900
input-line dd if=/bin/sh of=/dev/fd1 bs={HALF} seek={LAST} count=1
wait-frame 3820
capture-tvram write
input-line sync
wait-frame 4280
input-line dd if=/dev/fd1 of=/slice bs={HALF} skip={LAST} count=1
wait-frame 5200
capture-tvram read
input-line halt
wait-frame 6050
capture-tvram halt
exit
"""


def fixture():
    # Mark the last two unused sectors, including the half that must survive.
    raw = bytearray(unpack_disk(data_disk()))
    raw[-2*BLOCK:] = bytes(range(256)) * (2*BLOCK // 256)
    return d88(raw)


def verify(out, original, shell):
    expect(out, "halt", "PC-88VA halted.")
    files = check_disk(out/"disk.d88")
    check_disk(out/"second.d88")
    expected = shell[:HALF]
    if files["slice"].data != expected:
        raise ValueError("MINIX readback of last half-sector differs")
    if unpack_disk((out/"second.d88").read_bytes()) != unpack_disk(original)[:-HALF] + expected:
        raise ValueError("Data disk differs outside or inside the requested range")
    print("Last 512 bytes written and read correctly, all other bytes preserved")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=("va", "va2"), default="va")
    args = parser.parse_args()
    source = check_system()
    original = fixture()
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        second = Path(tmp)/"data.d88"
        second.write_bytes(original)
        out = run(args.model, OUT/"minix.d88", SCRIPT, "boundary", timeout=900, second=second)
        verify(out, original, source["bin/sh"].data)
