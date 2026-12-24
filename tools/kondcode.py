#!/usr/bin/env python3
"""Команды с адресом ДИСП70, записанные в исходниках числами (КОНД В'...').

    tools/kondcode.py [КАТАЛОГ_TAB] [С] [ПО]    по умолчанию build/tab 0600 05200

Полное слово из 16 восьмеричных цифр разбирается на две команды; печатаются те,
где длинноадресная команда (УИА, ПБ, ПВ, ПО, ПЕ, ПИО, ПИНО, ЦИКЛ, СЛИА) или
короткая (СЧ, ЗП, И, ИЛИ, НТЖ, ...) попадает точно в метку ДИСП70 между С и ПО.
Почти все находки случайны (маски), смотреть глазами: при сдвиге ДИСП70 такое
слово показывает мимо. Так был зашит адрес ЗЕND после э14.
"""
import glob
import re
import sys

tab = sys.argv[1] if len(sys.argv) > 1 else "build/tab"
lo, hi = (int(x, 8) for x in (sys.argv[2:4] if len(sys.argv) > 3 else ("600", "5200")))
LAB = {}
for l in open(f"{tab}/disp70.tab", encoding="utf-8"):
    f = l.split()
    if len(f) > 2:
        LAB.setdefault(int(f[0], 8), f[2])
LONG = {0o24: "УИА", 0o25: "СЛИА", 0o26: "ПО", 0o27: "ПЕ", 0o30: "ПБ", 0o31: "ПВ", 0o34: "ПИО", 0o35: "ПИНО", 0o37: "ЦИКЛ"}
SHORT = {0: "ЗП", 1: "ЗПМ", 3: "СЧМ", 4: "СЛ", 5: "ВЧ", 8: "СЧ", 9: "И", 10: "НТЖ", 11: "СЛЦ", 13: "ИЛИ"}


def half(h):
    r = h >> 20
    if h >> 19 & 1:
        op, a = (h >> 15 & 0o17) + 0o20, h & 0o77777
        name = LONG.get(op)
    else:
        op, a = h >> 12 & 0o77, h & 0o7777
        if h >> 18 & 1:
            a |= 0o70000
        name = SHORT.get(op)
    if name and lo <= a < hi and a in LAB:
        return f"{name} {LAB[a]}" + (f"(М{r:o})" if r else "")


for f in sorted(glob.glob("src/*.be")):
    for n, l in enumerate(open(f, encoding="utf-8"), 1):
        if l.startswith("*"):
            continue
        for m in re.finditer(r"[вВbB][’']([0-7]{16})[’']", l):
            w = int(m[1], 8)
            a, b = half(w >> 24), half(w & (1 << 24) - 1)
            if a or b:
                print(f"{f[4:]}:{n}: {l.split('!')[0].strip()[:50]} -> {a or '...'} / {b or '...'}")
