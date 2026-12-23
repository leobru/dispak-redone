#!/usr/bin/env python3
"""Адреса, верные только при старой раскладке: чужое имя вместо своей метки.

    tools/coincide.py КАТАЛОГ_СО_СТАРЫМ_TAB МОДУЛЬ...

В базированном модуле «уиа ШКЗЗП(М11)» с последующим сложением с базой значила
«уиа ПОВТ3-А(М11)»: адрес чужой ячейки совпал со смещением своей метки, и
восстановленный исходник назвал его чужим именем. Сдвиг кода это ломает.
Печатаются операнды УИА, МОДА, СЛИА, УМН(..), СЧИ и любые операнды с регистром
базы (М7, М16, М15), где адрес чужого имени или число равны смещению метки
модуля от его начала в старой сборке. Судить по списку: малые числа и константы
Е1-Е48 совпадают случайно.
"""
import re
import sys

LAT = str.maketrans("ABCEHKMOPTXY", "АВСЕНКМОРТХУ")
IMM = {"УИА", "МОДА", "СЛИА"}


def norm(s):
    return s.upper().translate(LAT)


def table(mod):
    res = {}
    for line in open(f"{sys.argv[1]}/{mod}.tab", encoding="utf-8", errors="replace"):
        f = line.split()
        if len(f) >= 3 and re.fullmatch("[0-7]{5}", f[0]):
            res[norm(f[2])] = int(f[0], 8)
    return res


for mod in sys.argv[2:]:
    lines = open(f"src/{mod}.be", encoding="utf-8").read().split("\n")
    start = next(norm(l.split()[0]) for l in lines if re.search(r"^\S+\s+старт\b", l, re.I))
    own = table(mod)
    base = own.get(start, min(own.values()))
    code = {}
    for n, a in own.items():
        if base <= a < base + 0o6000:
            code.setdefault(a - base, []).append(n)
    here = {norm(l.split()[0]) for l in lines if l and not l[0].isspace() and l[0] != "*"}
    ext = {}
    for l in lines:
        m = re.match(r"(\S+)\s+внеш\S*\s+(\S+)", l, re.I)
        if m:
            for alias, real, plain in re.findall(r"\(([^,()]+),([^,()]+)\)|([^,()]+)", m[2]):
                ext[norm(alias or plain)] = (norm(m[1]), norm(real or plain))
    homes = {}
    for n, l in enumerate(lines, 1):
        m = re.match(r"\S*\s+(\S+)\s+([^\s,()+-]+)([+-]\d+)?(?:\([MМ](\d+)\))?(?:\s|$)", l)
        if l.startswith("*") or not m:
            continue
        op, x, k, reg = norm(m[1]), norm(m[2]), int(m[3] or 0), m[4]
        if not (op in IMM and reg != "0" or reg in ("7", "15", "16")):
            continue
        if re.fullmatch(r"['’][0-7]+['’]", x):
            a, who = int(x[1:-1], 8), "число"
        elif x.isdigit():
            a, who = int(x), "число"
        elif x in ext and x not in here:
            h, real = ext[x]
            f = {"ДИСП70": "disp70", "СОСТАВ": "sostav", "ВЗУ": "vzu", "КИТ": "kit"}.get(h)
            if not f:
                continue
            homes.setdefault(f, table(f))
            if real not in homes[f]:
                continue
            a, who = homes[f][real], h
        else:
            continue
        a += k
        if a > 7 and a & 0o7777 == a and a in code and not (op in IMM and not reg and who != "число"):
            print(f"{mod}:{n}: {l.strip()[:44]:44} {a:05o} {who} = {'/'.join(code[a][:3])}")
