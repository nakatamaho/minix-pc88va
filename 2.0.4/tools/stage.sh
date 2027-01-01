#!/usr/bin/env bash
# Apply the platform changes only to a newly extracted /usr tree.
set -eu
stage=$1
variant=$2
k=$stage/src/kernel
va=../1.7.5/pc88va
patch --fuzz=0 -p1 -d "$stage" < pc88va/kernel.patch
cp "$va"/kernel/{console.c,va.h} "$k/"
cp pc88va/kernel/* "$k/"
cp "$va"/tsp/direct.s "$k/va.s"
sed 's/in_byte(/inb(/g;s/out_byte(/outb(/g;s/out_word(/outw(/g' "$va/tsp/direct.c" > "$k/direct.c"
sed -i '1i #define VA_DIRECT 1' "$k/console.c"
objs="va.o direct.o va_fdc.o"
# The loader omits the reserved area below KCS from the free list.
sed -i '/^  mem_init();/a\  tot_mem_size += 0x14000L >> CLICK_SHIFT;' "$k/main.c"
if [[ $variant != fd ]]; then
    objs="$objs wini.o m5.o"
    sed -i '/^#define _CONFIG_H/a #define VA_SASI 1' "$stage/include/minix/config.h"
    sed -i '/^! vafill(/,/^_va_halt:/{ /^_va_halt:/!d; }' "$k/va.s"
    cat "$va/m5/window.s" >> "$k/va.s"
    sed -e '1i #define M5_RELEASE 1' \
        -e 's/low_memsize == 640/tot_mem_size == 640/' \
        -e 's/in_byte(/inb(/g;s/out_byte(/outb(/g;s/k_to_click(\([0-9]*\))/\1/g' \
        "$va/m5/m5.c" > "$k/m5.c"
    if [[ $variant == memopt || $variant == host ]]; then
        # Keep the hook outside the shared IRQ handler patch context.
        sed -i '/^PRIVATE irq_hook_t hook;$/,+1d; /^#define KEY_DATA/i PRIVATE irq_hook_t hook;\n' "$k/keyboard.c"
        # Reuse the tested menu. The 2.0.4 IRQ hook API and click size differ.
        sed -e 's/keyboard_irq(int irq)/keyboard_irq(irq_hook_t *hp)/' \
            -e 's/in_byte(/inb(/g;s/k_to_click(\([0-9]*\))/\1/g' \
            "$va/memopt.patch" | patch -p1 -d "$stage" --fuzz=0
    fi
    sed -i '/^#include "kernel.h"/a _PROTOTYPE(void m5init, (void));
        /tot_mem_size += 0x14000L/a\  m5init();' "$k/main.c"
    sed -i '/^#include "kernel.h"/a _PROTOTYPE(void m5test, (void));
        /^  init_clock();/a\  m5test();
        /^  ticks = lost_ticks/i\  if (rp->p_reg.cs == 0xa000 \&\& rp->p_reg.ss == 0xd000) {\n    extern volatile unsigned m5ticks;\n    ++m5ticks;\n  }' "$k/clock.c"
fi
sed -i "s/^OBJS =/OBJS = $objs /" "$k/Makefile"
if [[ $variant == net ]]; then
    sed -i -E 's/^(#define[[:space:]]+NR_RS_LINES[[:space:]]+)0/\11/' "$stage/include/minix/config.h"
    cp pc88va/net/rs232.c "$k/rs232.c"
fi
if [[ $variant == host ]]; then
    patch -s --fuzz=0 -p1 -d "$stage/src/fs" <pc88va/host/fs.patch
    cp pc88va/host/host{fs.c,io.s} "$stage/src/fs/"
fi
