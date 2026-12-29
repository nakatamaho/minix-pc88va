"""Assemble a single-volume MINIX 2.0.4 PC-88VA root."""
import os
from pathlib import Path

from ipl import ROOT, Node
from i86_disk import readfs, unpack


def filesystem(sasi=True, variant=None):
    dist = Path(os.environ.get("MINIX204_DIR", ROOT/"build/dist"))
    root, usr = (readfs((dist/"i86"/name).read_bytes()) for name in ("ROOT.MNX", "USR.MNX"))
    unpack(usr, dist/"i86/USR.TAZ")
    stage = ROOT/"build"/(variant or ("sasi" if sasi else "fd"))/"root/usr"
    devices = "console fd0 fd1 kmem log mem null ram tty".split()
    if sasi:
        devices.append("c0d0")
    for path in list(root):
        if ((path.startswith("dev/") and path[4:] not in devices) or
            path in ("boot", "minix", "minix/2.0.4", "etc/issue", "bin/readclock",
                     "bin/loadkeys", "bin/M", "bin/U")):
            del root[path]
    dev = "/dev/c0d0" if sasi else "/dev/fd0"
    root["etc/hostname.file"].data = b"pc88va\n"
    root["etc/fstab"].data = f"root={dev}\nusr={dev}\n".encode()
    root["etc/ttytab"].data = b"console minix getty\n"
    term = root["etc/termcap"]
    term.data = term.data.replace(b":co#80:li#25:", b":co#80:li#20:", 1)
    root["etc/rc"].data = (ROOT/"pc88va/rc").read_bytes()
    root["etc/profile"].data = b"TZ=JST-9\nexport TZ\n"
    root["etc/mtab"].data = f"{dev} / 1 rw\n".encode()
    root["etc/motd"].data = b"MINIX 2.0.4 for PC-88VA / i86\n"
    root[".profile"].data = b"umask 022\nPATH=/bin:/usr/bin\nexport PATH\nstty erase '^H' intr '^C'\n"
    if sasi:
        root["dev/hd0"] = root["dev/c0d0"]
        for name in ("SYS.TAZ", "CMD.TAZ"):
            unpack(usr, dist/"src"/name)
        # Include the patched build inputs without importing host build products.
        for directory in ("include", "src/kernel", "src/fs", "src/mm", "src/tools"):
            for source in sorted((stage/directory).rglob("*")):
                path = source.relative_to(stage).as_posix()
                if source.name == "Makefile" or source.suffix in (".c", ".h", ".s"):
                    if path not in usr:
                        usr[path] = Node(0o100644, 2, 0, 1070000000)
                    usr[path].data = source.read_bytes()
        root.update(("usr/"+p, n) for p, n in usr.items() if p)
        # Start later than all source timestamps, even without a hardware clock.
        epoch = max(n.time for n in root.values()) + 1
        root["etc/vatime"] = Node(0o100644, 0, 0, epoch, f"{epoch}\n".encode())
        root["hello.c"] = Node(0o100644, 0, 0, 1070000000,
            b'#include <stdio.h>\nint main(void) { puts("Hello, PC-88VA!"); return 0; }\n')
    else:
        for p in "bin lib lib/pwdauth tmp adm adm/wtmp adm/lastlog etc".split():
            root["usr/"+p] = usr[p]
        for cmd in """getty login ls mkfs mkdir rm rmdir cp mv ln grep uname df tty
                      wc sleep update stty dd whoami id time head tail sed chmod chown
                      od ed sort kill more basename cmp crc touch shutdown""".split():
            root["usr/bin/"+cmd] = usr["bin/"+cmd]
    # The process table layout depends on the kernel configuration.
    root["usr/bin/ps"] = usr["bin/ps"]
    root["usr/bin/ps"].data = (stage/"src/tools/ps").read_bytes()
    return root
