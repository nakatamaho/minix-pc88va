# TSP console validation on VAEG

All tests here use disposable copies of the 512 KiB 2HD build.
The IPL and firmware still run before 1400:0000. Keep original ROMs,
manuals, screenshots and machine dumps out of the source tree.
See [the M0 source and map notes](tsp-baseline.md).

## M1 inherited display probe

Follow [the PC-88VA build setup](pc88va.md) and set VAEG, VAEG_ROMS
and MINIX_DIR. Use a VAEG binary built with the debug trace feature.

```sh
make check-va
make test-va-tsp-probe
```

The default BIOS image remains in build/va. The probe disk is
build/va-probe/minix.d88. It deliberately suppresses subsequent output.
In TVRAM the expected character and attribute offsets in bytes are

| Cell (x,y) | Character | Attribute | Character offset | Attribute offset |
|---|---|---|---|---|
| 0,0 | A | 70h | 0000h | 8000h |
| 79,0 | B | 60h | 009Eh | 809Eh |
| 0,19 | C | 50h | 0BE0h | 8BE0h |
| 79,19 | D | 30h | 0C7Eh | 8C7Eh |
| 40,10 | E | 40h | 0690h | 8690h |

CURS moves sprite 31 to column 41, row 10. Its descriptor holds X=328
and Y=100 in this mode. The regression checks actual pixels as well
as captured words, the command and parameter sequence, and the late
descriptor. At failure, inspect the linked kernel's _vastage and
_vastat in the data segment. The high stage bit indicates a fault.

### Review record

Implementation, review and decision used separate Codex instances.
Pi A stopped producing records after eleven tool results. Its working
copy was excluded. The Codex runtime did not expose a selectable
reasoning setting for the inherited child model. Run names are relative
to build/tsp-m0. Each candidate was frozen against
64e6a7afda6009b3e3d3b935b140ac2eedcf157a with git apply --check.
The reviewer and judge used separate clean copies and fresh contexts.

* M1r1 (implementation, review, judge), patch SHA-256
  376046231ae387efa87a96d5f87e89abc94e0e429d92a82d6462cf08990edb6a.
  C withheld acceptance. VA passed the display test. VA2 moved the
  cursor immediately, then vector 0Ah took control at F000:037E.
  The firmware wrote A7EF8h and A7EFAh, moving the cursor back to
  (0,30) by frame 1500. A separate injected ER bit falsely reported
  success. Keep both checks.
* M1r2 (implementation, review2, judge2), patch SHA-256
  2a9ca1342429a7e4d17a89e6f9464fe595b0d8d0881870a023b24a3c8b4baae2.
  Mask both PICs before the first task. Drivers install their own
  handlers and unmask the corresponding lines. Check ER before accepting
  any ready state. No changes to the BIOS build's interrupt path.

### Observer

Use the test-only patch pc88va/minix-observe.patch in a separate checkout
of nakatamaho/vaeg at 2b9f5427319e69d608f4859bf73d343d47e5f6c7.

```sh
git apply --check "$PORT/pc88va/minix-observe.patch"
git apply "$PORT/pc88va/minix-observe.patch"
cmake --preset linux-ci-gcc -DVAEG_ENABLE_RECORDING=OFF -DVAEG_ENABLE_LIBRASHADER=OFF -DVAEG_ENABLE_ARCHIVE_DROP=OFF
cmake --build build/linux-ci-gcc --target vaeg -j6
export VAEG="$PWD/build/linux-ci-gcc/sdl2/vaeg" MINIX_OBSERVE=1
cd "$PORT"
python3 tools/va/bios_baseline.py va va2
make test-va-tsp-probe
```

Set PORT to the absolute path of the `1.7.5` directory in the port checkout before running.
Each guest run writes minix-observe.log. Require the final end record.
The observer counts native CPU steps, including REP restarts, with
physical instruction starts in E0000h–FFFFFh from 1400:0000 until exit,
regardless of how control arrived. It separates hardware IRQ vectors
from software interrupts and exceptions. Renderer glyph lookups are
distinct from CPU reads of a mapped font area. The BIOS positive control
through halt recorded 9735 INT 83h per model, 6934386 ROM steps on VA
and 6800161 on VA2. IRQ vectors 0Ah and 15h also targeted firmware.
MINIX_BUSY=1 forces TSP busy after handoff. MINIX_PERTURB=1 changes
the text table, display start and cursor at handoff for initialization
tests. The inherited-display probe is intentionally sensitive to them.

C accepted M1r2 on both VAEG models. Codex rebuilt the rejected and
accepted candidates after their respective decisions. The first
reproduced the VA2 late cursor failure. The second passed both models
with the instrumented emulator. B's interpreter checked 28 combinations
including flags, six error and stall positions and a silent second
entry. Hardware and asynchronous NMI behavior remain untested.

