"""Check the inherited PC-88VA 80x20 TSP probe on disposable disks."""
import re
import struct

from emulate import run
from media import BASE, KCS
from test_system import symbols

ROOT = BASE/"build/va-probe"


def exercise(model):
    sym = symbols(ROOT)
    script = f"""debug-script 1
limit-frame 2100
counter completed {sym['_vadone']}
counter timeout {sym['_vafail']}
wait-pc {KCS:04x}:0000 1
wait-pc {sym['_va_put']} 1
capture before registers tvram video screen
trace probe 1800
wait-frame 1500
wait-pc {sym['_hwint00']} 1
capture after registers tvram video screen
exit
"""
    out = run(model, ROOT/"minix.d88", script, "probe")
    check(out)
    print(model, "five cells, attributes, CURS and cursor descriptor OK")


def plane(path, rasters=16):
    data = path.read_bytes()
    base = 16 + struct.unpack_from("<I", data, 12)[0]
    table, attr, height, cursor, sprites, _, size = struct.unpack_from("<7I", data, base)
    mem = memoryview(data)[base+28:]
    if len(mem) != size or (table, attr, height, cursor, sprites) != (0x7f00, 0x8000, rasters, 31, 0x7e00):
        raise ValueError("Unexpected inherited layout")
    y, x = struct.unpack_from("<HH", mem, sprites + cursor*8)
    return mem, (x & 1023, y & 511)


def visible(path):
    """Return a view relative to the first displayed character and attribute."""
    mem, cursor = plane(path)
    first, = struct.unpack_from("<H", mem, 0x7f10)
    if first % 160 or first + 4000 > 0x7e00:
        raise ValueError(f"Invalid text origin {first}")
    return mem[first:], cursor


def check(out):
    counts = {r[2]:int(r[3]) for r in (s.split("\t") for s in
              (out/"events.tsv").read_text().splitlines()) if r[0] == "counter"}
    if counts != {"completed": 1, "timeout": 0}:
        raise ValueError(f"Probe counters {counts}")
    _, old = plane(out/"before.tvram.bin", 20)
    mem, new = plane(out/"after.tvram.bin", 20)
    if old == new or new != (41*8, 10*10):
        raise ValueError(f"Unexpected cursor {old} -> {new}")
    bmp = (out/"after.screen.bmp").read_bytes()
    start, _, width, height, _, bpp = struct.unpack_from("<IIiiHH", bmp, 10)
    if (width, bpp) != (640, 32) or height < 400:
        raise ValueError("Unexpected VAEG BMP geometry")
    colours = set()
    for x, y, char, attr in [(0,0,"A",0x70), (79,0,"B",0x60), (0,19,"C",0x50),
                             (79,19,"D",0x30), (40,10,"E",0x40)]:
        pos = 2 * (80*y + x)
        if (struct.unpack_from("<H", mem, pos)[0] != ord(char) or
                struct.unpack_from("<H", mem, pos+0x8000)[0] != attr):
            raise ValueError(f"Unexpected cell at {x},{y}")
        # The bottom-up BMP has the 640x400 guest below the menu.
        pixels = set()
        for row in range(20):
            offset = start + 4*((399-y*20-row)*width + x*8)
            pixels.update(bmp[i:i+3] for i in range(offset, offset+32, 4))
        if len(pixels) < 2:
            raise ValueError(f"Blank cell at {x},{y}")
        colours.add(frozenset(pixels))
    if len(colours) != 5:
        raise ValueError("Expected five distinct foreground colours")
    trace = (out/"probe.trace.log").read_text()
    writes = [(int(a, 16), int(v, 16)) for a, v in re.findall(
        r"kind=io-write address=(\w+) value=(\w+) width=01", trace)
              if int(a, 16) in (0x142, 0x146)]
    if writes != [(0x142, 0x1e)] + [(0x146, i) for i in (10, 0, 41, 0)]:
        raise ValueError(f"Unexpected TSP writes {writes}")


if __name__ == "__main__":
    for machine in ("va", "va2"):
        exercise(machine)
