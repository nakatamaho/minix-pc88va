# Mount a VAEG host directory in MINIX 2.0.4

The experimental `host` image is a separate 40 MB SASI build using 640 KiB
of main RAM and 256 KiB of GVRAM. Use VAEG SDL2 with HOSTDRV v1 support.
The guest FS talks directly to VAEG. It needs neither DOS nor HOSTDRV.COM.
This image does not include the optional TCP/IP build. Use it only in VAEG.

## Linux

For the local Linux x86-64 kit, extract into a writable folder. Install
the SDL2 runtime and use Bash with flock. Set VAEG_ROMS to the ROM
directory, then run from the extracted directory

```sh
export VAEG="$PWD/vaeg" VAEG_REMOUNT=1
mkdir -p "$HOME/va-share"
./run-pc88va.sh va2 host "$HOME/va-share"
```

For a source build in `2.0.4`, with the normal build prerequisites
and media in place, set VAEG and VAEG_ROMS and run

```sh
make host
mkdir -p "$HOME/va-share"
echo HELLO >"$HOME/va-share/HELLO.TXT"
./run-pc88va.sh va2 host "$HOME/va-share"
```

Use `va` for the original model. Append `--write` to the launcher command
to enable writes. The working disk is `build/host/work-va2.hdi` or
`build/host/work-va.hdi`. The launcher preserves it across rebuilds.

## Windows

Extract the Windows kit into a writable directory on local NTFS.
Open cmd.exe there. VAEG_ROMS must point at your own ROM directory.
Use a dedicated local NTFS folder for the share.

```bat
set "VAEG=%CD%\vaeg.exe"
set "VAEG_REMOUNT=1"
set "VAEG_ROMS=C:\VAEG\roms"
mkdir C:\VAshare
echo HELLO>C:\VAshare\HELLO.TXT
run-host.cmd "C:\VAshare"
```

Use `run-host.cmd "C:\VAshare" --write` for write access. The launcher
creates a persistent VA2 disk called `host-va2.hdi` beside the image.
Run one instance per working disk. Native Windows operation is unverified.

## Guest

Log in as root. For the default read-only share run

```sh
mount -r /dev/host /host
ls /host
cat /host/hello.txt
cp /host/hello.txt /tmp/hello
cd /
umount /dev/host
```

For a writable share launched with `--write` use

```sh
mount /dev/host /host
cp /hello.c /host/hello.c
echo END >>/host/log.txt
sync
cd /
umount /dev/host
```

Writes affect the host immediately and can overwrite existing files.
Keep the share separate from ROMs, disk images, sources and important data.
Avoid editing a shared file from two systems at once. Close all files and
leave the mount before unmounting. The default VAEG behavior releases the
offer on unmount. Offer the folder again or restart VAEG to remount.
With the extension below and VAEG_REMOUNT=1 you can mount again immediately.

## VAEG extension

The optional `--hostdrv-remount` switch retains the originally selected
directory handle after a clean detach. It changes the generation before
the next attach. It preserves the read-only or writable policy. A reset
or explicit revocation still removes the offer. Use this only with a
trusted guest. The option also works directly with `--hostdrv-dir` and
requires the patched executable. For stock VAEG leave VAEG_REMOUNT unset.

To build on Linux, set VAEG_SRC to a VAEG Git checkout containing the
revision below. The default is `$HOME/work/vaeg`. The script extracts a
separate tree in `build/vaeg-host`, then applies `pc88va/host/vaeg-remount.patch`.
The source checkout is unchanged. Use the normal VAEG build prerequisites.

```sh
make vaeg-host
export VAEG="$PWD/build/vaeg-host/build/linux-ci-gcc/sdl2/vaeg"
export VAEG_REMOUNT=1
./run-pc88va.sh va2 host "$HOME/va-share"
```

For the Windows kit run `make host-win` on Linux with MinGW-w64. For an
offline build set SDL2_SOURCE to the absolute directory of an unpacked
SDL2 2.32.10 source release. The kit at `build/host/minix204-host-win.zip`
contains the patched executable and the guest image. The Windows build
omits archive drag and drop and librashader. ROMs are excluded.

### Windows verification

Extract the kit to a writable local NTFS folder. With Python 3 installed,
run this in cmd.exe from that folder, using your own ROM directory.

```bat
test-host.cmd "C:\VAEG\roms"
```

The command runs VA read-only and VA2 writable tests, both with remount.
Each gets its own disk copy and empty export. Allow about 100 MB of free
space. The command prints the name of a new `host-results-*.json` file.
It contains the OS version, test results, hashes, captured guest text and
debug events. ROMs, disk images, directory paths and raw memory dumps
are excluded. Keep the per-test directories locally for diagnosis.

These tests also work in the Linux source tree with `python3 tools/test_host.py suite`
and the patched VAEG. The second mount repeats the binary comparison and
then releases the share again.

## Limits and tests

* One export, root access, ASCII DOS 8.3 names, 127 bytes per relative
  path including separators. Use the names shown by `ls`. Unsupported
  names are skipped. Binary contents are transferred without conversion.
* Up to 255 distinct child paths per mount, including names seen during
  directory scans. The root consumes the remaining ID. A full table returns
  ENFILE. Use small transfer directories.
* Supports directory traversal, listing, reading, creation, truncating
  opens, writing and appending. Manage directories, deletion and renames
  on the host. Unix ownership, permissions and timestamps are synthetic.
* The FS uses a synchronous 4096-byte transfer buffer and the system
  ports 07EDh and 07EFh. Protocol references in the VAEG tree at
  `11ec288dce072125b1959f3aac6c6d4d8ec6c380` include
  `io/hostdrv_wire.h`, `io/hostdrv_wire.c` and `sdl2/hostdrv_service.cpp`.

On Linux the following tests use disposable disks and temporary exports.
They check listing, nested binary copies, write protection or write and
append, a busy unmount, clean unmount and halt. The last command rebuilds
the kernel inside MINIX using the batch emulator.

```sh
python3 tools/check.py --variant host
python3 tools/test_host.py va
python3 tools/test_host.py va2 --write
make build/machine
python3 tools/guest.py --variant host --install
```
