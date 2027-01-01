"""Exercise the common direct console with the real ELLE editor."""
import argparse
from disk import ROOT, symbols
import emulate
from test_system import symbols as old_symbols
from test_tsp_probe import visible


def exercise(version, model):
    if version == "1.7.5":
        root = ROOT.parent/version/"build/va-memopt"
        sym = old_symbols(root)
    else:
        root = ROOT/"build/memopt"
        sym = symbols("memopt")
    emulate.BASE = ROOT
    script = f"""debug-script 1
limit-frame 6500
wait-pc {sym['_m5menu']} 1
wait-pc {sym['_hwint00']} 3
input-line 256
wait-frame 2350
input-line root
wait-frame 3050
input-line elle
wait-frame 4000
wait-pc {sym["_hwint00"]} 1
capture editor registers tvram screen
input-line test
wait-frame 4500
wait-pc {sym["_hwint00"]} 1
capture edit registers tvram screen
exit
"""
    out = emulate.run(model, root/"minix.hdi", script, "elle-"+version,
                      timeout=900, main_ram=640)
    check(out)
    print(version, model, "ELLE OK")


def check(out):
    screen = emulate.screen(out/"editor")
    edited = emulate.screen(out/"edit")
    print(screen, edited, sep="\n")
    if ("ELLE" not in screen.splitlines()[18] or screen.splitlines()[0]
            or edited.splitlines()[0] != "test" or "[0m" in edited):
        raise ValueError("ELLE screen mismatch")
    mem, cursor = visible(out/"editor.tvram.bin")
    line = 0x8000 + 18*160
    if cursor != (0, 0) or bytes(mem[line:line+160:2]) != bytes([0x74])*80:
        raise ValueError("Expected home cursor and reverse mode line")
    mem, cursor = visible(out/"edit.tvram.bin")
    if cursor != (0, 10) or bytes(mem[0x8000:0x8008:2]) != bytes([0x70])*4:
        raise ValueError("Expected normal text and cursor on row two")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", choices=["1.7.5","2.0.4"])
    parser.add_argument("model", choices=["va","va2"])
    args = parser.parse_args()
    exercise(args.version,args.model)
