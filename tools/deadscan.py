#!/usr/bin/env python3
"""Подозрительные места модуля: tools/deadscan.py МОДУЛЬ

- команды после безусловного перехода, перед которыми нет метки с обращениями;
- метки, на которые нет обращений ни здесь, ни в других модулях;
- «пб X» прямо перед X и пустые команды с меткой;
- «сч X» сразу после «зп X».
Список смотреть глазами: переходы по регистру и «метка+N» учтены только по имени.
"""
import glob
import re
import sys

LAT = str.maketrans("ABCEHKMOPTXY", "АВСЕНКМОРТХУ")
N = lambda s: s.upper().translate(LAT)
mod = sys.argv[1]
used = {}
exported, real = set(), {}
for p in glob.glob("src/*.be"):
    for l in open(p, encoding="utf-8"):
        if l.startswith("*"):
            continue
        f = N(l).split()
        if re.match(r"\S+\s+внеш|\s+вход", l, re.I):
            # чужое имя засчитывается обращением, только если им пользуются
            continue
        for w in re.findall(r"[0-9A-ZА-ЯЁ∧№]+", " ".join(f[1:] if not l[0].isspace() else f)):
            used.setdefault(w, set()).add(p[4:-3])
prev = None
prog = []
for n, l in enumerate(open(f"src/{mod}.be", encoding="utf-8"), 1):
    if l.startswith("*") or not l.strip():
        continue
    m = re.match(r"(\S*)\s+(\S+)(?:\s+([^\s]+))?", l)
    if not m or N(m[2]) in ("ВНЕШ", "ВХОД", "ЭКВ", "ЭКВИВ"):
        continue
    prog.append((n, N(m[1]), N(m[2]), N(m[3] or ""), l.rstrip()))
for i, (n, lab, op, arg, l) in enumerate(prog):
    p = prog[i - 1] if i else None
    if lab and not used.get(lab):
        print(f"{n}: метка без обращений: {l}")
    if p and p[2] == "ПБ" and (not lab or not used.get(lab)) and op not in ("КОНД", "ПАМ", "КОНК", "ФИНИШ"):
        print(f"{n}: недостижимо? {l}")
    if p and p[2] in ("ПБ", "ПО", "ПЕ") and lab and p[3] == lab:
        print(f"{p[0]}: переход на следующую команду: {p[4]}")
    if op in ("НОП",) or (op == "МОДА" and not arg):
        nx = prog[i + 1] if i + 1 < len(prog) else None
        print(f"{n}: пустая команда: {l.strip()} | дальше {nx and nx[4].strip()}")
    if op == "ПАМ":
        print(f"{n}: {l}")
    if p and not lab and op == "СЧ" and p[2] == "ЗП" and p[3] == arg:
        print(f"{n}: лишнее чтение: {l}")
