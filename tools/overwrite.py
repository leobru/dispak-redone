#!/usr/bin/env python3
"""Не затирает ли модуль свой ещё не выполненный код.

    tools/overwrite.py ЛИСТИНГ.lst

ПЧКЗ складывает текст печати и счётчики на место начального кода. Для каждой
записи в модуль по прямому адресу печатается запас: адрес команды минус адрес
записи. Цель впереди команды (запас <= 0) допустима, если там рабочая ячейка
(ПАМ, КОНД, ТЕКСТ); иначе - строка "ВПЕРЁД". Циклы и подпрограммы не учитываются.
Индексная запись (с регистром, кроме базы) не проверяется - "ИНДЕКС".
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from e64cover import HEAD  # noqa: E402

code, data, addr, half, writes = {}, set(), None, 0, []
nam = None
for ln in open(sys.argv[1], encoding="utf-8"):
    ln = ln.rstrip("\n")
    m = re.search(r"НАМ=([0-7]+)", ln)
    if m:
        nam = int(m[1], 8)
    a = ln[25:30]
    if re.fullmatch(r"[0-7]{5}", a):
        addr, half = int(a, 8), 0
    elif addr is None:
        continue
    else:
        half = 1
    if re.search(r"\s(КОНК|КОНД|ТЕКСТ|ПАМ|КК)\s", ln[49:], re.I):
        data.add(addr)
        continue
    if not HEAD.match(ln[31:]):
        continue
    code[addr, half] = ln[49:].strip()
    f = ln[31:].split()
    if re.search(r"(^|\s)ЗП\s", ln[49:], re.I):
        writes.append((addr, half, f, ln[49:].strip()))
n = 0
least = None
for addr, half, f, text in writes:
    arg = re.split(r"\s+", re.sub(r"^.*?\bЗП\s+", "", text, flags=re.I))[0]
    if "(" in arg and not re.search(r"\(М(12|5)\)$", arg):
        print(f"ИНДЕКС  {addr:05o} {' '.join(f[:3])}  {text[:50]}")
        continue
    if int(f[0], 8) not in (5, 0o14):
        continue
    to = nam + int(f[2], 8)
    n += 1
    if to in data or (to, 0) not in code:
        continue
    gap = addr - to
    if gap <= 0:
        print(f"ВПЕРЁД  {addr:05o} -> {to:05o}  {text[:40]} | {code[to, 0][:40]}")
    elif least is None or gap < least[0]:
        least = (gap, addr, to, text[:40])
print("прямых записей", n, "наименьший запас", least)
