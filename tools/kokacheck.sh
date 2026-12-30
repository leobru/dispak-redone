#!/bin/bash
# Программа КОКА (проверка каталога областей архива) - src/koka.be: исправный и испорченные каталоги sim/kokadeck.py
# против эталона sim/koka-out.ref. От ядра не зависит, решается эмулятором dispak. Несколько секунд.
#   tools/kokacheck.sh          - транслировать, собрать программу (tools/itoglink.py --one), проверить все каталоги
#   tools/kokacheck.sh --save   - записать эталон
#   PROG=файл                   - готовая зона программы вместо сборки
#   FUZZ=число SEED=число       - вместо них случайно испорченные каталоги, без сравнения: выдача в KOKRUN/all.norm,
#                                 сличать с другим вариантом программы (PROG=, KOKRUN=другой каталог в build)
#   JOBS=                       - сколько задач сразу (по умолчанию половина процессоров)
cd "$(dirname "$0")/.." || exit 1
run=$PWD/${KOKRUN:-build/koka}
export SYS=${BESM6_PATH:-/usr/local/share/besm6}
rm -rf "$run"; mkdir -p "$run"
if [ -z "$PROG" ]; then
    BESM6_PATH=$SYS nice make build/lst/koka.lst > "$run/make.log" 2>&1 && grep -q 'ОШИБОК=0000' build/lst/koka.lst ||
        { echo "### KOKA: ошибки трансляции"; exit 1; }
    PROG=$run/prog.bin
    tools/itoglink.py --one КОКА 1 "$PROG" || exit 1
fi
sim/kokadeck.py "$run" "$PROG" ${FUZZ:+"$FUZZ" "${SEED:-1}"} || exit 1
cd "$run" || exit 1
one() {
    { echo "== $1"
      BESM6_PATH=$PWD/$1:$PWD/prog:$SYS nice timeout 20 dispak -p --no-insn-check pass.job 2>&1 | head -c 200000
      [ "${PIPESTATUS[0]}" = 0 ] || echo "### $1: TIMEOUT или ошибка"; } > "$1.out"
    sed -i 's/^ [0-7]\{5\}  00 07\([0-7]\) [0-7]*/ -----  00 07\1 ----/' "$1.out"   # адреса - дело раскладки
}
export -f one
find . -mindepth 2 -name 2054 -printf '%h\n' | sort | xargs -P "${JOBS:-$((($(nproc) + 1) / 2))}" -I{} bash -c 'one $(basename {})'
cat *.out > all.norm
cd ../.. || exit 1
[ -n "$FUZZ" ] && { echo "### KOKA FUZZ $run/all.norm"; exit 0; }
grep '^### ' build/koka/all.norm && { echo "### KOKA FAILED"; exit 1; }
if [ "$1" = --save ]; then
    cp build/koka/all.norm sim/koka-out.ref; echo "### KOKA REFERENCE SAVED"
elif diff sim/koka-out.ref build/koka/all.norm > build/koka/diff; then
    echo "### KOKA OK"
else
    head -20 build/koka/diff; echo "### KOKA DIFFERS (build/koka/diff)"; exit 1
fi
