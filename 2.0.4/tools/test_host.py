"""Exercise VAEG HOSTDRV from a disposable MINIX disk and private export."""
import argparse
import hashlib
import json
import platform
import os
from pathlib import Path
import shutil
import subprocess
import tempfile


HERE = Path(__file__).resolve().parent
PACKAGED = (HERE / "host-symbols.json").is_file()
if PACKAGED:
    ROOT = HERE
else:
    from disk import ROOT
    from host import host_target
import emulate


DATA = bytes(range(256)) * 37 + b"END"


def run(model, write, remount, result=None, exact=False):
    if PACKAGED:
        sym = json.loads((ROOT / "host-symbols.json").read_text())
        image = ROOT / "minix.hdi"
        parent = ROOT
    else:
        _, sym = host_target(ROOT.name == "1.7.5")
        parent = ROOT / "build"
        image = parent / "host/minix.hdi"
    out = Path(tempfile.mkdtemp(prefix="host-", dir=parent))
    print(out, flush=True)
    share = out/"share"
    share.mkdir()
    source = "sub/abcdefghij.txt" if exact else "sub/input.bin"
    target = "New.File.12345" if exact and write else "out.bin"
    if exact:
        (share / "Makefile").write_bytes(b"HELLO_FROM_HOST\n")
        (share / ".profile").write_bytes(b"DOT_OK\n")
        (share / "foo.tar.gz").write_bytes(b"DOTS_OK\n")
        (share / "winchester.c").write_bytes(b"LONG_OK\n")
        (share / "sub").mkdir()
        (share / source).write_bytes(DATA)
        (share / "abcdefghij.txt").write_bytes(b"ORIGINAL\n")
        (share / "abcdefghij.txtX").write_bytes(b"TOO_LONG\n")
    else:
        (share/"HELLO.TXT").write_bytes(b"HELLO_FROM_HOST\n")
        (share/"SUB").mkdir()
        (share/"SUB/INPUT.BIN").write_bytes(DATA)
    shutil.copyfile(image, out / "disk.hdi")
    (out/"vaeg.ini").write_text("[NekoProjectII]\nMain_RAM=640\nMain_RAM_Auto=true\nBoot_FixedDisk=true\ncalendar=false\n")
    mount = "mount " + ("" if write else "-r ") + "/dev/host /host"
    action = (f"cp /tmp/in /host/{target} && cmp /tmp/in /host/{target} && echo WRITE_OK"
              if write else "echo BAD >/host/out.bin")
    repeat = f"""input-line {mount}
wait-frame 9800
input-line cmp /tmp/in /host/{source} && echo REMOUNT_OK
wait-frame 10600
input-line umount /dev/host && echo RELEASE_OK
wait-frame 11300
""" if remount else ""
    script = f"""debug-script 1
limit-frame 13000
counter panic {sym['_panic']}
wait-frame 2400
input-line root
wait-frame 3000
input-line {mount}
wait-frame 3550
input-line {"ls -a /host" if exact else "ls /host"}
wait-frame 4000
input-line {"cat /host/Makefile /host/.profile /host/foo.tar.gz /host/winchester.c" if exact else "cat /host/hello.txt"}
wait-frame 4500
wait-pc {sym['_hwint00']} 1
capture listing registers tvram screen
input-line cp /host/{source} /tmp/in && cmp /host/{source} /tmp/in && echo READ_OK
wait-frame 5700
input-line {action}
wait-frame 7000
input-line {("echo TAIL >>/host/" + target) if write else "ls /host"}
wait-frame 7500
input-line cd /host && umount /dev/host
wait-frame 8200
wait-pc {sym['_hwint00']} 1
capture busy registers tvram screen
input-line cd /
wait-frame 8550
input-line umount /dev/host && echo UNMOUNT_OK
wait-frame 9250
{repeat}input-line sync && halt
wait-pc {sym['_va_halt']} 1
capture end registers tvram screen
exit
"""
    if exact and write:
        script = script.replace("wait-frame 7000", "wait-frame 6550\ninput-line echo BAD >/host/abcdefghij.txtX\nwait-frame 7000")
    (out/"test.debug").write_bytes(script.encode("ascii"))
    exe = shutil.which(os.getenv("VAEG", str(ROOT / "vaeg.exe") if PACKAGED else "vaeg"))
    if not exe or not os.getenv("VAEG_ROMS"):
        raise SystemExit("Set VAEG and VAEG_ROMS")
    args = [str(Path(exe).resolve()),"--model",model,
            "--roms",str(Path(os.environ["VAEG_ROMS"]).resolve()),"--nowait","--frameskip","full",
            "--debug-script","test.debug","--debug-output-dir",".","--cfg","vaeg.ini",
            "--bkupmem","memory.dat","--sasi1","disk.hdi","--sasi2","none","--fdd1","none",
            "--fdd2","none","--hostdrv-dir",str(share)]
    if write:
        args.append("--hostdrv-write")
    if exact:
        args.append("--hostdrv-minix")
    if remount:
        args.append("--hostdrv-remount")
    if result is not None:
        result["emulator_sha256"] = hashlib.sha256(Path(args[0]).read_bytes()).hexdigest()
        result["disk_sha256"] = hashlib.sha256(image.read_bytes()).hexdigest()
        result["model"] = model
        result["write"] = write
    with (out/"run.log").open("wb") as log:
        subprocess.run(args,cwd=out,env=dict(os.environ,SDL_VIDEODRIVER="dummy",SDL_AUDIODRIVER="dummy"),
                       stdout=log,stderr=subprocess.STDOUT,check=True,timeout=1200)
    verify(out, write, remount, result, exact)
    print(model, "HOSTDRV OK")


