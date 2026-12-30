# PC-88VA / VA2, MINIX 2.0.4 i86

## Build inputs

The five i86 and source archives listed in [media.sha256](../media.sha256)
were fetched from the MINIX 2.0.4 distribution. Their digests record the
local inputs. They are not publisher signatures. `make reference` builds
the upstream image. `make sasi`, `make memopt` and `make fd` extract
fresh kernel, MM, FS, tools and include directories into individual build
trees before applying [the kernel port](../pc88va/kernel.patch). The ACK
programs run under the adjacent 1.7.5 port's Linux i86 adapter. Only use
trusted media. The adapter does not sandbox untrusted programs.

## Handoff and memory

The firmware starts the IPL at 3000:0000. The IPL relocates to segment
7000h. It uses firmware for disk reads and messages before the kernel.
The loader lays out kernel, MM, FS and init from 14000h with 1024-byte
clicks. It supplies the physical address of four a.out headers on the
monitor stack. Each a_syms holds the process base. See the extracted
src/kernel/mpx88.s, src/kernel/main.c and src/boot/bootimage.c. The
1.7.5 kernel size table is incompatible. Boot slot magic is VA204HD
followed by a zero byte. The program [vainstall](../pc88va/vainstall.c)
checks the input image, disables the slot, writes and reads back the
payload, and publishes its checksum and location last.

The 80 KiB below 14000h stays reserved. The IPL advertises only main
memory above this reservation. Kernel memory accounting includes the
reservation in the total, never in the free list. SASI requires 640 KiB
of main RAM. [The shared M5 checks](../../1.7.5/docs/m5.md) run in CLOCK
before MM receives free memory. The fixed SASI image and the expanded
menu choice write the entire range 80000h–DFFFFh before comparing it.
They require the window and DMA buffer checks, execution in A000h and
a timer interrupt with SS=D000h before publishing 256 additional clicks.
On failure the kernel stops. The 640 KiB menu choice only tests upper
main RAM. On 2HD the loader supplies 512 KiB and the aperture is left
in text mode.

The direct TSP backend uses font ROM glyphs. The GVRAM variants switch
selector 0153h between 44h and 41h for short TVRAM operations. FDD and
SASI use the kernel DMA buffer. The driver port uses the 2.0.4 IRQ
hooks, timer callbacks and scattered I/O vectors. The default images leave networking
disabled. The [network build](network.md) uses SLIP.

## Reproduction

Run the following from `2.0.4/` with the local distribution available.

```sh
make verify check-sasi check-va memopt build/machine
python3 tools/check.py --variant memopt
python3 tools/guest.py
python3 tools/pressure.py
make self
python3 tools/check.py --installed build/sasi/self.hdi
python3 tools/guest.py --disk build/sasi/self.hdi
```

The batch adapter simulates peripherals and runs real i86 guest code.
The idle HLT with IF set waits for the next interrupt. A halt with IF
clear requires the guest shutdown message and successful command status.
The pressure test creates its own disk copy. It holds nine contiguous
47 KiB data and stack segments from 76400h to DFFFFh, forces ENOMEM,
performs file I/O from the last child and verifies each parent's pattern
on return. It runs twice. This is separate from the VAEG tests.

Use a debug-script capable VAEG with `VAEG` and `VAEG_ROMS` set.
For the ROM counters use the [instrumented observer](../../1.7.5/docs/m5.md)
and export `MINIX_OBSERVE=1`. The test captures the display before login,
after uname and at shutdown. Each boot uses a new copy.

```sh
make check-ipl
python3 tools/boot.py fd
python3 tools/boot.py sasi
python3 tools/boot.py memopt --choice high
python3 tools/boot.py memopt --model va --choice low
python3 tools/boot.py memopt --model va2 --choice timeout
python3 tools/boot.py sasi --installed --disk build/sasi/self.hdi
```

The first bootstrap test uses a synthetic 192 KiB payload. The remaining
commands boot MINIX. The 2HD and fixed SASI seed tests showed zero ROM
instructions, ROM entries and INT 83h calls after kernel entry through
halt on both models. Both reported the expected real-mode version and
completed login and uname. SASI also compiled and ran hello.c. The
menu booted both models at 896 KiB using 256 and Enter. The VA Enter
test and VA2 timeout test both booted at 640 KiB. All four completed
the compiler test. Hardware operation remains unverified.

## Independent checks and native tools

