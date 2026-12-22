#!/bin/sh
# Директивы ПРИК1-ПРИК8 с пульта (sim/prik.sh) и сравнение протокола пульта и
# печати АЦПУ с эталоном sim/prik.ref, sim/prik-out.ref; одновременно - ветви
# ПРИКАЗа по sim/prik2.scr (каталог build/run-prik2) с эталоном sim/prik2*.ref.
#   tools/prikcheck.sh         - прогон и сравнение
#   tools/prikcheck.sh --save  - прогон и запись эталонов
# IMAGE=образ - вместо build/2053.bin.
cd "$(dirname "$0")/.." || exit 1
top=$PWD
sim/prik.sh > /dev/null & p1=$!
RUNDIR=$top/build/run-prik2 sim/prik.sh sim/prik2.scr > /dev/null & p2=$!
wait $p1; r1=$?
wait $p2; r2=$?
[ $r1 = 0 ] && [ $r2 = 0 ] || { echo "### PRIK FAILED"; exit 1; }
if [ "$1" = --save ]; then
    cp sim/run/prik.norm sim/prik.ref
    cp sim/run/output.norm sim/prik-out.ref
    cp build/run-prik2/prik.norm sim/prik2.ref
    cp build/run-prik2/output.norm sim/prik2-out.ref
    echo "### PRIK REFERENCE SAVED"
    exit 0
fi
ok=1
diff sim/prik.ref sim/run/prik.norm || ok=0
diff sim/prik2.ref build/run-prik2/prik.norm || ok=0
diff sim/prik-out.ref sim/run/output.norm > /dev/null || {
    echo "### PRINTOUT DIFFERS (sim/run/output.norm)"; ok=0; }
diff sim/prik2-out.ref build/run-prik2/output.norm > /dev/null || {
    echo "### PRINTOUT DIFFERS (build/run-prik2/output.norm)"; ok=0; }
[ $ok = 1 ] && echo "### PRIK OK" || { echo "### PRIK DIFFERS"; exit 1; }
