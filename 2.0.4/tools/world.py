"""Add native PC-88VA build rules to a staged 2.0.4 SASI source tree."""
from pathlib import Path


def install(files):
    src = "usr/src/"
    targets = Path(__file__).resolve().parents[1] / "pc88va" / "targets.mk"
    files[src + "Makefile"].data += targets.read_bytes()

    # Avoid an extra resident make while bootstrapping bc on the i86.
    bc = files[src + "commands/bc/Makefile"]
    for old, new in (
        (b"math.h: libmath.b\n\t$(MAKE) -$(MAKEFLAGS) fbc\n", b"math.h: libmath.b fbc\n"),
        (b"\trm -f ./fbc\n", b""),
        (b"core math.h bc sbc\n", b"core math.h bc sbc fbc\n"),
    ):
        if bc.data.count(old) != 1:
            raise ValueError("Unexpected MINIX 2.0.4 bc build rules")
        bc.data = bc.data.replace(old, new)
