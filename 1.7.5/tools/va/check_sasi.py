"""Validate the PC-88VA SASI disk and compare the native i86 build."""
import argparse
import json
from pathlib import Path
import re
import stat
import struct
import subprocess
import tempfile

from media import (BLOCK, HDI_BLOCKS, HDI_GEOMETRY, HDI_HEADER, KCS,
                   SLOT_BLOCKS, SLOT_MAGIC, layout)
from i86_disk import readfs
from sasi import CROSS, OUT, PORT

LIBS = "libc.a libd.a libe.a libfp.a end.a libcurses.a libedit.a liby.a".split()
PROGRAMS = "kernel/kernel mm/mm fs/fs tools/init tools/ps tools/image".split()


def metadata(out=OUT):
    return json.loads((out/"minix.json").read_text())


def check_disk(disk, *, active=False, pristine=False, out=OUT):
    data = disk.read_bytes()
    raw = data[HDI_HEADER:]
    if (len(raw) != HDI_BLOCKS*BLOCK or
            struct.unpack_from("<6I", data, 8) != (HDI_HEADER, len(raw), *HDI_GEOMETRY)):
        raise ValueError(f"{disk}: expected 615 x 8 x 33 x 256 HDI")
    if pristine and raw != (out/"minix.img").read_bytes():
        raise ValueError("HDI does not match the raw disk")
    # Check a separate raw file even when inspecting a persistent work disk.
    with tempfile.NamedTemporaryFile(dir=out) as tmp:
        tmp.write(raw)
        tmp.flush()
        subprocess.run(["fsck.minix", "-f", tmp.name], check=True)
    files = readfs(raw)
    ipl = (out/"minix.ipl").read_bytes()
    if (ipl != raw[:BLOCK] or ipl[510:512] != b"\x55\xaa" or
            ipl[-2:] != b"\x55\xaa" or b"rootdev=768\0" not in ipl):
        raise ValueError("Wrong SASI IPL")
    if files["dev/hd0"].dev != 0x300 or not stat.S_ISBLK(files["dev/hd0"].mode):
        raise ValueError("Expected /dev/hd0 (3,0)")
    info = metadata(out)
    boot = info["boot"]
    payload, procs = layout((out/"cross/image").read_bytes())
    start = boot["FIRST"]*BLOCK
    if (boot.get("SASI") != 1 or boot["KCS"] != KCS or boot["KDS"] != procs["kernel"]["ds"]
            or info["processes"] != procs or boot["BLOCKS"]*BLOCK != len(payload)
            or raw[start:start+len(payload)] != payload or files["boot.va"].data != payload
            or sum(v for v, in struct.iter_unpack("<H",payload)) & 65535 != boot["CHECKSUM"]):
        raise ValueError("Unexpected base kernel payload or IPL parameters")
    slot = files["boot.next"].data
    pos = boot["SLOT"]*BLOCK
    if (len(slot) != (1+SLOT_BLOCKS)*BLOCK or raw[pos:pos+len(slot)] != slot
            or not slot.startswith(SLOT_MAGIC)):
        raise ValueError("Boot slot missing or relocated")
    header = struct.unpack_from("<9H",slot)
    if active:
        if (sum(header) & 65535 or header[4:8] != (0x88ab, boot["KDS"], boot["BLOCKS"],
                                                  boot["CHECKSUM"])
                or slot[BLOCK:BLOCK+len(payload)] != payload):
            raise ValueError("Native boot slot differs from cross-built kernel")
    elif header[4] or (pristine and any(slot[len(SLOT_MAGIC):])):
        raise ValueError("Expected inactive boot slot")
    return files


def i86(files, path):
    node = files[path]
    if (not stat.S_ISREG(node.mode) or not node.mode & 0o111 or len(node.data) < 32
            or node.data[:2] != b"\x01\x03" or node.data[3] != 4):
        raise ValueError(f"Not an i86 executable: {path}")


def commands(files):
    """Read all leaf 'all' targets from the distributed i86 commands tree."""
    root = "usr/src/commands/"
    master = files[root+"Makefile"].data.decode("ascii").replace("`arch`","i86")
    for d in re.findall(r"^\s*cd (\S+) &&", master, re.M):
        prefix = root+d+"/"
        text = files[prefix+"Makefile"].data.decode("latin1").replace("\\\n"," ")
        rule = re.search(r"^all[ \t]*:([^\n#]*)",text,re.M)
        if not rule:
            raise ValueError(f"No all target in {prefix}Makefile")

        def expand(match):
            value = re.search(r"^"+match[1]+r"[ \t]*=([^\n#]*)",text,re.M)
            if not value:
                raise ValueError(f"Missing {match[1]} in {prefix}Makefile")
            return value[1]

        for name in re.sub(r"\$\((\w+)\)", expand, rule[1]).split():
            if name != "bin":
                yield prefix+name


