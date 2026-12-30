"""Run an i86 guest command on a new SASI copy. Never overwrite an existing disk."""
import argparse
from pathlib import Path
import subprocess
import tempfile
from disk import ROOT, symbols

if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("command", nargs="?", default=None)
    parser.add_argument("--variant", choices=("sasi","memopt","net","host"), default="sasi")
    parser.add_argument("--disk", type=Path)
    parser.add_argument("--timeout", type=int, default=1800)
    parser.add_argument("--install", action="store_true", help="rebuild and validate the guest kernel")
    args = parser.parse_args()
    base = ROOT/"build"/args.variant
    if not args.disk:
        args.disk = base/"minix.hdi"
    if args.install and args.command:
        parser.error("--install takes no shell command")
    if args.install:
        args.command = "cd /usr/src && make installkernel"
    elif not args.command:
        args.command = "uname -a && cc hello.c -o hello && ./hello"
    out = Path(tempfile.mkdtemp(dir=ROOT/"build",prefix="guest-"))
    print(out, flush=True)
    subprocess.run([ROOT/"build/machine", args.disk, out/"guest.hdi", args.command,
                    "--m5", symbols(args.variant)["_va_put"]], check=True, timeout=args.timeout)

    if args.install:
        from check import check
        check(out/"guest.hdi", args.variant, True)
        (out/"guest.hdi").replace(base/"self.hdi")
