#!/bin/sh
# Директивы оператора по сценарию sim/prik.scr на собранном 2053.bin
# (проверка ПРИК1-ПРИК8). Протокол пульта - sim/run/prik.txt, он же
# без времени и даты - sim/run/prik.norm.
#   sim/prik.sh [сценарий]
# RUNDIR=каталог - прогон там вместо sim/run.
# TTY=вид - другой терминал вместо видеотона на пульте (образ правится в копии):
#   tt - пульт-телетайп (sim/teletype.scr);
#   as - ОТАС за аппаратурой сопряжения (ТМГУ НЕТ), tty11;
#   tmgu - он же за концентратором ТМГУ (ТЕРМАС); TRACE=1 - обмен в log.txt
#   (разбор - sim/tmgu_decode.py);
#   vidi, consul - пульт прежний, а строка @line сценария переводит клавиатуру
#   на T031 (tty25): видеотон на канале КОНСУЛА или КОНСУЛ.
# VK='\r' (Ctrl-M, 015) или '\n' (Ctrl-J, 012) - строки кончаются этим знаком
#   вместо ЕТХ; для РИНа (TYPE=Р) после НУС - всегда '\r'.
# EXTRA=файл - команды SIMH в конец прогона (отладка: e, set cpu debug).
set -e
here=$(cd "$(dirname "$0")" && pwd)
scr=$(realpath "${1:-$here/prik.scr}")
ini=$here/prik.ini
. "$here/setup.sh"
touch input.txt
rm -f prik.txt prik.norm output.norm   # после TIMEOUT не сравнить бы прежние
pace=20000000 vk=$VK delay=    # delay - пауза между знаками на линиях КОНСУЛА
case ${TTY:=} in
'') ;;
tt) # Телетайп печатает заставку русскими Н и М, видеотон - латинскими.
    "$here/ttline.py" 2053.bin 2053.bin
    sed -i 's/^load boot_dispak/set tty1 tt\n&/; s/^expect .*/expect -r "2(H|Н)(M|М)Б.*\\n"/' boot.ini ;;
as) "$here/muxvt.py" 2053.bin 2053.bin 13
    sed -i "s/^set tty turbo=on/&\nset tty mux/; s/^attach tty1 console/set tty11 mux\nattach tty11 console/
        s/^set tty1 authbs/set tty11 authbs/; s/^set -n tty1 /set -n tty11 /" boot.ini
    printf 'send "\\r"\nstep 20000000\n' >> boot.ini ;;
tmgu) # Терминал за концентратором ТМГУ (ТЕРМАС), тоже tty11.
    "$here/muxvt.py" 2053.bin 2053.bin 13
    "$here/tmgu.py" 2053.bin 2053.bin
    sed -i "s/^set tty turbo=on/&\nset tty tmgu${TRACE:+trace}/; s/^attach tty1 console/set tty11 mux\nattach tty11 console/
        s/^set tty1 authbs/set tty11 authbs/; s/^set -n tty1 /set -n tty11 /" boot.ini
    printf 'step 20000000\nsend "\\r"\nstep 20000000\n' >> boot.ini ;;
