#!/bin/sh
# Э70 (обмен с внешней памятью) на область архива в РЕЗАРХе с подставленными
# таблицами архива (sim/rezarkh.py) против эталона sim/rezarkh.ref.
#   tools/rezarkhcheck.sh          - образ build/2053.bin
#   tools/rezarkhcheck.sh --save   - записать эталон
#   IMAGE=образ TABS=каталог tools/rezarkhcheck.sh ... - другая сборка
cd "$(dirname "$0")/.." || exit 1
run=$PWD/build/run-rezarkh${1:+-save}
sim/rezarkh.py "${IMAGE:-build/2053.bin}" "${TABS:-build/tab}" "$run" > "$run.txt" 2> "$run.err" || {
    tail -3 "$run.err"; echo "### REZARKH FAILED"; exit 1; }
[ "$1" != --save ] || { cp "$run.txt" sim/rezarkh.ref; echo "### REZARKH REFERENCE SAVED"; exit 0; }
diff sim/rezarkh.ref "$run.txt" && echo "### REZARKH OK" || { echo "### REZARKH DIFFERS"; exit 1; }
