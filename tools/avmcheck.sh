#!/bin/sh
# Обработка сбоев МЛ в АВМЛ (sim/avm.py) и МД в АВМД (sim/avmd.py), разбор карт
# в СЛОЙКЕ (sim/slojka.py) на случайных данных: собранный модуль против прежнего.
# Протоколы велики, поэтому в репозитории их контрольные суммы; при расхождении
# смотреть diff с протоколом старого образа (build/run-avm.txt и т. п.).
#   tools/avmcheck.sh          - образ build/2053.bin против sim/{avm,avmd,slojka}.sum
#   MODS=slojka tools/avmcheck.sh - только этот модуль
#   tools/avmcheck.sh --save   - записать суммы
#   IMAGE=образ TABS=каталог tools/avmcheck.sh ... - другая сборка (рядом с
#   каталогом TABS должен лежать каталог lst)
cd "$(dirname "$0")/.." || exit 1
ok=1
for m in ${MODS:-avm avmd slojka}; do
    run=$PWD/build/run-$m${1:+-save}
    sim/$m.py "${IMAGE:-build/2053.bin}" "${TABS:-build/tab}" "$run" > "$run.txt" 2> "$run.err" || {
        tail -3 "$run.err"; echo "### $m FAILED"; ok=0; continue; }
    grep "ВЫХОД НЕТ" "$run.txt" && { echo "### $m FAILED: есть случаи без выхода"; ok=0; continue; }
    sum=$(sha256sum < "$run.txt" | cut -d' ' -f1)
    if [ "$1" = --save ]; then
        echo "$sum" > sim/$m.sum
    elif [ "$sum" != "$(cat sim/$m.sum)" ]; then
        echo "### $m DIFFERS ($run.txt)"; ok=0
    fi
done
[ $ok = 1 ] || exit 1
[ "$1" = --save ] && echo "### AVM REFERENCE SAVED" || echo "### AVM OK"
