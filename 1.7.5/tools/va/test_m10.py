"""Check local M5MM SASI readiness on disposable VAEG disks."""
import argparse
import os
from pathlib import Path
import re

import check_sasi
from emulate import BASE, run
from test_system import expect, symbols


def ipl_counters(root):
    # The memory diagnostics scroll the IPL banner off the login screen.
    # The second 'mov si,base' is the retry after a guest load failure.
    listing = (root/"minix.lst").read_text()
    segment, = re.findall(r"%define SELF 0x([0-9a-fA-F]+)", listing)
    paths = re.findall(r"^\s*\d+ +([\dA-F]{8}) +BE\[.*?\] +mov si,(guest|base)$",
                       listing, re.M)
    if [name for _, name in paths] != ["guest", "base", "base"]:
        raise ValueError(f"Unexpected SASI IPL selection paths: {paths}")
    return "\n".join(f"counter {name} {segment}:{int(offset, 16):04x}"
                     for name, (offset, _) in zip(("guest", "base", "fallback"), paths))


def observe(out, built):
    counts = {row[2]: int(row[3]) for row in
              (line.split("\t") for line in (out/"events.tsv").read_text().splitlines())
              if row[0] == "counter"}
    print(counts)
    if counts != dict(done=1, fail=0, guest=int(built), base=int(not built), fallback=0):
        raise ValueError(f"Unexpected IPL path or M5 checkpoints in {out}")

    def fields(line):
        return dict(token.split("=") for token in line.split() if "=" in token)

    lines = (out/"minix-observe.log").read_text().splitlines()
    summary, = [line for line in lines if line.startswith("m5 ")]
    stats = fields(summary)
    print(summary)
    print(lines[-1])
    if (stats["stage"] != "1" or stats["armed"] != "1" or stats["bank"] != "44"
            or int(stats["tv_windows"]) <= 0 or int(stats["dma"]) <= 0
            or any(int(stats[key]) for key in ("fail", "bad_fetch", "bad_bank", "bad_if",
                                               "tv_open", "tv_irq", "tv_fetch", "tv_int",
                                               "dma_high", "dma_high_tv"))):
        raise ValueError("Invalid M5 observation")
    end = fields(lines[-1])
    if (not any(line.startswith("start 1400:0000 ") for line in lines) or not lines[-1].startswith("end ")
            or any(int(end[key]) for key in ("rom_steps", "rom_entries", "int83", "cpu_font_reads"))
            or any(int(fields(line)["rom"]) for line in lines if line.startswith("vector "))):
        raise ValueError("Incomplete observation or firmware access after handoff")


def smoke(model, disk, built):
    root = check_sasi.OUT
    sym = symbols(root)
    os.environ.update(MINIX_OBSERVE="1", MINIX_M5="1",
                      MINIX_M5DONE=sym["_m5done"][5:], MINIX_M5FAIL=sym["_m5fail"][5:])
    # Wait for the halt routine so compilation and make need no fixed delays.
    command = "cc hello.c -o hello && ./hello"
    if built:
        command += " && cd /usr/src && make kernel"
    script = f"""debug-script 1
limit-frame 8500
{ipl_counters(root)}
counter done {sym['_m5done']}
counter fail {sym['_m5fail']}
wait-frame 1600
wait-pc {sym['_hwint00']} 1
capture login registers tvram screen
input-line root
wait-frame 2200
input-line uname -a
wait-frame 2600
wait-pc {sym['_hwint00']} 1
capture shell registers tvram screen
input-line {command} && sync && halt
wait-pc {sym['_va_halt']} 1
capture halt registers tvram screen
exit
"""
    out = run(model, disk, script, "m10-built" if built else "m10-seed", timeout=1800)
    observe(out, built)
    print(expect(out, "login", "Memory size =  896K", "Available =  629K",
                 "PC-88VA SASI root on /dev/hd0", "pc88va login:"))
    expect(out, "shell", "pc88va login: root", "# uname -a\nMinix pc88va 1.7 5 i86")
    print(expect(out, "halt", "\nHELLO VA I86\n", "PC-88VA halted."))
    if built:
        expect(out, "halt", "\nKERNEL_OK\n")
    files = check_sasi.check_disk(out/"disk.hdi", active=built)
    check_sasi.i86(files, "hello")
    print(model, disk, "SASI boot, M5MM, root, i86 cc and halt OK", flush=True)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=("va", "va2", "both"), default="both")
    parser.add_argument("--built", type=Path, help="boot a completed M5MM self-build HDI")
    args = parser.parse_args()
    check_sasi.OUT = BASE/"build/va-m5mm"
    check_sasi.CROSS = check_sasi.OUT/"cross"
    disk = args.built or check_sasi.OUT/"minix.hdi"
    if args.built:
        if disk.suffix != ".hdi":
            parser.error("--built requires a .hdi disk")
        check_sasi.check_build(disk, m5=True)
    else:
        check_sasi.check_seed()
    for model in (("va", "va2") if args.model == "both" else (args.model,)):
        smoke(model, disk, bool(args.built))


if __name__ == "__main__":
    main()
