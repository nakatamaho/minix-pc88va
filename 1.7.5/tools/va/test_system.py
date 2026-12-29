"""Boot two disposable V1 filesystems, log in and test the PC-88VA drivers."""
import argparse
import re
import struct
import tempfile
from pathlib import Path

from check_media import OUT, check_disk, check_system
from data_disk import data_disk
from emulate import run, screen
from media import KCS


def symbols(root=OUT):
    """Read ACK's 8-character a.out symbol names from the linked kernel."""
    binary = (root/"cross/root/usr/src/kernel/kernel").read_bytes()
    size, = struct.unpack_from("<I", binary, 28)
    if size == 0 or size > len(binary) or size % 16:
        raise ValueError("Missing kernel symbols")
    return {name.rstrip(b"\0").decode("ascii"): f"{KCS:04x}:{addr:04x}"
            for name, addr, kind in struct.iter_unpack("<8sIB3x", binary[-size:])
            if kind & 7 == 2}


def expect(out, name, *strings):
    text = screen(out/name)
    for string in strings:
        if string not in text:
            raise ValueError(f"{out.name}/{name} expected {string!r}\n{text}")
    return text


def exercise(model, disk, second, restored):
    sym = symbols()
    # The other model must see the first model's results after cold boot.
    check = "cat /proof" if restored else "echo VA-175 > /proof"
    copy = "cmp /bin/sh /mnt/test && echo SAME" if restored else "cp /bin/sh /mnt/test"
    script = f"""debug-script 1
limit-frame 7720
counter timer {sym['_hwint00']}
counter keyboard {sym['_hwint01']}
counter fdc {sym['_hwint11']}
wait-frame 1900
capture-tvram login
input-line root
wait-frame 2900
capture-tvram shell
input-line uname -a
wait-frame 3270
wait-pc {sym['_hwint00']} 1
capture uname registers tvram screen
input-line stty
wait-frame 3590
capture-tvram tty
input-line {check}
wait-frame 3890
capture-tvram proof
input-line time sleep 2
wait-frame 4440
capture-tvram timer
input-line mount /dev/fd1 /mnt
wait-frame 4880
capture-tvram mount
input-line {copy}
wait-frame 5760
capture-tvram copy
input-line sync
wait-frame 6220
input-line umount /dev/fd1
wait-frame 6670
capture-tvram umount
input-line halt
wait-pc {sym['_va_halt']} 1
capture halt registers tvram screen
exit
"""
    out = run(model, disk, script, "system", timeout=900, second=second)
    expect(out, "login", "Executing in real mode", "pc88va login:")
    expect(out, "shell", "pc88va login: root", "MINIX 1.7.5 for PC-88VA / i86", "#")
    expect(out, "tty", "20 rows 80 columns")
    expect(out, "uname", "Minix pc88va 1.7 5 i86")
    if restored:
        expect(out, "proof", "\nVA-175\n")
        expect(out, "copy", "\nSAME\n")
    timer = expect(out, "timer", "real", "user", "sys")
    if not re.search(r"(?:real +[23]\.00|[23]\.00 real)", timer):
        raise ValueError(f"Unexpected sleep duration\n{timer}")
    expect(out, "mount", "/dev/fd1 is read-write mounted on /mnt")
    expect(out, "umount", "/dev/fd1 unmounted from /mnt")
    expect(out, "halt", "PC-88VA halted.")
    counts = {}
    for line in (out/"events.tsv").read_text().splitlines():
        event, _, name, n = line.split("\t")
        if event == "counter":
            counts[name] = int(n)
    if counts["timer"] < 1000 or counts["keyboard"] < 10 or counts["fdc"] < 20:
        raise ValueError(f"Missing hardware interrupts: {counts}")
    print(model, "login, uname, sleep, mount, sync, unmount, halt OK", counts, flush=True)
    return out


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=("va", "va2", "both"), default="both",
                        help="Model for the first and second boot (both = VA then VA2)")
    args = parser.parse_args()
    models = ("va", "va2") if args.model == "both" else (args.model, args.model)
    source = check_system()
    disk = OUT/"minix.d88"
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        second = Path(tmp)/"data.d88"
        second.write_bytes(data_disk())
        for i, model in enumerate(models):
            out = exercise(model, disk, second, i != 0)
            disk, second = out/"disk.d88", out/"second.d88"
            root, data = check_disk(disk), check_disk(second)
            if (root["proof"].data != b"VA-175\n" or "test" in root or "proof" in data
                    or root["boot.va"].data != source["boot.va"].data
                    or root["bin/sh"].data != source["bin/sh"].data
                    or data["test"].data != source["bin/sh"].data):
                raise ValueError(f"Unexpected file data under {out}")
            print(model, "root and drive 2 contents and fsck OK", flush=True)
    print("Persistent data verified on cold boot.")


if __name__ == "__main__":
    main()
