#!/bin/bash
# Программа "ИТОГ" (статистика по задачам) - src/itog.be, src/nastr.be, src/schet.be: задания sim/itogdeck.py против эталона
# sim/itog-out.ref. От ядра не зависит, решается эмулятором dispak. Несколько секунд.
#   tools/itogcheck.sh          - транслировать три модуля, собрать программу (tools/itoglink.py), решить все задания
#   tools/itogcheck.sh --save   - записать эталон
#   PROG=файл                   - готовые шесть зон программы вместо сборки
#   NOSCHET=1                   - вместо СЧЕТа сразу конец задачи: покрытие НАСТРа, он стоит на том же месте (итог -
#                                 DIFFERS), потом tools/vydcov.py нас
#   JOBS=                       - сколько заданий сразу (по умолчанию половина процессоров)
# Длинные выдачи (больше 100 строк) в эталоне - началом и контрольной суммой; целиком они в build/itog/*.out.
# Команды, которых не прошло ни одно задание: tools/vydcov.py itog
cd "$(dirname "$0")/.." || exit 1
run=$PWD/build/itog
SYS=${BESM6_PATH:-/usr/local/share/besm6}
rm -rf "$run"; mkdir -p "$run"
if [ -z "$PROG" ]; then
    lsts="build/lst/itog.lst build/lst/nastr.lst build/lst/schet.lst"
    BESM6_PATH=$SYS nice make $lsts > "$run/make.log" 2>&1 &&
        [ "$(cat $lsts | grep -c 'ОШИБОК=0000')" = 3 ] || { echo "### ITOG: ошибки трансляции"; exit 1; }
    tools/itoglink.py --check || exit 1
    PROG=$run/prog.bin
    tools/itoglink.py "$PROG" || exit 1
fi
if [ -n "$NOSCHET" ]; then                  # в трех последних зонах везде Э74 (конец задачи)
    python3 -c 'import sys; b = open(sys.argv[1], "rb").read()[:3 * 6144]
open(sys.argv[1], "wb").write(b + (0o0074000000740000).to_bytes(6, "big") * 3072)' "$PROG"
fi
sim/itogdeck.py "$run" "$PROG" || exit 1
export BESM6_PATH=$run/disk:$SYS
cd "$run" || exit 1
cc -shared -fPIC -o fixdate.so ../../tools/fixdate.c || exit 1
export run
run1() {                                    # файл задания, ввод, имя: печать - на выход
    LD_PRELOAD=$run/fixdate.so TZ=UTC nice timeout 20 dispak -p --no-insn-check --coverage="$3.cov" "$1" < "$2" 2>&1 ||
        echo "### $3: TIMEOUT или ошибка"
}
one() {
    if [ -f "$1.ses" ]; then                # сеансы подряд на своих томах
        export BESM6_PATH=$run/$1/disk:$BESM6_PATH
        for in in "$1"/*.in; do
            echo "== $(tr '\n' ' ' < "$in" | cut -c1-150)"; run1 "$1.ses" "$in" "${in%.in}"
        done > "$1.out"
    else
        in=/dev/null; [ ! -f "$1.in" ] || in=$1.in
        [ ! -f "$1.date" ] || export FIXDATE_NOW=$(cat "$1.date")
        run1 "$1.job" "$in" "$1" > "$1.out"
    fi
    sed -i 's/^ [0-7]\{5\}  00 07\([14]\)/ -----  00 07\1/' "$1.out"   # адрес последней команды - дело раскладки
}
export -f one run1
ls *.job *.ses | sed 's/\.[a-z]*$//' | xargs -P "${JOBS:-$((($(nproc) + 1) / 2))}" -I{} bash -c 'one {}'
for out in *.out; do
    echo "#### ${out%.out}"
    if [ "$(wc -l < "$out")" -gt 100 ]; then
        head -n 30 "$out"; echo "... $(wc -l < "$out") строк, $(md5sum < "$out")"
    else
        cat "$out"
    fi
    grep '^### ' "$out"
done > all.norm
cat *.cov */*.cov | awk '$2 != "--"' | sort -u > cov
cd ../.. || exit 1
grep '^### ' build/itog/all.norm && { echo "### ITOG FAILED"; exit 1; }
if [ "$1" = --save ]; then
    cp build/itog/all.norm sim/itog-out.ref; echo "### ITOG REFERENCE SAVED"
elif diff sim/itog-out.ref build/itog/all.norm > build/itog/diff; then
    echo "### ITOG OK"
else
    head -20 build/itog/diff; echo "### ITOG DIFFERS (build/itog/diff)"; exit 1
fi
