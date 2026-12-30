#!/bin/bash
# Программа БЮДЖЕТ (сервис бюджетной системы) - src/budget.be: диалоги sim/buddeck.py против эталона sim/bud-out.ref.
# От ядра не зависит, решается эмулятором dispak. Несколько секунд.
#   tools/budcheck.sh          - транслировать, собрать программу (tools/itoglink.py --one), провести все сеансы
#   tools/budcheck.sh --save   - записать эталон
#   PROG=файл VLEVM=адрес      - готовые три зоны программы вместо сборки
#   FUZZ=число SEED=число      - вместо них случайные сеансы, без сравнения: выдача в $RUN/all.norm, сличать с другим
#                                вариантом программы (PROG=, VLEVM=, RUN=другой каталог в build)
#   JOBS=                      - сколько сеансов сразу (по умолчанию половина процессоров)
# После каждого сеанса печатаются изменившиеся слова четырех каталогов. Команды, которых не прошел ни один сеанс:
# tools/vydcov.py bud
cd "$(dirname "$0")/.." || exit 1
run=$PWD/${RUN:-build/bud}
SYS=${BESM6_PATH:-/usr/local/share/besm6}
rm -rf "$run"; mkdir -p "$run"
if [ -z "$PROG" ]; then
    BESM6_PATH=$SYS nice make build/lst/budget.lst > "$run/make.log" 2>&1 && grep -q 'ОШИБОК=0000' build/lst/budget.lst ||
        { echo "### BUD: ошибки трансляции"; exit 1; }
    PROG=$run/prog.bin
    tools/itoglink.py --one БЮДЖЕТ 2 "$PROG" || exit 1
    VLEVM=$(awk '$3 == "ВЛЭВМ" { print $1 }' build/tab/budget.tab)
fi
sim/buddeck.py "$run" "$PROG" "$VLEVM" || exit 1
export SYS run FIXDATE_NOW=503064000 TZ=UTC     # 10.12.85
cd "$run" || exit 1
cc -shared -fPIC -o fixdate.so ../../tools/fixdate.c || exit 1
cats() { for z in 0710 01464 01465 01466; do
    besmtool dump 2053 --start=$z --length=1 --to-file="$1/z" > /dev/null &&
        xxd -p -c6 "$1/z" | awk -v z=$z '{ printf "%s %04o %s\n", z, NR - 1, $1 }'; done; }
one() {
    export BESM6_PATH=$run/$1/disk:$SYS
    cats "$1" > "$1/was"
    for in in "$1"/*.in; do
        echo "== $1: $(tr '\n' '|' < "$in")"
        LD_PRELOAD=$run/fixdate.so nice timeout 10 dispak -p --no-insn-check --coverage="${in%.in}.cov" pass.job < "$in" 2>&1 | head -c 200000
        [ "${PIPESTATUS[0]}" = 0 ] || echo "### $in: TIMEOUT или ошибка"
        cats "$1" > "$1/now"; echo "-- каталоги"; diff "$1/was" "$1/now" | grep '^>'; mv "$1/now" "$1/was"
    done > "$1.out"
    sed -i 's/^ [0-7]\{5\}  00 07\([014]\) [0-7]*/ -----  00 07\1 ----/' "$1.out"   # адреса - дело раскладки
}
export -f one cats
ls -d */ | tr -d / | xargs -P "${JOBS:-$((($(nproc) + 1) / 2))}" -I{} bash -c 'one {}'
cat *.out > all.norm
cat */*.cov | awk '$2 != "--"' | sort -u > cov
cd ../.. || exit 1
[ -n "$FUZZ" ] && { echo "### BUD FUZZ $run/all.norm"; exit 0; }
grep '^### ' build/bud/all.norm && { echo "### BUD FAILED"; exit 1; }
if [ "$1" = --save ]; then
    cp build/bud/all.norm sim/bud-out.ref; echo "### BUD REFERENCE SAVED"
elif diff sim/bud-out.ref build/bud/all.norm > build/bud/diff; then
    echo "### BUD OK"
else
    head -20 build/bud/diff; echo "### BUD DIFFERS (build/bud/diff)"; exit 1
fi
