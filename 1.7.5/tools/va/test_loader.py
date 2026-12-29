"""Exercise the relocated loader and the first instruction of the i86 kernel."""
import argparse
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from media import BASE, build, Node
from emulate import run, registers, screen


def check_loader(model, probe, target, info):
    b = info["boot"]
    if probe:
        address = "7000:038d"
        expect = dict(ax=b["KCS"], bx=b["KDS"], cx=b["BLOCKS"], dx=b["CHECKSUM"])
    else:
        address = f'{b["KCS"]:04x}:0000'
        expect = dict(cs=b["KCS"],ds=b["KDS"],es=b["KDS"],ss=0x7000,sp=0x3fe8,ip=0)
    out = run(model,target.with_suffix(".d88"),f"""debug-script 1
limit-frame 1800
wait-pc 3000:0000 1
capture start registers
wait-pc {address} 1
capture done registers tvram screen
exit
""",target.name)
    got = registers(out/"done")
    if any(got[k]!=v for k,v in expect.items()) or got["flags"] & 0x600:
        raise ValueError(got)
    if probe and "Loader test complete" not in screen(out/"done"):
        raise ValueError("No IPL success message")
    print(model, address, "OK", expect, flush=True)


def corrupt(model, target, info):
    disk = target.with_suffix(".d88").read_bytes()
    corrupt_disk = target.with_name("bad-sum.d88")
    data = bytearray(disk)
    # Flip a word of the kernel text in a new D88. Keep the IPL intact.
    data[0x2b0 + info["boot"]["FIRST"] * (1024 + 16) + 16] ^= 1
    corrupt_disk.write_bytes(data)
    out = run(model, corrupt_disk, """debug-script 1
limit-frame 1800
wait-frame 1550
capture-tvram done
exit
""", "checksum")
    display = screen(out/"done")
    if "Image checksum error" not in display or "Loader test complete" in display:
        raise ValueError(display)
    print(model, "bad checksum rejected", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--handoff", action="store_true")
    parser.add_argument("--model", choices=["va","va2","both"], default="both")
    args = parser.parse_args()
    target = BASE/"build/va"/("handoff" if args.handoff else "probe")
    # The reference kernel is PC-specific. In handoff tests stop *before*
    # its first instruction. Only the probe is suitable for standalone use.
    files = {"": Node(0o40755,0,0,840000000)} if args.handoff else None
    info = build((BASE/"build/cross/image").read_bytes(),target,files)
    models = ["va","va2"] if args.model == "both" else [args.model]
    with ThreadPoolExecutor(3) as pool:
        bad = None if args.handoff else pool.submit(corrupt, models[0], target, info)
        list(pool.map(lambda model: check_loader(model,not args.handoff,target,info),models))
        if bad:
            bad.result()
