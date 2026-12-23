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
# tools/deckcheck.sh bop).
REWRITTEN=prik1,prik2,prik3,prik4,prik5,prik6,prik7,prik8,prikaz,cirkul,priskv,ek2,ek3,ek4,ek5,ekvvod,ek6,ekst,upryach,tupr,bop2,consul,term,termas,mott,rezarkh,diski,avml,avmd,khlam,dmlmb,gens,gens1,gens2,nombob,stat1s,stat2s
cd "$(dirname "$0")/.." || exit 1
make build > build.log 2>&1 || { tail -20 build.log; echo "### BUILD FAILED"; exit 1; }
bad=$(grep -L 'ОШИБОК=0000' build/lst/*.lst)
[ -z "$bad" ] || { echo "### ASSEMBLY ERRORS: $bad"; exit 1; }
grep -E 'differs' build.log | sed 's/\x1b\[[0-9;]*m//g'
REWRITTEN=$REWRITTEN,e64
tools/labels.py --check labels.base --allow $REWRITTEN || { echo "### LABELS MOVED"; exit 1; }
tools/modsize.py --base sizes.base
tools/modsize.py --base sizes.base e64
# Задача и сеансы идут одновременно, каждый прогон в своем каталоге
# build/run-*; колоды - после них: они сами занимают все процессоры.
one() {
    d=$PWD/build/run-$1; shift
    RUNDIR=$d "$@" > "$d.out" 2>&1
}
one job sim/run.sh & one term sim/term.sh & one cons sim/term.sh consuls &
one as sim/as.sh &
wait
# Сценарии - отдельно: их 18 разом, и при такой нагрузке ввод задачи портится.
tools/prikcheck.sh > build/run-prik.out 2>&1
tools/tmgucheck.sh > build/run-tmgu.out 2>&1 &
tools/rezarkhcheck.sh > build/run-rezarkh.out 2>&1 &
tools/avmcheck.sh > build/run-avm.out 2>&1 &
wait
tools/statcheck.sh > build/run-stat.out 2>&1
out=$( { cat build/run-job.out
          grep -q 'КОНЕЦ ЗАДАЧИ' build/run-job/output.txt || echo "### JOB FAILED"
          cat build/run-term.out build/run-cons.out build/run-as.out build/run-prik.out build/run-tmgu.out \
              build/run-rezarkh.out build/run-avm.out build/run-stat.out
          tools/e64check.sh; tools/deckcheck.sh ek; tools/deckcheck.sh bop; } 2>&1 )
echo "$out" | grep '^###'
echo "$out" | grep -q -E 'TIMEOUT|FAILED|DIFFERS' && { echo "### SIM TEST FAILED"; exit 1; }
echo "### ALL CHECKS OK"
