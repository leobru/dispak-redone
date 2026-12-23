#!/bin/sh
# Обработка сбоев МЛ в АВМЛ на случайных данных (sim/avm.py): собранный модуль
# против образа с прежним модулем. Протокол велик, поэтому в репозитории его
# контрольная сумма; при расхождении смотреть diff с протоколом старого образа.
#   tools/avmcheck.sh          - образ build/2053.bin против sim/avm.sum
#   tools/avmcheck.sh --save   - записать сумму
#   IMAGE=образ TABS=каталог tools/avmcheck.sh ... - другая сборка (рядом с
#   каталогом TABS должен лежать каталог lst)
cd "$(dirname "$0")/.." || exit 1
run=$PWD/build/run-avm${1:+-save}
sim/avm.py "${IMAGE:-build/2053.bin}" "${TABS:-build/tab}" "$run" > "$run.txt" 2> "$run.err" || {
    tail -3 "$run.err"; echo "### AVM FAILED"; exit 1; }
! grep -q "НЕТ" "$run.txt" || { echo "### AVM: есть случаи без выхода"; exit 1; }
sum=$(sha256sum < "$run.txt" | cut -d' ' -f1)
[ "$1" != --save ] || { echo "$sum" > sim/avm.sum; echo "### AVM REFERENCE SAVED"; exit 0; }
[ "$sum" = "$(cat sim/avm.sum)" ] && echo "### AVM OK" || { echo "### AVM DIFFERS ($run.txt)"; exit 1; }