def verify(out, write, remount, result=None, exact=False):
    share = out / "share"
    listing = emulate.screen(out/"listing")
    busy = emulate.screen(out/"busy")
    end = emulate.screen(out/"end")
    print(listing, busy, end, sep="\n",flush=True)
    events = (out / "events.tsv").read_text().splitlines()
    if result is not None:
        result.update(listing=listing, busy=busy, end=end, events=events)
    if "cannot open" in listing or "umount: Resource busy" not in busy:
        raise ValueError("Unexpected mount or busy unmount result")
    mode = "read-write" if write else "read-only"
    if f"/dev/host is {mode} mounted on /host" not in listing.splitlines():
        raise ValueError("Unexpected host mount mode")
    if not write:
        # The 1.7.5 shell does not print errno for redirection failures.
        if "MINIX 1.7.5 for PC-88VA" in listing:
            denied = "/host/out.bin: cannot create" in busy.splitlines()
        else:
            denied = "cannot create /host/out.bin: Read-only file system" in busy.splitlines()
        if not denied:
            raise ValueError("Expected the guest shell to reject output creation")
    counters = [line.split("\t")[2:] for line in events if line.startswith("counter\t")]
    if counters != [["panic", "0"]]:
        raise ValueError("Expected zero panics")
    if exact:
        entries = listing.partition("# ls -a /host")[2].partition("# cat ")[0].split()
        if "abcdefghij.txtX" in entries:
            raise ValueError("Overlong host entry was listed")
        for leaf in ("Makefile", ".profile", "foo.tar.gz", "winchester.c", "abcdefghij.txt"):
            if entries.count(leaf) != 1:
                raise ValueError("Missing exact directory entry " + leaf)
        for marker in ("DOT_OK", "DOTS_OK", "LONG_OK"):
            if marker not in listing.splitlines():
                raise ValueError("Missing " + marker)
        if (share / "abcdefghij.txt").read_bytes() != b"ORIGINAL\n" or (
                share / "abcdefghij.txtX").read_bytes() != b"TOO_LONG\n":
            raise ValueError("Overlong name modified a host file")
    if (not exact and "HELLO.TXT" not in listing) or "HELLO_FROM_HOST" not in listing.splitlines():
        raise ValueError("Host directory listing or read failed")
    if "READ_OK" not in busy.splitlines() or (write and "WRITE_OK" not in busy.splitlines()):
        raise ValueError("Guest comparison failed")
    markers = ["UNMOUNT_OK", "PC-88VA halted."]
    if remount:
        markers.extend(["REMOUNT_OK", "RELEASE_OK"])
    for marker in markers:
        if marker not in end.splitlines():
            raise ValueError("Missing "+marker)
    if (share / ("sub/abcdefghij.txt" if exact else "SUB/INPUT.BIN")).read_bytes() != DATA:
        raise ValueError("Input file changed")
    matches = [p for p in share.iterdir() if (p.name == "New.File.12345" if exact and write else p.name.lower() == "out.bin")]
    if (write and (len(matches) != 1 or matches[0].read_bytes() != DATA + b"TAIL\n")) or (not write and matches):
        raise ValueError("Host data mismatch")


    if result is not None:
        result["input_sha256"] = hashlib.sha256(DATA).hexdigest()
        result["output_sha256"] = hashlib.sha256(matches[0].read_bytes()).hexdigest() if write else None


def suite(exact=False):
    if not os.environ.get("VAEG_ROMS") or not Path(os.environ["VAEG_ROMS"]).is_dir():
        raise SystemExit("Set VAEG_ROMS to your local ROM directory")
    report = {"os": platform.system(), "version": platform.version(), "tests": []}
    with tempfile.NamedTemporaryFile(mode="w", prefix="host-results-", suffix=".json",
                                     dir=ROOT if PACKAGED else ROOT / "build",
                                     encoding="utf-8", delete=False) as log:
        print("Report", log.name, flush=True)
        for model, write in (("va", False), ("va2", True)):
            result = {"model": model, "write": write, "passed": False}
            report["tests"].append(result)
            try:
                run(model, write, True, result, exact)
                result["passed"] = True
            except (OSError, ValueError, subprocess.SubprocessError) as exc:
                result["failure"] = type(exc).__name__
                print(model, "failed", exc, flush=True)
            finally:
                log.seek(0)
                json.dump(report, log, indent=2)
                log.truncate()
                log.flush()
    if not all(case["passed"] for case in report["tests"]):
        raise SystemExit(1)


if __name__=="__main__":
    parser=argparse.ArgumentParser()
    parser.add_argument("model",choices=["va","va2","suite"])
    parser.add_argument("--write",action="store_true")
    parser.add_argument("--remount", action="store_true")
    if not PACKAGED:
        parser.add_argument("--minix175", action="store_true")
    parser.add_argument("--hostdrv-minix", action="store_true")
    opts=parser.parse_args()
    if not PACKAGED and opts.minix175:
        ROOT = ROOT.parent / "1.7.5"
    if opts.model == "suite":
        if opts.write or opts.remount:
            parser.error("suite selects write and remount settings automatically")
        suite(opts.hostdrv_minix)
    else:
        run(opts.model, opts.write, opts.remount, exact=opts.hostdrv_minix)
