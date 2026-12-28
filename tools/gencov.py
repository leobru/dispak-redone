#!/usr/bin/env python3
"""Команды СИПРОГа, IО и ГЕН, не пройденные сеансами tools/gencheck.py, БАЦа - tools/baccheck.py или СЕРП5 -
tools/serpcheck.py (после прогона).

dispak начинает счет заново, когда выполняется команда с адреса 1000 (она в СИПРОГе, БEPШИФ), и не
показывает адреса до 1000: пройденное до проверки шифра и начало СИПРОГа могут быть названы зря.

    tools/gencov.py [bac|serp5] [КАТАЛОГ_ЛИСТИНГОВ]     по умолчанию build/lst
"""
import glob
import re
import sys

mode = sys.argv.pop(1) if sys.argv[1:2] and sys.argv[1] in ("bac", "serp5") else "gen"
lst = sys.argv[1] if len(sys.argv) > 1 else "build/lst"
cov = {}


def load(files, shift=0):
    for f in glob.glob(files):
        for ln in open(f):
            half = set(ln[7:9]) & set("LR")
            if half:
                cov.setdefault(int(ln[:5], 8) + shift, set()).update(half)


def text(name):
    return open(f"{lst}/{name}.lst", encoding="utf-8", errors="replace").read()


def length(name):
    return int(re.search(r"ДЛИНА ПРОГ=(\d+)", text(name))[1], 8)


if mode == "serp5":                     # задача переписи - копия с метки base, работает с адреса 4000
    load("build/serp/per*/cov")
    load("build/serp/per*/cov-*", int(re.search(r"(?m)^.{24,26}([0-7]{5}) .*base  *УИА|^.{24,26}([0-7]{5}) .*ВАSЕ  *УИА", text(mode))[2], 8) - 0o4000)
else:
    load(f"build/{mode}/*/cov*")
# IО стоит за СИПРОГом с адреса 1
for name, base in [(mode, 0o6000)] if mode != "gen" else [("siprog", 1), ("io", 1 + length("siprog")), ("gen", 0o70000)]:
    cur, half, shift, total, rows = 0, "", None, 0, []
    for ln in text(name).split("\n"):
        m = re.match(r".{24,26}([0-7]{5}| {5}) ([0-7]{2}) ([0-7]{2,3}) +([0-7]{4,5}) ", ln)
        if not m:
            continue
        if m[1].strip():
            cur, half = int(m[1], 8), "L"
        else:                           # адрес печатается только при первой половине слова
            cur, half = (cur, "R") if half == "L" else (cur + 1, "L")
        shift = base - cur if shift is None else shift
        if re.search(r" (КОН[КД]|ДК|ПАМ|ТЕКСТ) ", ln):
            continue
        total += 1
        if half not in cov.get(cur + shift, ()):
            rows.append(f"{name} {cur + shift:05o}{half} {ln.rstrip()[60:104]}")
    print(f"{name}: не пройдено {len(rows)} из {total}")
    print("\n".join(rows))
