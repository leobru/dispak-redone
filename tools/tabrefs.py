#!/usr/bin/env python3
"""Кто ходит в слова модуля не прямо по метке: с числом (X±N) или с регистром.

    tools/tabrefs.py МОДУЛЬ [МЕТКА...]

Для меток src/МОДУЛЬ.be печатаются обращения из всех src/*.be вида «X±N», «X(Мi)»,
«УИА X(Мi)», «А(X)»: слова рядом с такой меткой - таблица, их нельзя снимать и
раздвигать, даже если на них самих ссылок нет. Регистр сразу после имени базы
модуля (УПОТР) тоже показывается: судить глазами. Метка, на которую ссылок нет, но
перед которой есть метка с такими обращениями, помечена «СОСЕД».
"""
import glob
import os
import re
import sys

LAT = str.maketrans("ABCEHKMOPTXY", "АВСЕНКМОРТХУ")


def norm(s):
    return s.upper().translate(LAT)


def fields(line):
    """метка, операция, операнд"""
    if line.startswith("*") or not line.strip():
        return None
    p = line.split()
    if not line[0].isspace():
        lab, p = norm(p[0]), p[1:]
    else:
        lab = ""
    return lab, norm(p[0]) if p else "", norm(p[1]) if len(p) > 1 else ""


mod = sys.argv[1]
only = {norm(x) for x in sys.argv[2:]}
labels, order = set(), []
for l in open(f"src/{mod}.be", encoding="utf-8"):
    f = fields(l)
    if f and f[0] and f[1] not in ("ВНЕШ", "СТАРТ", "ЭКВ", "ВХОДН"):
        labels.add(f[0])
        order.append((f[0], f[1]))
plain, near = {}, {}
for path in sorted(glob.glob("src/*.be")):
    name = os.path.basename(path)[:-3]
    for n, l in enumerate(open(path, encoding="utf-8"), 1):
        f = fields(l)
        if not f or f[1] in ("ВХОД", "ВНЕШ"):
            continue
        for m in re.finditer(r"([0-9А-ЯЁA-Z]*[А-ЯЁA-Z][0-9А-ЯЁA-Z]*)([+-][^,()]+)?(\((?:М\d+|[А-Я])\))?", f[2]):
            x = m.group(1)
            if x not in labels:
                continue
            where = f"{name}:{n} {f[1]} {f[2]}"
            if m.group(2) or m.group(3) or f[1] in ("УИА", "СЛИА", "КОНК", "МОДА") or "А(" in f[2]:
                near.setdefault(x, []).append(where)
            else:
                plain.setdefault(x, []).append(where)
prev = None
for lab, op in order:
    note = ""
    if lab not in plain and lab not in near:
        note = f"  БЕЗ ССЫЛОК{', СОСЕД ' + prev if prev else ''}"
    if (not only or lab in only) and (lab in near or note):
        print(f"{lab} {op}{note}")
        for w in near.get(lab, []):
            print("    " + w)
    prev = lab if lab in near else None
