#!/bin/sh
# Проверки после каждого шага: сборка без ошибок, ни одна метка не сдвинулась
# (кроме меток переписываемых модулей $REWRITTEN), задача, сеанс на T002,
# сеансы на КОНСУЛАХ T031/T032, операторский терминал на АС при ТМГУ НЕТ
# (sim/as.sh), директивы ПРИК1-ПРИК8, УПРЯЧЬ, КОНСУЛ и диалоговая
# задача на разных терминалах против эталона (tools/prikcheck.sh), сообщения
# концентратора ТМГУ (tools/tmgucheck.sh), обмен с областями архива
# (tools/rezarkhcheck.sh), почасовая статистика (tools/statcheck.sh),
# таблицы статистики ВЫДАЧ1 и НАКОПЛ (tools/vydcheck.sh),
# экстракод печати Э64 и экстракоды оверлеев ЭК2-ЭК6, ЭКСТ против эталонов
# (tools/e64check.sh, tools/deckcheck.sh ek), раздел паспорта ПЕЧ (БОП2,
# tools/deckcheck.sh bop), Э62 и Э63 (КАНАЛ, ЭКГДР: tools/deckcheck.sh gdr и
# sim/pz.scr - над подчиненной задачей), Э53 (ПРОЦЕС: tools/deckcheck.sh ev и
# sim/pe.scr), конец задачи (КЗ, КЗ1: sim/kz.scr), перехват вывода в области
# архива (ПЕРЕХ: sim/per*.scr, том архива делает tools/mkarch.py).
#
# Идут только тесты, которых касается правка: модуль - тесты в MAP файла
# tools/checkkey.py (отметки о пройденных - build/ok). Для модулей, которых там
# нет (резидент), - все. Загрузка и простая задача - всегда.
# После неудачи достаточно запустить снова: пойдут только непройденные тесты,
# а из колод - только несработавшие.
#   tools/check.sh         - нужное после правки
#   tools/check.sh --list  - только назвать нужные тесты (образ собирается)
#   tools/check.sh --full  - все заново
REWRITTEN=prik1,prik2,prik3,prik4,prik5,prik6,prik7,prik8,prikaz,cirkul,priskv,ek2,ek3,ek4,ek5,ekvvod,ek6,ekst,upryach,tupr,bop2,consul,term,termas,mott,rezarkh,diski,avml,avmd,khlam,dmlmb,gens,gens1,gens2,nombob,stat1s,stat2s,vzu,boek1,visp,kanal,ekgdr,proces,kz,kz1,bonbot,e71tk,nerot,perekh
cd "$(dirname "$0")/.." || exit 1
make build > build.log 2>&1 || { tail -20 build.log; echo "### BUILD FAILED"; exit 1; }
bad=$(grep -L 'ОШИБОК=0000' build/lst/*.lst)
[ -z "$bad" ] || { echo "### ASSEMBLY ERRORS: $bad"; exit 1; }
grep -E 'differs' build.log | sed 's/\x1b\[[0-9;]*m//g'
REWRITTEN=$REWRITTEN,resurs,e64,v3v4,v6v7,v1k,avrasp,pchkz,puskach,skor1,skor2,dnepr,bop1,robot,trubka,esml,ukachka,rpipl,vydins,vydach1,sbor80,pechat,e60,e60d,slojka,smena1,smena2,smena3,esuvvk,kachka,spoe67,doprez,espi80,espl,bop,kit,vektor,gnus,nrkod,pgs,osa,gruppa,plan,plan2,vyzovd,svyaz,io,clock,uchet,gp1,gp4,gp2,gp3,benson,dudka,pibesm,plbesm,obraz,nereza,arfa,arkhin,ra,gidra,trakh,nakopl,nakzad,itog,nastr,schet,mes86,ustsnya,budget,koka,proarx,metki,fmt,gen,siprog,bac,serp5,serp3,serp4,serp2,serp,nrot,disp70:0577
tools/labels.py --check labels.base --allow $REWRITTEN || { echo "### LABELS MOVED"; exit 1; }
# SIMH сам подает СМЕ и ВРЕ, только если цикл ЖДУ и МГРП на этих адресах (besm6_cpu.c, check_initial_setup).
for a in 04440.кцжт1 01455.мгрп; do
    grep -qiE "^${a%.*} . ${a#*.}( |\$)" build/tab/disp70.tab || { echo "### ДЛЯ SIMH НУЖЕН АДРЕС $a"; exit 1; }
done
tools/modsize.py --base sizes.base
tools/modsize.py --base sizes.base e64
[ "$1" != --full ] || rm -rf build/ok
mkdir -p build/ok
# need ТЕСТ ФАЙЛЫ... - нужен ли тест; в again остается "again", если прошлый
# прогон на том же образе был неудачен.
need() {
    again=$(tools/checkkey.py need "$@") || return 1
    echo "$1" >> build/ok/needed
}
# run ИМЯ "ТЕСТЫ" КОМАНДА... - прогнать и отметить ТЕСТЫ пройденными.
run() {
    o=build/ok/$1.out tests=$2; shift 2
    "$@" > $o 2>&1 || grep -q -E '^### .*(TIMEOUT|FAILED|DIFFERS)' $o ||
        echo "### $tests FAILED" >> $o
    grep -q -E '^### .*(TIMEOUT|FAILED|DIFFERS|SKIPPED)' $o ||
        for t in $tests; do tools/checkkey.py pass $t >> $o 2>&1; done
}
# test_ ИМЯ "ФАЙЛЫ" КОМАНДА...
test_() {
    t=$1 deps=$2; shift 2
    need $t $deps && [ -z "$list" ] && run $t $t "$@"
}
# Каждый прогон в своем каталоге build/run-*.
one() {
    d=$PWD/build/run-$1; shift
    RUNDIR=$d "$@"
}
job() {
    one job sim/run.sh || return
    grep -q 'КОНЕЦ ЗАДАЧИ' build/run-job/output.txt || { echo "### JOB FAILED"; return 1; }
}
# deck ИМЯ [КОЛОДЫ] - если в прошлый раз сорвались отдельные колоды, только их.
deck() {
    rerun=
    [ -z "$again" ] || ! grep -q '^### .* FAILED' "build/$1.last" 2>/dev/null || rerun=--rerun
    ONLY=$2 tools/deckcheck.sh $1 $rerun > build/$1.last 2>&1
    rc=$?
    cat build/$1.last
    return $rc
}
list=
[ "$1" != --list ] || list=1
rm -f build/ok/needed
touch build/ok/needed
# Задача и сеансы идут одновременно; колоды - после них: они сами занимают все
# процессоры.
test_ job "sim/run.sh sim/prime.job" job &
test_ term "sim/term.sh" one term sim/term.sh &
test_ cons "sim/term.sh" one cons sim/term.sh consuls &
test_ as "sim/as.sh" one as sim/as.sh &
wait
# Сценарии (p-ИМЯ) - отдельно: их бывает 20 разом, и при такой нагрузке ввод
# задачи портится.
only= tests=
for s in $(tools/prikcheck.sh --list); do
    scr=${s%%-*}
    # перехват вывода - еще и том архива
    case $s in rob|prnes) more="sim/esprn.py sim/setup.sh" ;; per*|dn*|mars|bob*) more="tools/mkarch.py tools/taffull.py tools/regions.py sim/setup.sh sim/arch.scr" ;; *) more= ;; esac
    need p-$s sim/prik.sh $more sim/$scr.scr "sim/$s.ref" "sim/$s-*.ref" && only="$only $s" tests="$tests p-$s"
done
[ -z "$only" ] || [ -n "$list" ] || ONLY=$only run prik "$tests" tools/prikcheck.sh
test_ tmgu "tools/tmgucheck.sh" tools/tmgucheck.sh &
test_ rezarkh "tools/rezarkhcheck.sh" tools/rezarkhcheck.sh &
test_ avm "tools/avmcheck.sh sim/avm.py sim/avmd.py sim/slojka.py sim/avm.sum sim/avmd.sum sim/slojka.sum" tools/avmcheck.sh &
wait
# Разбор паспорта (В3В4): слова, которые он отдает В6В7.
test_ pass "tools/passdump.py sim/passdeck.py sim/pass.ref" tools/passdump.py
# Ввод массивов (В6В7): абзацы на барабане, каталог задачи, сообщения.
test_ mass "tools/massdump.py tools/passdump.py sim/massdeck.py sim/mass.ref" tools/massdump.py
# Пуск ОС: ВЫЗОВД (сценарии грузятся не им, а sim/boot_dispak.b6).
test_ boot "tools/bootcheck.py tools/mkboot.py sim/boot.ref" tools/bootcheck.py --check
test_ stat "tools/statcheck.sh" tools/statcheck.sh
test_ vyd "tools/vydcheck.sh sim/vyddeck.py sim/vyd-out.ref build/dump/S1311-L1 build/dump/S1315-L2 build/tab/sbor80.tab build/tab/vydach1.tab" tools/vydcheck.sh
test_ nak "tools/vydcheck.sh sim/vyddeck.py sim/nakdeck.py sim/nak-out.ref build/dump/S1311-L1 build/dump/S1314-L1 build/tab/sbor80.tab build/tab/nakopl.tab" tools/vydcheck.sh nak
test_ zad "tools/vydcheck.sh sim/vyddeck.py sim/nakdeck.py sim/zaddeck.py sim/zad-out.ref build/dump/S1311-L1 build/dump/S1312-L2 build/tab/sbor80.tab build/tab/nakzad.tab" tools/vydcheck.sh zad
# Программа "ИТОГ" (статистика по задачам): ИТОГ, НАСТР, СЧЕТ.
test_ itog "tools/itogcheck.sh tools/itoglink.py sim/itogdeck.py sim/itog-out.ref tools/fixdate.c src/itog.be src/nastr.be src/schet.be" tools/itogcheck.sh
# Разметка лент ЕС-5017 (РАЗМЕС), в SIMH
test_ fmt "tools/fmtcheck.sh tools/itoglink.py tools/mkarch.py sim/fmtdeck.py sim/fmt-out.ref src/fmt.be" tools/fmtcheck.sh
# Метки в загрузочных модулях: МЕТКИ.
test_ met "tools/metcheck.sh tools/itoglink.py sim/metdeck.py sim/met-out.ref src/metki.be" tools/metcheck.sh
# Кто использует архив: ПРОАРХ.
test_ pro "tools/procheck.sh tools/itoglink.py sim/prodeck.py sim/pro-out.ref src/proarx.be" tools/procheck.sh
# Проверка каталога областей архива: КОКА.
test_ koka "tools/kokacheck.sh tools/itoglink.py sim/kokadeck.py sim/koka-out.ref src/koka.be" tools/kokacheck.sh
# Сервис бюджетной системы: БЮДЖЕТ.
test_ bud "tools/budcheck.sh tools/itoglink.py sim/buddeck.py sim/bud-out.ref tools/fixdate.c src/budget.be" tools/budcheck.sh
# Программа "МЕСЯЦ" (статистика по устройствам): МЕС86.
test_ mes "tools/mescheck.sh tools/itoglink.py sim/mesdeck.py sim/mes-out.ref tools/fixdate.c src/mes86.be" tools/mescheck.sh
# «Сервис архива» под dispak: СИПРОГ, IО, ГЕН.
test_ gen "tools/gencheck.py tools/mkarch.py sim/gen-out.ref" tools/gencheck.py
# Редактор СЕРПа (БАЦ) под dispak.
test_ serp "tools/serpcheck.py tools/baccheck.py tools/mkarch.py tools/fixdate.c sim/serp-out.ref" tools/serpcheck.py
test_ ritm "tools/ritmcheck.py tools/serpcheck.py tools/baccheck.py tools/mkarch.py tools/fixdate.c sim/ritm-out.ref" tools/ritmcheck.py
test_ ritmfuzz "tools/ritmfuzz.py tools/ritmcheck.py tools/serpcheck.py tools/baccheck.py tools/mkarch.py tools/fixdate.c" tools/ritmfuzz.py
test_ bac "tools/baccheck.py tools/mkarch.py sim/bac-out.ref" tools/baccheck.py
test_ md29 "tools/md29check.py sim/md29deck.py sim/ritm29.scr sim/prik.sh sim/prik.ini" tools/md29check.py
test_ vdi "tools/vdicheck.sh sim/run.sh sim/vdideck.py sim/vdi-out.ref" tools/vdicheck.sh
for d in e64 e65 e72 ek el e57 bop ev av trub dop sp; do
    test_ $d "tools/deckcheck.sh sim/run.sh sim/${d}deck.py sim/$d-out.ref" deck $d
done
# УСТСНЯ (признак архивного тома): программа берется с рабочего диска сборки.
test_ ust "tools/deckcheck.sh sim/run.sh sim/ustdeck.py tools/itoglink.py sim/ust-out.ref src/ustsnya.be" deck ust
test_ e60 "tools/deckcheck.sh sim/run.sh sim/e60deck.py sim/e60-out.ref" deck e60
# Перекодировка карт УПДК (Э60Д): образ с УПДК ДА.
test_ upd "tools/deckcheck.sh sim/run.sh sim/esprn.py sim/upddeck.py sim/upd-out.ref" deck upd
# Э62: gdr1 - функции ЭКГДР (1-57), gdr2 - КАНАЛа (60-136) и Э63.
only= tests= gdr="tools/deckcheck.sh sim/run.sh sim/gdrdeck.py sim/gdr-out.ref"
need gdr1 $gdr && only='(gs.|g[0-5]?[0-7])(_.*)?' tests=gdr1
one=$again
need gdr2 $gdr && only="${only:+$only|}(gk.|g[67][0-7]|g1[0-3][0-7])(_.*)?|w.*" tests="$tests gdr2"
again=$one$again
[ -z "$tests" ] || [ -n "$list" ] || run gdr "$tests" deck gdr "$only"
echo "### НУЖНЫ:" $(cat build/ok/needed)
[ -z "$list" ] || exit 0
for t in $(cat build/ok/needed); do
    [ ! -f build/ok/$t.now ] || { echo "### НЕ ПРОЙДЕН: $t"; }
    case $t in p-*) t=prik ;; gdr?) t=gdr ;; esac
    echo $t
done > build/ok/names
grep '^###' build/ok/names
for t in $(grep -v '^###' build/ok/names | sort -u); do grep '^###' build/ok/$t.out; done
grep -q '^###' build/ok/names && { echo "### SIM TEST FAILED"; exit 1; }
echo "### ALL CHECKS OK"
