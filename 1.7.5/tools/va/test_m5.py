"""Exercise disposable SASI and floppy copies with the M5 VAEG observer."""
import argparse
import os
import struct
from pathlib import Path
import tempfile

import check_sasi
from check_media import check_disk as check_floppy
from data_disk import data_disk
from emulate import BASE, registers, run
from m5guest import ROWS
from test_system import expect, symbols


def exercise(model, mm, *, variant=None, command=None, verify=None, finish=None,
             expected_tv_irq=0):
    variant = variant or ("va-m5mm" if mm else "va-m5")
    command = command or ("/m5 high" if mm else "/m5 low")
    root = BASE/"build"/variant
    sym = symbols(root)
    os.environ.update(MINIX_OBSERVE="1", MINIX_M5="1",
                      MINIX_M5DONE=sym["_m5done"][5:], MINIX_M5FAIL=sym["_m5fail"][5:],
                      MINIX_VAFILL=sym["_vafill"][5:], MINIX_VASHIFT=sym["_vashift"][5:],
                      MINIX_PHYS_COPY=sym["_phys_co"][5:])
    script = f"""debug-script 1
limit-frame {(finish or 6600) + 2900}
counter timer {sym['_hwint00']}
counter keyboard {sym['_hwint01']}
counter sasi {sym['_hwint09']}
counter fdc {sym['_hwint11']}
counter fail {sym['_m5fail']}
counter done {sym['_m5done']}
counter scroll {sym['_scroll']}
counter shift {sym['_vashift']}
counter copy {sym['_phys_co']}
wait-pc a000:0000 1
capture code registers gvram
wait-pc a000:0010 1
capture stack registers
wait-pc {sym['_m5done']} 1
capture ready registers gvram
wait-frame 1600
capture-tvram login
input-line root
wait-frame 2200
key-tap X 3
wait-frame 2210
key-tap BACKSPACE 3
wait-frame 2220
input-line uname -a
wait-frame 2600
capture-tvram edit
input-line mount /dev/fd1 /mnt
wait-frame 3100
capture-tvram mount
input-line {command} && echo VERIFIED
wait-frame 5200
capture-tvram midway
wait-frame {finish or (6600 if mm else 5600)}
wait-pc {sym['_hwint00']} 1
capture scroll registers tvram screen gvram
input-line umount /dev/fd1; halt
wait-pc {sym['_va_halt']} 1
capture halt registers tvram screen gvram
exit
"""
    with tempfile.TemporaryDirectory(dir=root) as tmp:
        floppy = Path(tmp)/"data.d88"
        floppy.write_bytes(data_disk())
        out = run(model, root/"minix.hdi", script, variant, 1800, floppy)
    check(out, root, mm, verify, expected_tv_irq)
    return out


def check(out, root, mm, verify=None, expected_tv_irq=0):
    counts = {r[2]: int(r[3]) for r in (s.split("\t") for s in
              (out/"events.tsv").read_text().splitlines()) if r[0] == "counter"}
    print(counts)
    if counts["fail"] or counts["done"] != 1 or any(
            counts[key] < minimum for key, minimum in (
                ("timer", 1000), ("keyboard", 20), ("sasi", 100),
                ("fdc", 5), ("scroll", 981), ("shift", 10), ("copy", 1536))):
        raise ValueError("Missing M5 checkpoints or interrupts")
    print(expect(out, "login", "Executing in real mode", "pc88va login:",
                 "896K" if mm else "640K"))
    expect(out, "edit", "# uname -a\nMinix pc88va 1.7 5 i86")
    expect(out, "mount", "/dev/fd1 is read-write mounted on /mnt")
    expect(out, "scroll", ROWS[-144:].decode() + "VERIFIED\n#")
    expect(out, "halt", "/dev/fd1 unmounted from /mnt", "PC-88VA halted.")
    # Compare with host-generated physical order before the high stack is used.
    expected = bytearray()
    for block in range(256, 768):
        for i in range(256):
            expected.extend(struct.pack("<H", ((block*0x1235) ^ (i*0x101)) & 0xffff))
    expected[:25] = bytes.fromhex("b83412cb" + "00"*12 + "b9ffffe2feb87856cb")
    if (out/"code.gvram.bin").read_bytes() != expected:
        raise ValueError("Unexpected graphics code or pattern")
    if registers(out/"code")["ss"] >= 0xa000 or registers(out/"stack")["ss"] != 0xd000:
        raise ValueError("Unexpected test stack")
    if not mm and (out/"ready.gvram.bin").read_bytes() != (out/"halt.gvram.bin").read_bytes():
        raise ValueError("Reserved graphics memory changed")
    check_sasi.OUT = root
    check_sasi.CROSS = root/"cross"
    files = check_sasi.check_disk(out/"disk.hdi")
    floppy = check_floppy(out/"second.d88")
    if any(node.data != ROWS for node in (files["rows"], files["copy"], floppy["copy"])):
        raise ValueError("Guest file contents differ")
    cs = verify(files) if verify else segments(files["m5log"].data.decode(), mm)
    observer(out, cs, mm, symbols(root), expected_tv_irq)


