"""Install MINIX 1.7.5 i86 sources, tools and the VA kernel on a SASI HDI."""
import os
import struct
import sys
from dataclasses import replace
from media import BASE, Node, build
from system import filesystem

OUT = BASE/"build/va/sasi"
CROSS = OUT/"cross"
PORT = BASE/"pc88va/sasi"


def development(offline=False):
    if offline:
        from host_seed import seed
        files = seed()
        term = files["etc/termcap"]
        term.data = term.data.replace(b":co#80:li#20:", b":co#80:li#25:", 1)
        files["usr/bin/ps"].data = (CROSS/"root/usr/src/tools/ps").read_bytes()
    else:
        files = filesystem(CROSS, sasi=True)

    def put(name, data, mode=0o100644):
        files[name] = Node(mode, 0, 0, 840000000, data)

    def change(path, old, new):
        node = files["usr/src/"+path]
        if node.data.count(old) != 1:
            raise ValueError(f"Unknown build rule in {path}")
        node.data = node.data.replace(old, new)

    if "dev/hd0" not in files or files["dev/hd0"].dev != 0x300:
        raise ValueError("Missing SASI device")
    files["etc/fstab"].data = b"root=/dev/hd0\nusr=/dev/hd0\n"
    files["etc/mtab"].data = b"/dev/hd0 / 1 rw\n"
    files["etc/rc"].data = (PORT/"rc").read_bytes()
    files["etc/motd"].data = b"MINIX 1.7.5 for PC-88VA / i86 / SASI 40 MB\n"
    # Copy the staged VA sources, never cross-built objects or executables.
    for parent in ("usr/include", "usr/src/kernel", "usr/src/fs", "usr/src/mm", "usr/src/tools"):
        for p in sorted((CROSS/"root"/parent).rglob("*")):
            name = p.relative_to(CROSS/"root").as_posix()
            if p.is_file() and (p.suffix in (".c", ".h", ".s") or p.name == "Makefile"):
                if name in files:
                    files[name].data = p.read_bytes()
                else:
                    put(name, p.read_bytes())
    if offline:
        return files
    # CMD.TAZ also contains two stale, unused objects next to the ash
    # sources. Its Makefile builds the actual objects under ash/bltin.
    for name in ("echo.o", "expr.o"):
        del files["usr/src/commands/ash/"+name]
    files["usr/src/Makefile"].data += (PORT/"targets.mk").read_bytes()
    # The original recipe starts a third resident make to build fbc.
    # Express the same dependency directly, leaving room for cc and ncem.
    bc = "commands/bc/Makefile"
    change(bc, b"math.h: libmath.b\n\t$(MAKE) -$(MAKEFLAGS) fbc\n",
           b"math.h: libmath.b fbc\n")
    change(bc, b"\trm -f ./fbc\n", b"")
    change(bc, b"core math.h bc sbc\n", b"core math.h bc sbc fbc\n")
    put("usr/src/vainstall.c", (PORT/"vainstall.c").read_bytes())
    # Equivalent to chmem =35000. Keep the unmodified executable available
    # for the unusually large commands/simple makefile.
    make = files["usr/bin/make"]
    files["usr/bin/makefull"] = replace(make)
    data, bss = struct.unpack_from("<II", make.data, 12)
    make.data = make.data[:24] + struct.pack("<I", data + bss + 35000) + make.data[28:]
    change("commands/Makefile", b"cd simple && $(MAKE) $@",
           b"cd simple && exec makefull -$(MAKEFLAGS) $@")
    put("hello.c", b'#include <stdio.h>\nint main(void) { puts("HELLO VA I86"); return 0; }\n')
    return files


if __name__ == "__main__":
    import argparse
    parser = argparse.ArgumentParser()
    parser.add_argument("variant", nargs="?", choices=("va-m5", "va-m5mm", "va-memopt", "host"))
    variant = parser.parse_args().variant
    if variant:
        OUT = BASE/"build"/variant
        CROSS = OUT/"cross"
    files = development(variant == "host" and bool(os.getenv("VA175_SEED")))
    if variant == "host":
        sys.path.insert(0, str(BASE.parent/"2.0.4/tools"))
        import host
        host.install(files, CROSS)
        files["dev/host"] = Node(0o60600, 0, 0, 840000000, dev=0x0f00)
        files["host"] = Node(0o40555, 0, 0, 840000000)
    elif variant:
        from m5guest import install
        install(files, CROSS)
    build((CROSS/"image").read_bytes(), OUT/"minix", files, sasi=True)
