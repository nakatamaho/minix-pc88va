# PC-88VA i86 console experiment — M0 evidence

Base `64e6a7afda6009b3e3d3b935b140ac2eedcf157a`, local
`nakatamaho/minix-pc88va`, 2HD. Only the BIOS control is exercised.
No kernel, IPL, or allocation change. No physical machine test.

## Reproduction

Use the MINIX archive checkout described in pc88va.md, set MINIX_DIR
if outside the sibling directory, and set VAEG and VAEG_ROMS to the
trace-enabled binary and local ROM directory. Run from the project root.

```sh
make check-va
python3 tools/va/test_system.py
python3 tools/va/bios_baseline.py va va2
```

The last test prints disposable directories in build/va. Keep test.debug,
events.tsv, first.trace.log, *.screen.bmp, *.tvram.bin, *.video.tsv and the
decoded *.txt locally. The output includes private machine state. The first
boot per model measures pre-entry hits separately. The second boot watches
the linked INT instruction from reset to the halt routine and traces six
instructions starting at the first hit after handoff. This detects the
known service only. It cannot certify absence of other ROM calls. For M2
count every destination after handoff, including IRQ and indirect targets,
and distinguish instruction fetch from font data reads.

A separate bundle checkout at the base passed make check-va (four media
tests). SHA-256 matched the tested build byte for byte.

- minix.d88 `b8c4b991f46a5604911259ab7f12c08daa413cb6f52648c545640d8b8f6ea69a`
- kernel `e938c59c0fc65fb8635c6ba28b5c6cc067a916e36ee6ac75fa33c5ebcfc12384`
- VAEG Rel.20261223 `4b5f12427c76d960f3ac490791631cd153eee13986284cdd768972916e6eae2f`

ACK kernel text/data/bss in bytes are 25600/3058/32996. Candidate delta
unmeasured. Both system tests passed login, uname, stty 80x20, sleep,
mount, copy or compare, sync, unmount, halt and filesystem checks. VA
timer/keyboard/FDC counts were 6199/246/229 and VA2 6330/260/228.

## Linked path

tools/cross/build.sh applies pc88va/va.patch and copies pc88va/kernel
into build/va/cross/root/usr/src/kernel. The staged Makefile links va.o
and console.o. pc88va/boot.asm uses firmware before jumping to 1400:0000.
start.c reads the memory parameters. tty.c tty_task calls tty_init before
printing the initial banner. scr_init installs va_write and va_echo.
User data is copied via phys_copy in chunks of up to 64 bytes. va_echo
implements ONLCR, tab expansion and column tracking. Kernel putk handles
its own CR before LF. Both paths reach va.s _va_put at 1400:04f3.
main.c panic prints then calls keyboard.c wreboot, also reached from
system.c. The halt message uses the console before _va_halt disables
interrupts and halts. Early panic can precede normal TTY setup.

## Source notes and address domains

References are relative to tekumani. Page numbers are tdocr page IDs in
PC88VA_テクニカルマニュアル_BNN.md (BNN) and uPD72022.md (IDP).
INDEX.TXT and 2.TXT through 4.TXT supply parallel register and chapter
entries. Original scan images were unavailable. Treat numeric register
fields, polarity, reserved bits and model differences as provisional.
No speculative port writes were made.

| Domain | VA | VA2 | Evidence |
|---|---|---|---|
| CPU low RAM | 00000–7FFFF | 00000–7FFFF | IPL 512 KiB declaration on floppy. SASI declares 640 KiB through 9FFFF. Installed expansion and 80000–9FFFF availability untested here |
| CPU system window | A0000–DFFFF | same candidate window | BNN ch.3 pp.51–54 and 3.TXT bank selection. CPU ROM banks above it use separate controls |
| CPU bank 1 | TVRAM A0000–AFFFF | 256 KiB nominal, full decode unverified | BNN §4.2 and 4.TXT §4.2.1. A 256 KiB emulator dump on either model cannot establish capacity |
| CPU bank 4 | GVRAM A0000–DFFFF proposed | same hypothesis | BNN p.41 MemMode and §3.3. No independent 64 KiB region established |
| TSP words | 0000–3FFF code, 8000–BFFF attribute | low layout observed, extra pages unknown | 4.TXT §§4.2.1–4.2.4. CPU byte offsets 0000–7FFF and 8000–FFFF on VA |
| SGP bytes | 180000–18FFFF TVRAM, 200000–23FFFF graphics | unverified | BNN p.98 address table. No SGP transfers |
| DMA | FDD channel 2, SASI channel 0 | same driver code | BNN §3.7 p.58. va_fdc.c and sasi/wini.c use tmp_phys from driver.c kernel buffer. Window changes during DMA untested |

