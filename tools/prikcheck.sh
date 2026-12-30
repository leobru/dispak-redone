#!/bin/bash
# Директивы с пульта (sim/prik.sh) и сравнение протокола пульта (*.ref) и
# печати АЦПУ (*-out.ref) с эталонами. Сценарии идут одновременно,
# но не больше 2*JOBS сразу (JOBS - как в tools/deckcheck.sh), на каждый - TIMEOUT секунд (600):
#   sim/prik.scr            - ПРИК1-ПРИК8 и ЦИРКУЛ (каталог sim/run)
#   sim/prik2.scr           - ветви ПРИКАЗа (build/run-prik2)
#   sim/upr.scr, upr2.scr, upr3.scr - УПРЯЧЬ (build/run-upr*)
#   sim/consul.scr, consul2.scr - КОНСУЛ (build/run-consul*); сравнивается и его
#                             протокол на барабане (tools/conslog.py)
#   sim/tele.scr            - диалоговая задача с Э71 (build/run-tele*): tele -
#                             видеотон на пульте, tele-ВИД - с TTY=ВИД
#                             (tele-tmgu - через ТЕРМАС), tele-ВИД-ТИП - после
#                             НУС (опознание): e - Электроника, d - VDT, r - РИН
#   sim/teletype.scr        - она же покороче с телетайпа (TTY=tt)
#   sim/ttesc.scr           - телетайп: ESC, отмена строки и знака (TTY=tt)
#   sim/pz.scr              - функции Э62 над подчиненной задачей (sim/pzdeck.py)
#   sim/gru.scr             - группы задач: Э62 6200-6203 и Э53 31 (ГРУППА, sim/grudeck.py)
#   sim/pe.scr              - функции Э53 над подчиненной задачей (sim/pedeck.py)
#   sim/kz.scr              - конец задачи: КЗ и КЗ1 (sim/kzdeck.py)
#   sim/pusk.scr, pusk2.scr - вызов задач по шифру и по ключу (ПУСКАЧ, СКОР1, СКОР2)
#   sim/ep.scr              - Э50 7710: запуск задачи с буфера ввода (sim/epdeck.py)
#   sim/rasp.scr            - терминальное расписание, том build/rasp.bin
#                             (с IMAGE - build/rasp-image.bin) делает tools/mkrasp.py
#   sim/rob.scr             - печать с буфера вывода: сбой АЦПУ, ПОВ, ПРО, СБО (РОБОТ,
#                             sim/robdeck.py); образ с АЦПУ ЕС build/es.bin (с IMAGE -
#                             build/es-image.bin) делает sim/esprn.py
#   sim/prn.scr, prng.scr, prnes.scr - печать на двух АЦПУ сразу (ПЕЧАТЬ, sim/robdeck.py):
#                             АЦПУ-128, они же с учтенными выдачами (УЧЕТ), АЦПУ ЕС
#                             (образ build/es2.bin, с IMAGE - build/es2-image.bin)
#   sim/es.scr              - ленты ЕС-5017 (ЕСМЛ, sim/esmldeck.py)
#   sim/bon.scr             - разбор директив БОНБОТом
#   sim/per.scr, per2.scr ... per4.scr, pertele.scr - перехват вывода (ПЕРЕХ, sim/perdeck.py) с
#                             архивом: диски делает tools/mkarch.py в build/arch
#                             (с IMAGE - build/arch-image), сравнивается и
#                             записанное в области (tools/regions.py)
#   sim/dn.scr, dn2.scr     - упрятывание и восстановление, контрольная точка (ДНЕПР,
#                             sim/dndeck.py) с тем же архивом
#   sim/mars.scr            - задача-МАРС и ее клиент (sim/marsdeck.py) с тем же архивом
#   sim/bob.scr, bob1.scr ... bob4.scr - области по логическим номерам, индивидуальная область,
#                             передача подчиненной, смена даты (АРХИН, sim/bobdeck.py) с тем же
#                             архивом (bob3 - build/arch-srok, со сроком хранения; bob4 -
#                             build/arch-taf, tools/taffull.py, с тесной ТАФ); сравниваются
#                             и области, и каталоги архива (tools/regions.py, -k)
#   sim/ra.scr, ra2.scr     - Э63 (запросы к архиву) и Э50 над областями: пароли, дозаказ, сдвиги,
#                             захват двумя задачами (РА, sim/radeck.py); сравнивается то же
#   sim/gid.scr, gidt.scr   - права, сведения и имена областей, тома; диалог архива с терминала,
#                             его останов и запуск (ГИДРА, sim/gidrdeck.py)
#   sim/ner.scr, ner2, ner3 - бюджеты, администраторы, уничтожение, новый том (НЕРЕЗА, sim/nerdeck.py)
#   sim/obr.scr, obr2, obr3 - области и каталоги, длина, раздробленный том, упрятывание (ОБРАЗ, sim/obrdeck.py)
#   sim/gid2.scr ... gid4.scr - вторичный том: выталкивание и возврат области, запуск после
#                             обрыва; диски делает tools/archvt.py в build/arch-vt*
#   sim/trax.scr ... trax4.scr - трасса архива (ТРАХ): условия включает tools/mkarch.py --trace,
#                             сравниваются и сами записи (tools/archtrax.py)
#   sim/smena.scr           - установка, съем и перестановка МЛ и МД на ходу
#   sim/vmd.scr, vmg.scr, vmgoch.scr - ВМД и ВМГ, когда задача ждет
#                             обмена с выключенным диском или лентой
#   sim/janus.scr           - отладчик ядра ЯНУС с АС (TTY=as)
#   sim/svyaz.scr           - СВЯЗЬ: перехват и возврат ПРП (TTY=as)
#   sim/bens.scr            - графопостроитель Бенсон (БЕНСОН); образ с CALCOMP БЭСМ build/bens.bin
#                             (с IMAGE - build/bens-image.bin) делает sim/rpg.py
#   sim/zra.scr             - ЗРА на ленту ЕС-5017 (ПРИК3, ЕСМЛ); том 2153 с программой разметки делает
#                             sim/fmtdeck.py
#   sim/mars2.scr           - МАРС кончается раньше клиента, без архива
#   tools/prikcheck.sh         - прогон и сравнение
#   tools/prikcheck.sh --save  - прогон и запись эталонов
# IMAGE=образ - вместо build/2053.bin; ONLY="upr upr2" - только эти сценарии;
# --list - их список.
cd "$(dirname "$0")/.." || exit 1
top=$PWD
all=${ONLY:-prik prik2 upr upr2 upr3 consul consul2 tele teletype ttesc tele-as tele-vidi tele-consul \
    tele-pult-e tele-as-e tele-tmgu tele-tmgu-e tele-tmgu-d tele-tmgu-r tele-as-r pz gru pe kz mars mars2 bob bob1 bob2 bob3 bob4 ra ra2 obr obr2 obr3 ner ner2 ner3 gid gidt gid2 gid3 gid4 trax trax2 trax3 trax4 bon per per2 per3 per4 pertele dn dn2 pusk pusk2 ep rasp rob prn prng prnes es smena janus svyaz bens vmd vmg vmgoch zra}
