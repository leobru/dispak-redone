#!/usr/bin/env python3
"""Команды ВЫДАЧ1, не пройденные колодами tools/vydcheck.sh (после ее прогона).

    tools/vydcov.py [ЛИСТИНГ]       по умолчанию build/lst/vydach1.lst
    tools/vydcov.py nak [ЛИСТИНГ]   НАКОПЛ после tools/vydcheck.sh nak
    tools/vydcov.py zad [ЛИСТИНГ]   НАКЗАД после tools/vydcheck.sh zad
    tools/vydcov.py itog [ЛИСТИНГ]  СЧЕТ после tools/itogcheck.sh (общие с НАСТРом адреса засчитаны обоим)
    tools/vydcov.py ито, нас        ИТОГ - после него же, НАСТР - после NOSCHET=1 tools/itogcheck.sh
    tools/vydcov.py mes [ЛИСТИНГ]   МЕС86 после tools/mescheck.sh
    tools/vydcov.py bud [ЛИСТИНГ]   БЮДЖЕТ после tools/budcheck.sh
    tools/vydcov.py met [ЛИСТИНГ]   МЕТКИ после tools/metcheck.sh
"""
import re
import sys

name, module, first = "vyd", "vydach1", "ВЫДУС"
OTHER = {"nak": ("nakopl", "НАК "), "zad": ("nakzad", "ПОДГОТ"), "itog": ("schet", "НАЧНАК"),
         "ито": ("itog", "ПБ"), "нас": ("nastr", "НАСТ"), "mes": ("mes86", "ПБ"), "bud": ("budget", "СЛЦ "), "met": ("metki", "НАЧАЛО РЖА")}
if sys.argv[1:2] and sys.argv[1] in OTHER:
    name = sys.argv.pop(1)
    module, first = OTHER[name]
    name = {"ито": "itog", "нас": "itog"}.get(name, name)
cov = {}
for ln in open(f"build/{name}/cov"):
    cov.setdefault(int(ln[:5], 8), set()).update(set(ln[7:9]) - {" ", "\n"})
code, cur = False, 0
for ln in open(sys.argv[1] if len(sys.argv) > 1 else f"build/lst/{module}.lst", encoding="utf-8"):
    m = re.match(r".{24,26}([0-7]{5}| {5}) ([0-7]{2}) ([0-7]{2,3}) +([0-7]{4,5}) ", ln)
    if not m:
        if m := re.match(r".{24,26}([0-7]{5}) [0-7]{2} ", ln):  # слово начато дополнением до метки
            cur = int(m[1], 8)
        continue
    cur, half = (int(m[1], 8), "L") if m[1].strip() else (cur, "R")
    code = code or first in ln
    if re.search(r"КОН[КД] |ДК ", ln):
        continue
    if code and half not in cov.get(cur, ()):
        print(f"{cur:05o}{half} {ln.rstrip()[60:110]}")
