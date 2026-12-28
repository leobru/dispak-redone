#!/bin/bash
# Таблицы статистики ВЫДАЧ1 (программа СБОР80): колоды sim/vyddeck.py против эталона
# sim/vyd-out.ref. Это программа задачи, от ядра она не зависит, поэтому решается
# эмулятором dispak, без загрузки ОС. Несколько секунд.
#   tools/vydcheck.sh          - сборка из build/dump и build/tab
#   tools/vydcheck.sh --save   - записать эталон
#   tools/vydcheck.sh nak [--save] - то же для НАКОПЛа: sim/nakdeck.py, sim/nak-out.ref
#   tools/vydcheck.sh zad [--save] - НАКЗАД: sim/zaddeck.py, sim/zad-out.ref; ответы диалога в ИМЯ.in
#   DUMP=, TABS=               - каталоги другой сборки
# Сколько команд ВЫДАЧ1 пройдено хоть одной колодой: build/vyd/cov
cd "$(dirname "$0")/.." || exit 1
name=vyd NAME=VYD
case $1 in
nak) name=nak NAME=NAK; shift ;;
zad) name=zad NAME=ZAD; shift ;;
esac
run=$PWD/build/$name
rm -rf "$run"; mkdir -p "$run"
sim/${name}deck.py "$run" || exit 1
cd "$run" || exit 1
for deck in *.job; do
    n=${deck%.job}
    mkdir "$n"
    in=/dev/null
    [ ! -f "$n.in" ] || in=../$n.in
    (cd "$n" && timeout 20 dispak -p --no-insn-check --coverage=cov "../$deck" < $in > out 2>&1 ||
        echo "### $n: TIMEOUT или ошибка") &
done
wait
for deck in *.job; do
    n=${deck%.job}
    echo "#### $n"
    # адрес Э74 - в самой колоде
    sed -E '/disk_close: bad/d; s/^ [0-7]{5}  (00 07[14])/ *****  \1/' "$n/out"
done > all.norm
cat */cov | awk '$2 != "--"' | sort -u > cov
grep '^### ' all.norm && { echo "### $NAME FAILED"; exit 1; }
cd ../.. || exit 1
if [ "$1" = --save ]; then
    cp build/$name/all.norm sim/$name-out.ref; echo "### $NAME REFERENCE SAVED"
elif diff sim/$name-out.ref build/$name/all.norm > build/$name/diff; then
    echo "### $NAME OK"
else
    head -20 build/$name/diff; echo "### $NAME DIFFERS (build/$name/diff)"; exit 1
fi
