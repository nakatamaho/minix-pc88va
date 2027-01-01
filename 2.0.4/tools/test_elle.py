"""Exercise the common direct console with the real ELLE editor."""
import argparse
from disk import ROOT, symbols
import emulate
from test_system import symbols as old_symbols
from test_tsp_probe import visible


def exercise(version, model, host=False):
    if host:
        from host import host_target
        base, sym = host_target(version == "1.7.5")
        root = base/"build/host"
    elif version == "1.7.5":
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
{"key-tap RETURN 3" if host else "input-line 256"}
wait-frame 2400
capture-tvram login
input-line root
wait-frame 3000
input-line elle
wait-frame 4000
wait-pc {sym["_hwint00"]} 1
capture editor registers tvram screen
input-line test
wait-frame 4600
wait-pc {sym["_hwint00"]} 1
capture edit registers tvram screen
exit
"""
    out = emulate.run(model, root/"minix.hdi", script, "elle-"+version,
                      timeout=900, main_ram=640)
    size = "640K" if host else "896K"
    if "Memory size = "+size not in " ".join(emulate.screen(out/"login").split()):
        raise ValueError("Unexpected memory choice")
    check(out)
    print(version, model, "ELLE OK")


def check(out):
    screen = emulate.screen(out/"editor")
    edited = emulate.screen(out/"edit")
    print(screen, edited, sep="\n")
    if ("ELLE" not in screen.splitlines()[23] or screen.splitlines()[0]
            or edited.splitlines()[0] != "test" or "[0m" in edited):
        raise ValueError("ELLE screen mismatch")
    mem, cursor = visible(out/"editor.tvram.bin")
    line = 0x8000 + 23*160
    if cursor != (0, 0) or bytes(mem[line:line+160:2]) != bytes([0x74])*80:
        raise ValueError("Expected home cursor and reverse mode line")
    mem, cursor = visible(out/"edit.tvram.bin")
    if cursor != (0, 8) or bytes(mem[0x8000:0x8008:2]) != bytes([0x70])*4:
        raise ValueError("Expected normal text and cursor on row two")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("version", choices=["1.7.5","2.0.4"])
    parser.add_argument("model", choices=["va","va2"])
    parser.add_argument("--host", action="store_true",
                        help="Use the HOSTDRV disk and select 640 KiB with Enter")
    args = parser.parse_args()
    exercise(args.version, args.model, args.host)
