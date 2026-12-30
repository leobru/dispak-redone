#!/bin/bash
# Программа "МЕСЯЦ" (статистика по устройствам за месяцы) - src/mes86.be: задания и диалоги sim/mesdeck.py против эталона
# sim/mes-out.ref. От ядра не зависит, решается эмулятором dispak. Несколько секунд.
#   tools/mescheck.sh          - транслировать, собрать программу (tools/itoglink.py --one), решить все задания
#   tools/mescheck.sh --save   - записать эталон
#   PROG=файл [VLEVM=адрес]    - готовые три зоны программы вместо сборки; VLEVM - слово ЭВМ, у готовой 3123
#   JOBS=                      - сколько заданий сразу (по умолчанию половина процессоров)
# Выдачи длиннее 60 строк в эталоне - началом и контрольной суммой; целиком они в build/mes/*.out.
# Команды, которых не прошло ни одно задание: tools/vydcov.py mes
cd "$(dirname "$0")/.." || exit 1
run=$PWD/build/mes
SYS=${BESM6_PATH:-/usr/local/share/besm6}
rm -rf "$run"; mkdir -p "$run"
if [ -z "$PROG" ]; then
    BESM6_PATH=$SYS nice make build/lst/mes86.lst > "$run/make.log" 2>&1 && grep -q 'ОШИБОК=0000' build/lst/mes86.lst ||
        { echo "### MES: ошибки трансляции"; exit 1; }
    PROG=$run/prog.bin
    tools/itoglink.py --one МЕС86 3 "$PROG" || exit 1
    VLEVM=$(awk '$3 == "ВЛЭВМ" { print $1 }' build/tab/mes86.tab)
    # программа записывает на том лист 1 (ЗАПГП): слово ЭВМ и таблица групп за ним (301 слово) - только в нем
    ((8#$VLEVM >= 8#2000 && 8#$VLEVM + 301 <= 8#4000)) || { echo "### MES: ВЛЭВМ $VLEVM не в листе 1"; exit 1; }
fi
sim/mesdeck.py "$run" "$PROG" "${VLEVM:-3123}" || exit 1
export BESM6_PATH=$run/disk:$SYS
cd "$run" || exit 1
cc -shared -fPIC -o fixdate.so ../../tools/fixdate.c || exit 1
export run FIXDATE_NOW=503064000 TZ=UTC     # 10.12.85
run1() {                                    # файл задания, ввод, имя: печать - на выход
    LD_PRELOAD=$run/fixdate.so nice timeout 20 dispak -p --no-insn-check --coverage="$3.cov" "$1" < "$2" 2>&1 ||
        echo "### $3: TIMEOUT или ошибка"
}
one() {
    if [ -f "$1.ses" ]; then                # сеансы подряд на своем томе
        export BESM6_PATH=$run/$1/disk:$BESM6_PATH
        for in in "$1"/*.in; do
            echo "== $(tr '\n' ' ' < "$in" | cut -c1-150)"; run1 "$1.ses" "$in" "${in%.in}"
        done > "$1.out"
    else
        run1 "$1.job" /dev/null "$1" > "$1.out"
    fi
    sed -i 's/^ [0-7]\{5\}  00 07\([14]\) [0-7]*/ -----  00 07\1 ----/' "$1.out"   # адреса - дело раскладки
}
export -f one run1
ls *.job *.ses | sed 's/\.[a-z]*$//' | xargs -P "${JOBS:-$((($(nproc) + 1) / 2))}" -I{} bash -c 'one {}'
for out in *.out; do
    echo "#### ${out%.out}"
    if [ "$(wc -l < "$out")" -gt 60 ]; then
        head -n 60 "$out"; echo "... $(wc -l < "$out") строк, $(md5sum < "$out")"
    else
        cat "$out"
    fi
    grep '^### ' "$out"
done > all.norm
cat *.cov */*.cov | awk '$2 != "--"' | sort -u > cov
cd ../.. || exit 1
grep '^### ' build/mes/all.norm && { echo "### MES FAILED"; exit 1; }
if [ "$1" = --save ]; then
    cp build/mes/all.norm sim/mes-out.ref; echo "### MES REFERENCE SAVED"
elif diff sim/mes-out.ref build/mes/all.norm > build/mes/diff; then
    echo "### MES OK"
else
    head -20 build/mes/diff; echo "### MES DIFFERS (build/mes/diff)"; exit 1
fi
