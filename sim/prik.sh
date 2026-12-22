#!/bin/sh
# Директивы оператора по сценарию sim/prik.scr на собранном 2053.bin
# (проверка ПРИК1-ПРИК8). Протокол пульта - sim/run/prik.txt, он же
# без времени и даты - sim/run/prik.norm.
#   sim/prik.sh [сценарий]
# RUNDIR=каталог - прогон там вместо sim/run.
# EXTRA=файл - команды SIMH в конец прогона (отладка: e, set cpu debug).
set -e
here=$(cd "$(dirname "$0")" && pwd)
scr=$(realpath "${1:-$here/prik.scr}")
ini=$here/prik.ini
. "$here/setup.sh"
touch input.txt
{
    cat boot.ini
    grep -v '^#' "$scr" | while IFS= read -r line; do
        [ -n "$line" ] || continue
        case $line in
        @job\ *)
            # Ввод колоды с ФС8, как в boot.ini.
            job=${line#@job }
            cp "$here/$job" .
            printf 'det fs0\nat -t fs0 %s\nd 6 1\nd 5 10\nset cpu req\nstep 20000000\n' "$job" ;;
        @onl)
            # Включение АЦПУ (ONL A0), как в boot.ini.
            printf 'd 6 10\nd 5 1\nset cpu req\nstep 20000000\n' ;;
        @pult\ *)
            # Приказ с тумблерных регистров пульта: номер, ТР5, ТР4 (восьм.).
            set -- ${line#@pult }
            printf 'echo\necho #### ПУЛЬТ %s %s %s\nd 6 %s\nd 5 %s\nd 4 %s\nset cpu req\nstep 20000000\n' \
                "$1" "$2" "${3:-0}" "$1" "$2" "${3:-0}" ;;
        @step\ *)
            printf 'step %s\n' "${line#@step }" ;;
        @set\ *)
            # Запись в ячейку: @set ИМЯ ЗНАЧЕНИЕ (восьм.); вместо имени может
            # быть восьмеричный адрес. Имя ищется
            # в ДИСП70 (там Е-константы, повторяемые модулями), затем в
            # остальных модулях - оно должно быть единственным.
            set -- ${line#@set }
            case $1 in *[!0-7]*) ;; *) printf 'd %s %s\n' "$1" "$2"; continue ;; esac
            addr=$(grep -a " $1 entry ДИСП70\$" "$top"/build/tab/disp70.tab | cut -d' ' -f1)
            [ -n "$addr" ] || addr=$(cat "$top"/build/tab/*.tab |
                grep -a " $1 entry " | cut -d' ' -f1 | sort -u)
            case $addr in
            *[!0-7]*|'') echo "### NO SYMBOL $1" >&2; exit 1 ;;
            esac
            printf 'd %s %s\n' "$addr" "$2" ;;
        @fill\ *)
            # @fill АДРЕС ШАГ ЧИСЛО ЗНАЧЕНИЕ (число десятичное, остальное восьм.)
            set -- ${line#@fill }
            a=$((0$1)); n=0
            while [ $n -lt "$3" ]; do
                printf 'd %o %s\n' "$a" "$4"; a=$((a + 0$2)); n=$((n + 1))
            done ;;
        @drum\ *)
            # Первый сектор зоны барабана 2 заново: @drum ЗОНА СЛОВО0 СЛОВО1
            # (восьм.), остальные слова - 0. Второе служебное слово - сумма
            # слов, свернутая циклически по 12 разрядов.
            set -- ${line#@drum }
            z=$((0$1 * 1032)); c=$((0$2 + 0$3))
            while [ $c -gt 4095 ]; do c=$(((c & 4095) + (c >> 12))); done
            printf 'd drum1 %o 1%016o\n' $((z + 1)) $c
            printf 'd drum1 %o-%o 20000000000000000\n' $((z + 8)) $((z + 263))
            printf 'd drum1 %o 2%016o\n' $((z + 8)) $((0$2)) $((z + 9)) $((0$3)) ;;
        *)
            printf 'echo\necho #### %s\nsend "%s\\r"\nstep 20000000\n' "$line" "$line" ;;
        esac
    done
    [ -n "$EXTRA" ] && cat "$EXTRA"
    echo quit
} > prik-run.ini
timeout "${TIMEOUT:-300}" "$besm6" prik-run.ini < /dev/null > sim.out 2>&1 || {
    tail -c 600 sim.out; echo "### PRIK TIMEOUT"; exit 1; }
sed -n '/^### BOOTED/,$p' sim.out | grep -av -e '^Step expired' -e '^\./prik-run.ini-' -e '^Unit not attached' | tr -d '\r' > prik.txt
sed -E -e 's/[0-9]{2}\.[0-9]{2}\.[0-9]{2}/HH.MM.SS/g' \
    -e 's/[0-9]{2}\.[0-9]{2}( M=)/HH.MM\1/g' \
    -e 's/(Д.T.:|BPEMЯ:|B.EM.:)[^ ]*/\1*/g' prik.txt > prik.norm
sed -E -e 's/[0-9]{2}\.[0-9]{2}\.[0-9]{2}/HH.MM.SS/g' \
    -e 's/^( СНЯТА ОПЕРАТОРОМ +).*/\1*/' \
    -e '/^ +АП +Э +РК /{n;s/^([0-7]{5} [0-7]{5} )[0-7]{5}/\1*****/}' output.txt > output.norm
echo "### PRIK DONE"
