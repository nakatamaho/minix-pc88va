# Choosing 640 or 896 KiB at boot

Build a selectable 40 MB SASI disk for MINIX 1.7.5 i86 with
`make va-memopt`. Use a disposable copy of `build/va-memopt/minix.hdi`
in VAEG with 640 KiB of main RAM. The physical VA and VA2 are untested.
Do not use this experimental disk on hardware. Both choices write to
upper main RAM during startup.

```text
Memory: Enter = 640 KiB (default in 5s), 256 Enter = 896 KiB (+256 KiB GVRAM)
```

Type **256** using the top row and press **Enter** within five guest
seconds to add graphics RAM. A typo invalidates the whole line. The
menu displays **?** for invalid input and uses 640 KiB on Enter or timeout.
Press **Enter** or leave the prompt alone for five guest seconds to
use main RAM only. The selection lasts for this boot. Wait for the
memory test to finish and check the Memory size line before logging
in as root. The test takes additional time after a choice. Emulation
speed affects wall time. Neither choice changes a saved preference.

| Choice | Tested range | Total | Free at MM startup | Rounded display |
|---|---|---:|---:|---:|
| Enter or timeout | 80000h–9FFFFh | 640 KiB | 372 KiB | 372K |
| 256 then Enter | 80000h–DFFFFh | 896 KiB | 628 KiB | 628K |

The menu costs two extra 256-byte clicks compared with the fixed M5
builds. Both choices reserve 268 KiB. The whole 256 KiB delta
remains available to MM.

The loader still declares 640 KiB. CLOCK displays the prompt through
the direct console after IRQ1 is installed, before MM obtains memory.
The keyboard IRQ discards input before the menu and consumes choice
events while waiting. The timeout uses five times HZ and requires a
working timer. The default tests the 128 KiB expansion assumed by the
loader. It retains the M5 window mapping for the console but skips
the GVRAM pattern, high code and high stack probes and the MM increase.
The expanded choice runs the [M5 checks](m5.md) before adding 1024
clicks. A failed check stops the kernel. No BIOS service is introduced.
The IPL still uses firmware. The separate memory-menu patch only runs
for va-memopt. Previously created HDIs retain their original behavior.

## Regression

Use the [M5 normal observer and build environment](m5.md). Keep the
disk and matching build/va-memopt/cross tree together.

```sh
make va-memopt
python3 tools/va/test_memopt.py --model both
python3 tools/va/test_memopt.py --mode low
python3 tools/va/test_memopt.py --mode 512
```

The default test command checks timeout and 256 followed by Enter. The low test presses
Enter. The 512 test removes the emulated expansion and expects a halt
before MM starts. For an installed kernel, start with a fresh disk and
run the following from the host in Bash. The simulator waits for the
guest timeout and runs the build in 640 KiB mode.

```sh
set -eu
make build/va/sasi/machine
root=build/va-memopt
put=$(PYTHONPATH=tools/va python3 -c 'from pathlib import Path; from test_system import symbols; print(symbols(Path("build/va-memopt"))["_va_put"])')
build/va/sasi/machine "$root/minix.hdi" "$root/installed.hdi" \
    'cd /usr/src && make installkernel' --m5 "$put"
python3 tools/va/test_memopt.py --built "$root/installed.hdi"
```

## Input handling

The IRQ tracks each scan code independently, including both Enter keys.
A make observed before the prompt or during selection owns that key
until the keyboard delivers its break code. Repeated makes for that key
cannot select expansion or reach login. A new press after release is
accepted. Firmware input before the kernel takes control is outside the
observation interval. To account for keys held since firmware, CLOCK
samples two matrix rows with maskable interrupts disabled just before
enabling the menu. It merges these readings with previously observed
makes. A lost break can suppress a subsequent make until release.

The keyboard matrix table in tekumani/2.TXT section 2.3.1 (lines
199–234) maps port 0006h bits 2, 5 and 6 to the top-row digits and
000Eh bits 0 and 1 to the two Enter keys. VAEG io/serial.c implements
active-low reads in keyboardva_i000 and updates these bits in setmapbit.
The CPU-only M5 test machine starts with both rows released. No hardware
measurements were made.

Run `python3 tools/va/test_memkeys.py` after building to check
held and freshly pressed keys against the generated handler using a
host C harness. This test complements the VAEG boots.

## Review record

Base 7d0f5b973314288a418da69cb480d0520673ffc1. The first review
reproduced a repeat of 2 that selected expansion without release. The
initial candidate was rejected. The second candidate filtered repeats
after IRQ1 installation but a key held from firmware still enabled
expansion on VA2. The third candidate required the complete sequence
but a held 2 could still supply the initial digit before 56 and Enter
on both models. The fourth candidate adds the matrix check. It has tree
646a6944b888f4787fbe08848a002d98605cc007 before documentation and
binary patch SHA-256 2402f46e79a43f7a7dd1a2e2aa56e373f18fe89081677ce18f3689cbbf485ef2.
The local build/bootopt records identify A sessions opta and opttest,
B and C sessions optb and optc in r1, optb2 and optc2 in r2, optb3 and optc3 in r3,
and optb4 and optc4 in r4.
These were independent Codex sessions with inherited model and reasoning
defaults. Exact child model revision and effort were not reported.
Reviews used isolated copies. A separate VAEG debug input adapter
forwards repeated make codes omitted by the normal debug script.
Selection and disk regressions use the ordinary M5 observer.

## Results on VAEG

B and C accepted the fourth revision. In both repeats of the failed
third-revision case, a held 2 across the firmware handoff followed by
release and 56 then Enter produced zero executions at A000:0000. All
27 host cases passed. On the seed disk both models booted at 640 KiB
with Enter. Both halted before MM under the 512 KiB configuration.

The native test used the CPU-only SASI simulator in 640 KiB mode.
The guest ran `make installkernel` successfully and installed the
188 KiB image. The kernel, MM, FS, init and image matched their
cross-built counterparts byte for byte. The test did not rebuild
the entire userland. The independent fixed `va-m5mm` rebuild matched
the existing fixed image.

After C's decision, both VAEG models booted copies of the same
installed disk with timeout and with 256 then Enter. All four used
the guest slot with no fallback, logged in, ran uname and halted.
The high-memory runs also compiled and ran hello.c. The observer
counted zero ROM instructions, ROM entries or INT 83h calls between
kernel handoff and halt. Display font lookups continued. From menu
to completion of the memory check, VA and VA2 took 425 and 423 frames
on timeout, 469 and 468 frames with expansion.
