#!/bin/sh
# Сравнение генерации старым и новым образом в разных конфигурациях:
#   tools/genscfg.sh СТАРЫЙ.bin НОВЫЙ.bin АДРЕС_СТАРЫЙ,АДРЕС_НОВЫЙ   (вых777 ГЕНСа)
# По строке на конфигурацию: сколько слов памяти отличается по листам (листы
# 30 и 34 - сами ГЕНС2 и ГЕНС) и зоны барабанов и диска. Подробно - build/tmp/cfg-*.txt
cd "$(dirname "$0")/.." || exit 1
old=$1 new=$2 at=$3
one() {
    n=$1; shift
    TIMEOUT=${TIMEOUT:-25} tools/bootcmp.py --tag="-$n" --at "$at" "$@" "$old" "$new" > "build/tmp/cfg-$n.txt" 2>&1
    echo "$n: $(sed -n 's/^завершение: //p; s/^  лист \([0-7]*\): \([0-9]*\)$/ л\1:\2/p; s/^не загр.*/НЕ ЗАГРУЗИЛАСЬ/p; s/^\(drum.\).*зоны/ \1:/p; s/^\(2053\).*зоны/ \1:/p' "build/tmp/cfg-$n.txt" | tr '\n' ' ')"
    rm -rf "build/run-bc-$n"1 "build/run-bc-$n"2
}
{
one base & one gp --bits 71755=400000000000 & one kalk --bits 71755=1000000000000 & wait
one es --bits 71745=30000000000000 & one notmgu --set 71755=4000006000000400 & wait
one raz31 --bits 71755=10000000000 & one e22 --bits 71755=10000000 & one nor1 --set 71752=7777700000000000 & wait
one as --set 71773=1721 --set 71755=4000006000000400 --bits 71774=77 & one as64 --bits 71752=40000 --set 71753=7777000000000000 & one rpg --bits 71751=2 --bits 71755=400000000000 & wait
one key4 --key 3=77600010 --then 3=0 & one key12 --key 3=4000 --key 4=7777000000000020 & one key7 --key 3=100 & wait
one souz --set 71755=4000016000000400 & one mds --bits 71741=1000000000000000 & one mb5 --set 71750=23 --set 71747=37122 & one key29 --key 3=2000000000 & wait
}