Base b3223c6394309613d810f20c59bc23728a6dc96d. Independent Codex
implementation sessions kernel204, loader204 and root204 covered the
hardware, bootstrap and filesystem. Reviewer b204 checked the IRQ,
DMA, monitor and MM paths and exercised partial-sector and EOF cases
with simulated transfers. Judge c204 accepted the corrected capture
sequence and verified the native slot, the pressure test and the shell
logs. These sessions used inherited Codex defaults. Their exact model
revision and reasoning settings were unavailable.

Early builds used the 1.7.5 kernel compiler flag -m. The final builds
use the flags from the 2.0.4 kernel Makefile. C identified a later
keyboard declaration reorder in candidate tree
ad8ce5b4a01e21734a74341921da16c32d9eab7f. Only the menu variant now
moves the hook outside the shared patch context. A clean rebuild
reproduced all three disks byte for byte. The final fixed SASI
installboot image has SHA-256
1eb9de8a5ee709ba3f2986ca0276427bb8601c1897a141dac13203914ec9cb80.
Its native rebuild matched kernel, MM, FS, init and image exactly.
The 174 KiB slot includes 173 KiB of resident programs and one header
block. The slot checksum was a658h. The parent repeated fsck, slot
verification, native compilation on the installed kernel, and two
pressure passes after review.

The command below compiled the TCP/IP server inside MINIX on a
disposable SASI disk. The resulting i86 separate I&D executable had
65120 bytes of text, 1674 data, 36878 BSS and 42648 total data space.
This earlier run tested compilation only. See [the network tests](network.md) for communication.

```sh
python3 tools/guest.py 'cd /usr/src/inet && make all'
```

With the installed slot on VAEG, both VA and VA2 recorded guest=1,
base=0 and fallback=0. Each ran uname, compiled hello.c, ran the
executable and halted. There were 1137 SASI interrupts on each model
and no panic, M5 failure, ROM execution or INT 83h after kernel entry.
The IPL and font lookups still use ROM.
Run `python3 tools/floppy.py` to mount a blank second drive, copy
/bin/sh and compare the copy inside MINIX. Both VA and VA2 also passed
the host-side byte comparison after unmount and shutdown.

## Menu HDD rebuild

Both SASI variants include the PC-88VA make targets and vainstall.
The batch machine types 256 and Enter when it sees the memory prompt.
VAEG tests independently exercise the menu and timeout.

```sh
python3 tools/guest.py --variant memopt --install
python3 tools/guest.py --variant memopt --disk build/memopt/self.hdi
python3 tools/boot.py memopt --choice high --installed --disk build/memopt/self.hdi
python3 tools/boot.py memopt --choice timeout
```

The new menu disk was reproduced byte for byte in a separate tree.
The native menu build also matched all five cross-built outputs. Both
models booted the installed slot at 896 KiB, compiled and ran hello.c
and halted with zero ROM entries after handoff. The timeout on the
seed selected 640 KiB on both models.

## Full native build on the fixed 896 KiB SASI disk

```sh
python3 -Bu tools/guest.py 'cd /usr/src && make buildworld kernel && make installkernel' --timeout 10800 >build/world.log 2>&1
disk="$(head -n1 build/world.log)/guest.hdi"
python3 tools/check.py --installed "$disk"
python3 tools/guest.py --disk "$disk" 'uname -a && df && cc hello.c -o hello && ./hello'
python3 tools/boot.py sasi --installed --disk "$disk"
```

The batch run took about 72 minutes. It reported LIBRARIES_OK,
COMMANDS_OK, BUILDWORLD_OK, KERNEL_OK, a 174 KiB guest installation
with sum a658, VA_STATUS=0 and a clean halt. There were 1026938 reads,
165335 writes and zero resets. The build covers 23 library directories,
boot tools, 36 command directories, inet, keymaps and ps. The build
leaves these products under /usr/src and uses the installed toolchain
and libraries. Only the boot slot was installed. The rebooted guest
reported 12900 KiB free and ran a newly compiled program.

The long run started on the earlier fixed disk with -m in the initial
kernel build. The files on the two seed filesystems had identical
contents except for boot.va. The original world disk passed fsck.
For comparison with the final seed, the IPL and boot.va were replaced
on a temporary verification copy only. The installed slot and all five
native outputs matched the final cross build. The commands above use
the final seed directly.

Both VAEG models rebooted independent copies of the unmodified world
disk with guest=1, base=0 and fallback=0. Each ran uname and compiled
and executed hello.c. From kernel entry to halt both recorded zero
ROM instructions, ROM entries and INT 83h calls.
