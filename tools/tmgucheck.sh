#!/bin/sh
# Разбор сообщений концентратора ТМГУ (sim/tmgumsg.py) против эталона sim/tmgumsg.ref.
#   tools/tmgucheck.sh          - образ build/2053.bin
#   tools/tmgucheck.sh --save   - записать эталон
#   IMAGE=образ TABS=каталог tools/tmgucheck.sh ... - другая сборка
cd "$(dirname "$0")/.." || exit 1
run=$PWD/build/run-tmgumsg${1:+-save}
sim/tmgumsg.py "${IMAGE:-build/2053.bin}" "${TABS:-build/tab}" "$run" > "$run.txt" 2> "$run.err" || {
    tail -3 "$run.err"; echo "### TMGU FAILED"; exit 1; }
[ "$1" != --save ] || { cp "$run.txt" sim/tmgumsg.ref; echo "### TMGU REFERENCE SAVED"; exit 0; }
diff sim/tmgumsg.ref "$run.txt" && echo "### TMGU OK" || { echo "### TMGU DIFFERS"; exit 1; }
