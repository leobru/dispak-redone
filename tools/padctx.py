#!/usr/bin/env python3
"""Пустые полуслова модуля вместе с командами вокруг.

    tools/padctx.py МОДУЛЬ [ДО [ПОСЛЕ]]     по build/lst/МОДУЛЬ.lst (по умолчанию 9 и 4)

'|' - команда в левой половине слова, '.' - в правой, '----' - пустое полуслово,
'^' перед меткой. Видно, какую независимую команду можно переставить: выигрыш
дают два пустых полуслова между соседними метками или вызовами.
"""
import re
import sys

mod = sys.argv[1]
before = int(sys.argv[2]) if len(sys.argv) > 2 else 9
after = int(sys.argv[3]) if len(sys.argv) > 3 else 4
out = []
for ln in open(f"build/lst/{mod}.lst", encoding="utf-8", errors="replace"):
    ln = ln.rstrip("\n")
    if re.search(r" 00 22\s*$", ln):
        out.append("----")
        continue
    m = re.search(r"\s(?:\d{4}\s+)?(\d{4}) (\S*)\s+(\S.*)$", ln[40:]) if len(ln) > 49 else None
    code = re.match(r".{31}\d\d \d", ln)
    if not m or (not code and not m.group(2)) or m.group(2).startswith("*"):
        continue
    half = "" if not code else "|" if re.match(r".{25}[0-7]{5} ", ln) else "."
    lab = f"^{m.group(2)} " if m.group(2) else ""
    out.append(f"{half}{m.group(1)} {lab}{re.sub(chr(32) + '+', ' ', m.group(3))[:26].strip()}")
done = 0
for i in (i for i, x in enumerate(out) if x == "----"):
    a, b = max(done, i - before), min(len(out), i + after)
    if b > a:
        if a > done:
            print("~~")
        print("  ".join(out[a:b]))
        done = b
