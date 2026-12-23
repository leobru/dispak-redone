#!/bin/sh
# Почасовая статистика при заданных датах и счетчиках сбоев (sim/stat.py) против
# эталона sim/stat.ref. Около 20 секунд.
#   tools/statcheck.sh          - образ build/2053.bin
#   tools/statcheck.sh --save   - записать эталон
#   IMAGE=образ TABS=каталог    - другая сборка
cd "$(dirname "$0")/.." || exit 1
run=$PWD/build/run-stat
sim/stat.py "${IMAGE:-build/2053.bin}" "${TABS:-build/tab}" "$run" > "$run.txt" 2> "$run.err" || {
    tail -3 "$run.err"; echo "### STAT FAILED"; exit 1; }
if [ "$1" = --save ]; then
    cp "$run.txt" sim/stat.ref; echo "### STAT REFERENCE SAVED"
elif diff sim/stat.ref "$run.txt" > "$run.diff"; then
    echo "### STAT OK"
else
    head -20 "$run.diff"; echo "### STAT DIFFERS ($run.diff)"; exit 1
fi
