"""Exercise Ctrl+C, write protection and an empty PC-88VA drive."""
import argparse
import tempfile
from pathlib import Path

from check_media import OUT, check_disk, check_system
from data_disk import data_disk
from emulate import run
from test_system import expect, symbols


def exercise(model):
    check_system()
    script = f"""debug-script 1
resource absent none
limit-frame 7400
wait-frame 1900
input-line root
wait-frame 2900
input-line sleep 60
wait-frame 3300
key-down CTRL
key-tap C 2
key-up CTRL
wait-frame 3480
input-line echo ctrl-ok
wait-frame 3800
capture-tvram ctrl
input-line mount /dev/fd1 /mnt
wait-frame 4250
capture-tvram protected
input-line mount /dev/fd1 /mnt -r
wait-frame 4760
input-line cat /mnt/hello
wait-frame 5120
capture-tvram read
input-line umount /dev/fd1
wait-frame 5540
capture-tvram umount
mount-fdd 2 absent
wait-frame 5610
input-line mount /dev/fd1 /mnt
wait-frame 6140
capture-tvram empty
input-line halt
wait-pc {symbols()['_va_halt']} 1
capture-tvram halt
exit
"""
    with tempfile.TemporaryDirectory(dir=OUT) as tmp:
        second = Path(tmp)/"protected.d88"
        second.write_bytes(data_disk(read_only=True))
        out = run(model, OUT/"minix.d88", script, "errors", timeout=900, second=second)
        if second.read_bytes() != (out/"second.d88").read_bytes():
            raise ValueError("Write-protected disk changed")
    expect(out, "ctrl", "sleep 60", "\nctrl-ok\n")
    expect(out, "protected", "mount: Read-only file system")
    expect(out, "read", "/dev/fd1 is read-only mounted on /mnt", "\nPC88VA drive two\n")
    expect(out, "umount", "/dev/fd1 unmounted from /mnt")
    expect(out, "empty", "mount: No such device or address")
    expect(out, "halt", "PC-88VA halted.")
    check_disk(out/"disk.d88")
    check_disk(out/"second.d88")
    print(model, "Ctrl+C, write protection, read-only mount, eject, empty drive, halt OK")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=("va", "va2"), default="va2")
    exercise(parser.parse_args().model)
