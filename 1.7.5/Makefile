# Linux host entry points. The original MINIX makefiles live under src/.
.PHONY: reference cross verify compare-native
reference: cross
	tools/cross/smoke.sh
	python3 tools/cross/compare.py
cross:
	tools/cross/build.sh
verify:
	python3 tools/verify_source.py
compare-native:
	python3 tools/cross/compare.py --native-disk build/ref.img

.PHONY: probe test-loader
probe: reference
	python3 tools/va/media.py build/cross/image build/va/probe
test-loader: probe
	python3 tools/va/test_loader.py
	python3 tools/va/test_loader.py --handoff

.PHONY: va
va:
	tools/cross/build.sh va
	python3 tools/va/system.py

.PHONY: check-va test-va test-va-errors test-va-boundary
check-va: va
	python3 tools/va/check_media.py
	python3 tools/va/test_media.py
test-va: va
	python3 tools/va/test_system.py
test-va-errors: va
	python3 tools/va/test_errors.py
test-va-boundary: va
	python3 tools/va/test_boundary.py

.PHONY: sasi check-sasi test-sasi test-sasi-vaeg
sasi:
	tools/cross/build.sh sasi
	python3 tools/va/sasi.py
check-sasi: sasi
	python3 tools/va/check_sasi.py
build/va/sasi/machine: tools/cross/i86.c tools/cross/i86.h tools/va/machine.c
	mkdir -p $(@D)
	$(or $(HOSTCC),cc) -std=c11 -O3 -Wall -Wextra -DI86_SYSTEM -Itools/cross \
		tools/cross/i86.c tools/va/machine.c -o $@
test-sasi: sasi build/va/sasi/machine
	python3 tools/va/test_sasi.py
test-sasi-vaeg: sasi
	python3 tools/va/test_sasi_vaeg.py

.PHONY: va-tsp-probe test-va-tsp-probe
va-tsp-probe:
	tools/cross/build.sh va-probe
	python3 tools/va/system.py --tsp-probe
test-va-tsp-probe: va-tsp-probe
	python3 tools/va/test_tsp_probe.py

.PHONY: va-tsp-direct
va-tsp-direct:
	tools/cross/build.sh va-direct
	python3 tools/va/system.py --tsp-direct
.PHONY: test-va-tsp-direct
test-va-tsp-direct: va-tsp-direct
	python3 tools/va/test_tsp_direct.py

.PHONY: va-graphics va-alias
va-graphics va-alias:
	tools/cross/build.sh $@
	python3 tools/va/system.py --$(patsubst va-%,%,$@)

.PHONY: va-m5 va-m5mm va-memopt
va-m5 va-m5mm va-memopt:
	tools/cross/build.sh $@
	python3 tools/va/sasi.py $@

.PHONY: host
host:
	tools/cross/build.sh host
	python3 tools/va/sasi.py host

HOST_TOOLS = ../2.0.4/tools
HOST_VAEG = $(abspath ../2.0.4/build/vaeg-host/build/linux-ci-gcc/sdl2/vaeg)
.PHONY: check-host self-host vaeg-host test-host host-linux host-win
check-host: host
	python3 tools/va/check_host.py
self-host: host build/va/sasi/machine
	python3 tools/va/check_host.py --install
vaeg-host:
	$(HOST_TOOLS)/vaeg-host.sh linux
test-host: check-host vaeg-host
	VAEG="$(HOST_VAEG)" python3 $(HOST_TOOLS)/test_host.py suite --minix175 --hostdrv-minix
host-linux: check-host vaeg-host
	python3 $(HOST_TOOLS)/host_bundle.py linux --minix175
host-win: check-host
	$(HOST_TOOLS)/vaeg-host.sh windows
	python3 $(HOST_TOOLS)/host_bundle.py windows --minix175
