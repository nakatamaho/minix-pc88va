"""Optional offline input for the 1.7.5 host build."""
import hashlib
import os
from pathlib import Path

from media import HDI_HEADER
from i86_disk import readfs


def seed():
    image = Path(os.environ["VA175_SEED"]).read_bytes()
    if hashlib.sha256(image).hexdigest() != "558e845aaa80f08e2489b07850258bc5953dccbb46cfb5b0bd6d22944330e13a":
        raise ValueError("Expected the pristine MINIX 1.7.5 SASI image")
    return readfs(image[HDI_HEADER:])


if __name__ == "__main__":
    import sys
    from sysroot import TOOLS
    root = Path(sys.argv[1])
    files = seed()
    for name in TOOLS:
        target = root / "usr" / name
        target.parent.mkdir(parents=True, exist_ok=True)
        item = files["usr/" + name]
        target.write_bytes(item.data)
        target.chmod(item.mode & 0o777)
    (root / "tmp").mkdir(exist_ok=True)