def check_seed():
    files = check_disk(OUT/"minix.hdi", pristine=True)
    for path in ("bin/sh", "usr/bin/cc", "usr/bin/make", "usr/bin/makefull", "usr/bin/aal",
                 "usr/bin/installboot", "usr/lib/ncem", "usr/lib/nopt", "usr/lib/ncg",
                 "usr/lib/as", "usr/lib/ld", "usr/bin/ps"):
        i86(files,path)
    for path in ("usr/include/minix/config.h", "usr/src/kernel/wini.c", "usr/src/kernel/va.s",
                 "usr/src/fs/Makefile", "usr/src/mm/Makefile", "usr/src/tools/Makefile"):
        if files[path].data != (CROSS/"root"/path).read_bytes():
            raise ValueError(f"Staged sources differ: {path}")
    if not files["usr/src/Makefile"].data.endswith((PORT/"targets.mk").read_bytes()):
        raise ValueError("Missing VA build targets")
    outputs = list(commands(files)) + ["usr/src/"+path for path in PROGRAMS]
    if any(path in files for path in outputs) or any(
            p.startswith("usr/src/") and p.endswith((".o",".a")) for p in files):
        raise ValueError("Build output already present in the initial system")
    print("minix.hdi: 40 MB SASI, V1, IPL, i86 compiler, make and sources OK",flush=True)
    return files


def archive(data):
    """Compare ordered ACK members (including the index), ignoring metadata."""
    if data[:2] != b",\xff":
        raise ValueError("Bad ACK archive magic")
    pos = 2
    while pos < len(data):
        name, high, low = struct.unpack_from("<14s8xHH", data, pos)
        pos += 26
        size = (high << 16) | low
        if pos + size > len(data):
            raise ValueError(f"Truncated ACK member {name!r}")
        yield name.rstrip(b"\0"), data[pos:pos+size]
        pos += size + (size & 1)


def check_build(disk, *, m5=False):
    files = check_disk(disk, active=True)
    for lib in LIBS:
        if list(archive(files["usr/lib/"+lib].data)) != list(archive(files["usr/src/lib/"+lib].data)):
            raise ValueError(f"Native and distributed {lib} members differ")
    if files["usr/lib/ncrtso.o"].data != files["usr/src/lib/ncrtso.o"].data:
        raise ValueError("Native ncrtso.o differs")
    products = list(commands(files))
    count = sum(not path.endswith(".dat") for path in products)
    if count != 226 or len(products) != 230:
        raise ValueError(f"Unexpected commands tree: {count} commands, {len(products)} files")
    for path in products:
        if path.endswith(".dat"):
            if not files[path].data:
                raise ValueError(f"Empty adventure data: {path}")
        else:
            i86(files,path)
    for name in ("bootblock", "boot", "masterboot", "extboot", "installboot", "edparams"):
        i86(files,"usr/src/boot/"+name)
    maps = [p for p in files if p.startswith("usr/src/kernel/keymaps/") and p.endswith(".map")]
    if len(maps) != 10 or any(files[p].data != files["usr/lib/keymaps/"+Path(p).name].data
                              for p in maps):
        raise ValueError("Native keymaps differ")
    i86(files,"usr/src/vainstall")
    src = CROSS/"root/usr/src"
    objects = [p.relative_to(src).as_posix() for d in ("kernel","mm","fs")
               for p in (src/d).glob("*.o")]
    direct = {"kernel/direct.o", "kernel/m5.o"}
    expected = 71 if m5 else 69
    if len(objects) != expected or direct.intersection(objects) != (direct if m5 else set()):
        raise ValueError(f"Expected {expected} i86 kernel, MM and FS objects (m5={m5}), found {len(objects)}")
    for path in objects + PROGRAMS:
        if files["usr/src/"+path].data != (src/path).read_bytes():
            raise ValueError(f"Native and cross builds differ: {path}")
    print(f"{disk.name}: {len(LIBS)} archives, ncrtso.o, {count} commands, 10 maps, boot tools, ps, "
          f"{len(objects)} objects, kernel/mm/fs/init, tools/image and active slot OK",flush=True)
    return files


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--built", type=Path, help="also check a completed self-build")
    args = parser.parse_args()
    check_seed()
    if args.built:
        check_build(args.built)
