"""Compare a Linux-built i86 image with the unmodified 1.7.5 media."""
import argparse
import gzip
import hashlib
import os
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from check_i86 import components
from i86_disk import USR, readfs
from verify_source import ROOT, REF, check_media


def compare(name, actual, expected):
    if actual == expected:
        return
    pos = next((i for i, (a, b) in enumerate(zip(actual, expected)) if a != b),
               min(len(actual), len(expected)))
    raise SystemExit(f"{name}: first mismatch at {pos:#x}, "
                     f"got {actual[pos:pos+8].hex()} ({len(actual)} bytes), "
                     f"expected {expected[pos:pos+8].hex()} ({len(expected)} bytes)")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--image", type=Path, default=ROOT/"build/cross/image")
    parser.add_argument("--native-disk", type=Path, help="also compare intermediate files on a stopped HDD")
    args = parser.parse_args()
    repo = Path(os.environ.get("MINIX_DIR", ROOT.parent.parent/"minix")).resolve()
    check_media(repo)
    floppy = gzip.decompress((repo/"1.7.5/MINIX/I86/ROOT.gz").read_bytes())
    original = readfs(floppy)["minix/1.7.5"].data
    digest = hashlib.sha256(original).hexdigest()
    if digest != (REF/"kernel.sha256").read_text().split()[0]:
        raise SystemExit("Unexpected kernel in ROOT.gz")
    image = args.image.read_bytes()
    compare("Linux vs I86/ROOT.gz", image, original)
    names = components(image)
    if names != ["kernel", "mm", "fs", "init"]:
        raise SystemExit(f"Unexpected i86 components: {names}")
    print(f"Linux = I86/ROOT.gz /minix/1.7.5 ({len(image)} bytes, SHA-256 {digest})")
    print("A_I8086:", *names)

    if args.native_disk:
        with args.native_disk.open("rb") as disk:
            disk.seek(USR*512)
            files = readfs(disk.read())
        src = args.image.parent/"root/usr/src"
        compare("Linux vs MINIX /usr/src/tools/image", image, files["src/tools/image"].data)
        for name in ["kernel/kernel", "mm/mm", "fs/fs", "tools/init", "tools/image"]:
            actual = (src/name).read_bytes()
            compare(name, actual, files["src/"+name].data)
            print(f"{name}: identical ({len(actual)} bytes)")
        for group in ["kernel", "mm", "fs"]:
            native = {k[4:] for k in files if k.startswith(f"src/{group}/") and k.endswith(".o")}
            cross = {str(p.relative_to(src)) for p in (src/group).glob("*.o")}
            if not native or native != cross:
                raise SystemExit(f"{group}: object set mismatch {sorted(native ^ cross)}")
            for key in sorted(native):
                compare(key, (src/key).read_bytes(), files["src/"+key].data)
            print(f"{group}: {len(native)} identical object files")


if __name__ == "__main__":
    main()
