"""Record the BIOS positive control on disposable PC-88VA floppy images."""
import re
import sys
import tempfile
from pathlib import Path

from check_media import OUT
from emulate import run, screen
from media import KCS, Node, SECTORS, d88, writefs
from test_system import symbols, expect


def baseline(model):
    sym = symbols()
    start = int(sym["_va_put"].split(":")[1], 16)
    kernel = (OUT/"cross/root/usr/src/kernel/kernel").read_bytes()
    site = start + kernel[32+start:32+start+24].index(b"\xcd\x83")
    pc = f"{KCS:04x}:{site:04x}"
    prefix = f"""debug-script 1
limit-frame 2000
counter int83 {pc}
wait-pc {KCS:04x}:0000 1
exit
"""
    before = run(model, OUT/"minix.d88", prefix, "prebios")
    if not any(row.startswith("counter\t") and row.endswith("\tint83\t0")
               for row in (before/"events.tsv").read_text().splitlines()):
        raise ValueError("Unexpected pre-handoff site hit")
    script = f"""debug-script 1
limit-frame 8500
counter int83 {pc}
wait-pc {KCS:04x}:0000 1
capture entry registers video tvram
wait-pc {pc} 1
trace first 6
wait-frame 1900
input-line root
wait-frame 2900
wait-pc {sym['_hwint00']} 1
capture shell registers video tvram screen
input-line mount /dev/fd1 /mnt
wait-frame 3500
input-line cat /mnt/control
wait-frame 4100
wait-pc {sym['_hwint00']} 1
capture control registers video tvram screen
input-line cat /mnt/width
wait-frame 4500
wait-pc {sym['_hwint00']} 1
capture width registers video tvram screen
input-line cat /mnt/lines
wait-frame 6600
wait-pc {sym['_hwint00']} 1
capture scroll registers video tvram screen
input-line umount /dev/fd1
wait-frame 7200
input-line halt
wait-pc {sym['_va_halt']} 1
capture halt registers tvram screen
exit
"""
    files = {"": Node(0o40755, 0, 0, 840000000),
             "control": Node(0o100444, 0, 0, 840000000, b"AB\bC\tX\rZ\nEND\n"),
             "width": Node(0o100444, 0, 0, 840000000,
                           b"A"*79+b"\n"+b"B"*80+b"\n"+b"C"*81+b"\n"),
             "lines": Node(0o100444, 0, 0, 840000000,
                           b"".join(b"Row%04d\n" % i for i in range(1, 1001)))}
    with tempfile.TemporaryDirectory() as tmp:
        disk = Path(tmp)/"input.d88"
        disk.write_bytes(d88(writefs(files, SECTORS, 256)[0]))
        out = run(model, OUT/"minix.d88", script, "bios", 900, disk)
    for label in ("shell", "control", "width", "scroll", "halt"):
        (out/(label+".txt")).write_text(screen(out/label)+"\n")
    steps = re.findall(r"^begin step=\w+ cs=(\w+) ip=(\w+) bytes=(\w+)",
                       (out/"first.trace.log").read_text(), re.M)
    if ":".join(steps[0][:2]) != pc or not steps[0][2].startswith("cd83"):
        raise ValueError("Unexpected BIOS call site")
    print(model, pc, "->", ":".join(steps[1][:2]), flush=True)
    count = next(int(row.split("\t")[3]) for row in (out/"events.tsv").read_text().splitlines()
                 if row.startswith("counter\t") and "\tint83\t" in row)
    print("Site hits from reset through halt entry:", count)
    if not count or steps[1][0] != "f000":
        raise ValueError("BIOS positive control failed")
    expect(out, "shell", "pc88va login: root", "#")
    expect(out, "control", "ZC      X", "END")
    expect(out, "width", "A"*79+"\n"+"B"*80+"\n\n"+"C"*80+"\nC")
    expect(out, "scroll", "\n".join("Row%04d" % i for i in range(982, 1001)))
    expect(out, "halt", "PC-88VA halted.")


if __name__ == "__main__":
    for machine in sys.argv[1:] or ("va", "va2"):
        baseline(machine)
