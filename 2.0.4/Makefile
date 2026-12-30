.PHONY: all fetch verify reference sasi fd memopt host net va check-ipl test-sasi test-va test-guest
all: sasi fd
fetch:
	./fetch.sh
verify:
	cd "$${MINIX204_DIR:-build/dist}" && sha256sum -c "$(CURDIR)/media.sha256"
reference:
	./tools/build.sh reference
sasi fd memopt host net:
	./tools/build.sh $@
	python3 tools/disk.py $@
va: fd
check-ipl:
	python3 tools/test_ipl.py
test-va: fd
	python3 tools/boot.py fd
test-sasi: sasi
	python3 tools/boot.py sasi

CROSS = ../1.7.5/tools/cross
build/machine: tools/serial.patch tools/menu.patch tools/idle.patch $(CROSS)/i86.c $(CROSS)/i86.h ../1.7.5/tools/va/machine.c
	mkdir -p build
	patch -s -o build/i86.c $(CROSS)/i86.c < tools/idle.patch
	patch -s -o build/menu.c ../1.7.5/tools/va/machine.c < tools/menu.patch
	patch -s -o build/machine.c build/menu.c < tools/serial.patch
	$(CC) -std=c11 -O3 -Wall -DI86_SYSTEM -I$(CROSS) build/i86.c build/machine.c -o $@
test-guest: sasi build/machine
	python3 tools/guest.py

.PHONY: check-sasi check-va self
check-sasi: sasi
	python3 tools/check.py
check-va: fd
	fsck.minix -f build/fd/minix.img
self: sasi build/machine
	python3 tools/guest.py --install

.PHONY: test-net test-net-vaeg vaeg-net
test-net: net build/machine
	python3 tools/test_net.py
vaeg-net:
	./tools/vaeg-net.sh
test-net-vaeg: net vaeg-net
	python3 tools/test_net.py --vaeg

.PHONY: test-host
test-host: host
	python3 tools/check.py --variant host
	python3 tools/test_host.py va
	python3 tools/test_host.py va2 --write

.PHONY: vaeg-host test-host-remount host-win
vaeg-host:
	./tools/vaeg-host.sh linux
test-host-remount: host vaeg-host
	VAEG=$(CURDIR)/build/vaeg-host/build/linux-ci-gcc/sdl2/vaeg python3 tools/test_host.py va --remount --hostdrv-minix
	VAEG=$(CURDIR)/build/vaeg-host/build/linux-ci-gcc/sdl2/vaeg python3 tools/test_host.py va2 --write --remount --hostdrv-minix
host-win: host
	./tools/vaeg-host.sh windows
	python3 tools/host_bundle.py

.PHONY: host-linux
host-linux: host vaeg-host
	python3 tools/host_bundle.py linux