[ "$1" != --list ] || { echo $all; exit 0; }
dir() { [ "$1" = prik ] && echo "$top/sim/run" || echo "$top/build/run-$1"; }
case " $all " in *" per"*|*" dn"*|*" mars "*|*" bob"*|*" ra "*|*" ra2 "*|*" obr"*|*" ner"*|*" gid"*|*" trax"*)
    arch=$top/build/arch${IMAGE:+-image}
    mkdir -p build/tmp
    python3 tools/mkarch.py --image "${IMAGE:-build/2053.bin}" --out $arch > build/tmp/mkarch.log || {
        cat build/tmp/mkarch.log; echo "### PRIK FAILED (ARCH)"; exit 1; }
    python3 tools/mkarch.py --out $arch --aging $arch-srok || exit 1
    tools/taffull.py $arch $arch-taf || exit 1
    case " $all " in *" gid"[234]" "*|*" ner3 "*|*" trax4 "*) python3 tools/archvt.py $arch || { echo "### PRIK FAILED (ARCH-VT)"; exit 1; } ;; esac
    case " $all " in *" trax"*) python3 tools/mkarch.py --out $arch --trace $arch-trax || exit 1 ;; esac
    case " $all " in *" trax4 "*)
        python3 tools/mkarch.py --out $arch-vt --trace $arch-trax-vt && cp $arch-vt/2055.bin $arch-trax-vt/ || exit 1 ;; esac ;;
