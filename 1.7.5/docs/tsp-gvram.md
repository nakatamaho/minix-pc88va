# VAEG graphics memory experiment, MINIX 1.7.5 i86

## Limits and reproduction

Use only disposable VAEG 2HD images. The two opt-in kernels overwrite
graphics memory on a test trigger. Do not install them on hardware.
The ordinary BIOS, marker and direct console builds do not enable this
test. No storage is handed to MM. The loader still declares 512 KiB.

Use the [console test environment](tsp-validation.md), local ROMs and
a separate checkout of the stated VAEG revision. The observer patch
measures native transfers. To include clock measurements, apply
pc88va/minix-timing.patch after pc88va/minix-observe.patch in that
checkout before building it. From the port checkout’s `1.7.5` directory run

```sh
make va-graphics va-alias
export MINIX_OBSERVE=1
python3 tools/va/test_graphics.py --model va
python3 tools/va/test_graphics.py --model va2
python3 tools/va/test_graphics.py --model va --negative
python3 tools/va/test_graphics.py --model va2 --negative
```

The positive kernel responds to control bytes 1Dh and 1Eh during TTY
output. The fixture supplies them through cat on a temporary second
floppy. The first runs the destructive test. The second verifies the
retained pattern. The negative kernel redirects all D000h segment
copies to A000h to check detection. This is intentional software
aliasing, not an observed hardware alias.

## Address domains and restoration

In both VAEG models the tested main RAM declaration covers 00000h
through 7FFFFh. No expansion was tested. The aperture A0000h through
DFFFFh is separate. See [M0 references](tsp-baseline.md) and tekumani
2.TXT entries 0152h, 0153h, 0510h and 0518h, 4.TXT graphics section
on independent access, and BNN ch.3 pp.51–58, ch.4 text and graphics.
Primary image verification remains open. The emulator code consulted
is io/memctrlva.c, io/gactrlva.c, memoryva/gvramva.c and
memoryva/memoryva.c. These are emulator results only.

| VAEG VA and VA2 | CPU view | TSP view |
|---|---|---|
| 0153h reads 41h | Bank 1, text in A0000h–AFFFFh | Existing display table, code, attributes and sprite |
| 0153h reads 44h | Bank 4, A/B/C/D each 64 KiB of graphics | Same TVRAM scan, no CPU character write until restoration |

The experiment requires V3 multi-plane independent access. Extended
access uses per-plane masks, reduction to a subrange, logic and
pattern operations that could hide aliasing or fan writes out to
multiple planes. It is excluded. The independent path uses indexed
loads and stores without the extended latch operations. The test
changes only the bank nibble after checking the mode. It avoids
changing GMSP, which resets graphics access state in this VAEG
revision. The ROM selector 0152h is untouched. No assumption is made
about other models or all register bits being readable on real hardware.

All executable code, call frames, test buffers, guard words and IRQ
handlers remain in low RAM. The TTY output owner prevents nested output
from touching the aperture during the test. No screen pointer is used
in bank 4. The initial full passes keep interrupts enabled. Short
samples during scrolling also restore and read back bank 1 before
resuming console writes. The halt path attempts restoration as well.
A failed restoration inhibits further console output. Driver DMA uses
tmp_phys in main RAM. This is a guard on the bounce buffer, not a
proof of arbitrary DMA through the window. No hardware NMI, SGP copy,
SASI overlap or artificial restoration failure is assumed here.

## Patterns and checks

Each pass writes all 512 blocks of 512 bytes before reading any back.
For plane p = 0..3 the word is 1111h times p XOR the pass value.
That value is AAAAh, then 5555h, then the even byte offset within
the plane. The last word in each block is followed by a new 512-byte
transfer, never a count of 65536. Word writes are checked by byte
reads and byte writes by word reads. The guest monitors main RAM guard
words and the 3200 character bytes and 3200 attribute bytes. Host
checks compare full GVRAM captures with independent expected bytes.

During the live workload the shell copies /bin/sh to the second disk
in the background and prints 1000 numbered lines. Every eighth scroll
samples a block. A final complete pass verifies persistence. The
test checks the guest cmp result, unmount and halt, then compares
the files on the host and checks the filesystems.

## Candidate and evidence

M3r1 was frozen as patch SHA-256
b50209c9ed71df742379567e26c3fa94f1b61e8c91108ba949700d8e016d6e38
against isolated M2r2 snapshot bbdffd23aedd02408a526eb12b60e27f80ae15a0.
The three Codex roles were implementation, m3review and m3judge.
The initial positive runs were saved locally under
build/tsp-m0/M2r1/next-A/build/va/gvram-va-ski9ayfj and gvram-va2-xg1wu0ra.
The test kernel text/data/bss was 28304/3252/40492 bytes, an increase
of 2704/194/7496 bytes over the unmodified BIOS kernel. This includes
test scratch buffers. The guest reported 241 KiB available.

| Initial instrumented run | VA | VA2 |
|---|---:|---:|
| Total steps to halt | 58051686 | 58223515 |
| ROM entries / steps / INT 83h | 0 / 0 / 0 | 0 / 0 / 0 |
| Timer / keyboard / FDD interrupts | 6371 / 144 / 288 | 6341 / 144 / 288 |
| Complete passes / live samples | 4 / 125 | 4 / 125 |
| GVRAM matching after file compare and halt | 256 KiB | 256 KiB |
| RAM copy, 1 MiB | 43 ticks | 43 ticks |
| RAM to GVRAM, 1 MiB | 61 ticks | 61 ticks |
| GVRAM to RAM, 1 MiB | 74 ticks | 74 ticks |
| 128 shifts | 58 ticks | 55 ticks |

