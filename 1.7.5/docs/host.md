# MINIX 1.7.5 i86 HOSTDRV for VAEG

This separate 40 MB SASI disk uses the direct TSP console with an 80x25
display and an 8x16 block cursor. It requires VAEG with HOSTDRV support.
Use your own ROMs. Keep the transfer directory separate from the working
disk, source tree, ROMs and other important files.

## Memory selection

Press Enter or wait five seconds for 640 KiB of main RAM. To add 256 KiB
of GVRAM for a total of 896 KiB, type `256` on the number row and press
Enter within five seconds. The choice applies to this boot only.

## Exact MINIX names

Pass `--hostdrv-minix` to the supplied launcher or to VAEG together with
`--hostdrv-dir`. Both the patched VAEG and the updated guest disk are
required. Move any earlier working disk to a backup before first use.
The launcher preserves existing working disks across upgrades.

Names are case-sensitive and occupy 1 to 14 UTF-8 bytes per component.
`Makefile`, `.profile`, `winchester.c`, `foo.tar.gz` and `abcdefghij.txt`
keep their spelling. Use `ls -a` to see dot files. The guest console is
best suited to ASCII. Components longer than 14 bytes are omitted from
listings and rejected on lookup. No short aliases are assigned.
Slash, backslash, colon and control characters are excluded. Windows
also enforces NTFS and Windows name constraints. A case-insensitive
volume cannot create two files differing only in case.

Omit `--hostdrv-minix` for the original HOSTDRV DOS 8.3 format.
Read-only access remains the default in both modes. The two switches
`--write` and `--hostdrv-minix` can be given in either order.
A direct VAEG invocation uses `--hostdrv-write` for write access.

## Linux x86-64

Extract the Linux kit to a writable directory and run there with Bash,
flock and the SDL2 runtime installed. Adjust the ROM path.

```sh
export VAEG="$PWD/vaeg" VAEG_ROMS="$HOME/va-roms" VAEG_REMOUNT=1
mkdir -p "$HOME/va-share"
echo HELLO >"$HOME/va-share/HELLO.TXT"
./run-pc88va.sh va2 host "$HOME/va-share" --hostdrv-minix
```

Use `va` for the first model. Append `--write` for write access.
Working disks are saved in `build/host/work-va.hdi` and
`build/host/work-va2.hdi`. Rebuilding preserves these copies.

## Windows x64

Extract the Windows kit into a writable directory on local NTFS.
Open cmd.exe there and adjust the ROM directory.

```bat
set "VAEG=%CD%\vaeg.exe"
set "VAEG_ROMS=C:\VAEG\roms"
set "VAEG_REMOUNT=1"
mkdir C:\VAshare
echo HELLO>C:\VAshare\HELLO.TXT
run-host.cmd "C:\VAshare" --hostdrv-minix
```

Use `run-host.cmd "C:\VAshare" --hostdrv-minix --write` for write access.
The VA2 working disk is `host-va2.hdi`. Only one instance may use it.
For the native VA and VA2 checks, install Python 3 and run
`test-host.cmd "C:\VAEG\roms"`. Both use disposable disks and print a
`host-results-*.json` report path. Windows runtime verification is pending.

## Guest commands

Log in as root. For the default read-only offer run

```sh
mount -r /dev/host /host
ls /host
cat /host/HELLO.TXT
cp /host/HELLO.TXT /tmp/hello
cd /
umount /dev/host
```

The original 1.7.5 spelling `mount /dev/host /host -r` also works.
After launching with `--write`, use the following to write directly
to the selected folder. Existing files can be overwritten.

```sh
mount /dev/host /host
cp /hello.c /host/hello.c
echo END >>/host/log.txt
sync
cd /
umount /dev/host
```

The included VAEG extension retains the selected directory after a clean
unmount when VAEG_REMOUNT=1 passes `--hostdrv-remount`. To use an unpatched
VAEG, omit --hostdrv-minix, unset VAEG_REMOUNT and offer the directory again after unmount.
No DOS client is needed. Close files before unmounting.

Relative paths are limited to 127 bytes including separators.
The name table holds 255 distinct non-root paths per mount, including
directory listings. Use small directories. Binary data is copied unchanged.
Manage renames, deletion, directories and metadata on the host. Avoid
concurrent edits to an open guest file.

## Source builds

From the repository's `1.7.5` directory use the normal distribution media
and build dependencies. Set MINIX_DIR to the parent of the distribution
directory `1.7.5` and VAEG_SRC to the VAEG checkout. The extension is built
from VAEG 11ec288dce072125b1959f3aac6c6d4d8ec6c380 in a separate directory.
The two MINIX releases share the HOSTDRV protocol adapter and test tools
under `../2.0.4`. Only this variant reduces NR_BUFS from 40 to 24 so the
FS data and stack fit in 64 KiB.

```sh
make check-host
make self-host
make test-host
make host-linux
make host-win
```

The output directory is `build/host`. The Windows target requires MinGW-w64.
For an offline build set SDL2_SOURCE to the absolute directory of the
unpacked SDL2 2.32.10 release. If the original media are unavailable,
set `VA175_SEED=build/va/sasi/minix.hdi` in the environment before make.
This mode accepts only the pristine SASI disk with SHA-256
`558e845aaa80f08e2489b07850258bc5953dccbb46cfb5b0bd6d22944330e13a`.
The build extracts the i86 tools and userland from that copy and replaces
the system sources and binaries from the staged 1.7.5 build.
