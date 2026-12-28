#!/usr/bin/env python3
"""Убирает из строк ВНЕШ и ВХОД модуля имена, которые tools/unusedext.py считает лишними,
и собирает оставшиеся имена заново в строки той же ширины.

    tools/pruneext.py МОДУЛЬ [--keep ИМЯ,ИМЯ]
"""
import re
import subprocess
import sys
from pathlib import Path

mod = sys.argv[1]
keep = set(sys.argv[3].split(",")) if sys.argv[2:3] == ["--keep"] else set()
out = subprocess.run(["tools/unusedext.py", mod], capture_output=True, text=True).stdout
drop = set()
for ln in out.splitlines():
    if "лишние:" in ln:
        drop |= set(ln.split("лишние:")[1].strip().split(","))
drop -= keep
path = Path("src") / f"{mod}.be"
lines = open(path, newline="").read().split("\n")
res, pend, head = [], [], None


def flush():
    global pend, head
    row = []
    for n in pend:
        if row and len(",".join(row + [n])) > 50:
            res.append(head + ",".join(row))
            row = []
        row.append(n)
    if row:
        res.append(head + ",".join(row))
    pend, head = [], None


for ln in lines:
    m = re.match(r"([^\s*]*\s+(?:ВНЕШ|ВХОД)\s+)([^\s]+)\s*$", ln)
    if not m or not any(n in drop for n in m[2].split(",")) and m[1] != head:
        flush()
        res.append(ln)
        continue
    if head is not None and m[1] != head:
        flush()
    head = m[1]
    pend += [n for n in m[2].split(",") if n not in drop]
flush()
open(path, "w", newline="").write("\n".join(res))
print(f"{mod}: убрано имен {len(drop)}")
