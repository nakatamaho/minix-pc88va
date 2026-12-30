"""Run a private pair of VAEG guests on a fresh, local serial link."""
import os
from pathlib import Path
import shutil
import subprocess
import tempfile
from ipl import ROOT

VAEG = ROOT/"build/vaeg-net/build/linux-ci-gcc/sdl2/vaeg"


def prepare():
    out = Path(tempfile.mkdtemp(prefix="link-", dir=ROOT/"build"))
    print(out, flush=True)
    for side in (1, 2):
        (out/f"tx{side}").touch()
        (out/str(side)).mkdir()
    return out


def disk(side):
    return ROOT/"build/net"/("minix.hdi" if side == 1 else "peer.hdi")


def start(out, side, script=None):
    host = out/str(side)
    roms = Path(os.environ["VAEG_ROMS"]).resolve()
    if not roms.is_dir():
        raise ValueError("Missing VAEG_ROMS directory")
    shutil.copyfile(disk(side), host/"disk.hdi")
    (host/"vaeg.ini").write_text(
        "[NekoProjectII]\nMain_RAM=640\nMain_RAM_Auto=true\n"
        "Boot_FixedDisk=true\ncalendar=false\n")
    model = "va" if side == 1 else "va2"
    args = [VAEG, "--model", model, "--roms", roms, "--cfg", "vaeg.ini",
            "--bkupmem", "memory.dat", "--sasi1", "disk.hdi", "--sasi2", "none",
            "--fdd1", "none", "--fdd2", "none", "--serial-in", out/f"tx{3-side}",
            "--serial-out", out/f"tx{side}"]
    env = dict(os.environ, VAEG_SERIAL_FOLLOW="1")
    if script:
        env.update(SDL_AUDIODRIVER="dummy", SDL_VIDEODRIVER="dummy")
        (host/"test.debug").write_text(script)
        args += ["--nowait", "--debug-script", "test.debug", "--debug-output-dir",
                 ".", "--frameskip", "full"]
    print(model, f"10.0.0.{side}", host, flush=True)
    with (host/"run.log").open("wb") as log:
        return subprocess.Popen(args, cwd=host, env=env, stdout=log, stderr=subprocess.STDOUT)


if __name__ == "__main__":
    if not os.getenv("VAEG_ROMS"):
        raise SystemExit("Set VAEG_ROMS to your local ROM directory")
    out = prepare()
    guests = []
    try:
        for side in (1, 2):
            guests.append(start(out, side))
        for guest in guests:
            if guest.wait():
                raise SystemExit("VAEG failed. See run.log for each guest")
    finally:
        for guest in guests:
            if guest.poll() is None:
                guest.terminate()
                guest.wait()
