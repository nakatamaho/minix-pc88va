"""Negative controls for the experimental M5 MM gate, disposable HDI only."""
import argparse
import os

from emulate import BASE, registers, run
from test_system import symbols


def negative(model, bad_read):
    root = BASE/"build/va-m5mm"
    sym = symbols(root)
    os.environ.update(MINIX_OBSERVE="1", MINIX_M5="1",
                      MINIX_M5_BAD_READ=str(int(bad_read)),
                      MINIX_M5DONE=sym["_m5done"][5:], MINIX_M5FAIL=sym["_m5fail"][5:])
    script = f"""debug-script 1
limit-frame 2000
counter fail {sym['_m5fail']}
counter done {sym['_m5done']}
wait-pc {sym['_va_halt']} 1
capture fault registers
exit
"""
    out = run(model, root/"minix.hdi", script, "m5-bad-read" if bad_read else "m5-512",
              main_ram=640 if bad_read else 512)
    counts = {r[2]: int(r[3]) for r in (s.split("\t") for s in
              (out/"events.tsv").read_text().splitlines()) if r[0] == "counter"}
    regs = registers(out/"fault")
    if counts != {"fail": 1, "done": 0} or regs["flags"] & 0x200:
        raise ValueError("Expected fail-stop before release with IF clear")
    expected = (2, 0x8000, 0) if bad_read else (4, 0x8001, 0)
    if (regs["ax"], regs["bx"], regs["cx"]) != expected:
        raise ValueError(f"Unexpected M5 fault, state or sector: {regs}")
    if bad_read and "M5 injecting" not in (out/"run.log").read_text():
        raise ValueError("Missing selector fault injection")
    print(model, "stopped before MM as expected", expected)


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=("va", "va2"), required=True)
    parser.add_argument("--bad-read", action="store_true",
                        help="Use VAEG with the separate M5 readback injection patch")
    args = parser.parse_args()
    negative(args.model, args.bad_read)