The M1 pixel diversity test alone accepts swapped rendered A/B cells.
The exact TVRAM checks, independent glyph inspection and replay checks
below supplement it. BGR triples at A through E were fffeff, 00feff,
fffe00, ff00ff and 00fe00 on black for this inherited palette.

## M2 native console

The direct 2HD image is a separate build. Use the environment from M1.
For the complete ROM check use the instrumented VAEG described above.

```sh
make va-tsp-direct
export MINIX_OBSERVE=1
python3 tools/va/test_tsp_direct.py va
MINIX_PERTURB=1 python3 tools/va/test_tsp_direct.py va2
MINIX_BUSY=1 python3 tools/va/test_tsp_direct.py va va2
```

Use build/va-direct/minix.d88 on drive one. The guest root login has
no password. The shell tests create fresh input media for drive two.
The probe and BIOS disks remain independent. Without the observer use
make test-va-tsp-direct for functional testing only.

The direct build replaces va.s, adds the character renderer and masks
unowned interrupts at real-mode startup. TTY copying, echo and ONLCR
remain in console.c. The first character starts controller setup before
any glyph is emitted. Initialization stops display, resets the table,
sprite, character and attribute regions, and configures composition.
The eight commands are DSPOFF, SYNC, DSPDEF, ACTSCR, CURDEF, SPRON,
DSPON and CURS. A steady sprite cursor then moves by descriptor writes.
The 80 by 25 screen has separate character and attribute planes. The
current renderer handles CSI attributes and uses RSA for forward scroll.
The original M2 measurements below predate those changes.

The inherited clock, TVRAM mapping, font selection and palette contents
remain assumptions. Firmware still loads the system. CPU execution in
the ROM window, CPU reads in font mappings and renderer glyph lookups
are separate metrics. The test does not establish operation without
firmware at power-on or without the font ROM.

### M2r1 evidence

Base 3f72f33dbc1665190db39a503ae3fed333650ca6 is an isolated snapshot
of the M1r2 source tree. Patch SHA-256
f2d5b3ccc68bc189f1496bffec7b05d5c1e67cbb4b89a100951ca42c9e905363.
The same patch applies cleanly to the documented local M1 commit 345c5ed.
A and B produced identical disk SHA-256
2b1876d71f96b4552723e61c771210b9ab65955476030cd1972b7598e11d57ff.
Initial implementation runs are relative to
build/tsp-m0/M1r2/next-A/build/va. Each interval starts at 1400:0000
and ends at the halt entry captured by the harness.

| Observation | VA direct-va-32h644n4 | VA2 direct-va2-9nz53l0f |
|---|---:|---:|
| Initial state | ordinary | perturbed |
| Frames | 1037–9148 | 946–9152 |
| Native steps | 70694672 | 71810956 |
| ROM steps / entries / INT 83h | 0 / 0 / 0 | 0 / 0 / 0 |
| CPU font reads / renderer lookups | 0 / 1622691 | 0 / 1645037 |
| TSP status / commands / parameters | 176 / 8 / 32 | 208 / 8 / 32 |
| TVRAM handler writes | 1654852 | 1654852 |
| IRQ vectors 08h / 09h / 13h | 8622 / 226 / 178 | 8722 / 226 / 178 |
| MINIX vector 20h | 9434 | 9433 |

Both guests accepted root, erased a wrong keystroke and ran uname -a
twice. Control, 79/80/81 columns, Row0982 through Row1000 and the final
prompt at (16,190) matched. BMP files for login, shell, controls, widths,
scroll and halt compared byte-for-byte equal. A separate VA test captured
the four corner cells on entry to the bottom-right scroll. With forced
BUSY, VA returned after 4096 status reads with no command, parameter or
TVRAM write. A disposable VA build injected a panic on entry to vatty.
It reached halt after 61 calls of va_put with one entry to vatty and
one panic. Recursive output is dropped, so the nested message need not
appear on screen.

C rejected M2r1. B reproduced a stale character on deletion immediately
after an automatic wrap. C and the Codex replay also reproduced it in
the linked kernel. After a form feed the TTY could retain a stale tab
position. These faults were independent of the ROM counter results.

### M2r2 corrected candidate

The direct writer now moves BS to column 79 of the preceding row
when possible. The direct TTY reads the renderer's column, including
after FF and tab expansion. The BIOS backend retains its original code.
The test writes an FF and tab fixture, types a character at the right
edge, and checks the erase echo. C also entered 78 characters after
the prompt, deleted the last and typed a replacement. The new character
overwrote the old final cell. Run the additional nested panic test from
the checkout after setting VAEG to the instrumented emulator.

```sh
bash tools/va/test_tsp_panic.sh
```

Implementation, m2review and m2judge handled M2r1. Implementation,
m2review2 and m2judge2 handled M2r2. The corrected patch is
601062dcbb5c02d53763ca2df711e5ca9b73e72c309e0c2ffd01d14187e4ae14
against the same isolated M1r2 baseline. The D88 SHA-256 in all
three independent builds is
9690aede4f9ce738554e4ce3afc9657b926b34924a628ef0157a1b4b6d74b833.
The judge accepted both VAEG models. The first output saw table 7000h,
offset 160, cursor (280,90) in perturbed boots. Both subsequently used
table 7F00h, offset zero and login cursor (112,110). The comparison
included all 1600 cells in each of six BMP files per model.

