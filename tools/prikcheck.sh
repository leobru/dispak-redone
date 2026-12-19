#!/bin/sh
# Директивы ПРИК1-ПРИК8 с пульта (sim/prik.sh) и сравнение протокола пульта и
# печати АЦПУ с эталоном sim/prik.ref, sim/prik-out.ref.
#   tools/prikcheck.sh         - прогон и сравнение
#   tools/prikcheck.sh --save  - прогон и запись эталона
cd "$(dirname "$0")/.." || exit 1
sim/prik.sh > /dev/null || { echo "### PRIK FAILED"; exit 1; }
if [ "$1" = --save ]; then
    cp sim/run/prik.norm sim/prik.ref
    cp sim/run/output.norm sim/prik-out.ref
    echo "### PRIK REFERENCE SAVED"
    exit 0
fi
ok=1
diff sim/prik.ref sim/run/prik.norm || ok=0
diff sim/prik-out.ref sim/run/output.norm > /dev/null || {
    echo "### PRINTOUT DIFFERS (sim/run/output.norm)"; ok=0; }
[ $ok = 1 ] && echo "### PRIK OK" || { echo "### PRIK DIFFERS"; exit 1; }
