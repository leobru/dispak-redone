#!/bin/bash
# Программа "ИТОГ" (статистика по задачам) со СЧЕТом из src/schet.be: задания sim/itogdeck.py против эталона
# sim/itog-out.ref. От ядра не зависит, решается эмулятором dispak. Несколько секунд.
#   tools/itogcheck.sh          - транслировать СЧЕТ, собрать программу (tools/itoglink.py), решить все задания
#   tools/itogcheck.sh --save   - записать эталон
#   PROG=файл                   - готовые шесть зон программы вместо сборки
#   JOBS=                       - сколько заданий сразу (по умолчанию половина процессоров)
# Длинные выдачи (больше 100 строк) в эталоне - началом и контрольной суммой; целиком они в build/itog/*.out.
# Команды СЧЕТа, которых не прошло ни одно задание: tools/vydcov.py itog
cd "$(dirname "$0")/.." || exit 1
run=$PWD/build/itog
SYS=${BESM6_PATH:-/usr/local/share/besm6}
rm -rf "$run"; mkdir -p "$run"
if [ -z "$PROG" ]; then
    BESM6_PATH=$SYS nice make build/lst/schet.lst > "$run/make.log" 2>&1 &&
        grep -q 'ОШИБОК=0000' build/lst/schet.lst || { echo "### ITOG: ошибки трансляции"; exit 1; }
    tools/itoglink.py --check || exit 1
    PROG=$run/prog.bin
    tools/itoglink.py "$PROG" || exit 1
fi
sim/itogdeck.py "$run" "$PROG" || exit 1
export BESM6_PATH=$run/disk:$SYS
cd "$run" || exit 1
one() {
    in=/dev/null
    [ ! -f "$1.in" ] || in=$1.in
    nice timeout 20 dispak -p --no-insn-check --coverage="$1.cov" "$1.job" < $in > "$1.out" 2>&1 ||
        echo "### $1: TIMEOUT или ошибка" >> "$1.out"
    sed -i 's/^ [0-7]\{5\}  00 074 0000/ -----  00 074 0000/' "$1.out"   # адрес последней команды - дело раскладки
}
export -f one
ls *.job | sed 's/\.job$//' | xargs -P "${JOBS:-$((($(nproc) + 1) / 2))}" -I{} bash -c 'one {}'
for out in *.out; do
    echo "#### ${out%.out}"
    if [ "$(wc -l < "$out")" -gt 100 ]; then
        head -n 30 "$out"; echo "... $(wc -l < "$out") строк, $(md5sum < "$out")"
    else
        cat "$out"
    fi
    grep '^### ' "$out"
done > all.norm
cat *.cov | awk '$2 != "--"' | sort -u > cov
cd ../.. || exit 1
grep '^### ' build/itog/all.norm && { echo "### ITOG FAILED"; exit 1; }
if [ "$1" = --save ]; then
    cp build/itog/all.norm sim/itog-out.ref; echo "### ITOG REFERENCE SAVED"
elif diff sim/itog-out.ref build/itog/all.norm > build/itog/diff; then
    echo "### ITOG OK"
else
    head -20 build/itog/diff; echo "### ITOG DIFFERS (build/itog/diff)"; exit 1
fi
