"""Boot disposable copies of one SASI HDI with both memory choices."""
import argparse
import hashlib
import os
from pathlib import Path

import check_sasi
from emulate import BASE, registers, run
from test_m10 import ipl_counters, observe
from test_system import expect, symbols


def check_choice(out, mode, sym):
    frames = {row[2]: int(row[1]) for row in
              (line.split("\t") for line in (out/"events.tsv").read_text().splitlines())
              if row[0] == "capture"}
    delay = frames["ready"] - frames["menu"]
    print("Menu through memory selection and test:", delay, "frames")
    # The 128 KiB main RAM test alone takes about 146 frames on VAEG.
    if (mode == "timeout" and not 360 <= delay <= 520) or (mode == "low" and delay > 230):
        raise ValueError("Unexpected timeout or key response")
    lines = (out/"minix-observe.log").read_text().splitlines()
    # pc_even is REP MOVS in phys_copy. Require a full GVRAM round trip
    # and execution from the aperture before the kernel releases memory.
    transfers = [dict(item.split("=") for item in line.split()[1:])
                 for line in lines if line.startswith("m5kernel ip=" + sym["pc_even"][5:] + " ")]
    if mode == "high":
        copy, = transfers
        if min(int(copy["read"]), int(copy["write"])) < 256 * 1024:
            raise ValueError("Missing GVRAM pattern transfers")
        if registers(out/"stack")["ss"] != 0xd000:
            raise ValueError("Missing high-stack test")
    elif (any(line.startswith(("m5seg ", "m5kernel ")) for line in lines)
          or (out/"menu.gvram.bin").read_bytes() != (out/"ready.gvram.bin").read_bytes()):
        raise ValueError("Unexpected GVRAM activity in 640K mode")


def smoke(model, disk, built, mode):
    root = check_sasi.OUT
    sym = symbols(root)
    os.environ.update(MINIX_OBSERVE="1", MINIX_M5="1",
                      MINIX_M5DONE=sym["_m5done"][5:], MINIX_M5FAIL=sym["_m5fail"][5:])
    key = {"low": "key-tap RETURN 3", "high": "input-line 256"}.get(mode, "")
    script = f"""debug-script 1
limit-frame 6500
{ipl_counters(root)}
counter done {sym['_m5done']}
counter fail {sym['_m5fail']}
wait-pc {sym['_m5menu']} 1
capture menu registers tvram screen gvram
wait-pc {sym['_hwint00']} 3
{key}
"""
    label = f"memopt-{'built' if built else 'seed'}-{mode}"
    if mode == "512":
        script += f"""wait-pc {sym['_va_halt']} 1
capture fault registers
exit
"""
        out = run(model, disk, script, label, main_ram=512)
        regs = registers(out/"fault")
        if (regs["ax"], regs["bx"], regs["cx"], regs["flags"] & 0x200) != (4, 0x8001, 0, 0):
            raise ValueError(f"Expected 512K fail-stop before MM: {regs}")
        print(model, "512K rejected before MM")
        return
    if mode == "high":
        script += """wait-pc a000:0000 1
capture code registers gvram
wait-pc a000:0010 1
capture stack registers
"""
    command = "cc hello.c -o hello && ./hello && " if mode == "high" else ""
    script += f"""wait-pc {sym['_m5done']} 1
capture ready registers gvram
wait-frame 2000
wait-pc {sym['_hwint00']} 1
capture login registers tvram screen
input-line root
wait-frame 2600
input-line uname -a
wait-frame 3000
wait-pc {sym['_hwint00']} 1
capture shell registers tvram screen
input-line {command}sync && halt
wait-pc {sym['_va_halt']} 1
capture halt registers tvram screen
exit
"""
    out = run(model, disk, script, label, timeout=1800)
    observe(out, built)
    expect(out, "menu", "Enter = 640 KiB (default in 5s)",
           "256 Enter = 896 KiB (+256 KiB GVRAM)")
    check_choice(out, mode, sym)
    size = 896 if mode == "high" else 640
    print(expect(out, "login", f"Memory size =  {size}K", "PC-88VA SASI root on /dev/hd0",
                 "pc88va login:"))
    expect(out, "shell", "pc88va login: root", "# uname -a\nMinix pc88va 1.7 5 i86")
    print(expect(out, "halt", "PC-88VA halted."))
    files = check_sasi.check_disk(out/"disk.hdi", active=built)
    if mode == "high":
        expect(out, "halt", "\nHELLO VA I86\n")
        check_sasi.i86(files, "hello")
    print(model, mode, size, "KiB SASI boot, root and halt OK", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=("va", "va2", "both"), default="both")
    parser.add_argument("--mode", choices=("timeout", "low", "high", "512", "both"),
                        default="both", help="both runs timeout and high, low presses Enter")
    parser.add_argument("--built", type=Path, help="HDI with a native kernel installed")
    args = parser.parse_args()
    check_sasi.OUT = BASE/"build/va-memopt"
    check_sasi.CROSS = check_sasi.OUT/"cross"
    disk = args.built or check_sasi.OUT/"minix.hdi"
    if args.built:
        if disk.suffix != ".hdi":
            parser.error("--built requires a .hdi disk")
        check_sasi.check_disk(disk, active=True)
    else:
        check_sasi.check_seed()
    digest = hashlib.sha256(disk.read_bytes()).hexdigest()
    print("Source HDI SHA-256", digest, disk, flush=True)
    for model in (("va", "va2") if args.model == "both" else (args.model,)):
        for mode in (("timeout", "high") if args.mode == "both" else (args.mode,)):
            smoke(model, disk, bool(args.built), mode)
            if hashlib.sha256(disk.read_bytes()).hexdigest() != digest:
                raise ValueError(f"Source HDI changed: {disk}")
    print("Unchanged source HDI SHA-256", digest)


if __name__ == "__main__":
    main()
