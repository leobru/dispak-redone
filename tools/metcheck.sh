#!/bin/bash
# Программа МЕТКИ (метки в загрузочных модулях) - src/metki.be: диалоги sim/metdeck.py против эталона sim/met-out.ref.
# Решается эмулятором dispak на модулях тома 2113. Несколько секунд.
#   tools/metcheck.sh          - транслировать, собрать программу (tools/itoglink.py --one), провести все сеансы
#   tools/metcheck.sh --save   - записать эталон
#   PROG=файл START=адрес      - готовая программа вместо сборки и ее начало
#   FUZZ=число SEED=число      - вместо них случайные сеансы, без сравнения: выдача в METRUN/all.norm, сличать с другим
#                                вариантом программы (PROG=, METRUN=другой каталог в build)
#   JOBS=                      - сколько сеансов сразу (по умолчанию половина процессоров)
# Команды, которых не прошел ни один сеанс: tools/vydcov.py met (карта есть, если программа стоит с 1000)
cd "$(dirname "$0")/.." || exit 1
export run=$PWD/${METRUN:-build/met}
export SYS=${BESM6_PATH:-/usr/local/share/besm6}
rm -rf "$run"; mkdir -p "$run"
if [ -z "$PROG" ]; then
    BESM6_PATH=$SYS nice make build/lst/metki.lst > "$run/make.log" 2>&1 && grep -q 'ОШИБОК=0000' build/lst/metki.lst ||
        { echo "### MET: ошибки трансляции"; exit 1; }
    PROG=$run/prog.bin
    tools/itoglink.py --one МЕТКИ ${ZONES:-2} "$PROG" || exit 1
fi
sim/metdeck.py "$run" "$PROG" ${FUZZ:+"$FUZZ" "${SEED:-1}"} || exit 1
cd "$run" || exit 1
one() {
    { echo "== $1: $(tr '\n' '|' < "$1.in")"
      BESM6_PATH=$run/disk:$SYS nice timeout 20 dispak -p --no-insn-check --coverage="$1.cov" pass.job < "$1.in" 2>&1 | head -c 2000000
      [ "${PIPESTATUS[0]}" = 0 ] || echo "### $1: TIMEOUT или ошибка"; } > "$1.out"
    sed -i 's/^ [0-7]\{5\}  00 07\([0-7]\) [0-7]*/ -----  00 07\1 ----/' "$1.out"   # адреса - дело раскладки
}
export -f one
ls *.in | sed 's/\.in$//' | xargs -P "${JOBS:-$((($(nproc) + 1) / 2))}" -I{} bash -c 'one {}'
cat *.out > all.norm
cat *.cov | awk '$2 != "--"' | sort -u > cov
cd ../.. || exit 1
[ -n "$FUZZ" ] && { echo "### MET FUZZ $run/all.norm"; exit 0; }
grep -a '^### ' build/met/all.norm && { echo "### MET FAILED"; exit 1; }
if [ "$1" = --save ]; then
    cp build/met/all.norm sim/met-out.ref; echo "### MET REFERENCE SAVED"
elif diff -a sim/met-out.ref build/met/all.norm > build/met/diff; then
    echo "### MET OK"
else
    head -20 build/met/diff; echo "### MET DIFFERS (build/met/diff)"; exit 1
fi
