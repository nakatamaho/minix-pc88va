"""Test the second floppy and compare a file written under MINIX."""
from concurrent.futures import ThreadPoolExecutor
import tempfile
from pathlib import Path
from disk import ROOT, symbols
from ipl import media, Node, writefs
from i86_disk import readfs
from check_media import unpack_disk
import emulate

emulate.BASE = ROOT


def test(model, disk, second):
    sym = symbols("fd")
    out = emulate.run(model,disk,f"""debug-script 1
limit-frame 8500
counter panic {sym['_panic']}
wait-frame 2350
input-line root
wait-frame 3100
input-line mount /dev/fd1 /mnt
wait-frame 3800
input-line cp /bin/sh /mnt/test
wait-frame 5200
input-line cmp /bin/sh /mnt/test && echo COPY_OK
wait-frame 6200
input-line umount /dev/fd1
wait-frame 6900
input-line sync && halt
wait-pc {sym['_va_halt']} 1
capture end registers tvram screen
exit
""","fdcopy",timeout=1200,second=second)
    screen = emulate.screen(out/"end")
    print(screen,flush=True)
    if "\nCOPY_OK\n" not in screen or "PC-88VA halted." not in screen:
        raise ValueError("Guest copy or halt failed")
    src = readfs(unpack_disk(disk.read_bytes()))
    dst = readfs(unpack_disk((out/"second.d88").read_bytes()))
    if dst["test"].data != src["bin/sh"].data:
        raise ValueError("Copy differs after shutdown")
    print(model, "second drive verified",flush=True)


if __name__ == "__main__":
    raw, _ = writefs({"":Node(0o40755,0,0,1070000000)},media.SECTORS,256)
    with tempfile.TemporaryDirectory(dir=ROOT/"build") as tmp:
        second = Path(tmp)/"blank.d88"
        second.write_bytes(media.d88(raw))
        with ThreadPoolExecutor(2) as pool:
            list(pool.map(lambda m: test(m, ROOT/"build/fd/minix.d88", second), ["va","va2"]))
