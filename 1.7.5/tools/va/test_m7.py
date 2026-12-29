"""Exercise real driver DMA during M5 text windows on disposable VAEG images."""
import argparse
import json
import os
from pathlib import Path
import shutil
import struct
import subprocess
import tempfile

from emulate import BASE
from test_system import symbols


def inject(path, anchor, code):
    data = path.read_text()
    if data.count(anchor) != 1:
        raise ValueError(f"Unexpected driver in {path}")
    path.write_text(data.replace(anchor, anchor + code))


def fixture():
    # Keep the ordinary port and images untouched. Spin only until IRQ or
    # the bounded iteration limit. The original receive still drains the IRQ.
    (BASE/"build").mkdir(exist_ok=True)
    root = Path(tempfile.mkdtemp(prefix="m7-", dir=BASE/"build"))
    print(root, flush=True)
    for name in ("tools", "include", "src", "pc88va", "reference"):
        shutil.copytree(BASE/name, root/name)
    shutil.copyfile(BASE/"Makefile", root/"Makefile")
    for name, anchor, condition in (
            ("kernel/va_fdc.c", "out_byte(FDC_DATA, *p++);\n  }",
             "transfer_cmd && state == WAIT_FDC"),
            ("sasi/wini.c", "out_byte(DATA, cmd[i]);\n  }", "waiting")):
        driver = root/"pc88va"/name
        if name.startswith("kernel"):
            inject(driver, "command(unsigned char *p, int n, int wait)\n{",
                   "\n  int transfer_cmd = n == 9;")
        inject(driver, '#include "driver.h"',
               '\n_PROTOTYPE(void vafill, (unsigned, unsigned, unsigned));')
        inject(driver, anchor, """
  {
        unsigned k;
        for (k = 0; k < 2048 && %s; ++k)
                vafill(0x4000, 0xA55A, 32);
  }""" % condition)
    # Preserve the driver choice of either half of its buffer. Reserve
    # canaries even if the selected half borders unrelated live kernel data.
    driver = root/"src/kernel/driver.c"
    inject(driver, "PRIVATE u8_t buffer[(unsigned) 2 * DMA_BUF_SIZE + BUF_EXTRA];",
           "\n#define buffer (storage + 16)")
    driver.write_text(driver.read_text().replace("PRIVATE u8_t buffer[(unsigned)",
                                               "PRIVATE u8_t storage[32 + (unsigned)"))
    inject(driver, "init_buffer();", """
  memset(tmp_buf - 16, 0xA5, 16);
  memset(tmp_buf + DMA_BUF_SIZE, 0x5A, 16);""")
    subprocess.run(["make", "va-m5mm"], cwd=root, check=True)
    return root


def dma_layout(build):
    data = (build/"cross/root/usr/src/kernel/kernel").read_bytes()
    size, = struct.unpack_from("<I", data, 28)
    bss = [(name, addr) for name, addr, kind in struct.iter_unpack("<8sIB3x", data[-size:])
           if kind & 7 == 4]
    ds = json.loads((build/"minix.json").read_text())["boot"]["KDS"] * 16
    pointer, = [ds + addr for name, addr in bss if name == b"_tmp_phy"]
    base, = [ds + addr + 16 for name, addr in bss if name == b"_storage"]
    # Mirror init_buffer's choice without using the observed pointer value.
    if (base & 0xffff) + 8192 > 65536:
        base += 8192
    return pointer, base


def exercise(root, model):
    import test_m5
    test_m5.BASE = root
    build = root/"build/va-m5mm"
    pointer, _ = dma_layout(build)
    os.environ["MINIX_M7_PTR"] = f"{pointer:x}"
    validate(test_m5.exercise(model, True), build)


def text_pcs(build):
    """Match the linked window.s instructions, including both near call targets."""
    sym = symbols(build)
    data = (build/"cross/root/usr/src/kernel/kernel").read_bytes()
    size, = struct.unpack_from("<I", data, 8)
    code = data[data[4]:data[4] + size]
    pcs = set()

    def ip(name):
        return int(sym[name][5:], 16)

    def match(pos, *instructions, selected=False):
        for insn in instructions:
            if insn.startswith("call "):
                target = ip(insn.split()[1])
                raw = struct.pack("<Bh", 0xe8, target - (pos + 3))
            else:
                raw = bytes.fromhex(insn)
            if not code.startswith(raw, pos):
                raise ValueError(f"Unexpected window instruction at {pos:04x}")
            if selected:
                pcs.add(f"1400:{pos:04x}")
            pos += len(raw)
        return pos

    # The observer reports the last instruction, so include OUT 41h
    # itself and exclude OUT 44h. Only instruction starts can be PCs.
    start = match(ip("enter_te"), "fa", "fc", "ba5301", "ec", "3c44", "7512", "b041")
    leave = match(start, "ee", "ec", "3c41", "7512", "c3", selected=True)
    if leave != ip("leave_te"):
        raise ValueError("Unexpected leave_text address")
    restore = match(leave, "b044", selected=True)
    match(restore, "ee")

    # VAEG may report individual REP and segment prefixes as steps.
    for chunk, body in (("fill_chu", ("8b4606", "f2", "ab")),
                        ("shift_ch", ("f2", "26", "a5"))):
        start = match(ip(chunk), "29cb", "9c", "call enter_te")
        end = match(start, *body, "call leave_te", selected=True)
        match(end, "9d")
    return pcs


def validate(out, build):
    _, expected = dma_layout(build)
    pcs = text_pcs(build)
    lines = (out/"minix-observe.log").read_text().splitlines()

    def records(tag):
        for line in lines:
            if line.startswith(tag + " "):
                print(line)
                yield dict(token.split("=") for token in line.split()[1:])

    m5, = records("m5")
    summary, = records("m7")
    base = int(summary["base"], 16)
    if (base != expected or not 16 <= base <= 0x80000 - 8208 or int(summary["bad"]) or
            int(summary["guard"]) or (base & 0xffff) + 8192 > 65536):
        raise ValueError("DMA data, selector, tmp_phys or guard violation")
    total = overlap = 0
    first = list(records("m7first"))
    counters = list(records("m7dma"))
    if len(counters) != 4 or len(first) != 4:
        raise ValueError("Incomplete M7 trace")
    for i, row in enumerate(counters):
        event, = [e for e in first if int(e["id"]) == i]
        count, text, windows = (int(row[k]) for k in ("bytes", "text", "windows"))
        if (int(row["channel"]) != i & 2 or int(row["mode"]) != (8 if i & 1 else 4)
                or not 2 <= windows <= text <= count or count % (1024 if i & 2 else 256)
                or event["bank"] != "41" or event["pc"] not in pcs
                or not base <= int(event["addr"], 16) < base + 8192):
            raise ValueError(f"Invalid DMA overlap for {row}")
        total += count
        overlap += text
    if total != int(m5["dma"]) or overlap != int(m5["dma_tv"]):
        raise ValueError("M5 and M7 counters disagree")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--fixture", type=Path)
    parser.add_argument("--model", choices=("va", "va2"), required=True)
    args = parser.parse_args()
    exercise(args.fixture or fixture(), args.model)
