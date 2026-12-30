"""Build the guest mount utility for the non-block HOSTDRV device."""
import subprocess


def install(files, cross=None):
    source = files["usr/src/commands/simple/mount.c"]
    probe = b'fsversion(argv[1], "mount")'
    if source.data.count(probe) != 1:
        raise ValueError("Unexpected mount source")
    source.data = source.data.replace(probe, b'!strcmp(argv[1], "/dev/host") ? 0 : ' + probe)
    if cross is None:
        from ipl import ROOT
        cross = ROOT / "build/host"
    else:
        # 1.7.5 originally accepts only a trailing -r. Keep both spellings.
        marker = b"  if (argc == 1)"
        if source.data.count(marker) != 1:
            raise ValueError("Unexpected 1.7.5 mount source")
        source.data = source.data.replace(marker, b"""  if (argc == 4 && !strcmp(argv[1], "-r")) {
        argv[1] = argv[2];
        argv[2] = argv[3];
        argv[3] = "-r";
  }
""" + marker)
    tmp = cross / "root/tmp"
    (tmp / "mount.c").write_bytes(source.data)
    subprocess.run([cross / "i86-run", cross / "root", "/usr/bin/cc",
                    "-i", "-D_MINIX", "-D_POSIX_SOURCE", "-o", "mount", "mount.c"],
                   cwd=tmp, check=True)
    files["bin/mount"].data = files["usr/bin/mount"].data = (tmp / "mount").read_bytes()

def host_target(legacy):
    """Return the image root and the correct linked-kernel symbol reader."""
    from disk import ROOT, symbols
    if legacy:
        from test_system import symbols as legacy_symbols
        base = ROOT.parent / "1.7.5"
        return base, legacy_symbols(base / "build/host")
    return ROOT, symbols("host")
