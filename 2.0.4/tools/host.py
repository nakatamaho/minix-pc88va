"""Build the guest mount utility for the non-block HOSTDRV device."""
import subprocess
from ipl import ROOT


def install(files):
    source = files["usr/src/commands/simple/mount.c"]
    probe = b'fsversion(argv[1], "mount")'
    if source.data.count(probe) != 1:
        raise ValueError("Unexpected mount source")
    source.data = source.data.replace(probe, b'!strcmp(argv[1], "/dev/host") ? 0 : ' + probe)
    cross = ROOT / "build/host"
    tmp = cross / "root/tmp"
    (tmp / "mount.c").write_bytes(source.data)
    subprocess.run([cross / "i86-run", cross / "root", "/usr/bin/cc",
                    "-i", "-D_MINIX", "-D_POSIX_SOURCE", "-o", "mount", "mount.c"],
                   cwd=tmp, check=True)
    files["bin/mount"].data = files["usr/bin/mount"].data = (tmp / "mount").read_bytes()
