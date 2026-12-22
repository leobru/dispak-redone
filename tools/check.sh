#!/bin/sh
# Проверки после каждого шага: сборка без ошибок, ни одна метка не сдвинулась
# (кроме меток переписываемых модулей $REWRITTEN), задача, сеанс на T002,
# сеансы на КОНСУЛАХ T031/T032, операторский терминал на АС при ТМГУ НЕТ
# (sim/as.sh), директивы ПРИК1-ПРИК8 с пульта против эталона (tools/prikcheck.sh),
# экстракод печати Э64 и экстракоды оверлеев ЭК2-ЭК6, ЭКСТ против эталонов
# (tools/e64check.sh, tools/deckcheck.sh ek).
REWRITTEN=prik1,prik2,prik3,prik4,prik5,prik6,prik7,prik8,prikaz,cirkul,priskv,ek2,ek3,ek4,ek5,ekvvod,ek6,ekst
cd "$(dirname "$0")/.." || exit 1
make build > build.log 2>&1 || { tail -20 build.log; echo "### BUILD FAILED"; exit 1; }
bad=$(grep -L 'ОШИБОК=0000' build/lst/*.lst)
[ -z "$bad" ] || { echo "### ASSEMBLY ERRORS: $bad"; exit 1; }
grep -E 'differs' build.log | sed 's/\x1b\[[0-9;]*m//g'
REWRITTEN=$REWRITTEN,e64
tools/labels.py --check labels.base --allow $REWRITTEN || { echo "### LABELS MOVED"; exit 1; }
tools/modsize.py --base sizes.base
tools/modsize.py --base sizes.base e64
out=$( { sim/run.sh
          grep -q 'КОНЕЦ ЗАДАЧИ' sim/run/output.txt || echo "### JOB FAILED"
          sim/term.sh; sim/term.sh consuls; sim/as.sh; tools/prikcheck.sh; tools/e64check.sh
          tools/deckcheck.sh ek; } 2>&1 )
echo "$out" | grep '^###'
echo "$out" | grep -q -E 'TIMEOUT|FAILED|DIFFERS' && { echo "### SIM TEST FAILED"; exit 1; }
echo "### ALL CHECKS OK"
