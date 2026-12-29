"""Boot MINIX on the batch VA machine and self-build a fresh SASI disk."""
import argparse
from pathlib import Path
import shutil
import subprocess
import tempfile

from check_sasi import LIBS, OUT, check_build, check_disk, check_seed, commands, metadata
from media import BLOCK, HDI_HEADER, HDI_BLOCKS, layout
from i86_disk import readfs
from restore_sasi import restore

BUILD = "cd /usr/src && make buildworld kernel && make installkernel"
OK = ("LIBRARIES_OK", "COMMANDS_OK", "BUILDWORLD_OK", "KERNEL_OK",
      "Installed guest kernel,")
CHANGE = ("cd /usr/src && sed 's/Executing in/Self build running in/' kernel/tty.c > t"
          " && mv t kernel/tty.c && make installkernel")
STAGE = ("cd /usr/src && mkdir /stage && cp commands/i86/cc commands/make/make /stage"
         " && chmem =35000 /stage/make && cp lib/*.a lib/ncrtso.o /usr/lib && ls -l /stage")
REBUILD = ("PATH=/stage:/bin:/usr/bin; export PATH; which cc && which make"
           " && cd /usr/src && make clean && make buildworld kernel && make installkernel")


def guest(out, source, name, cmd, *expected, status=0, retry=False):
    """Each cold boot creates a new disk. Preserve the console log on failure."""
    target = out/(name+".hdi")
    console = out/(name+".log")
    print(f"{name}: {cmd}  [{console}]", flush=True)
    with console.open("xb") as log:
        args = [OUT/"machine", source, target, cmd]
        if retry:
            args.append("--test-retry")
        result = subprocess.run(args, stdout=log,
                                stderr=subprocess.STDOUT, timeout=28800)
    text = console.read_text(encoding="latin1")
    if result.returncode != status or not all(s in text for s in (
            f"\nVA_STATUS={status}\n", "PC-88VA halted.", *expected)):
        raise RuntimeError(f"Failed {console}\n{text[-1200:]}")
    return target


