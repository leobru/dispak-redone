#!/bin/bash
# Программа ПРОАРХ (кто использует архив) - src/proarx.be: состояния ОС из sim/prodeck.py
# против эталона sim/pro-out.ref. Решается эмулятором dispak. Несколько секунд.
#   tools/procheck.sh           - транслировать, собрать программу (tools/itoglink.py --one), проверить все случаи
#   tools/procheck.sh --save    - записать эталон
#   PROG=файл                   - готовая зона программы вместо сборки
#   FUZZ=число SEED=число       - вместо них случайные состояния, без сравнения: выдача в PRORUN/all.norm,
#                                 сличать с другим вариантом программы (PROG=, PRORUN=другой каталог в build)
#   JOBS=                       - сколько задач сразу (по умолчанию половина процессоров)
cd "$(dirname "$0")/.." || exit 1
run=$PWD/${PRORUN:-build/pro}
export SYS=${BESM6_PATH:-/usr/local/share/besm6}
rm -rf "$run"; mkdir -p "$run"
if [ -z "$PROG" ]; then
    BESM6_PATH=$SYS nice make build/lst/proarx.lst > "$run/make.log" 2>&1 && grep -q 'ОШИБОК=0000' build/lst/proarx.lst ||
        { echo "### PRO: ошибки трансляции"; exit 1; }
    PROG=$run/prog.bin
    tools/itoglink.py --one ПРОАРХ 1 "$PROG" || exit 1
fi
sim/prodeck.py "$run" "$PROG" ${FUZZ:+"$FUZZ" "${SEED:-1}"} || exit 1
cd "$run" || exit 1
one() {
    { echo "== $1"
      env $(cat $1/env) BESM6_PATH=$PWD/$1:$PWD/prog:$SYS nice timeout 20 dispak -p --no-insn-check pass.job 2>&1 | head -c 200000
      [ "${PIPESTATUS[0]}" = 0 ] || echo "### $1: TIMEOUT или ошибка"; } > "$1.out"
    sed -i 's/^ [0-7]\{5\}  00 07\([0-7]\) [0-7]*/ -----  00 07\1 ----/' "$1.out"   # адреса - дело раскладки
}
export -f one
find . -mindepth 2 -name 2053 -printf '%h\n' | sort | xargs -P "${JOBS:-$((($(nproc) + 1) / 2))}" -I{} bash -c 'one $(basename {})'
cat *.out > all.norm
cd ../.. || exit 1
[ -n "$FUZZ" ] && { echo "### PRO FUZZ $run/all.norm"; exit 0; }
grep '^### ' build/pro/all.norm && { echo "### PRO FAILED"; exit 1; }
if [ "$1" = --save ]; then
    cp build/pro/all.norm sim/pro-out.ref; echo "### PRO REFERENCE SAVED"
elif diff sim/pro-out.ref build/pro/all.norm > build/pro/diff; then
    echo "### PRO OK"
else
    head -20 build/pro/diff; echo "### PRO DIFFERS (build/pro/diff)"; exit 1
fi