0152h low byte controls ROM banks. 0153h contains the system bank,
graphics mode and system mode. 2.TXT MemMode prohibits SMM=0 with GMSP=1.
Avoid whole-word changes and assumptions about readback. The alternative
CPU banks do not establish whether autonomous TSP fetch survives a switch.
No graphics masks, latches, plane independence or MM capacity verified.

## Display state inherited from firmware

| Item | Source or measured value |
|---|---|
| Byte I/O | BNN pp.39,75–76 §4.4.1 and 2.TXT. Read status/write command 0142h, write parameters 0146h. Wait for IBF and BUSY clear (05h) at command boundaries. For each parameter wait for IBF clear (01h). IDP p.31 status table. Bound all waits |
| Initialization | IDP p.33 fig.19 and BNN pp.75–78 command table. SYNC 10h (14 bytes), DSPDEF 14h (6), optional ACTSCR 16h (1) and CURDEF 15h (1), DSPON 12h (3). DSPOFF 13h stops display. CURS 1Eh takes vertical then horizontal little-endian words |
| Scan and text | Both shell captures show text table offset 7F00h, sprite table 7E00h, display and sprites enabled, 640×400, 20 scan lines per row, 160 bytes per row, first offset zero, attribute offset 8000h |
| Font | 2.TXT 0148h and 4.TXT §4.2. ANKM selects ANK height, TD gates text, TVWM controls access. Font ROM data fetches uncounted |
| Composition | 4.TXT §§4.1.2–3 and 2.TXT 010Ch. Priority words 0106h/0108h, sprite above text. BIOS state ColComp 0A89h, RGBComp 0000h, PalMode 0180h. No independent palette or priority initialization |

## Execution gate

Pi 1.10.0, local catalog entry openai-codex/gpt-6.3-astra, medium.
A preflight M0-A-01 in a separate base clone failed before session creation.
The normal Pi directory was read-only for lock creation, including
auth.json.lock. pi --list-models could not confirm availability and the
provider host did not resolve. No substitute, B or C run, or acceptance
decision. Raw launch and test logs are local in build/tsp-m0.
M1–M4 pending. No direct-mode, alias, stress, timing or MM test results.

## Positive control M0-R3

| Model | Pre-entry run | Guest run | Entry / first INT / halt frames | First destination | Site hits |
|---|---|---|---|---|---|
| VA | prebios-va-ns21ft9s | bios-va-08g36n6s | 1036 / 1037 / 7448 | F000:253F | 9735 |
| VA2 | prebios-va2-r46raav0 | bios-va2-ozr3y_4c | 945 / 946 / 7442 | F000:2B2B | 9735 |

Both separate pre-entry counters were zero. The full counters cover reset
through halt entry, watching the INT site at 1400:0500. Only the first
transfer was instruction-traced per model. CR overwrote column one, BS
allowed overtyping, TAB reached column nine and LF advanced the line.
79 characters followed by LF advanced once. Exactly 80 followed by LF
left a blank row. Character 81 wrapped. The final screen contained
Row0982 through Row1000 and the prompt. R2 sampled too early at frame
5700 during output. R3 moved that capture to 6600 and delayed unmount
and halt accordingly. These checks use decoded TVRAM. Cursor position,
attributes, intermediate frames and interactive editing remain unchecked.


## M1 follow-up to the BIOS measurements

The BNN parameter example using 05h cannot be used literally with
VAEG's CURS. On both models the first probe sent 1Eh and then timed
out before the first parameter. IDP p.31 distinguishes the input buffer
from outstanding execution. VAEG io/tsp.c sets BUSY in tsp_o142 and
clears it when exec_curs consumes the complete parameter set. Keep
the initial failed run as a negative control.

The BIOS dumps use cursor descriptor 31 at TVRAM offset 7EF8h. Masking
the first word to nine bits and the second to ten gives Y and X. Both
models gave (X,Y) = (16,160) after login and (16,190) at the final prompt
after the control, width and scroll cases. These are descriptor units
with doubled vertical sprites. Prompt attribute bytes were 70h 00h.
The checks concern descriptor state, not blink visibility.
