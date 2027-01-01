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
    script = f"""debug-script 1
limit-frame 8500
counter panic {sym['_panic']}
wait-frame 2400
input-line root
wait-frame 3000
input-line mount -r /dev/host /host
wait-frame 3550
input-line cat /host/ref.txt
wait-frame 4150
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
        for name, rows in (("REF", lines[-19:]), ("ALL", lines)):
            (Path(tmp)/(name+".TXT")).write_bytes(("\f"+"\n".join(rows)+"\n").encode())
        out = emulate.run(model, root/"build/host/minix.hdi", script,
                          "rsa-"+version, timeout=1200, share=Path(tmp))
    check(out, lines[-19:])
    print(version, model, "RSA scroll OK")


def check(out, rows):
    for label, top in (("ref", 0), ("scroll", (1000-19) % 182)):
        path = out/(label+".tvram.bin")
        raw, cursor = plane(path)
        mem, _ = visible(path)
        if (struct.unpack_from("<H", raw, 0x7f04)[0] != 201 or
                struct.unpack_from("<H", raw, 0x7f10)[0] != top*160):
            raise ValueError("Unexpected framebuffer height or RSA at "+label)
        if emulate.screen(out/label).splitlines() != rows+["#"] or cursor != (16,190):
            raise ValueError("Text or cursor mismatch at "+label)
        if mem[0x8000:0x8c80] != b"\x70\0"*1600:
            raise ValueError("Attribute mismatch at "+label)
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
