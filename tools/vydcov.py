#!/usr/bin/env python3
"""Команды ВЫДАЧ1, не пройденные колодами tools/vydcheck.sh (после ее прогона).

    tools/vydcov.py [ЛИСТИНГ]       по умолчанию build/lst/vydach1.lst
"""
import re
import sys

cov = {}
for ln in open("build/vyd/cov"):
    cov.setdefault(int(ln[:5], 8), set()).update(set(ln[7:9]) - {" ", "\n"})
code, cur = False, 0
for ln in open(sys.argv[1] if len(sys.argv) > 1 else "build/lst/vydach1.lst", encoding="utf-8"):
    m = re.match(r".{24,26}([0-7]{5}| {5}) ([0-7]{2}) ([0-7]{2,3}) +([0-7]{4,5}) ", ln)
    if not m:
        continue
    cur, half = (int(m[1], 8), "L") if m[1].strip() else (cur, "R")
    code = code or "ВЫДУС" in ln
    if re.search(r"КОН[КД] |ДК ", ln):
        continue
    if code and half not in cov.get(cur, ()):
        print(f"{cur:05o}{half} {ln.rstrip()[60:110]}")
