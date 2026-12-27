"""Create a fresh MINIX V1 2HD for PC-88VA drive 2."""
import argparse
from pathlib import Path

from media import Node, SECTORS, d88, writefs


def data_disk(read_only=False):
    files = {"": Node(0o40755, 0, 0, 840000000)}
    if read_only:
        files["hello"] = Node(0o100444, 0, 0, 840000000, b"PC88VA drive two\n")
    raw, _ = writefs(files, SECTORS, 256)
    data = d88(raw)
    if read_only:
        data[0x1a] = 0x10  # D88 write-protect flag
    return data


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("output", type=Path)
    args = parser.parse_args()
    try:
        with args.output.open("xb") as f:
            f.write(data_disk())
    except FileExistsError:
        parser.error(f"Refusing to overwrite {args.output}")
