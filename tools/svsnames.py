#!/usr/bin/env python3
"""Где текст модуля расходится с СВС только операндом: кандидаты на ложные имена.

    tools/svsnames.py МОДУЛЬ ФАЙЛ.bemsh     (файлы: besm6.github.io/sources/dispak-svs)
"""
import difflib
import os
import re
import sys

LAT = str.maketrans("ABCEHKMOPTXY", "АВСЕНКМОРТХУ")
SVS = os.path.expanduser("~/git/besm6.github.io/sources/dispak-svs/")


def read(path):
    res = []
    for n, l in enumerate(open(path, encoding="utf-8", errors="replace"), 1):
        m = re.match(r"(\S*)\s+(\S+)(?:\s+(\S+))?", l)
        if m and l[0] != "*":
            op = f"{m[2]} {m[3] or ''}".upper().translate(LAT).replace("’", "'")
            res.append((op, n, l.strip()))
    return res


a, b = read(SVS + sys.argv[2]), read(f"src/{sys.argv[1]}.be")
sm = difflib.SequenceMatcher(None, [x[0] for x in a], [x[0] for x in b], autojunk=False)
for tag, i, j, x, y in sm.get_opcodes():
    if tag == "replace" and j - i == y - x and j - i <= 3:
        for u, v in zip(a[i:j], b[x:y]):
            if u[0].split()[0] == v[0].split()[0] and u[0] != v[0]:
                print(f"{v[1]:5} {' '.join(v[2].split())[:42]:43} СВС {u[1]}: {' '.join(u[2].split())[:42]}")