| Perturbed M2r2 runs | VA | VA2 |
|---|---:|---:|
| Final frame | 9148 | 9152 |
| Steps since handoff | 70685844 | 71802104 |
| ROM entries / steps / INT 83h | 0 / 0 / 0 | 0 / 0 / 0 |
| TSP commands / parameters | 8 / 32 | 8 / 32 |
| TVRAM writes | 1654852 | 1654852 |

Raw directories in M2r2 are C/build/va/direct-va-lzll6mw1
and B/build/va/direct-va2-1qyuig0x. B and C manually checked the
individual RAM vector targets, final observer records, glyph contrast
and underline. The built-in checker alone accepts a synthetic white BMP
or a log with zero aggregate counters and inconsistent vector fields.
The panic test alone checks halt and call counts. For the real panic
capture also verify no ROM, TSP or TVRAM traffic during early recursion.
An interrupted console drops nested output, so a nested panic may halt
without printing a message.

| ACK kernel, bytes | Text | Data | BSS |
|---|---:|---:|---:|
| BIOS | 25600 | 3058 | 32996 |
| M1r2 delta | +192 | +8 | 0 |
| M2r2 delta | +864 | +70 | +10 |

After the decision, Codex rebuilt the corrected candidate in M2r2/replay
and verified that the D88 matched B. Ordinary handoff on VA and VA2
reproduced the full shell runs with no firmware execution. All six BMP
files per machine matched the corresponding perturbed run byte-for-byte.
Additional checks on the original captures required a complete observer
end record, no ROM vector or step, contrast in the top-left character,
and the two bright cursor scan lines with dark neighbors after login
and after 1000 lines. These checks supplement the built-in test.
Replays in build/tsp-m0/M2r2/replay also passed the wrap, erase,
form feed, tab and four-corner test on each model. Both forced-BUSY
runs reached the timer after 4096 reads and no command, parameter,
TVRAM or ROM activity by the direct output path.

## RSA scrolling on the shared 1.7.5 and 2.0.4 console

DSPDEF selects 16 rasters per row for 25 rows at 640x400. Sprite 31
uses eight 32-bit rows with the leftmost eight bits set. Vertical
doubling produces an 8x16 block. The descriptor Y coordinate advances
by eight per text row. The inherited BIOS probe retains 20 rows.

The screen table at TVRAM offset 0x7f00 specifies 201 rows at +4 and
a pitch of 160 bytes at +8. The word at +0x10 (RSA) is the first
displayed byte. VAEG reads it in vram/maketextva.c. Row 200 ends at
0x7d9f for characters and 0xfd9f for attributes. Sprite descriptors
start at 0x7e00 and the cursor pattern starts at 0xff00.

The origin in direct.c counts cells, from 0 to 176 times 80. An ordinary
scroll clears the incoming row in both planes before publishing RSA.
Every 177th scroll copies rows 177 through 200 to rows 0 through 23,
clears row 24 and resets RSA. Form feed also resets RSA. CSI editing
uses logical coordinates and the sprite cursor stays screen relative.

For the M5 window routines, one selection means a write of 0x41 to
port 0x153 followed by restoration to 0x44. Counts exclude the two
cursor writes shared by all three paths.

| Path | TVRAM words written | Window selections |
| --- | ---: | ---: |
| Full copy at 25 rows | 4000 | 126 |
| Advance RSA | 161 | 7 |
| Compact and reset RSA | 4001 | 127 |

One cycle averages 182.69 words and 7.68 selections per scroll. These
counts do not predict the elapsed time of a write system call.

Run from the repository root with VAEG and VAEG_ROMS set as in the
[HOSTDRV instructions](host.md). Build both host disks first. Use the
emulator with HOSTDRV and debug script support.

```sh
bash 1.7.5/tools/va/test_csi.sh
for version in 1.7.5 2.0.4; do
    for model in va va2; do
        python3 2.0.4/tools/test_rsa.py "$version" "$model"
    done
    python3 2.0.4/tools/test_elle.py "$version" va2 --host
done
```

The C model checks the two planes at every newline, including five
compactions, and tests insertion and deletion away from origin zero.
The VA test waits for the 640 KiB timeout. The VA2 test selects
896 KiB with 256 and Enter. The ELLE test selects 640 KiB with Enter.
The scroll test prints rows 977 through 1000 after form feed, then
prints all 1,000 lines after another form feed. The second capture must
have RSA 14560, the same visible attributes, prompt and cursor, and
a byte-identical rendered BMP. The test checks all 128 pixels of the
block cursor on row 25 and the blank columns on either side. These static captures cannot detect
a transient during a scan on physical hardware.