def segments(log, mm):
    print(log, end="")
    records = []
    for line in log.splitlines():
        phase, cs, ds, ss, local = line.split()
        cs, ds, ss, local = (int(field, 16) for field in (cs, ds, ss, local))
        limit = 0xe000 if mm else 0xa000
        if ds != ss or cs >= limit or ds + 0xa00 > limit or not 0x6000 <= local < 0xa000:
            raise ValueError(f"Invalid guest segments or stack: {line}")
        records.append((phase, cs, ds))
    forks = (len(records) - 2) // 2
    if forks < 1 or [r[0] for r in records] != ["PARENT", "CHILD"]*forks + ["EXEC", "DONE"]:
        raise ValueError("Incomplete guest fork and exec log")
    for i in range(0, 2*forks, 2):
        _, cs, ds = records[i]
        _, child_cs, child_ds = records[i+1]
        if cs != child_cs or ds == child_ds or (i and records[i-1][1:] != (cs, ds)):
            raise ValueError("Unexpected fork chain")
    _, code, data = records[-2]
    if records[-1][1:] != (code, data) or code == cs:
        raise ValueError("Unexpected exec segments")
    if mm and min(ds, child_ds, code, data) < 0xa000:
        raise ValueError("Expected high-to-high fork followed by high exec")
    return code


def observer(out, cs, mm, sym, expected_tv_irq=0):
    lines = (out/"minix-observe.log").read_text().splitlines()

    def fields(line):
        return dict(token.split("=") for token in line.split() if "=" in token)

    end = fields(lines[-1])
    if (not lines[-1].startswith("end ") or
            any(int(end[k]) for k in ("rom_steps", "rom_entries", "int83", "cpu_font_reads")) or
            any(int(fields(line)["rom"]) for line in lines if line.startswith("vector "))):
        raise ValueError("Incomplete observation or firmware traffic")
    vectors = {tuple(line.split()[1:3]): fields(line)
               for line in lines if line.startswith("vector ")}
    for source in (("cpu", "20"), ("irq", "08"), ("irq", "09"), ("irq", "11"), ("irq", "13")):
        vector = vectors[source]
        if not int(vector["total"]) or not vector["last"].startswith("1400:"):
            raise ValueError(f"Unexpected vector target: {source} {vector}")
    summary, = [line for line in lines if line.startswith("m5 ")]
    print(summary)
    print(lines[-1])
    stats = fields(summary)
    if (stats["bank"] != "44" or stats["stage"] != "1" or stats["armed"] != "1" or
            int(stats["tv_windows"]) < 1000 or not int(stats["dma"]) or
            int(stats["tv_irq"]) != expected_tv_irq or
            any(int(stats[k]) for k in ("fail", "bad_fetch", "bad_bank", "bad_if",
                                        "tv_open", "tv_int", "tv_fetch", "dma_high"))):
        raise ValueError("Invalid bank, DMA or interrupt observations")
    # ACK pc_even is the REP MOVS instruction in klib88.s phys_copy.
    transfers = [fields(line) for line in lines if line.startswith("m5kernel ")]
    words, = [t for t in transfers if t["ip"] == sym["pc_even"][5:]]
    print("phys_copy", words)
    minimum = 262144 + (40960 if mm else 0)
    if min(int(words["read"]), int(words["write"])) < minimum:
        raise ValueError("Missing physical copies through GVRAM")
    segs = [fields(line) for line in lines if line.startswith("m5seg ")]
    for stage, code in enumerate([0xa000, cs] if mm else [0xa000]):
        seg, = [s for s in segs if int(s["stage"]) == stage and int(s["cs"], 16) == code]
        print(seg)
        if (not int(seg["fetch"]) or not int(seg["irq"]) or seg["irq_frames"] != seg["irq"]
                or (stage and (not int(seg["sys"]) or seg["sys_frames"] != seg["sys"]))):
            raise ValueError("Missing high execution or stack frames")
        if not any(e["kind"] == "irq" and e["v"] == "08" and e["bank"] == "44"
                   and e["if"] == "1" and int(e["stage"]) == stage
                   and int(e["pc"][:4], 16) == code
                   and 0xa0000 <= int(e["frame"], 16) <= 0xdfffa
                   for e in (fields(line) for line in lines if line.startswith("m5event "))):
            raise ValueError("Missing timer interrupt with a high stack")
    if not mm and any(int(s["stage"]) for s in segs):
        raise ValueError("Unexpected use of reserved memory")


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--model", choices=("va", "va2"), required=True)
    parser.add_argument("--mm", action="store_true")
    args = parser.parse_args()
    exercise(args.model, args.mm)
