
# Additional PC-88VA targets.  Use the original leaf makefiles in order,
# avoiding multiple resident copies of the 16-bit make and shell.
buildworld:	buildlibs buildcmds
	cd inet && exec make all
	cd kernel/keymaps && exec make all
	cd tools && exec make ps
	date +%s >/etc/vatime
	sync
	@echo BUILDWORLD_OK

buildlibs:
	cd lib/ansi && exec make
	cd lib/curses && exec make
	cd lib/dummy && exec make
	cd lib/editline && exec make
	cd lib/end && exec make
	cd lib/float && exec make
	cd lib/fphook && exec make
	cd lib/ip && exec make
	cd lib/libm2 && exec make
	cd lib/libp && exec make
	cd lib/liby && exec make
	cd lib/math && exec make
	cd lib/other && exec make
	cd lib/posix && exec make
	cd lib/rts && exec make
	cd lib/stdio && exec make
	cd lib/syscall && exec make
	cd lib/syslib && exec make
	cd lib/i86/em && exec make
	cd lib/i86/int64 && exec make
	cd lib/i86/misc && exec make
	cd lib/i86/rts && exec make
	cd lib/i86/string && exec make
	@echo LIBRARIES_OK

buildcmds:
	cd boot && exec make all
	cd commands/i86 && exec make all
	cd commands/aal && exec make all
	cd commands/advent && exec make all
	cd commands/ash && exec make all
	cd commands/autil && exec make all
	cd commands/awk && exec make all
	cd commands/bc && exec make all
	cd commands/byacc && exec make all
	cd commands/cawf && exec make all
	cd commands/cron && exec make all
	cd commands/de && exec make all
	cd commands/dhcpd && exec make all
	cd commands/dis88 && exec make all
	cd commands/elle && exec make all
	cd commands/elvis && exec make all
	cd commands/flex-2.3.7 && exec make all
	cd commands/ftp && exec make all
	cd commands/ftpd && exec make all
	cd commands/ibm && exec make all
	cd commands/kermit && exec make all
	cd commands/m4 && exec make all
	cd commands/make && exec make all
	cd commands/mined && exec make all
	cd commands/patch && exec make all
	cd commands/reboot && exec make all
	cd commands/rlogind && exec make all
	cd commands/scripts && exec make all
	cd commands/sh && exec make all
	cd commands/simple && sed -n '/^install:/q;p' Makefile >build.mk
	cd commands/simple && exec make -f build.mk all
	cd commands/talk && exec make all
	cd commands/talkd && exec make all
	cd commands/telnet && exec make all
	cd commands/telnetd && exec make all
	cd commands/urlget && exec make all
	cd commands/yap && exec make all
	cd commands/zmodem && exec make all
	@echo COMMANDS_OK

# "kernel" is an existing directory. Put the recipe on a separate target
# so that changing a source with mv in the same second cannot skip it.
kernel:	buildkernel

buildkernel:
	cd kernel && exec make kernel
	cd mm && exec make mm
	cd fs && exec make fs
	cd tools && exec make image
	date +%s >/etc/vatime
	sync
	@echo KERNEL_OK

vainstall:	vainstall.c
	exec cc -i -o vainstall vainstall.c

installkernel:	buildkernel vainstall
	./vainstall tools/image
	date +%s >/etc/vatime
	sync

restorekernel:	vainstall
	./vainstall -r
	sync

clean::
	rm -f vainstall commands/simple/build.mk
