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
