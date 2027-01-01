"""Create a standalone i86 PC-88VA boot and root disk."""
import sys
import gzip
import os
from pathlib import Path

from media import BASE, build
from i86_disk import readfs, unpack
from verify_source import check_media

OUT = BASE/"build/va"
CROSS = OUT/"cross"
CMDS = """getty login ls mkfs mkdir rm rmdir cp mv ln grep uname df tty
          wc sleep update stty date dd whoami id time cat head tail sed
          chmod chown od ed sort kill more basename pwd cmp crc sync touch
          shutdown printenv""".split()
DEVICES = "console fd0 fd1 kmem log mem null ram tty".split()


def filesystem(cross=CROSS, *, sasi=False):
    repo = Path(os.environ.get("MINIX_DIR", BASE.parent.parent/"minix")).resolve()
    check_media(repo)
    src = repo/"1.7.5/MINIX/I86"
    root, usr = (readfs(gzip.decompress((src/name).read_bytes()))
                 for name in ("ROOT.gz", "USR.gz"))
    unpack(usr, src/"USR.TAZ")
    for path in list(root):
        if (path.startswith("dev/") and path[4:] not in DEVICES and not (sasi and path == "dev/hd0") or
                path in ("boot", "minix", "minix/1.7.5", "etc/issue", ".rhosts",
                         "bin/readclock", "bin/loadkeys", "bin/M", "bin/U")):
            del root[path]
    root["etc/hostname.file"].data = b"pc88va\n"
    root["etc/fstab"].data = b"root=/dev/fd0\nusr=/dev/fd0\n"
    root["etc/ttytab"].data = b"console minix getty\n"
    term = root["etc/termcap"]
    if not (cross/"root/usr/src/kernel/direct.c").is_file():
        term.data = term.data.replace(b":co#80:li#25:", b":co#80:li#20:", 1)
    root["etc/rc"].data = (BASE/"pc88va/rc").read_bytes()
    root["etc/profile"].data = b"TZ=JST-9\nexport TZ\n"
    root["etc/mtab"].data = b"/dev/fd0 / 1 rw\n"
    root["etc/motd"].data = b"MINIX 1.7.5 for PC-88VA / i86\n"
    root[".profile"].data = b"umask 022\nPATH=/bin:/usr/bin\nexport PATH\nstty erase '^H' intr '^C'\n"
    if sasi:
        for archive in ("SYS.TAZ", "CMD.TAZ"):
            unpack(usr, src.parent/archive)
        for path, node in usr.items():
            if path:
                root["usr/"+path] = node
    else:
        for path in ["bin", "lib", "lib/pwdauth", "tmp", "adm", "adm/wtmp", "adm/lastlog", "etc"]:
            root["usr/"+path] = usr[path]
        for cmd in CMDS:
            if "bin/"+cmd not in root:
                root["usr/bin/"+cmd] = usr["bin/"+cmd]
    # ps embeds kernel structure sizes and task numbers.
    ps = usr["bin/ps"]
    ps.data = (cross/"root/usr/src/tools/ps").read_bytes()
    root["usr/bin/ps"] = ps
    return root


if __name__ == "__main__":
    if sys.argv[1:] in (["--graphics"], ["--alias"]):
        OUT = BASE/("build/va-"+sys.argv[1][2:])
        CROSS = OUT/"cross"
    elif sys.argv[1:] == ["--tsp-direct"]:
        OUT = BASE/"build/va-direct"
        CROSS = OUT/"cross"
    elif sys.argv[1:] == ["--tsp-probe"]:
        OUT = BASE/"build/va-probe"
        CROSS = OUT/"cross"
    elif sys.argv[1:]:
        raise SystemExit("Usage: system.py [--tsp-probe|--tsp-direct|--graphics|--alias]")
    build((CROSS/"image").read_bytes(), OUT/"minix", filesystem(CROSS))
