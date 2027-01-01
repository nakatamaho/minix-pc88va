"""Exercise the native PC-88VA console on two disposable 2HD disks."""
import os
from pathlib import Path
import struct
import sys
import tempfile

from emulate import run, screen
from media import BASE, KCS, Node, SECTORS, d88, writefs
from test_system import symbols, expect
from test_tsp_probe import visible


ROOT = BASE/"build/va-direct"


def exercise(model):
    sym = symbols(ROOT)
    script = f"""debug-script 1
limit-frame 10000
wait-pc {KCS:04x}:0000 1
capture entry registers video tvram
wait-pc {sym['_va_put']} 1
capture first registers tvram
wait-frame 1900
wait-pc {sym['_hwint00']} 1
capture login registers tvram video screen
input-line root
wait-frame 2900
wait-pc {sym['_hwint00']} 1
capture shell registers tvram video screen
key-tap X 3
wait-frame 2910
key-tap BACKSPACE 3
wait-frame 2920
input-line uname -a
wait-frame 3350
capture-tvram edit
input-line uname -a
wait-frame 3800
capture-tvram again
input-line mount /dev/fd1 /mnt
wait-frame 4350
input-line cat /mnt/control
wait-frame 4900
wait-pc {sym['_hwint00']} 1
capture control registers tvram video screen
input-line cat /mnt/width
wait-frame 5350
wait-pc {sym['_hwint00']} 1
capture width registers tvram video screen
input-line cat /mnt/lines
wait-frame 8300
wait-pc {sym['_hwint00']} 1
capture scroll registers tvram video screen
input-line umount /dev/fd1
wait-frame 8900
input-line halt
wait-pc {sym['_va_halt']} 1
capture halt registers tvram video screen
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
        out = run(model, ROOT/"minix.d88", script, "direct", 1200, disk)
    check(out)
    observer(out)
    print(model, "login, editing, repeated uname, controls, wrap, scroll, halt OK")


def check(out):
    for name in ("login", "shell", "edit", "again", "control", "width", "scroll", "halt"):
        (out/(name+".txt")).write_text(screen(out/name)+"\n")
    pixels(out/"login.screen.bmp")
    expect(out, "login", "Executing in real mode", "pc88va login:")
    expect(out, "shell", "pc88va login: root", "#")
    expect(out, "edit", "# uname -a", "Minix pc88va 1.7 5 i86")
    if screen(out/"again").count("Minix pc88va 1.7 5 i86") != 2:
        raise ValueError("Repeated external command failed")
    expect(out, "control", "ZC      X", "END")
    expect(out, "width", "A"*79+"\n"+"B"*80+"\n\n"+"C"*80+"\nC")
    expect(out, "scroll", "\n".join("Row%04d" % i for i in range(977, 1001)))
    expect(out, "halt", "PC-88VA halted.")
    for name in ("shell", "edit", "again", "control", "width", "scroll"):
        mem, cursor = visible(out/(name+".tvram.bin"))
        line = screen(out/name).rstrip().splitlines()
        if line[-1] != "#" or cursor != (16, 8*(len(line)-1)):
            raise ValueError(f"Unexpected cursor at {name}: {cursor}")
        if mem[0x8000:0x8fa0] != b"\x70\0"*2000:
            raise ValueError(f"Unexpected attributes at {name}")


def pixels(path):
    """Check the first rendered glyph and steady login cursor, not just TVRAM."""
    bmp = path.read_bytes()
    start, _, width, height, _, bpp = struct.unpack_from("<IIiiHH", bmp, 10)
    if (width, bpp) != (640, 32) or height < 400:
        raise ValueError("Unexpected BMP geometry")

    def lit(x, y):
        offset = start + 4*((399-y)*width + x)
        return any(bmp[offset:offset+3])

    if not any(lit(x, y) for x in range(8) for y in range(16)):
        raise ValueError("Missing initial glyph")
    if not all(lit(x, y) for x in range(112,120) for y in range(176,192)):
        raise ValueError("Missing login cursor")


def observer(out, busy=False):
    if os.environ.get("MINIX_OBSERVE") != "1":
        print("Observer disabled, ROM transfers unmeasured")
        return
    lines = (out/"minix-observe.log").read_text().splitlines()
    perturb = int(os.environ.get("MINIX_PERTURB") == "1")
    if lines[0] != f"start 1400:0000 perturb={perturb} busy={int(busy)}":
        raise ValueError("Unexpected observer configuration")
    stats = dict(field.split("=") for field in lines[-1].split()[1:])
    expected = dict(rom_entries=0, rom_steps=0, int83=0,
                    commands=0 if busy else 8, params=0 if busy else 32)
    if busy:
        expected.update(status=4096, tv_writes=0)
    for key, value in expected.items():
        if int(stats[key]) != value:
            raise ValueError(lines[-1])
    print(lines[-1])


def timeout(model):
    """Forced BUSY must return to the kernel without a recursive retry."""
    if os.environ.get("MINIX_OBSERVE") != "1":
        raise ValueError("Forced BUSY needs an observer build")
    sym = symbols(ROOT)
    script = f"""debug-script 1
