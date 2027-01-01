"""Compare a 1,000-line scroll with a stationary screen on both HOSTDRV disks."""
import argparse
from pathlib import Path
import struct
import tempfile

from host import host_target
import disk  # Add the shared VA test helpers to the module path.
import emulate
from test_tsp_probe import plane, visible


def exercise(version, model):
    root, sym = host_target(version == "1.7.5")
    # Exercise both menu paths across the two models.
    choice = "input-line 256" if model == "va2" else ""
    script = f"""debug-script 1
limit-frame 8500
counter panic {sym['_panic']}
counter high a000:0000
wait-pc {sym['_m5menu']} 1
capture menu registers tvram screen
wait-pc {sym['_hwint00']} 3
{choice}
wait-frame 2400
input-line root
wait-frame 2800
input-line stty
wait-frame 3300
capture-tvram size
input-line mount -r /dev/host /host
wait-frame 3850
input-line cat /host/ref.txt
wait-frame 4450
wait-pc {sym['_hwint00']} 1
capture ref registers tvram screen
input-line cat /host/all.txt
wait-frame 7200
wait-pc {sym['_hwint00']} 1
capture scroll registers tvram screen
input-line umount /dev/host
wait-frame 7750
input-line sync && halt
wait-pc {sym['_va_halt']} 1
capture end registers tvram screen
exit
"""
    lines = ["Row%04d" % i for i in range(1, 1001)]
    with tempfile.TemporaryDirectory(dir=root/"build") as tmp:
        for name, rows in (("REF", lines[-24:]), ("ALL", lines)):
            (Path(tmp)/(name+".TXT")).write_bytes(("\f"+"\n".join(rows)+"\n").encode())
        out = emulate.run(model, root/"build/host/minix.hdi", script,
                          "rsa-"+version, timeout=1200, share=Path(tmp))
    check(out, lines[-24:], model == "va2")
    print(version, model, "RSA scroll OK")


def check(out, rows, expanded):
    if "Enter = 640 KiB (default in 5s), 256 Enter = 896 KiB" not in emulate.screen(out/"menu"):
        raise ValueError("Missing memory prompt")
    size = "896K" if expanded else "640K"
    if "Memory size = "+size not in " ".join(emulate.screen(out/"size").split()):
        raise ValueError("Unexpected memory size")
    if f"\thigh\t{int(expanded)}" not in (out/"events.tsv").read_text():
        raise ValueError("Unexpected GVRAM execution count")
    if "25 rows 80 columns" not in emulate.screen(out/"size"):
        raise ValueError("TTY geometry mismatch")
    for label, top in (("ref", 0), ("scroll", (1000-24) % 177)):
        path = out/(label+".tvram.bin")
        raw, cursor = plane(path)
        mem, _ = visible(path)
        if (struct.unpack_from("<H", raw, 0x7f04)[0] != 201 or
                struct.unpack_from("<H", raw, 0x7f10)[0] != top*160):
            raise ValueError("Unexpected framebuffer height or RSA at "+label)
        if emulate.screen(out/label).splitlines() != rows+["#"] or cursor != (16,192):
            raise ValueError("Text or cursor mismatch at "+label)
        if mem[0x8000:0x8fa0] != b"\x70\0"*2000:
            raise ValueError("Attribute mismatch at "+label)
    # Check the full block at column 3 on the last line, with a blank border.
    bmp = (out/"scroll.screen.bmp").read_bytes()
    start, _, width, height, _, bpp = struct.unpack_from("<IIiiHH", bmp, 10)
    if (width, bpp) != (640, 32) or height < 400:
        raise ValueError("Unexpected BMP geometry")
    for y in range(384, 400):
        for x in range(15, 25):
            offset = start + 4*((399-y)*width + x)
            if any(bmp[offset:offset+3]) != (16 <= x < 24):
                raise ValueError(f"Cursor pixel mismatch at {x},{y}")
    if (out/"ref.screen.bmp").read_bytes() != (out/"scroll.screen.bmp").read_bytes():
        raise ValueError("Rendered screens differ")
    if "PC-88VA halted." not in emulate.screen(out/"end") or "\tpanic\t0" not in (out/"events.tsv").read_text():
        raise ValueError("Unexpected shutdown")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", choices=["1.7.5", "2.0.4"])
    parser.add_argument("model", choices=["va", "va2"])
    args = parser.parse_args()
    exercise(args.version, args.model)
