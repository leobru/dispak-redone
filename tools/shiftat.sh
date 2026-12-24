#!/bin/sh
# Поиск скрытых ссылок на адреса: собрать ОС со вставкой пустых слов в модуль и загрузить.
#   tools/shiftat.sh МОДУЛЬ N МЕТКА...     напр. tools/shiftat.sh disp70 1 ШИФРАЦ ТАС ВЫЗОВ
# Для каждой МЕТКИ (до 6 сразу) - своя копия дерева build/shift-МОДУЛЬ-K, в src/МОДУЛЬ.be
# перед строкой с меткой вставлено N слов ПАМ; печатается «МЕТКА: OK» или «НЕ РАБОТАЕТ»
# (напечаталась ли sim/prime.job). МЕТКА "-" - без вставки. Все метки после
# вставки сдвинуты (SRC=КАТАЛОГ - взять исходники оттуда, а не из src: так ищут, где
# надо вернуть слово, чтобы сокращенный модуль снова заработал), так что граница между OK и отказом указывает на виноватое слово.
# TEST='КОМАНДА' - вместо sim/run.sh sim/prime.job; выполняется в копии дерева с RUNDIR,
# «OK» - код возврата 0.  Напр. TEST='sim/term.sh consuls'.
cd "$(dirname "$0")/.." || exit 1
mod=$1 n=$2; shift 2
k=0
for l; do
    k=$((k + 1))
    (
    d=$PWD/build/shift-$mod-$k
    mkdir -p "$d/build"
    rm -rf "$d/src"
    cp -pr "${SRC:-src}" "$d/src"
    cp -pr sim tools Makefile *.pl *.py *.src prn.sh labels.base "$d/"
    cp -pr build/lst build/tab build/job build/disk build/dump build/modloc.txt build/sbor2053.orig "$d/build/"
    cd "$d" || exit 1
    if [ "$l" != - ]; then
        awk -v l="$l" -v n="$n" '!f && $1 == l && /^[^ \t*]/ {print "\tпам\t" n; f = 1} {print} END {exit !f}' src/$mod.be > new.be ||
            { echo "$l: нет такой метки"; exit; }
        mv new.be src/$mod.be
    fi
    for f in src/*.be; do cmp -s "$f" "../../src/${f##*/}" || touch "$f"; done
    make build > make.log 2>&1
    bad=$(grep -L 'ОШИБОК=0000' build/lst/*.lst)
    [ -z "$bad" ] || { echo "$l: ошибки сборки $bad"; exit; }
    export TIMEOUT=${TIMEOUT:-25} RUNDIR=$d/run
    if [ -n "$TEST" ]; then
        TIMEOUT=$TIMEOUT sh -c "$TEST" > run.log 2>&1
    else
        sim/run.sh sim/prime.job > run.log 2>&1
        grep -q 'КОНЕЦ ЗАДАЧИ' run/output.txt 2>/dev/null
    fi && echo "$l: OK" || echo "$l: НЕ РАБОТАЕТ"
    rm -f run/*.bin
    ) &
done
wait
