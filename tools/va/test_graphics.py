"""Exercise independent PC-88VA GVRAM only on disposable VAEG media."""
import argparse
import os
from pathlib import Path
import re
import struct
import tempfile

from check_media import check_disk
from emulate import run, screen
from media import BASE, KCS, Node, SECTORS, d88, writefs
from test_system import symbols, expect


def exercise(model, negative):
    root = BASE/("build/va-alias" if negative else "build/va-graphics")
    s = symbols(root)
    script = f"""debug-script 1
limit-frame 25000
counter ticks {s['_hwint00']}
counter keyboard {s['_hwint01']}
counter disk {s['_hwint11']}
counter passes {s['_gread']}
wait-pc {KCS:04x}:0000 1
wait-frame 1900
input-line root
wait-frame 2900
input-line mount /dev/fd1 /mnt
wait-frame 3450
wait-pc {s['_hwint00']} 1
capture start registers tvram screen
input-line cat /mnt/go
wait-pc {s['_gread']} 1
capture fixed registers tvram screen gvram
"""
    if not negative:
        script += f"""wait-pc {s['_gread']} 1
capture inverse registers tvram screen gvram
wait-pc {s['_gread']} 1
capture address registers tvram screen gvram
"""
    script += f"""wait-pc {s['_gdone']} 1
capture done registers tvram gvram
"""
    if not negative:
        script += f"""input-line sh /mnt/work
wait-pc {s['_gafter']} 1
capture checked registers tvram gvram
input-line umount /dev/fd1; halt
wait-pc {s['_va_halt']} 1
capture halt registers tvram screen gvram
"""
    script += "exit\n"
    files = {"": Node(0o40755, 0, 0, 840000000)}
    data = {"go": b"\035", "verify": b"\036",
            "lines": b"".join(b"Line%04d\n" % i for i in range(1, 1001)),
            "work": (b"cp /bin/sh /mnt/saved &\ncat /mnt/lines\nwait\nsync\n"
                     b"cmp /bin/sh /mnt/saved && echo SAME\ncat /mnt/verify\n")}
    for name, value in data.items():
        files[name] = Node(0o100444, 0, 0, 840000000, value)
    with tempfile.TemporaryDirectory() as tmp:
        disk = Path(tmp)/"input.d88"
        disk.write_bytes(d88(writefs(files, SECTORS, 256)[0]))
        out = run(model, root/"minix.d88", script, "gvram", 1800, disk)
    check(out, negative)


def expected(phase):
    buf = bytearray()
    for plane in range(4):
        for addr in range(0, 65536, 2):
            value = (0xaaaa, 0x5555, addr)[phase] ^ (plane * 0x1111)
            buf.extend(struct.pack("<H", value))
    return buf


def check(out, negative):
    counts = {r[2]:int(r[3]) for r in (s.split("\t") for s in
              (out/"events.tsv").read_text().splitlines()) if r[0] == "counter"}
    print(counts)
    if counts["passes"] != (1 if negative else 4):
        raise ValueError("Missing verification pass")
    if os.environ.get("MINIX_OBSERVE") == "1":
        end = (out/"minix-observe.log").read_text().splitlines()[-1]
        stats = dict(field.split("=") for field in end.split()[1:])
        if any(int(stats[k]) for k in ("rom_steps", "rom_entries", "int83")):
            raise ValueError(end)
        print(end)
    print(screen(out/"done"))
    if negative:
        expect(out, "done", "FAIL 0005 SEG A000 OFF 0000 WANT AAAA GOT 9999")
        return
    for i, label in enumerate(("fixed", "inverse", "address", "done", "checked", "halt")):
        actual = (out/(label+".gvram.bin")).read_bytes()
        wanted = expected(min(i, 2))
        if actual != wanted:
            bad = next((j for j in range(min(len(actual),len(wanted)))
                        if actual[j] != wanted[j]), min(len(actual),len(wanted)))
            raise ValueError(f"{label}: mismatch at {0xa0000+bad:05x}")
    if not ((out/"fixed.screen.bmp").read_bytes() ==
            (out/"inverse.screen.bmp").read_bytes() ==
            (out/"address.screen.bmp").read_bytes()):
        raise ValueError("Display changed while graphics memory was mapped")
    expect(out, "done", "GVRAM OK 256 KiB")
    checked = expect(out, "checked", "Line1000", "SAME", "GVRAM OK 256 KiB")
    print(checked)
    if not re.search(r"PROBES [0-9A-F]{4}", checked) or "PROBES 0000" in checked:
        raise ValueError("Missing live probes")
    expect(out, "halt", "PC-88VA halted.", "/dev/fd1 unmounted from /mnt")
    if check_disk(out/"disk.d88")["bin/sh"].data != check_disk(out/"second.d88")["saved"].data:
        raise ValueError("Disk comparison failed")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=("va", "va2"), required=True)
    parser.add_argument("--negative", action="store_true")
    args = parser.parse_args()
    exercise(args.model, args.negative)
