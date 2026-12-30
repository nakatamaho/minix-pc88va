"""Prepare a local test kit from the host disk and patched VAEG."""
import argparse
import json
import tarfile
from pathlib import Path
import zipfile
from disk import ROOT, symbols
import emulate


def package(platform):
    folder = ROOT / "build/host"
    vaeg = ROOT / "build/vaeg-host"
    common = (ROOT / "LICENSE", ROOT / "docs/host.md",
              ROOT / "pc88va/host/vaeg-remount.patch", vaeg / "LICENSES/legacy-vaeg.txt")
    if platform == "linux":
        target = folder / "minix204-host-linux.tar.gz"
        with tarfile.open(target, "w:gz") as archive:
            for source in (*common, ROOT / "run-pc88va.sh",
                           vaeg / "build/linux-ci-gcc/sdl2/vaeg"):
                archive.add(source, arcname=source.name)
            archive.add(folder / "minix.hdi", arcname="build/host/minix.hdi")
        print(target)
        return
    target = folder / "minix204-host-win.zip"
    names = symbols("host")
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
    package(parser.parse_args().platform)
