#!/bin/sh
# Проверка экстракода печати Э64: колоды sim/e64deck.py решаются на собранном
# 2053.bin, печать сравнивается с эталоном sim/e64-out.ref.
#   tools/e64check.sh         - прогон и сравнение
#   tools/e64check.sh --save  - прогон и запись эталона
# IMAGE=образ - другой образ вместо build/2053.bin.
# Колоды идут одновременно, каждая в своей копии sim (build/e64/ИМЯ/sim).
cd "$(dirname "$0")/.." || exit 1
image=$(realpath "${IMAGE:-build/2053.bin}")
work=$PWD/build/e64
rm -rf "$work"
mkdir -p "$work"
sim/e64deck.py "$work" || exit 1
run() {
    n=$(basename "$1" .job)
    mkdir -p "$work/$n/sim"
    cp sim/*.sh sim/*.ini sim/boot_dispak.b6 "$work/$n/sim/"
    # Ввод в неудачный момент искажается (STYLE.md), поэтому одна попытка ещё.
    for try in 1 2; do
        IMAGE=$image TIMEOUT=${TIMEOUT:-60} "$work/$n/sim/run.sh" "$1" > "$work/$n.log" 2>&1
        grep -q '^### PRINTED' "$work/$n.log" && return
        echo "#### $n: попытка $try не удалась"
    done
}
for deck in "$work"/*.job; do run "$deck" & done
wait
for deck in "$work"/*.job; do
    n=$(basename "$deck" .job)
    grep -q '^### PRINTED' "$work/$n.log" || { echo "### E64 $n FAILED"; continue; }
    echo "#### $n"
    # Время и дата - из часов хоста; сумматор и РМР после Э64 не определены
    # (КОНЕЦ ЗАДАЧИ), авост ДАЙ МЕТРЫ асинхронный.
    sed -E -e 's/[0-9]{2}\.[0-9]{2}\.[0-9]{2}/DD.DD.DD/g' \
        -e 's/^( ДАЙ МЕТРЫ АЦПУ! +| КОНЕЦ ЗАДАЧИ +).*/\1*/' \
        "$work/$n/sim/run/output.txt"
done > "$work/all.norm"
grep '^### ' "$work/all.norm"
grep -q '^### ' "$work/all.norm" && exit 1
if [ "$1" = --save ]; then
    cp "$work/all.norm" sim/e64-out.ref
    echo "### E64 REFERENCE SAVED"
    exit 0
fi
diff sim/e64-out.ref "$work/all.norm" && echo "### E64 OK" || { echo "### E64 DIFFERS"; exit 1; }