limit-frame 1800
wait-pc {KCS:04x}:0000 1
wait-pc {sym['_va_put']} 2
capture returned registers tvram
wait-frame 1400
wait-pc {sym['_hwint00']} 1
capture timer registers tvram
exit
"""
    observer(run(model, ROOT/"minix.d88", script, "direct-busy"), busy=True)


def corners(model):
    """Sample the last cell before its write triggers automatic scrolling."""
    sym = symbols(ROOT)
    script = f"""debug-script 1
limit-frame 5100
wait-pc {KCS:04x}:0000 1
wait-frame 1900
input-line root
wait-frame 2900
input-line mount /dev/fd1 /mnt
wait-frame 3500
input-line cat /mnt/wrap
wait-frame 4100
capture-tvram tab
key-tap X 3
wait-frame 4110
capture-tvram wrapped
key-tap BACKSPACE 3
wait-frame 4120
capture-tvram erased
input-line cat /mnt/edges
wait-pc {sym['_scroll']} 1
capture edges registers tvram
exit
"""
    data = b"\fA"+b" "*78+b"B"+b"\n"*23+b"C"+b" "*78+b"D"
    files = {"": Node(0o40755, 0, 0, 840000000),
             "wrap": Node(0o100444, 0, 0, 840000000, b"A\f\tX\n"+b"."*77),
             "edges": Node(0o100444, 0, 0, 840000000, data)}
    with tempfile.TemporaryDirectory() as tmp:
        disk = Path(tmp)/"input.d88"
        disk.write_bytes(d88(writefs(files, SECTORS, 256)[0]))
        out = run(model, ROOT/"minix.d88", script, "direct-edges", 900, disk)
    # The fixture puts the first typed character at column 79. Canonical
    # erase sends BS, space, BS, returning to that column on the prior row.
    line = "."*77+"#"
    for label, suffix, cursor in (("tab", "", (632,8)),
                                  ("wrapped", " x", (0,16)),
                                  ("erased", "", (632,8))):
        if (screen(out/label).rstrip().splitlines() != ["        X", line+suffix]
                or visible(out/(label+".tvram.bin"))[1] != cursor):
            raise ValueError(f"Unexpected wrap fixture at {label}")
    rows = screen(out/"edges").splitlines()
    if rows != ["A"+" "*78+"B"] + [""]*23 + ["C"+" "*78+"D"]:
        raise ValueError("Unexpected edge cells")
    observer(out)


if __name__ == "__main__":
    for machine in sys.argv[1:] or ("va", "va2"):
        if os.environ.get("MINIX_BUSY") == "1":
            timeout(machine)
        else:
            exercise(machine)
            corners(machine)
