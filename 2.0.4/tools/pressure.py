"""Run native MM pressure with a dedicated disk, independent of the boot image."""
import re
import shutil
import struct
import subprocess
import tempfile
from pathlib import Path
from disk import ROOT, Node, symbols
from i86_disk import readfs, writefs
from ipl import media

out = ROOT/"build/sasi"
with tempfile.TemporaryDirectory(dir=out/"root/usr/src") as tmp:
    shutil.copy(ROOT/"pc88va/pressure.c", tmp)
    shutil.copy(ROOT.parent/"1.7.5/pc88va/m5/segments.s", tmp)
    subprocess.run([out/"i86-run",out/"root","/usr/bin/cc","-i","-o","pressure",
                    "pressure.c","segments.s"],cwd=tmp,check=True)
    binary = bytearray((Path(tmp)/"pressure").read_bytes())
struct.pack_into("<I",binary,24,47*1024)
original = (out/"minix.hdi").read_bytes()[4096:]
files = readfs(original)
files["pressure"] = Node(0o100755,0,0,1070000000,binary)
# Keep both boot extents unchanged when reserializing.
raw, first = writefs(files,media.HDI_BLOCKS,6144)
raw[:1024] = original[:1024]
for path in ("boot.va","boot.next"):
    data = files[path].data
    if raw.index(data) != original.index(data):
        raise ValueError("Boot extent changed")
with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
    seed = Path(tmp)/"seed.hdi"
    seed.write_bytes(media.hdi(raw))
    test = subprocess.run([ROOT/"build/machine",seed,Path(tmp)/"out.hdi",
                    "/pressure && /pressure","--m5",symbols("sasi")["_va_put"]],
                    timeout=180, check=True, stdout=subprocess.PIPE, text=True)
    print(test.stdout)
    # The final nine live data/stack segments occupy 423 consecutive KiB.
    runs = test.stdout.split("High memory I/O passed")
    if len(runs) != 3:
        raise ValueError("Expected two successful I/O tests")
    for run in runs[:2]:
        segments = [int(x,16) for x in re.findall(r"^DS ([0-9a-fA-F]+)$",run,re.M)]
        if segments[-9:] != list(range(0xe000-9*47*64,0xe000,47*64)):
            raise ValueError("Process allocation did not cover A0000h through DFFFFh")
