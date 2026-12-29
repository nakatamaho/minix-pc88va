# ELLE and the direct PC-88VA console

Both MINIX releases have an 80 by 20 minix termcap entry. The previous
direct driver dropped ESC and printed the following bytes literally.
A change of TERM alone cannot repair those kernels. Use a fresh copy of
a rebuilt disk. An existing work disk or previously installed boot slot
can still select the old kernel.

The shared direct driver handles cursor addressing and relative motion,
screen and line erasure, insert/delete characters and lines, ESC M,
and SGR for normal, bright, reverse and blink. Mode 1 has no independent
underline bit, so underline uses reverse. This is a subset of ANSI.
The firmware console in the legacy 1.7.5 BIOS build is unchanged.

To reproduce from the repository root with both distributions, VAEG
and VAEG_ROMS available, run the following commands.

```sh
1.7.5/tools/va/test_csi.sh
make -C 1.7.5 va-memopt
make -C 2.0.4 memopt
for version in 1.7.5 2.0.4; do
    for model in va va2; do
        python3 2.0.4/tools/test_elle.py "$version" "$model"
    done
done
```

The emulator tests use disposable disk copies, choose 896 KiB and
inspect the TVRAM character and attribute planes and the cursor sprite.
The opening screen should show a reverse mode line across row 19 and
the cursor at home. Typing test and Return should leave normal text on
row 1 and the cursor at the start of row 2.
