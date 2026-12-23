#!/bin/sh
# Проверки после каждого шага: сборка без ошибок, ни одна метка не сдвинулась
# (кроме меток переписываемых модулей $REWRITTEN), задача, сеанс на T002,
# сеансы на КОНСУЛАХ T031/T032, операторский терминал на АС при ТМГУ НЕТ
# (sim/as.sh), директивы ПРИК1-ПРИК8, УПРЯЧЬ, КОНСУЛ и диалоговая
# задача на разных терминалах против эталона (tools/prikcheck.sh), сообщения
# концентратора ТМГУ (tools/tmgucheck.sh), обмен с областями архива
# (tools/rezarkhcheck.sh), почасовая статистика (tools/statcheck.sh),
# экстракод печати Э64 и экстракоды оверлеев ЭК2-ЭК6, ЭКСТ против эталонов
# (tools/e64check.sh, tools/deckcheck.sh ek), раздел паспорта ПЕЧ (БОП2,
# tools/deckcheck.sh bop), Э62 и Э63 (КАНАЛ, ЭКГДР: tools/deckcheck.sh gdr и
# sim/pz.scr - над подчиненной задачей).
#
# Проверка идет по частям: пройденный тест не повторяется, пока не изменились
# образ и файлы самого теста (ключ - tools/checkkey.py, отметки - build/ok).
# После неудачи достаточно запустить снова: пойдут только непройденные тесты,
# а из колод - только несработавшие.
#   tools/check.sh         - что еще не пройдено
#   tools/check.sh --full  - все заново
REWRITTEN=prik1,prik2,prik3,prik4,prik5,prik6,prik7,prik8,prikaz,cirkul,priskv,ek2,ek3,ek4,ek5,ekvvod,ek6,ekst,upryach,tupr,bop2,consul,term,termas,mott,rezarkh,diski,avml,avmd,khlam,dmlmb,gens,gens1,gens2,nombob,stat1s,stat2s,vzu,boek1,visp,kanal
cd "$(dirname "$0")/.." || exit 1
make build > build.log 2>&1 || { tail -20 build.log; echo "### BUILD FAILED"; exit 1; }
bad=$(grep -L 'ОШИБОК=0000' build/lst/*.lst)
[ -z "$bad" ] || { echo "### ASSEMBLY ERRORS: $bad"; exit 1; }
grep -E 'differs' build.log | sed 's/\x1b\[[0-9;]*m//g'
REWRITTEN=$REWRITTEN,e64
tools/labels.py --check labels.base --allow $REWRITTEN || { echo "### LABELS MOVED"; exit 1; }
tools/modsize.py --base sizes.base
tools/modsize.py --base sizes.base e64
[ "$1" != --full ] || rm -rf build/ok
mkdir -p build/ok
# test_ ИМЯ "ФАЙЛЫ ДЛЯ КЛЮЧА" КОМАНДА... - прогнать, если с этим ключом не пройден.
# build/ok/ИМЯ.key - ключ пройденного, .try - ключ и число неудач, .out - вывод.
test_() {
    t=$1 deps=$2; shift 2
    o=build/ok/$t
    key=$(tools/checkkey.py $deps) || { echo "### $t FAILED (ключ)" > $o.out; return; }
    if [ "$key" = "$(cat $o.key 2>/dev/null)" ]; then
        grep -q '^### .* (пройден раньше)$' $o.out || sed -i '/^### /s/$/ (пройден раньше)/' $o.out
        return
    fi
    was= bad=0
    [ ! -f $o.try ] || read -r was bad < $o.try
    [ "$was" = "$key" ] || bad=0
    rm -f $o.key
    BAD=$bad "$@" > $o.out 2>&1
    rc=$?
    if [ $rc != 0 ] && ! grep -q -E '^###.*(TIMEOUT|FAILED|DIFFERS)' $o.out; then
        echo "### $t FAILED (код $rc)" >> $o.out
    fi
    if grep -q -E 'TIMEOUT|FAILED|DIFFERS' $o.out; then
        echo "$key $((bad + 1))" > $o.try
    elif [ "$key" != "$(tools/checkkey.py $deps)" ]; then
        echo "### $t FAILED (образ или тест изменились во время прогона)" >> $o.out
    else
        [ $bad = 0 ] || echo "### $t: до этого неудач с тем же образом: $bad" >> $o.out
        echo "$key" > $o.key
        rm -f $o.try
    fi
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
# Если в прошлый раз сорвались отдельные колоды, дорешать только их.
deck() {
    again=
    [ "$BAD" = 0 ] || ! grep -q '^### .* FAILED' "build/$1.last" 2>/dev/null || again=--rerun
    tools/deckcheck.sh $1 $again > build/$1.last 2>&1
    rc=$?
    cat build/$1.last
    return $rc
}
# Задача и сеансы идут одновременно; колоды - после них: они сами занимают все
# процессоры.
test_ job "sim/run.sh sim/prime.job" job &
test_ term "sim/term.sh" one term sim/term.sh &
test_ cons "sim/term.sh" one cons sim/term.sh consuls &
test_ as "sim/as.sh" one as sim/as.sh &
wait
# Сценарии - отдельно: их 18 разом, и при такой нагрузке ввод задачи портится.
test_ prik "tools/prikcheck.sh sim/*.scr sim/*.job sim/prik*.ref sim/upr*.ref sim/consul*.ref sim/tele*.ref sim/pz*.ref" tools/prikcheck.sh
test_ tmgu "tools/tmgucheck.sh" tools/tmgucheck.sh &
test_ rezarkh "tools/rezarkhcheck.sh" tools/rezarkhcheck.sh &
test_ avm "tools/avmcheck.sh sim/avm.py sim/avmd.py sim/avm.sum sim/avmd.sum" tools/avmcheck.sh &
wait
test_ stat "tools/statcheck.sh" tools/statcheck.sh
for d in e64 ek bop gdr; do
    test_ $d "tools/deckcheck.sh sim/run.sh sim/${d}deck.py sim/$d-out.ref" deck $d
done
bad=0
for t in job term cons as prik tmgu rezarkh avm stat e64 ek bop gdr; do
    grep '^###' build/ok/$t.out
    [ -f build/ok/$t.key ] || { bad=1; echo "### НЕ ПРОЙДЕН: $t"; }
done
[ $bad = 0 ] || { echo "### SIM TEST FAILED"; exit 1; }
echo "### ALL CHECKS OK"
