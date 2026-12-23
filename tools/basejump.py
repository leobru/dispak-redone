#!/usr/bin/env python3
"""Чужое имя или число с базой НОМБОБа: не адрес ли это внутри НОМБОБа и СМЕН.

    tools/basejump.py [РЕГИСТР...]      по умолчанию М7 М15 М16 М17

Подпрограммы, которых НОМБОБ зовет в других модулях (ЕСМЛ, ДМЛМБ, АВМД...), возвращаются
к нему через базу в М7. В восстановленном тексте такой адрес назван чужой константой:
`пе E13(М7)` в ЕСМЛе - это МГЗАН (НОМБОБ + 0146). Печатаются операнды модулей вне
группы НОМБОБа, чье значение, прибавленное к 10000, попадает точно на метку НОМБОБа
или СМЕНЫ; каждую находку смотреть глазами: база в регистре бывает и другая.
"""
import glob
import os
import re
import sys

LAT = str.maketrans("ABCEHKMOPTXY", "АВСЕНКМОРТХУ")
up = lambda s: s.upper().translate(LAT).replace("’", "'")
regs = [up(r) for r in sys.argv[1:]] or ["М7", "М15", "М16", "М17"]
GROUP = ("nombob", "smena1", "smena2", "smena3", "stat1s", "stat2s")
JUMPS = "ПБ ПЕ ПО ПИНО ПИО ПВ ЗП СЧ УИА И ИЛИ НТЖ".split()


def tab(m):
    t = {}
    for l in open(f"build/tab/{m}.tab", errors="replace"):
        a, _, n, *_ = l.split()
        t.setdefault(up(n), int(a, 8))
    return t


at = {}
for m in GROUP:
    for n, a in tab(m).items():
        if 0o10000 <= a < 0o12000 and not re.fullmatch(r"М\d+", n):
            at.setdefault(a - 0o10000, []).append(f"{m}:{n}")
for f in sorted(glob.glob("src/*.be")):
    m = os.path.basename(f)[:-3]
    if m in GROUP or not os.path.exists(f"build/tab/{m}.tab"):
        continue
    t = tab(m)
    for i, l in enumerate(open(f, errors="replace"), 1):
        g = None if l[0] == "*" else re.match(r"\S*\s+(\S+)\s+([^\s(]+)\((М\d+)\)", up(l))
        if not g or g[1] not in JUMPS or g[3] not in regs:
            continue
        e = re.fullmatch(r"([^+\-']+)?([+\-]?)('?)(\d*)'?", g[2])
        if not e or e[1] and not e[1].isdigit() and e[1] not in t:
            continue
        v = 0
        if e[1]:
            v = int(e[1]) if e[1].isdigit() else t[e[1]]
        if e[4]:
            k = int(e[4], 8 if e[3] else 10)
            v = v - k if e[2] == "-" else v + k
        if 0o24 <= v < 0o2000 and v in at and not (e[1] and v == t.get(e[1]) and t[e[1]] >= 0o2000):
            print(f"{m}:{i}: {g[1]} {g[2]}({g[3]})  {v:05o} = {' '.join(at[v])}")
