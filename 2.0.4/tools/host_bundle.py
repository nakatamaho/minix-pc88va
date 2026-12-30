"""Prepare a local test kit from the host disk and patched VAEG."""
import argparse
import json
import tarfile
from pathlib import Path
import zipfile
from disk import ROOT
from host import host_target
import emulate


def package(platform, legacy=False):
    base, names = host_target(legacy)
    prefix = "minix175" if legacy else "minix204"
    folder = base / "build/host"
    vaeg = ROOT / "build/vaeg-host"
    common = (ROOT / "LICENSE", base / "docs/host.md",
              ROOT / "pc88va/host/vaeg-remount.patch", ROOT / "pc88va/host/vaeg-minix.patch",
              vaeg / "LICENSES/legacy-vaeg.txt")
    if platform == "linux":
        target = folder / f"{prefix}-host-linux.tar.gz"
        with tarfile.open(target, "w:gz") as archive:
            for source in (*common, base / "run-pc88va.sh",
                           vaeg / "build/linux-ci-gcc/sdl2/vaeg"):
                archive.add(source, arcname=source.name)
            archive.add(folder / "minix.hdi", arcname="build/host/minix.hdi")
        print(target)
        return
    target = folder / f"{prefix}-host-win.zip"
    pc = {name: names[name] for name in ("_panic", "_hwint00", "_va_halt")}
    exe = vaeg / "build/mingw-cross/sdl2/vaeg.exe"
    if not exe.is_file():
        raise SystemExit("Build the Windows emulator with tools/vaeg-host.sh windows")
    with zipfile.ZipFile(target, "w", zipfile.ZIP_DEFLATED) as z:
        for source in (*common, folder / "minix.hdi", ROOT / "tools/test_host.py",
                       Path(emulate.__file__), exe):
            z.write(source, source.name)
        z.writestr("host-symbols.json", json.dumps(pc))
        for launcher in ("run-host.cmd", "test-host.cmd"):
            z.writestr(launcher, (ROOT / launcher).read_text().replace("\n", "\r\n"))
    with zipfile.ZipFile(target) as z:
        if z.testzip() is not None:
            raise ValueError("ZIP verification failed")
    print(target)


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("platform", choices=("windows", "linux"), default="windows", nargs="?")
    parser.add_argument("--minix175", action="store_true")
    args = parser.parse_args()
    package(args.platform, args.minix175)