vidi) "$here/consuls.py" 2053.bin 2053.bin; delay='delay=300000 ' ;;
consul) "$here/consuls.py" 2053.bin 2053.bin --consul; delay='delay=300000 ' ;;
*) echo "### TTY=$TTY?" >&2; exit 1 ;;
esac
# Адрес имени: ДИСП70 (там Е-константы, повторяемые модулями), затем остальные
# модули - оно должно быть единственным.
entry() { grep -a " $2 entry " "$top/build/tab/$1.tab" | cut -d' ' -f1; }
symbol() {
    addr=$(grep -a " $1 entry ДИСП70\$" "$top"/build/tab/disp70.tab | cut -d' ' -f1)
    [ -n "$addr" ] || addr=$(cat "$top"/build/tab/*.tab |
        grep -a " $1 entry " | cut -d' ' -f1 | sort -u)
    case $addr in
    *[!0-7]*|'') echo "### NO SYMBOL $1" >&2; exit 1 ;;
    esac
}
{
    cat boot.ini
    grep -v '^#' "$scr" | while IFS= read -r line; do
        [ -n "$line" ] || continue
        case $line in
        @job\ *)
            # Ввод колоды с ФС8, как в boot.ini: @job ФАЙЛ [ШАГОВ]. Ввод должен
            # уложиться в один step: остановка SIMH посреди него портит колоду.
            set -- ${line#@job }
            job=$1
            cp "$here/$job" .
            printf 'det fs0\nat -t fs0 %s\nd 6 1\nd 5 10\nset cpu req\nstep %s\n' "$job" "${2:-20000000}" ;;
        @pace\ *)
            # Шагов на каждую следующую директиву.
            pace=${line#@pace } ;;
        @line)
            # Раньше tty25 не включать: обе линии разбирали бы один ввод.
            type=vt; [ "$TTY" = vidi ] || type=consul
            case $TTY in vidi|consul)
                printf 'attach tty1 none\nset tty25 %s\nset tty25 authbs\nattach tty25 console\nsend "\\r"\nstep 20000000\n' $type ;;
            esac ;;
        @type)
            # TYPE=Э|D|Р - объявить терминал Электроникой, VDT-52130 или РИНом.
            [ -z "$TYPE" ] || {
                case $TTY in vidi|consul) n=31 ;; *) n=1 ;; esac
                printf 'send %s"НУС %s %s\\r"\nstep %s\n' "$delay" $n "$TYPE" "$pace"; }
            [ "$TYPE" != Р ] || vk='\r' ;;
        @onl)
            # Включение АЦПУ (ONL A0), как в boot.ini.
            printf 'd 6 10\nd 5 1\nset cpu req\nstep 20000000\n' ;;
        @pult\ *)
            # Приказ с тумблерных регистров пульта: номер, ТР5, ТР4 (восьм.).
            set -- ${line#@pult }
            printf 'echo\necho #### ПУЛЬТ %s %s %s\nd 6 %s\nd 5 %s\nd 4 %s\nset cpu req\nstep 20000000\n' \
                "$1" "$2" "${3:-0}" "$1" "$2" "${3:-0}" ;;
        @send\ *)
            # Знаки без конца строки: @send ТЕКСТ
            printf 'send "%s"\nstep %s\n' "${line#@send }" "$pace" ;;
        @key\ *)
            # Код с телетайпа, которого SIMH не передает: @key КОД (восьм.). Код
            # пробела подменяется в М15 на входе РКУ1 (МОТТ), до разбора.
            a=$(awk '$3 == "РКУ1" {print $1}' "$top/build/tab/mott.tab")
            printf 'break %s\nsend " "\nstep %s\nd M15 %s\nnobreak %s\nstep %s\n' \
                "$a" "$pace" "${line#@key }" "$a" "$pace" ;;
        @step\ *)
            printf 'step %s\n' "${line#@step }" ;;
        @simh\ *)
            # Команда SIMH как есть (отладка): @simh break 76717
            printf '%s\n' "${line#@simh }" ;;
        @set\ *)
            # Запись в ячейку: @set ИМЯ ЗНАЧЕНИЕ (восьм.); вместо имени может
            # быть восьмеричный адрес.
            set -- ${line#@set }
            case $1 in *[!0-7]*) ;; *) printf 'd %s %s\n' "$1" "$2"; continue ;; esac
            symbol "$1"
            printf 'd %s %s\n' "$addr" "$2" ;;
        @page\ *)
            # Слово нерезидента, лежащего в памяти: @page СТРАНИЦА МОДУЛЬ
            # ИМЯ[+N] ЗНАЧЕНИЕ (восьм.); МОДУЛЬ - имя файла в build/tab.
            set -- ${line#@page }
            n=0; case $3 in *+*) n=${3#*+} ;; esac
            printf 'd %o %s\n' $((0$1 + 0$(entry "$2" "${3%+*}") - 4096 + 0$n)) "$4" ;;
        @drumex\ *)
            # Показать слова нерезидента в зоне файла барабана 2: @drumex ЗОНА
            # МОДУЛЬ ИМЯ ЧИСЛО (зона восьм., число десятичное)
            set -- ${line#@drumex }
            a=$((0$1 * 1032 + 8 + 0$(entry "$2" "$3") - 4096))
            printf 'echo %s, зона %s\n' "$3" "$1"
            n=0; while [ $n -lt "$4" ]; do printf 'ex drum1 %o\n' $((a + n)); n=$((n + 1)); done ;;
        @ex\ *)
            # Показать ячейки: @ex ИМЯ[:ЧИСЛО] ... (число десятичное)
            for w in ${line#@ex }; do
                n=1; case $w in *:*) n=${w#*:} ;; esac
                symbol "${w%%:*}"
                printf 'echo %s\nex %s-%o\n' "$w" "$addr" $((0$addr + n - 1))
            done ;;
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
            printf 'echo\necho #### %s\n' "$line"
            if [ -z "$vk" ]; then
                printf 'send %s"%s\\r"\nstep %s\n' "$delay" "$line" "$pace"
            else
                # SIMH заменяет Enter на ЕТХ везде, кроме режима raw.
                case $TTY in as|tmgu) n=11 ;; vidi|consul) n=25 ;; *) n=1 ;; esac
                printf 'send %s"%s"\nstep 5000000\nset tty%s raw\nsend "%s"\nstep 200000\nset tty%s unicode\nstep %s\n' \
                    "$delay" "$line" $n "$vk" $n "$pace"
            fi ;;
        esac
    done
    [ -n "$EXTRA" ] && cat "$EXTRA"
    echo quit
} > prik-run.ini
timeout -k 10 "${TIMEOUT:-300}" "$besm6" prik-run.ini < /dev/null > sim.out 2>&1 || {
    tail -c 600 sim.out; echo "### PRIK TIMEOUT"; exit 1; }
sed -n '/^### BOOTED/,$p' sim.out | grep -av -e '^Step expired' -e '^\./prik-run.ini-' -e '^Unit not attached' -e '^write cache \[' | tr -d '\r' > prik.txt
sed -E -e 's/[0-9]{2}\.[0-9]{2}\.[0-9]{2}/HH.MM.SS/g' \
    -e 's/[0-9]{2}\.[0-9]{2}( M=)/HH.MM\1/g' \
    -e 's/(СчАС": )[0-7]+ .*/\1*/' \
    -e 's/(Д.T.:|BPEMЯ:|B.EM.:)[^ ]*/\1*/g' prik.txt > prik.norm
# С телетайпом время работы ОС в строке CM1П зависит от скорости прогона.
[ "$TTY" != tt ] || sed -i -E '/CM1П:/s/[0-9]+\.[0-9]{2}/HH.MM/g; s/^(ДАТА:.*  )[0-9.]+$/\1HH.MM/' prik.norm
sed -E -e 's/[0-9]{2}\.[0-9]{2}\.[0-9]{2}/HH.MM.SS/g' \
    -e 's/^( СНЯТА ОПЕРАТОРОМ +).*/\1*/' \
    -e '/^ +АП +Э +РК /{n;s/^([0-7]{5} [0-7]{5} )[0-7]{5}/\1*****/}' output.txt $(ls prn1.txt 2> /dev/null) > output.norm
echo "### PRIK DONE"
