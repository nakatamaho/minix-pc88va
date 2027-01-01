#!/usr/bin/env bash
set -euo pipefail
cd "$(dirname "$0")/../.."
mkdir -p build
: "${VAEG:?}" "${MINIX_DIR:?}" "${VAEG_ROMS:?}"
work=$(mktemp -d "$PWD/build/panic.XXXXXXXX")
echo "$work"
cp -a Makefile src include reference tools pc88va "$work"
cd "$work"
sed -i '/PUBLIC void vatty(int c)/,/^}/ { /unsigned off;/a\  panic("Nested console test", 123);
}' pc88va/tsp/direct.c
grep 'panic("Nested' pc88va/tsp/direct.c
make va-tsp-direct >build.log 2>&1
PYTHONPATH=tools/va MINIX_OBSERVE=1 python3 - <<'PY'
from test_tsp_direct import *
sym = symbols(ROOT)
script=f"""debug-script 1
limit-frame 1600
counter outer {sym['_vatty']}
counter puts {sym['_va_put']}
counter panic {sym['_panic']}
wait-pc {KCS:04x}:0000 1
wait-pc {sym['_va_halt']} 1
capture halted registers tvram
exit
"""
out = run("va", ROOT/"minix.d88", script, "nested")
counts = {r[2]:int(r[3]) for r in (s.split("\t") for s in
          (out/"events.tsv").read_text().splitlines()) if r[0] == "counter"}
print(counts)
assert counts["outer"] == counts["panic"] == 1 and counts["puts"] > 10
print((out/"minix-observe.log").read_text().splitlines()[-1])
PY
