"""Boot a disposable copy with VAEG and verify that the shell executes native code."""
import argparse
import os
import re
from concurrent.futures import ThreadPoolExecutor
from pathlib import Path
from disk import ROOT, symbols
import emulate

emulate.BASE = ROOT


def exercise(model, variant, disk, choice, installed):
    sym = symbols(variant)
    sasi = variant != "fd"
    size = 896 if sasi else 512
    extra = (f"""counter fail {sym['_m5fail']}
counter ready {sym['_m5done']}
counter exec a000:0000
counter stack a000:0010
""" if sasi else "")
    if sasi:
        from test_m10 import ipl_counters
        extra += ipl_counters(ROOT/"build"/variant)+"\n"
    if variant == "memopt":
        key = {"high": "input-line 256", "low": "key-tap RETURN 3", "timeout": ""}[choice]
        size = 896 if choice == "high" else 640
        extra += f"""wait-pc {sym['_m5menu']} 1
capture menu registers tvram screen
wait-pc {sym['_hwint00']} 3
{key}
"""
    command = "cc hello.c -o hello && ./hello && " if sasi else ""
    script = f"""debug-script 1
limit-frame 8500
counter timer {sym['_hwint00']}
counter keyboard {sym['_hwint01']}
counter disk {sym['_hwint09' if sasi else '_hwint11']}
counter panic {sym['_panic']}
{extra}wait-frame 2350
wait-pc {sym['_hwint00']} 1
capture login registers tvram screen
input-line root
wait-frame 3100
input-line uname -a
wait-frame 3600
wait-pc {sym['_hwint00']} 1
capture shell registers tvram screen
input-line {command}sync && halt
wait-pc {sym['_va_halt']} 1
capture halt registers tvram screen
exit
"""
    out = emulate.run(model, disk, script, "minix204-"+variant, timeout=1200,
                      main_ram=640 if sasi else 512)
    counters = {row[2]:int(row[3]) for row in
                (s.split("\t") for s in (out/"events.tsv").read_text().splitlines())
                if row[0]=="counter"}
    login, shell, halt = [emulate.screen(out/page) for page in ("login","shell","halt")]
    print(counters, login, shell, halt, sep="\n", flush=True)
    if (not re.search(r"Memory size =\s*%dK" % size, login) or
            "pc88va login:" not in login or "Minix pc88va 2 0.4 i86" not in shell or
            "PC-88VA halted." not in halt or counters["panic"] or
            min(counters[k] for k in ("timer","keyboard","disk")) < 1):
        raise ValueError("Boot or shell check failed")
    if sasi and (counters["guest"], counters["base"], counters["fallback"]) != (
            int(installed), int(not installed), 0):
        raise ValueError("Unexpected boot slot or fallback")
    if os.getenv("MINIX_OBSERVE") == "1":
        last = (out/"minix-observe.log").read_text().splitlines()[-1]
        print(model, last)
        if not all(key+"=0" in last.split() for key in ("rom_steps","rom_entries","int83")):
            raise ValueError("Unexpected ROM execution")
    if variant == "memopt" and "256 Enter = 896 KiB" not in emulate.screen(out/"menu"):
        raise ValueError("Missing memory menu")
    if sasi and (counters["fail"] or counters["ready"] != 1
                 or any(counters[k]!=int(size==896) for k in ("exec","stack"))
                 or "Hello, PC-88VA!" not in halt):
        raise ValueError("GVRAM checks or compiler test failed")
    print(model, variant, "OK", flush=True)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("variant",choices=["fd","sasi","memopt"])
    parser.add_argument("--model",choices=["va","va2","both"],default="both")
    parser.add_argument("--disk",type=Path)
    parser.add_argument("--choice", choices=["low","high","timeout"], default="high")
    parser.add_argument("--installed", action="store_true", help="require installed guest slot")
    args = parser.parse_args()
    if args.installed and (args.variant == "fd" or not args.disk):
        parser.error("--installed requires --disk and SASI")
    if args.choice != "high" and args.variant != "memopt":
        parser.error("--choice requires memopt")
    models = ["va","va2"] if args.model == "both" else [args.model]
    disk = args.disk or ROOT/"build"/args.variant/("minix.hdi" if args.variant!="fd" else "minix.d88")
    with ThreadPoolExecutor(2) as pool:
        list(pool.map(lambda model: exercise(model,args.variant,disk,args.choice,args.installed),models))
