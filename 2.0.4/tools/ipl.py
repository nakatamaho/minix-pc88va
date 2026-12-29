"""Build PC-88VA disks from a contiguous, already relocated real-mode payload."""
import struct
import subprocess
import sys
from pathlib import Path
ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT.parent/"1.7.5/tools/va"))
import media
from i86_disk import Node, writefs

KCS = 0x1400
LIMIT = 0x70000
CAPACITY = (LIMIT - KCS*16)//1024
MAGIC = b"VA204HD\0"


def build(target, payload, kds, files, sasi):
    blocks = (len(payload)+1023)//1024
    if not 0 < blocks <= CAPACITY or not KCS < kds < KCS+64*blocks:
        raise ValueError("Invalid payload size or data segment")
    payload = payload.ljust(blocks*1024, b'\0')
    if "boot.va" in files or "boot.next" in files:
        raise ValueError("Reserved boot file")
    files["boot.va"] = Node(0o100444, 0, 0, 1070000000, payload)
    if sasi:
        slot = MAGIC.ljust((1+CAPACITY)*1024, b'\0')
        files["boot.next"] = Node(0o100600, 0, 0, 1070000000, slot)
    raw, first = writefs(files, media.HDI_BLOCKS if sasi else media.SECTORS,
                         6144 if sasi else 512)

    def locate(data):
        pos = raw.index(data, first*1024)
        if pos % 1024 or raw.find(data, pos+1) != -1:
            raise ValueError("Image extent is ambiguous")
        return pos//1024

    args = dict(KCS=KCS, KDS=kds, FIRST=locate(payload), BLOCKS=blocks,
                CHECKSUM=sum(x[0] for x in struct.iter_unpack("<H",payload)) & 65535)
    if sasi:
        args.update(SASI=1, SLOT=locate(slot))
    target.parent.mkdir(parents=True, exist_ok=True)
    boot = target.with_suffix(".ipl")
    subprocess.run(["nasm","-f","bin","-Werror",*(f"-D{k}={v}" for k,v in args.items()),
                    "-l",target.with_suffix(".lst"),"-o",boot,ROOT/"pc88va/boot.asm"],check=True)
    code = boot.read_bytes()
    if len(code) != 1024 or code[510:512] != b"\x55\xaa":
        raise ValueError("Invalid IPL")
    raw[:1024] = code
    if not sasi:
        target.with_suffix(".img").write_bytes(raw)
    if sasi:
        target.with_suffix(".hdi").write_bytes(media.hdi(raw))
    else:
        disk = media.d88(raw)
        disk[:12] = b"MINIX 2.0.4 "
        target.with_suffix(".d88").write_bytes(disk)
    return args
