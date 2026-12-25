#!/bin/bash
# Таблицы статистики ВЫДАЧ1 (программа СБОР80): колоды sim/vyddeck.py против эталона
# sim/vyd-out.ref. Это программа задачи, от ядра она не зависит, поэтому решается
# эмулятором dispak, без загрузки ОС. Несколько секунд.
#   tools/vydcheck.sh          - сборка из build/dump и build/tab
#   tools/vydcheck.sh --save   - записать эталон
#   DUMP=, TABS=               - каталоги другой сборки
# Сколько команд ВЫДАЧ1 пройдено хоть одной колодой: build/vyd/cov
cd "$(dirname "$0")/.." || exit 1
run=$PWD/build/vyd
rm -rf "$run"; mkdir -p "$run"
sim/vyddeck.py "$run" || exit 1
cd "$run" || exit 1
for deck in *.job; do
    n=${deck%.job}
    mkdir "$n"
    (cd "$n" && timeout 20 dispak --no-insn-check --coverage=cov "../$deck" < /dev/null > out 2>&1 ||
        echo "### $n: TIMEOUT или ошибка") &
done
wait
for deck in *.job; do
    n=${deck%.job}
    echo "#### $n"
    # адрес Э74 - в самой колоде
    sed -E 's/^ [0-7]{5}  (00 074)/ *****  \1/' "$n/out"
done > all.norm
cat */cov | awk '$2 != "--"' | sort -u > cov
grep '^### ' all.norm && { echo "### VYD FAILED"; exit 1; }
cd ../.. || exit 1
if [ "$1" = --save ]; then
    cp build/vyd/all.norm sim/vyd-out.ref; echo "### VYD REFERENCE SAVED"
elif diff sim/vyd-out.ref build/vyd/all.norm > build/vyd/diff; then
    echo "### VYD OK"
else
    head -20 build/vyd/diff; echo "### VYD DIFFERS (build/vyd/diff)"; exit 1
fi
