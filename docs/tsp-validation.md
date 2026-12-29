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

Set PORT to the absolute path of the MINIX checkout before running.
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
