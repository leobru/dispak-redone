#!/usr/bin/env python3
"""Команды модуля СЕРПа, не пройденные сеансами стенда tools/serpcheck.py, - по полной трассе dispak.

    tools/serpcov.py serp3 'opt|ver|pri|pln|vyv' [--image ОБРАЗ] [--lst ЛИСТИНГ]

Второй параметр - начала имен сеансов. В отличие от --coverage (tools/gencov.py serp5) счет не обнуляется командой с адреса
1000, которая в СЕРПе есть. Модуль читается на лист 3 (адреса 6000-7777), там же бывают и другие: сеансы брать только свои.
"""
import os
import re
import sys
from concurrent.futures import ThreadPoolExecutor

import serpcheck as s


def option(name, default):
    if name in sys.argv:
        i = sys.argv.index(name)
        value = sys.argv[i + 1]
        del sys.argv[i:i + 2]
        return value
    return default


def visited(name):
    s.run(name, image, ("-t", "-t"))
    seen, prev = set(), None
    for ln in open(os.path.join(s.RUN, name, "trace"), errors="replace"):
        m = re.search(r"([0-7]{5}): [a-z*0-9]", ln)
        if m:
            half = "R" if prev == m[1] + "L" else "L"
            prev = m[1] + half
            seen.add(prev)
    os.remove(os.path.join(s.RUN, name, "trace"))
    return seen


image = option("--image", os.path.join(s.TOP, "build/2053.bin"))
mod = sys.argv[1]
lst = option("--lst", os.path.join(s.TOP, f"build/lst/{mod}.lst"))
s.prepare()
image = s.patched(image)
names = [n for n in s.SESSIONS if re.match(sys.argv[2], n)]
with ThreadPoolExecutor((os.cpu_count() + 1) // 2) as pool:
    seen = set().union(*pool.map(visited, names))
cur, half, total, rows = 0, "", 0, []
for ln in open(lst, errors="replace"):
    m = re.match(r".{24,26}([0-7]{5}| {5}) ([0-7]{2}) ([0-7]{2,3}) +([0-7]{4,5}) ", ln)
    if not m:
        continue
    if m[1].strip():
        cur, half = int(m[1], 8), "L"
    else:
        cur, half = (cur, "R") if half == "L" else (cur + 1, "L")
    if re.search(r" (КОН[КД]|ДК|ПАМ|ТЕКСТ) ", ln):
        continue
    total += 1
    if f"{cur:05o}{half}" not in seen:
        rows.append(f"{cur:05o}{half} {ln.rstrip()[60:104]}")
print(f"{mod}: не пройдено {len(rows)} из {total}")
print("\n".join(rows))
