"""Probe the loader with a deterministic 192 KiB 8086 test pattern, without an OS."""
import sys
from concurrent.futures import ThreadPoolExecutor
from ipl import ROOT, Node, build
import emulate
emulate.BASE = ROOT


def check(model, disk):
    out = emulate.run(model, disk, """debug-script 1
limit-frame 2000
wait-pc 1400:0000 1
capture entry registers tvram
wait-pc 1400:000a 1
capture done registers
exit
""", "ipl-"+disk.suffix[1:])
    entry = emulate.registers(out/"entry")
    done = emulate.registers(out/"done")
    expected = dict(cs=0x1400, ds=0x2400, es=0x2400, ss=0x7000, sp=0x3fe8)
    if any(entry[k] != v for k,v in expected.items()) or entry["flags"] & 0x600:
        raise ValueError(entry)
    if done["ax"] != 0x204 or done["bx"] != 0x88 or done["dx"] != 0xCAFE:
        raise ValueError(done)
    if "Load checksum OK" not in emulate.screen(out/"entry"):
        raise ValueError("Missing loader banner")
    print(model, disk.suffix, "8086 handoff passed", flush=True)


if __name__ == "__main__":
    # MOV AX,0204h / MOV BX,0088h / MOV DX,[0000h] / HLT.
    payload = bytearray((n*17+n//1024) & 255 for n in range(192*1024))
    payload[:11] = bytes.fromhex("b80402 bb8800 8b160000 f4")
    payload[65536:65538] = b"\xfe\xca"
    targets = []
    for sasi in (False, True):
        path = ROOT/"build"/("sasi-probe" if sasi else "fd-probe")
        files = {"": Node(0o40755,0,0,1070000000)}
        print(build(path, bytes(payload), 0x2400, files, sasi), flush=True)
        targets.append(path.with_suffix(".hdi" if sasi else ".d88"))
    if "--build-only" not in sys.argv:
        with ThreadPoolExecutor(4) as pool:
            tasks = [pool.submit(check, model, disk) for disk in targets for model in ("va","va2")]
            for task in tasks:
                task.result()