With the configured 60 ticks/s these are about 1.40, 0.98 and
0.81 MiB/s respectively. The shifts average 7.55 ms on VA and 7.16 ms
on VA2. These guest tick measurements include interrupts and overhead.
Each copy benchmark repeats the same 512-byte transfer 2048 times.
They do not measure sustained real hardware bandwidth.

The mapped fixed, inverse and address captures have identical rendered
screens within each model. The last line of the workload is Line1000.
Both copies of /bin/sh (27116 bytes) matched the originals. GVRAM at the
three pattern checkpoints, first completion, second completion and halt
matched the respective expected bytes. The failure address is absent in
the positive runs. The deliberate alias first failed at A000:0000 with
AAAAh expected and 9999h observed. Do not interpret this negative control
as evidence of a physical mirror.

## Timing the mapped interval

Use a fresh build of VAEG with both patches applied in order. Set VAEG
to the new binary and run the following from the port root after
building va-graphics. Recalculate the symbol addresses after a rebuild.

```sh
export MINIX_OBSERVE=1
for key in VA_PUT VASHIFT GCOPY; do
    ip=$(PYTHONPATH=tools/va python3 - "$key" <<'PY'
from pathlib import Path
from test_system import symbols
import sys
cs, ip = symbols(Path("build/va-graphics"))["_"+sys.argv[1].lower()].split(":")
assert cs == "1400"
print(ip)
PY
    ) || exit 1
    export "MINIX_$key=$ip"
done
python3 tools/va/test_graphics.py --model va
python3 tools/va/test_graphics.py --model va2
```

In each minix-observe.log require zero open spans, alternating
41h → 44h → 41h and IF=1 on the selector writes. Timings are
upd9002_now clock differences, sampled at instruction boundaries.
They include guest scheduling and IRQ service. The IF sample omits
STI shadow effects. CLI does not stop DMA or NMI. Whole-boot maxima
must not be attributed to a screen operation.

| Timing observer | VA | VA2 |
|---|---:|---:|
| Bank pairs / selector writes | 127 / 254 | 127 / 254 |
| Block copies / shifts / character calls | 3709 / 1135 / 10450 | 3709 / 1135 / 10450 |
| Longest IF clear during any of those routines, clocks | 352 | 352 |
| Longest IF clear in bank 4, clocks | 352 | 352 |
| Longest IF clear since handoff, clocks | 119658 | 119607 |
| Longest shift, clocks | 62162 | 58563 |
| Longest live sample in bank 4, clocks | 53073 | 53073 |
| Initial test in bank 4, clocks | 130068841 | 130066376 |

The initial uninterrupted bank selection is long. Text scan continues
during it, but ordinary CPU text updates wait for restoration. Initial
timed traces gvram-va-u04i8khi and gvram-va2-umilzv11 used a fresh
timing core linked with existing observer frontend objects.
The timing supplement is for debug runs only.

## M4 decision

| Target | Direct text | Experimental banked storage | Always-resident RAM | MM expansion |
|---|---|---|---|---|
| VAEG VA | PASS | PASS, 256 KiB | FAIL | BLOCKED |
| VAEG VA2 | PASS | PASS, 256 KiB | FAIL | BLOCKED |
| Physical VA and VA2 | BLOCKED | BLOCKED | BLOCKED | BLOCKED |

C accepted the experimental storage result and both low-severity B
findings. Some precondition failures can leave gstate at 1 or 2 instead
of 4. Treat failure, missing checkpoints or timeout as inconclusive
or failed. The automated screen equality check alone accepts three
identical blank BMPs. C also inspected actual nonblank pixels, TVRAM
contents, files and all memory dumps. No observed positive run failed.

Banked storage supports an explicit transfer experiment. It does not
permit the kernel to keep general pointers in the graphics bank while
writing ordinary console text. No execution, IRQ stack or fork/exec
trial in GVRAM was justified. Added MM capacity after reservations is
0 KiB. Neither 640 KiB main RAM nor a contiguous 896 KiB region was
established by the floppy experiment. A cache or RAM disk would need
its own ownership and error handling tests. No such driver is enabled.

## Post-decision replay

Codex rebuilt both images and compared them to B. SHA-256 values follow.

* Positive 8e7f2258fe6dd1c70b5cb1a40047fa1e495d721cd5d08289b57f86945b8ce411
* Alias a724f00cd5f03ab7390a1694af0243700e7af6e3ac8b056fdf3f483540cdf951

The full CMake timing build (SHA-256
11c8eeb376cd3dc7fd7aeb7e752be377a333a8f5fb0c72f855599775885b2685)
reproduced both sets of counts and timings above. Both VAEG patches
were checked in order on pristine source files. The three complete
TVRAM payloads per model matched after removing capture labels. The
positive GVRAM data also matched the host word generator after the
file comparison and at halt. The rebuilt alias failed exactly as
intended on VA in the replay and VA2 in B's run.

Local raw directories under build/tsp-m0/M3r1 are
replay/build/va/gvram-va-ldo7xlio, replay/build/va/gvram-va2-a7liebvi,
replay/build/va/gvram-va-dx7a12fq and B/build/va/gvram-va2-er93rf25.
No NMI or failed selector readback was injected. Concurrent copying
and scrolling do not establish that a DMA bus cycle occurred while
bank 4 was selected. The conclusion is limited to these workloads.
