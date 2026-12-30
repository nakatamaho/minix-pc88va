"""Package the real-mode kernel and root file system for PC-88VA."""
import argparse
import json
import struct
from ipl import ROOT, KCS, Node, build
from layout import layout


def symbols(variant):
    image = (ROOT/"build"/variant/"root/usr/src/kernel/kernel").read_bytes()
    size, = struct.unpack_from("<I", image, 28)
    if size == 0 or size > len(image) or size % 16:
        raise ValueError("Missing kernel symbols")
    return {name.rstrip(b"\0").decode("ascii"): f"{KCS:04x}:{addr:04x}"
            for name, addr, kind in struct.iter_unpack("<8sIB3x", image[-size:])
            if kind & 7 == 2}


def package(variant, files, name="minix"):
    root = ROOT/"build"/variant
    payload, processes = layout((root/"image").read_bytes())
    boot = build(root/name, payload, processes["kernel"]["ds"], files, variant!="fd")
    info = dict(boot=boot, processes=processes)
    (root/(name+".json")).write_text(json.dumps(info, indent=2)+"\n")
    print(info)


if __name__ == "__main__":
    import rootfs
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("variant",choices=["fd","sasi","memopt","net","host"])
    args = parser.parse_args()
    files = rootfs.filesystem(sasi=args.variant!="fd", variant=args.variant)
    if args.variant != "fd":
        import world
        world.install(files)
        files["usr/src/vainstall.c"] = Node(0o100644,0,0,1070000000,
                                             (ROOT/"pc88va/vainstall.c").read_bytes())
    if args.variant == "host":
        import host
        host.install(files)
        files["dev/host"] = Node(0o60600, 0, 0, 1070000000, dev=0x0f00)
        files["host"] = Node(0o40555, 0, 0, 1070000000)
    if args.variant == "net":
        import network
        network.configure(files, 2)
        package("net", files.copy(), "peer")
        network.configure(files, 1)
    package(args.variant, files)
