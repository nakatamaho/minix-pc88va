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
