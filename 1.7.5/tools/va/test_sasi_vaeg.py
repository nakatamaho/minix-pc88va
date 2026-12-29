"""Run the i86 SASI system on disposable disks under VA/VA2 firmware."""
import argparse
from pathlib import Path
import tempfile

from check_media import check_disk as check_floppy
from check_sasi import OUT, check_build, check_disk, check_seed, i86
from data_disk import data_disk
from emulate import run
from test_sasi import OK
from test_system import expect, symbols


def smoke(model, disk, active):
    sym = symbols(OUT)
    source = "guest" if active else "base"
    command = "cd /usr/src && make kernel" if active else "ps"
    script = f"""debug-script 1
limit-frame 10000
counter timer {sym['_hwint00']}
counter keyboard {sym['_hwint01']}
counter sasi {sym['_hwint09']}
counter fdc {sym['_hwint11']}
wait-frame 1200
capture-tvram login
input-line root
wait-frame 1850
input-line uname -a
wait-frame 2210
wait-pc {sym['_hwint00']} 1
capture shell registers tvram screen
input-line df
wait-frame 2640
capture-tvram df
input-line cc hello.c -o hello && ./hello
wait-frame 4350
wait-pc {sym['_hwint00']} 1
capture hello registers tvram screen
input-line mount /dev/fd1 /mnt
wait-frame 4850
capture-tvram mount
input-line cp /hello /mnt/hello && sync && umount /dev/fd1
wait-frame 5980
capture-tvram umount
input-line {command}
wait-frame 8270
wait-pc {sym['_hwint00']} 1
capture check registers tvram screen
input-line halt
wait-pc {sym['_va_halt']} 1
capture halt registers tvram screen
exit
"""
    with tempfile.TemporaryDirectory(dir=OUT) as temp:
        floppy = Path(temp)/"data.d88"
        floppy.write_bytes(data_disk())
        out = run(model, disk, script, "sasi-"+source, timeout=1800, second=floppy)
    expect(out, "login", f"SASI {source} kernel", "Executing in real mode", "pc88va login:")
    expect(out, "shell", "MINIX 1.7.5 for PC-88VA / i86 / SASI", "Minix pc88va 1.7 5 i86")
    expect(out, "df", "/dev/hd0", "40590")
    expect(out, "hello", "\nHELLO VA I86\n")
    expect(out, "mount", "/dev/fd1 is read-write mounted on /mnt")
    expect(out, "umount", "/dev/fd1 unmounted from /mnt")
    expect(out, "check", "KERNEL_OK" if active else "PID")
    expect(out, "halt", "PC-88VA halted.")
    files = check_disk(out/"disk.hdi", active=active)
    i86(files,"hello")
    if check_floppy(out/"second.d88")["hello"].data != files["hello"].data:
        raise ValueError("Copy from /dev/hd0 to /dev/fd1 differs")
    counts = {}
    for line in (out/"events.tsv").read_text().splitlines():
        event, _, name, n = line.split("\t")
        if event == "counter":
            counts[name] = int(n)
    for name, minimum in (("timer",1000), ("keyboard",20), ("sasi",100), ("fdc",5)):
        if counts.get(name,0) < minimum:
            raise ValueError(f"Missing interrupts: {counts}")
    print(model, source, "boot, i86 cc, SASI, FDC and halt OK", counts, flush=True)


def full(model):
    # This takes hours. Record the transcript inside the guest. Stop only
    # when the actual PC-88VA kernel reaches its final halt routine.
    script = f"""debug-script 1
limit-frame 9000000
wait-frame 1200
capture-tvram login
input-line root
wait-frame 1850
capture-tvram shell
input-line cd /usr/src && make buildworld kernel >/build.log 2>&1 && make installkernel >>/build.log 2>&1; echo $?; sync; halt
wait-pc {symbols(OUT)['_va_halt']} 1
capture halt registers tvram screen
exit
"""
    out = run(model, OUT/"minix.hdi", script, "sasi-world", timeout=172800)
    expect(out,"halt","\n0\n","PC-88VA halted.")
    built = out/"disk.hdi"
    log = check_build(built)["build.log"].data
    (out/"build.log").write_bytes(log)
    if not all(s.encode("ascii") in log for s in OK):
        raise ValueError(f"Incomplete guest build in {out}")
    return built


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=("va", "va2", "both"), default="both")
    group = parser.add_mutually_exclusive_group()
    group.add_argument("--built", type=Path, help="boot a checked self-build")
    group.add_argument("--full", action="store_true", help="build from scratch in VAEG first (hours)")
    args = parser.parse_args()
    check_seed()
    models = ("va","va2") if args.model == "both" else (args.model,)
    disk = args.built or OUT/"minix.hdi"
    if args.built:
        check_build(disk)
    if args.full:
        disk = full(models[0])
    for model in models:
        smoke(model,disk,bool(args.built or args.full))


if __name__ == "__main__":
    main()
