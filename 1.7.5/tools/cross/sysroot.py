"""Install the original compiler suite from the i86 distribution, without booting it."""
import gzip
import os
import stat
import sys
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from i86_disk import readfs, unpack
from verify_source import ROOT, check_media

TOOLS = {"bin/cc", "bin/install", "bin/installboot", "bin/aal", "bin/strip",
         "lib/ncpp", "lib/cpp", "lib/ncem", "lib/nopt", "lib/ncg", "lib/irrel",
         "lib/as", "lib/ld", "lib/cv", "lib/ncrtso.o", "lib/libc.a", "lib/libe.a",
         "lib/libd.a", "lib/end.a"}


def install(out):
    repo = Path(os.environ.get("MINIX_DIR", ROOT.parent.parent/"minix")).resolve()
    check_media(repo)
    src = repo/"1.7.5/MINIX/I86"
    usr = readfs(gzip.decompress((src/"USR.gz").read_bytes()))
    unpack(usr, src/"USR.TAZ")
    for name in sorted(TOOLS):
        item = usr[name]
        assert stat.S_ISREG(item.mode) and item.data
        target = out/"usr"/name
        target.parent.mkdir(parents=True, exist_ok=True)
        target.write_bytes(item.data)
        target.chmod(0o755 if item.mode & 0o111 else 0o644)
    (out/"tmp").mkdir(exist_ok=True)


if __name__ == "__main__":
    install(Path(sys.argv[1]))