def exercise(out, built):
    files = check_build(built)
    # Run the newly built compiler driver, make and shell, then update the
    # same tree. Keep all tests after the first install off the release disk.
    repeat = guest(out, built, "repeat",
                   "cd /usr/src && ./commands/i86/cc -i -o /hello /hello.c"
                   " && ./commands/sh/sh -c /hello && ./commands/make/make kernel"
                   " && make buildworld kernel && make installkernel && df",
                   "SASI guest kernel", "HELLO VA I86", "/dev/hd0", *OK)
    check_build(repeat)
    repeat.unlink()
    # Edit an actual source on the guest and prove that the resulting kernel
    # runs. The altered banner must disappear again after restorekernel.
    changed = guest(out, built, "edit", CHANGE, "exec cc -c -m -I/usr/include tty.c",
                    "KERNEL_OK", "Installed guest kernel,")
    edited = readfs(changed.read_bytes()[HDI_HEADER:])
    payload, _ = layout(edited["usr/src/tools/image"].data)
    if (payload == files["boot.va"].data or edited["boot.va"].data != files["boot.va"].data
            or edited["boot.next"].data[BLOCK:BLOCK+len(payload)] != payload):
        raise ValueError("Edited kernel was not installed in the second slot")
    restored = guest(out, changed, "restore", "cd /usr/src && make restorekernel",
                     "SASI guest kernel", "Self build running in real mode", "Selected base kernel")
    recovered = out/"recovered.hdi"
    restore(changed, recovered)
    if check_disk(restored)["boot.next"].data != check_disk(recovered)["boot.next"].data:
        raise ValueError("The two recovery methods selected different boot descriptors")
    recovered.unlink()
    base = guest(out, restored, "base", "uname -a", "SASI base kernel",
                 "Executing in real mode", "Minix pc88va 1.7 5 i86", "2 resets", retry=True)
    check_disk(base)
    restored.unlink()
    base.unlink()
    # A rejected i86 image must leave the previously active slot untouched.
    bad = guest(out, built, "reject", "cd /usr/src && ./vainstall /bin/sh",
                "vainstall: bad i86 executable", status=1)
    if check_build(bad)["boot.next"].data != files["boot.next"].data:
        raise ValueError("Failed installation changed the active slot")
    bad.unlink()
    for name, offset in (("header", 16), ("payload", BLOCK+14)):
        damaged = out/("bad-"+name+".hdi")
        shutil.copyfile(changed,damaged)
        with damaged.open("r+b") as f:
            pos = HDI_HEADER + metadata()["boot"]["SLOT"]*BLOCK + offset
            f.seek(pos)
            value = f.read(1)[0]
            f.seek(pos)
            f.write(bytes([value ^ 1]))
        fallback = guest(out, damaged, name, "uname -a", "Invalid guest image", "SASI base kernel",
                         "Executing in real mode", "Minix pc88va 1.7 5 i86")
        fallback.unlink()
        damaged.unlink()
    changed.unlink()
    # Only touch the unallocated final block on a fresh disposable copy.
    last = HDI_BLOCKS-1
    end = guest(out, OUT/"minix.hdi", "boundary",
                f"dd if=/bin/sh of=/dev/hd0 bs=1024 seek={last} count=1 && sync"
                f" && dd if=/dev/hd0 of=/last bs=1024 skip={last} count=1"
                f" && dd if=/dev/hd0 of=/eof bs=1024 skip={last+1} count=1",
                "1+0 records out", "0+0 records in")
    boundary = check_disk(end)
    if boundary["eof"].data:
        raise ValueError("Read past the end of the 40 MB HDI")
    if not (boundary["last"].data == boundary["bin/sh"].data[:BLOCK] ==
            end.read_bytes()[-BLOCK:]):
        raise ValueError("Readback of last block of 40 MB HDI differs")
    end.unlink()
    clean = guest(out, built, "clean", "cd /usr/src && make clean")
    remaining = check_disk(clean, active=True)
    if any("usr/src/"+p in remaining for p in ("tools/image", "kernel/kernel",
                                                "lib/libc.a", "commands/simple/bin/ls")):
        raise ValueError("Incomplete clean")
    clean.unlink()
    print("Rebuild, edited kernel, rollback, retry, corrupt image fallback, last block and clean OK")


def compare_generations(first, second):
    source = check_build(first)
    result = check_build(second)
    for path in commands(source):
        if source[path].data != result[path].data:
            raise ValueError(f"Second-generation build differs: {path}")
    for name in LIBS + ["ncrtso.o"]:
        if result["usr/lib/"+name].data != source["usr/src/lib/"+name].data:
            raise ValueError(f"Expected first-generation library: {name}")
    print("Second-generation commands, data, libraries and kernel OK",flush=True)


def bootstrap(out, built):
    # The first-generation cc driver, make and libraries are staged on an
    # expendable disk. The original ACK compiler passes remain installed.
    staged = guest(out, built, "stage", STAGE, "35000 bytes")
    second = guest(out, staged, "second", REBUILD, "\n/stage/cc\n", "\n/stage/make\n", *OK)
    compare_generations(built,second)
    staged.unlink()
    second.unlink()


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--built", type=Path, help="retest an existing self-build without publishing it")
    parser.add_argument("--bootstrap", action="store_true",
                        help="also clean and build again with the newly built cc, make and libraries")
    args = parser.parse_args()
    check_seed()
    out = Path(tempfile.mkdtemp(prefix="native-", dir=OUT))
    built = args.built or guest(out, OUT/"minix.hdi", "build", BUILD, "SASI base kernel", *OK)
    exercise(out,built)
    if args.bootstrap:
        bootstrap(out,built)
    if not args.built:
        # Publish only the successful native build. Persistent working
        # copies used by run-pc88va.sh have different names.
        shutil.copyfile(out/"build.log",out/"self.log")
        (out/"self.log").replace(OUT/"self.log")
        built.replace(OUT/"self.hdi")
        print("Created", OUT/"self.hdi")


if __name__ == "__main__":
    main()