esac
rasp=$top/build/rasp${IMAGE:+-image}.bin
case " $all " in *" rasp "*) python3 tools/mkrasp.py "${IMAGE:-build/2053.bin}" $rasp || { echo "### PRIK FAILED (RASP)"; exit 1; } ;; esac
es=$top/build/es${IMAGE:+-image}.bin
case " $all " in *" rob "*) python3 sim/esprn.py "${IMAGE:-build/2053.bin}" $es || { echo "### PRIK FAILED (ES)"; exit 1; } ;; esac
es2=$top/build/es2${IMAGE:+-image}.bin
case " $all " in *" prnes "*) python3 sim/esprn.py "${IMAGE:-build/2053.bin}" $es2 01 || { echo "### PRIK FAILED (ES)"; exit 1; } ;; esac
bens=$top/build/bens${IMAGE:+-image}.bin
case " $all " in *" bens "*) python3 sim/rpg.py --bits 35,37 "${IMAGE:-build/2053.bin}" $bens || { echo "### PRIK FAILED (BENS)"; exit 1; } ;; esac
case " $all " in *" zra "*) python3 sim/fmtdeck.py "${IMAGE:-build/2053.bin}" build/zra-2153.bin || { echo "### PRIK FAILED (FMT)"; exit 1; } ;; esac
image=$IMAGE
export TIMEOUT=${TIMEOUT:-600}
limit=$((2 * ${JOBS:-$((($(nproc) + 1) / 2))}))
i=0
for s in $all; do
    [ $i -lt $limit ] || wait -n
    i=$((i + 1))
    rm -f $(dir $s)/failed
    IMAGE=$image; [ $s != rasp ] || IMAGE=$rasp; [ $s != rob ] || IMAGE=$es; [ $s != prnes ] || IMAGE=$es2; [ $s != bens ] || IMAGE=$bens
    ARCH=; case $s in per*|dn*|mars|bob*|ra|ra2|obr*|ner*|gid*) ARCH=$arch ;; trax4) ARCH=$arch-trax-vt ;; trax*) ARCH=$arch-trax ;; esac
    [ $s != bob3 ] || ARCH=$arch-srok; [ $s != bob4 ] || ARCH=$arch-taf
    case $s in gid2|ner3) ARCH=$arch-vt ;; gid[34]) ARCH=$arch-vt$((${s#gid} - 2)) ;; esac
    tty=; scr=$s; type=
    case $s in *-e) type=Э ;; *-d) type=D ;; *-r) type=Р ;; esac
    case $s in tele-*) tty=${s#tele-}; tty=${tty%-?}; scr=tele ;; teletype|ttesc) tty=tt ;; janus|svyaz) tty=as ;; gidt|trax3) tty=vidi ;; esac
    [ "$tty" != pult ] || tty=
    # SIMH под нагрузкой не всегда может измерить часы хоста и не стартует - тогда еще раз
    {
        export IMAGE ARCH TYPE=$type TTY=$tty RUNDIR=$(dir $s)
        for try in 1 2 3; do
            sim/prik.sh sim/$scr.scr > /dev/null && exit 0
            grep -q 'Fatal timer initialization error' $RUNDIR/sim.out || break
            echo "#### $s: попытка $try не удалась (часы SIMH)"
        done
        mkdir -p $RUNDIR; touch $RUNDIR/failed
    } &
done
wait
ok=1
for s in $all; do [ ! -e $(dir $s)/failed ] || { echo "### $s FAILED"; ok=0; }; done
[ $ok = 1 ] || { echo "### PRIK FAILED"; exit 1; }
for s in $all; do
    d=$(dir $s)
    [ "${s#consul}" != "$s" ] && tools/conslog.py $d > $d/conslog.txt
    # адреса слов ПУСКАЧа и резидента зависят от раскладки
    case $s in rasp|kz) sed -i -E 's/^[0-7]+:/*:/' $d/prik.norm ;; esac
    # АДР 74412 показывает слово ДИСКов, оно зависит от раскладки
    case $s in prik|bon) sed -i -E 's/^ 74412:[0-7]+$/ 74412:*/' $d/prik.norm ;; esac
    # время счета - в тиках
    case $s in per*) sed -i -E 's/^(ВРЕМЯ СЧЕТА HH.MM.SS +)[0-7]+$/\1*/' $d/output.norm ;; esac
    # сумматор и РМР после Э64 не определены (в dn* - и от момента контрольной точки)
    case $s in rob|prn*|dn*|ner*) sed -i -E 's/^( КОНЕЦ ЗАДАЧИ +).*/\1*/' $d/output.norm ;; esac
    # в распечатке ИПЗ - адрес возврата в резидент (ПЕЭ50+5)
    [ $s != pe ] || sed -i "s/ 0000$(printf %04o $((0$(awk '$3=="ПЕЭ50"{print $1}' build/tab/disp70.tab) + 5)))00053402 / 0000<Э50>00053402 /" $d/output.norm
    # M= в сообщениях КЗ и ОЗ зависит от того, что успел напечатать АЦПУ
    case $s in prik*|dn*|es|pe|gru|mars*|janus|svyaz|prng|vm*) sed -i 's/ M=[0-9]*$/ M=*/' $d/prik.norm ;; per*) sed -i 's/ M=[0-9]*$/ M=*/' $d/prik.norm; tools/regions.py $arch/2054.bin $d/2054.bin > $d/regions.txt ;; esac
    # в выдаче состояния архива - адреса программ, отдельно и в конце слова
    [ $s != gidt ] || sed -i -E 's/\b(05[0-7]{9})?7[0-7]{4}\b/\17****/g' $d/output.norm
    case $s in trax*) sed -i 's/ M=[0-9]*$/ M=*/' $d/prik.norm; tools/archtrax.py $d/2056.bin > $d/trace.txt ;; esac
    # в распечатке архива - адреса внутри ТРАХа: отдельно, в конце слова и в команде врезки (ПБ)
    # и слово 0672 (ИПЗСОБ+6): его младшие разряды - остаток, меняется от образа к образу
    case $s in trax*) sed -i -E 's/\b16000072000[0-7]{5}\b/16000072000*****/; s/\b(16000072000|030)?6[67][0-7]{3}(02200000)?\b/\16****\2/g' $d/output.norm ;; esac
    case $s in bob*|ra|ra2|obr*|ner*|gid*)
        sed -i 's/ M=[0-9]*$/ M=*/' $d/prik.norm
        a=$arch; [ $s != bob3 ] || a=$arch-srok
        case $s in gid2|ner3) a=$arch-vt ;; gid[34]) a=$arch-vt$((${s#gid} - 2)) ;; esac
        { tools/regions.py $a/2054.bin $d/2054.bin; tools/regions.py -k $a/2054.bin $d/2054.bin; } > $d/regions.txt ;;
    esac
    # строка о конце задачи бывает разорвана на времени; новый том 2055 - целиком (в ner3 - что изменилось)
    case $s in ner*) perl -0pi -e 's/ \d\d\s*\.\d\d(\s+M=)/ HH.MM$1/g' $d/prik.norm ;; esac
    case $s in
    ner2) tools/regions.py -n $d/2055.bin >> $d/regions.txt ;;
    ner3) { tools/regions.py $a/2055.bin $d/2055.bin; tools/regions.py -k $a/2055.bin $d/2055.bin; } >> $d/regions.txt ;;
    esac
    # образ упрятанной задачи зависит от всей системы: из областей - только номера зон
    case $s in obr3) sed -i '/^[0-7]\{4\} /d' $d/regions.txt ;;
    esac
    if [ "$1" = --save ]; then
        cp $d/prik.norm sim/$s.ref; cp $d/output.norm sim/$s-out.ref
        [ "${s#consul}" != "$s" ] && cp $d/conslog.txt sim/$s-log.ref
        case $s in per*|bob*|ra|ra2|obr*|ner*|gid*) cp $d/regions.txt sim/$s-reg.ref ;; trax*) cp $d/trace.txt sim/$s-tr.ref ;; esac
        continue
    fi
    case $s in per*|bob*|ra|ra2|obr*|ner*|gid*) diff sim/$s-reg.ref $d/regions.txt || ok=0 ;; trax*) diff sim/$s-tr.ref $d/trace.txt || ok=0 ;; esac
    diff sim/$s.ref $d/prik.norm || ok=0
    [ "${s#consul}" = "$s" ] || diff sim/$s-log.ref $d/conslog.txt || ok=0
    diff sim/$s-out.ref $d/output.norm > /dev/null || {
        echo "### PRINTOUT DIFFERS ($d/output.norm)"; ok=0; }
done
[ "$1" = --save ] && { echo "### PRIK REFERENCE SAVED"; exit 0; }
[ $ok = 1 ] && echo "### PRIK OK" || { echo "### PRIK DIFFERS"; exit 1; }
