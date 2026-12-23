#!/usr/bin/env python3
"""Обращения «метка±N» к своим словам: чем было слово по адресу и чем стало.

    tools/offrefs.py СТАРЫЙ.be СТАРЫЙ.tab МОДУЛЬ

Для каждого «метка±N» (N десятичное или 'восьмеричное') в старом тексте печатает
метку, стоявшую точно по этому адресу, и отмечает, есть ли она в новом модуле.
Удаляя ячейку «без обращений», сначала смотреть сюда: ПРЧТМБ в ГЕНСе писалась
как КУСБ-1.
"""
import re
import sys

LAT = str.maketrans("ABCEHKMOPTXY", "АВСЕНКМОРТХУ")


def norm(s):
    return s.upper().translate(LAT).replace("’", "'")


def tab(f):
    t = {}
    for l in open(f):
        a, _, n, *_ = l.split()
        t[norm(n)] = int(a, 8)
    return t


old = tab(sys.argv[2])
new = tab(f"build/tab/{sys.argv[3]}.tab")
at = {}
for n, a in old.items():
    if a > 0o200:
        at.setdefault(a, []).append(n)
for i, l in enumerate(open(sys.argv[1], errors="replace"), 1):
    if l[0] == "*":
        continue
    for m in re.finditer(r"([^\s,()='+\-]+)([+-])('?)(\d+)'?(\(М\d+\))?", norm(l)):
        if m[1] in old and old[m[1]] > 0o200:
            k = int(m[4], 8 if m[3] else 10)
            a = old[m[1]] + (k if m[2] == "+" else -k)
            who = at.get(a, [])
            mark = "" if not who or any(w in new for w in who) else "  УБРАНО"
            print(f"{i:5} {m[0]:20} {a:05o} {','.join(who) or '?'}{mark}")
