#!/usr/bin/env python3
"""Команды, служащие рабочими ячейками: запись (ЗП) по метке,
на которой стоит команда, а не КОНД/ПАМ/КОНК.
    tools/codecells.py МОДУЛЬ...     (src/МОДУЛЬ.be)
Настройка команд (запись в исполняемую команду) тоже попадает в список."""
import re
import sys

DATA = {"КОНД", "КОНК", "ПАМ", "ЭКВ", "ЭКВИВ", "ВНЕШ", "СТАРТ", "ТЕКСТ"}
for m in sys.argv[1:]:
    lab, wr = {}, []
    for n, l in enumerate(open(f"src/{m}.be", encoding="utf-8"), 1):
        l = l.upper().rstrip("\n")
        if l[:1] == "*":
            continue
        f = l.split()
        if l[:1] not in ("", " ", "\t") and len(f) > 1:
            lab[f[0]] = (n, f[1])
            f = f[1:]
        if len(f) > 1 and f[0] == "ЗП":
            wr.append((n, re.split(r"[-+(,]", f[1])[0]))
    for n, x in wr:
        if x in lab and lab[x][1] not in DATA:
            print(f"src/{m}.be:{n}: ЗП {x} - строка {lab[x][0]}: {lab[x][1]}")
