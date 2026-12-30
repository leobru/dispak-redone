#!/bin/bash
# Программа РАЗМЕС (разметка магнитных лент ЕС-5017) - src/fmt.be: сценарии sim/fmtdeck.py против эталона sim/fmt-out.ref.
# Решается в SIMH собранной ОС по РЗЕ и ЗРА; сбои ленты вносятся точками останова. Около минуты.
# Сравниваются пульт, протокол разметки, порядок движений ленты и записанный образ (зоны и маркеры).
#   tools/fmtcheck.sh          - транслировать, собрать программу, прогнать все сценарии
#   tools/fmtcheck.sh --save   - записать эталон
#   ONLY="чистая повтор"       - только эти (без сравнения целиком: выдача в build/fmt/ИМЯ.out)
#   PROG=файл TAB=файл         - готовая программа (tools/itoglink.py) и таблица ее меток вместо сборки
#   JOBS=                      - сколько прогонов сразу (по умолчанию половина процессоров)
#   BESM6=файл                 - другой эмулятор. Стирание на ЕС-5017 должно уводить ленту от начала (besm6_mg.c).
cd "$(dirname "$0")/.." || exit 1
top=$PWD run=$PWD/build/fmt
mkdir -p "$run/scr"
[ -n "$PROG" ] || { nice make build/lst/fmt.lst > "$run/make.log" 2>&1 && grep -aq 'ОШИБОК=0000' build/lst/fmt.lst ||
    { echo "### FMT: ошибки трансляции"; exit 1; }; tools/itoglink.py --one РАЗМЕС 2 "$run/prog.bin"; } || exit 1
export TAB=${TAB:-build/tab/fmt.tab}
python3 sim/fmtdeck.py build/2053.bin "$run/2153.bin" "${PROG:-$run/prog.bin}" || exit 1
one() {
    python3 sim/fmtdeck.py --scr "$run/scr" ../../fmt "$TAB" "$1"
    rm -f "$run/$1.out"
    d=$top/build/run-fmt/$1; mkdir -p "$top/build/run-fmt"
    RUNDIR=$d nice sim/prik.sh "$run/scr/$1.scr" > /dev/null || { echo "### $1: сбой прогона" > "$run/$1.out"; return; }
    { echo "== $1"
      # пульт; команды движения ленты
      sed -n '/#### РЗЕ/,$p' "$d/prik.norm" | sed -E 's/:?:?:? *::: .*//' | grep -av '^ *[0-9]* *$\|DBG\|^%SIM\|^Точка\|^Step' | sed -E 's/ M=[0-9]*$/ M=*/; s/^[0-7]+: *\t//'
      echo "-- движения"; grep -aoE '::: MG40: command [0-7]+(, [a-z]+)?' "$d/sim.out" | cut -d' ' -f4- | uniq -c | awk '{printf "%s%s", (n++ % 10 ? "; " : n > 1 ? "\n" : ""), $2 $3 ($1 > 1 ? " x" $1 : "")} END {print ""}' 
      echo "-- печать"; grep -v '^ *$' "$d/output.norm" | sed '/АВВД \|КОНЕЦ ЗАДАЧИ/,$d' | cut -c1-128
      echo "-- лента"; python3 sim/fmtdeck.py --tap "$d/tape.tap"; } > "$run/$1.out"
}
export -f one; export top run
all=$(python3 sim/fmtdeck.py --scr)
one чистая
# лента не ушла от начала - эмулятор не ведет стирание, остальные ждали бы долго
grep -aq 'НЕТ СТИРАНИЯ' "$run/чистая.out" && {
    echo "### FMT SKIPPED: стирание на ЕС-5017 в этом SIMH не двигает ленту (besm6_mg.c)"; exit 0; }
echo ${ONLY:-${all#чистая }} | tr ' ' '\n' | xargs -P "${JOBS:-$((($(nproc) + 1) / 2))}" -I{} bash -c 'one {}'
if [ -n "$ONLY" ]; then grep -a '^### ' $(printf "$run/%s.out " $ONLY); exit 0; fi
for s in $all; do cat "$run/$s.out"; done > "$run/all.norm"
grep -a '^### ' "$run/all.norm" && { echo "### FMT FAILED"; exit 1; }
if [ "$1" = --save ]; then
    cp "$run/all.norm" sim/fmt-out.ref; echo "### FMT REFERENCE SAVED"
elif diff -a sim/fmt-out.ref "$run/all.norm" > "$run/diff"; then
    echo "### FMT OK"
else
    head -20 "$run/diff"; echo "### FMT DIFFERS (build/fmt/diff)"; exit 1
fi
