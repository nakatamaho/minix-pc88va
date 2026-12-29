.PHONY: all fetch verify reference sasi fd memopt va check-ipl test-sasi test-va test-guest
all: sasi fd
fetch:
	./fetch.sh
verify:
	cd "$${MINIX204_DIR:-build/dist}" && sha256sum -c "$(CURDIR)/media.sha256"
reference:
	./tools/build.sh reference
sasi fd memopt:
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
build/machine: tools/menu.patch tools/idle.patch $(CROSS)/i86.c $(CROSS)/i86.h ../1.7.5/tools/va/machine.c
	mkdir -p build
	patch -s -o build/i86.c $(CROSS)/i86.c < tools/idle.patch
	patch -s -o build/machine.c ../1.7.5/tools/va/machine.c < tools/menu.patch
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
