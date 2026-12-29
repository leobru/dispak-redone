#!/usr/bin/env python3
"""Команды РИТМа, не пройденные сеансами tools/ritmcheck.py (после прогона; читает build/ritm/*/cov).

    tools/ritmcov.py [--list]       адреса 1-5777 общие с СЕРПом, поэтому пройденное могло быть и его командой
"""
import glob
import re
import sys

done = {}
for f in glob.glob("build/ritm/*/cov*"):
    for ln in open(f):
        done.setdefault(int(ln[:5], 8), set()).update(set(ln[7:9]) & set("LR"))
label, total, missed, runs, last = "", 0, 0, {}, None
for ln in open("build/lst/ritm.lst", encoding="utf-8", errors="replace"):
    m = re.match(r"^[ \d]{0,28}?\s*([0-7]{5})?\s+[0-7]{2} \d\d\d? [0-7]{4,5}\s+\d+\s+\d+ (\S*)\s+(\S+)", ln[20:])
    if not m:
        continue
    if m[1]:
        addr, side = int(m[1], 8), "L"
    elif last:
        addr, side = last[0], "R"
    else:
        continue
    last = (addr, side)
    if m[2]:
        label = m[2]
    if m[3] in ("КОНК",):
        continue
    total += 1
    if side not in done.get(addr, ()):
        missed += 1
        runs.setdefault(label, []).append(m[3])
print(f"команд {total}, не пройдено {missed}")
for k, v in runs.items():
    print(k, len(v), " ".join(v) if "--list" in sys.argv else "")
