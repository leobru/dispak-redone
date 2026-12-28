#!/bin/bash
# Проверка по колодам: колоды sim/ИМЯdeck.py решаются на собранном 2053.bin,
# печать сравнивается с эталоном sim/ИМЯ-out.ref.
#   tools/deckcheck.sh ИМЯ         - прогон и сравнение
#   tools/deckcheck.sh ИМЯ --save  - прогон и запись эталона
#   tools/deckcheck.sh ИМЯ --rerun - дорешать только неудавшиеся колоды прошлого
#                                    прогона (образ тот же) и сравнить все
# IMAGE=образ - другой образ вместо build/2053.bin; ONLY=ВЫРАЖЕНИЕ (egrep) - только
# колоды с такими именами.
# Колоды идут одновременно, каждая в своей копии sim (build/ИМЯ/КОЛОДА/sim).
name=$1
shift
NAME=$(echo "$name" | tr a-z A-Z)
cd "$(dirname "$0")/.." || exit 1
image=$(realpath "${IMAGE:-build/2053.bin}")
work=$PWD/build/$name
# Карты УПДК перекодируются (Э60Д) только при УПДК ДА в генерации.
[ "$name" != upd ] || { python3 sim/esprn.py "$image" "build/upd${IMAGE:+-image}.bin" =40000000000 || exit 1
    image=$PWD/build/upd${IMAGE:+-image}.bin; }
sum="$(md5sum < "$image") $ONLY"
if [ "$1" = --rerun ]; then
    [ "$sum" = "$(cat "$work/image.md5" 2>/dev/null)" ] || {
        echo "### $NAME: прошлый прогон был на другом образе"; exit 1; }
else
    rm -rf "$work"
    mkdir -p "$work"
    "sim/${name}deck.py" "$work" || exit 1
    [ -z "$ONLY" ] || for deck in "$work"/*.job; do
        basename "$deck" .job | grep -qxE "$ONLY" || rm "$deck"
    done
    echo "$sum" > "$work/image.md5"
fi
run() {
    n=$(basename "$1" .job)
    mkdir -p "$work/$n/sim"
    cp sim/*.sh sim/*.ini sim/boot_dispak.b6 "$work/$n/sim/"
    # ТРУБКЕ нужен графопостроитель; выданное на него входит в сравнение.
    [ "$name" = trub ] && sed -i 's|^attach -n prn0 output.txt$|&\nattach -n clc clc.txt|' "$work/$n/sim/boot.ini"
    # ДОПРЕЗу - лента на втором ФСМ.
    [ "$name" = dop ] && cp "$work/tape.bin" "$work/$n/sim/" &&
        sed -i 's|^attach -n prn0 output.txt$|&\nattach fs1 ../tape.bin|' "$work/$n/sim/boot.ini"
    # Ввод в неудачный момент искажается (STYLE.md): так срывается до 8 %
    # прогонов, поэтому до трёх попыток. Удачный прогон - 12 с, длинной колоды - 30.
    for try in 1 2 3; do
        IMAGE=$image TIMEOUT=${TIMEOUT:-60} "$work/$n/sim/run.sh" "$1" > "$work/$n.log" 2>&1
        grep -q '^### PRINTED' "$work/$n.log" && return
        echo "#### $n: попытка $try не удалась ($(grep -a '^###' "$work/$n.log" | tail -1 | tr -cd 'A-Z '))"
    done
}
# Не больше JOBS колод сразу (по умолчанию - половина процессоров): как только
# одна кончилась, начинается следующая.
jobs=${JOBS:-$((($(nproc) + 1) / 2))}
i=0
for deck in "$work"/*.job; do
    if [ "$1" = --rerun ]; then
        grep -q '^### PRINTED' "${deck%.job}.log" && continue
    fi
    [ $i -ge "$jobs" ] && wait -n
    run "$deck" &
    i=$((i + 1))
done
wait
# Адреса резидента в печати (М17 после Э53, слово АП авоста) - именами меток.
lab() { awk -v l="$1" '$3 == l {print $1; exit}' "${TABS:-build/tab}/disp70.tab"; }
net=$(lab НЕТ) avr=$(lab АВРАСП)
# Авост 43 в Э57 601 асинхронный: АП, Э и И15 изредка другие
async=; [ "$name" = e57 ] && async='/НЕСУЩ.СП/,/^#### /s/^[0-7]{5} [0-7]{5} (([0-7]{5} ){13})[0-7]{5} /***** ***** \1***** /'
# М16 авоста в элементарной функции - адрес ее кода
elem=; [ "$name" = el ] && for l in ЗЕND Э33 Э35; do elem="$elem;s/ $(lab $l) 53402 / <$l> 53402 /"; done
# И13 авоста в ДОПРЕЗе - адрес его листа
[ "$name" = dop ] && elem=';s/^(([0-7]{5} ){13})[0-7]{2}000 /\1<ЛИСТ> /'
for deck in "$work"/*.job; do
    n=$(basename "$deck" .job)
    grep -q '^### PRINTED' "$work/$n.log" || { echo "### $NAME $n FAILED"; continue; }
    ! grep -q 'БЫЛИ ОШИБКИ ПРИ ТРАНСЛЯЦИИ' "$work/$n/sim/run/output.txt" || echo "### $NAME $n FAILED (мадлен)"
    echo "#### $n"
    # сумматор авоста в Э60 после печати Э64 не определен
    acc=; [ "$n" = e60end ] && acc='s/^( МАССИВ НЕ СУЩ-Т\. +).*/\1*/'
    # Время и дата - из часов хоста; сумматор и РМР после Э64 не определены
    # (КОНЕЦ ЗАДАЧИ), авост ДАЙ МЕТРЫ асинхронный; десятичная запись слова из
    # одних единиц в строке авоста от прогона к прогону разная.
    sed -E -e 's/[0-9]{2}\.[0-9]{2}\.[0-9]{2}/DD.DD.DD/g' -e 's/^( ?ВРЕМЯ СЧЕТА ).*/\1*/' \
        -e 's/^( ДАЙ МЕТРЫ АЦПУ! +| КОНЕЦ ЗАДАЧИ +).*/\1*/' \
        -e "s/^(([0-7]{16}    ){3}000)${net}([0-7]{8})\$/\1<НЕТ>\3/" -e "s/^$avr ([0-7]{5} )/<АВР> \1/" \
        -e "$async" -e "$acc" -e "${elem#;}" -e 's/-?[0-9]+⏨[+-][0-9]+( +7777777777777777)$/*\1/' \
        "$work/$n/sim/run/output.txt"
    [ -s "$work/$n/sim/run/clc.txt" ] && { echo "== CLC"; cat "$work/$n/sim/run/clc.txt"; }
done > "$work/all.norm"
grep '^### ' "$work/all.norm"
grep -q '^### ' "$work/all.norm" && exit 1
if [ "$1" = --save ]; then
    [ -z "$ONLY" ] || { echo "### $NAME: --save только без ONLY"; exit 1; }
    cp "$work/all.norm" "sim/$name-out.ref"
    echo "### $NAME REFERENCE SAVED"
    exit 0
fi
awk -v only="$ONLY" '/^#### /{p = only == "" || $2 ~ "^(" only ")$"} p' \
    "sim/$name-out.ref" > "$work/ref.norm"
diff "$work/ref.norm" "$work/all.norm" && echo "### $NAME OK" || { echo "### $NAME DIFFERS"; exit 1; }
