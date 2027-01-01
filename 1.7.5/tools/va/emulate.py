"""Cold boot a disposable copy under VAEG's headless debug harness."""
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

BASE = Path(__file__).resolve().parents[2]


def run(model, disk, script, label=None, timeout=600, second=None, *, main_ram=640, share=None):
    vaeg = shutil.which(os.environ.get("VAEG") or "vaeg")
    roms = os.environ.get("VAEG_ROMS")
    if not vaeg or not roms or not Path(roms).is_dir():
        raise SystemExit("Set VAEG and VAEG_ROMS to the emulator and local ROM directory")
    parent = BASE/"build/va"
    parent.mkdir(parents=True,exist_ok=True)
    out = Path(tempfile.mkdtemp(prefix=f"{label or 'test'}-{model}-", dir=parent))
    print(out,flush=True)
    args = [str(Path(vaeg).resolve()), "--model",model,"--roms",str(Path(roms).resolve()),
            "--nowait","--debug-script","test.debug","--debug-output-dir","."]
    if disk.suffix == ".hdi":
        shutil.copyfile(disk, out/"disk.hdi")
        (out/"vaeg.ini").write_text(f"[NekoProjectII]\nMain_RAM={main_ram}\nMain_RAM_Auto=true\n"
                                    "Boot_FixedDisk=true\ncalendar=false\n")
        args.extend(["--cfg","vaeg.ini","--bkupmem","memory.dat","--frameskip","full",
                     "--sasi1","disk.hdi","--sasi2","none","--fdd1","none"])
        if not second:
            args.extend(["--fdd2","none"])
    else:
        shutil.copyfile(disk, out/"disk.d88")
        args.extend(["--no-cfg","--no-bkupmem","--fdd1","disk.d88"])
    if share is not None:
        args.extend(["--hostdrv-dir", str(share.resolve())])
    if second:
        shutil.copyfile(second, out/"second.d88")
        args.extend(["--fdd2","second.d88"])
    (out/"test.debug").write_text(script)
    env = dict(os.environ, SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy")
    with (out/"run.log").open("wb") as log:
        result = subprocess.run(args, cwd=out, env=env, stdout=log,
                                stderr=subprocess.STDOUT, timeout=timeout)
    events = out/"events.tsv"
    if result.returncode or not events.is_file() or not any(
            line.startswith("exit\t") for line in events.read_text().splitlines()):
        raise RuntimeError(f"Check {out}/run.log and events.tsv")
    return out


def registers(path):
    rows = (path.with_suffix(".registers.tsv")).read_text().splitlines()
    return {key:int(x,16) for key,x in (line.split("\t") for line in rows)
            if key in "ax bx cx dx si di bp sp cs ds es ss ip flags".split()}


def screen(path):
    """Read the current 8-pixel ASCII text plane of a VAEG TVRAM capture."""
    data = path.with_suffix(".tvram.bin").read_bytes()
    pos = 16 + struct.unpack_from("<I",data,12)[0]
    table, _, height, _, _, _, size = struct.unpack_from("<7I",data,pos)
    mem = memoryview(data)[pos+28:]
    if len(mem) != size or not height:
        raise ValueError("invalid TVRAM capture")
    first, h, w = struct.unpack_from("<H2xHH",mem,table+16)
    columns, rows = (w & 1023)//8, (h & 510)//height
    return "\n".join("".join(chr(ch) if 32 <= ch < 127 else " "
                           for ch in mem[start:start+2*columns:2]).rstrip()
                     for start in range(first,first+rows*columns*2,columns*2))
