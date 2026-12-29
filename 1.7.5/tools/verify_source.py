"""Verify the original MINIX archives, or materialize a clean source tree."""
import argparse
import hashlib
import io
import os
from pathlib import Path
import subprocess
import tarfile

ROOT = Path(__file__).resolve().parents[1]
REF = ROOT / "reference"


def check_media(repo):
    pin = (REF / "upstream.commit").read_text().strip()
    for line in (REF / "media.sha256").read_text().splitlines():
        digest, name = line.split()
        path = "1.7.5/MINIX/" + name
        data = (repo / path).read_bytes()
        if hashlib.sha256(data).hexdigest() != digest:
            raise SystemExit(f"SHA-256 mismatch: {path}")
        if (repo / ".git").exists():
            original = subprocess.check_output(["git", "-C", repo, "show", f"{pin}:{path}"])
            if original != data:
                raise SystemExit(f"Different from {pin}: {path}")
    print("Verified five distribution files")


def entries(media):
    for name in ("SYS.TAZ", "CMD.TAZ"):
        data = subprocess.check_output(["gzip", "-dc", media / name])
        with tarfile.open(fileobj=io.BytesIO(data)) as archive:
            for item in archive:
                if item.isdir() or item.name == "/tmp/LAST":
                    continue
                path = Path(item.name)
                if (not item.isfile() or ".." in path.parts or
                        path.parts[0] not in ("src", "include", "man")):
                    raise ValueError(item.name)
                yield path, archive.extractfile(item).read(), bool(item.mode & 0o111)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--extract", type=Path, help="write to a new directory")
    parser.add_argument("--media-only", action="store_true")
    args = parser.parse_args()
    repo = Path(os.environ.get("MINIX_DIR", ROOT.parent.parent / "minix")).resolve()
    check_media(repo)
    if args.media_only:
        return
    tree = args.extract or ROOT
    if args.extract:
        tree.mkdir()
    seen = set()
    for path, data, executable in entries(repo / "1.7.5/MINIX"):
        if path in seen:
            raise ValueError(f"Duplicate entry: {path}")
        seen.add(path)
        target = tree / path
        if args.extract:
            target.parent.mkdir(parents=True, exist_ok=True)
            target.write_bytes(data)
            target.chmod(0o755 if executable else 0o644)
        if (target.is_symlink() or not target.is_file() or target.read_bytes() != data
                or bool(target.stat().st_mode & 0o111) != executable):
            raise SystemExit(f"Source mismatch: {path}")
    actual = {p.relative_to(tree) for base in ("include", "src", "man")
              for p in (tree / base).rglob("*") if p.is_file() or p.is_symlink()}
    if actual != seen:
        raise SystemExit(f"Unexpected paths: {sorted(actual ^ seen)[:10]}")
    print(f"Verified {len(seen)} original files and executable flags")


if __name__ == "__main__":
    main()
