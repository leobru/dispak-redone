#!/usr/bin/env python3
"""Протокол терминала оператора, который КОНСУЛ ведет на барабане (кольцо из
1022 слов по 6 байтов; слово 0 - ключ 77777777, слово 1 - указатель).

    tools/conslog.py КАТАЛОГ_ПРОГОНА [--raw]

Лист печатается от старых записей к новым, время и дата заменены на "**"
(--raw - без замены). Байты вне кода ГОСТ - в виде <восьм.>.
"""
import re
import struct
import sys

G = {i: c for i, c in enumerate("0123456789+-/,. ")}
G.update({0o40 + i: c for i, c in enumerate("АБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЫЬЭЮЯDFGIJLNQRSUVWZ")})
M48 = (1 << 48) - 1


def sheet(run):
    for name in ("drum1x.bin", "drum2x.bin"):
        d = open(f"{run}/{name}", "rb").read()
        w = [x & M48 for x in struct.unpack(f"<{len(d) // 8}Q", d)]
        for z in range(len(w) // 1032):
            b = w[z * 1032 + 8:(z + 1) * 1032]
            if b[0] == 0o77777777 and any(b[2:]):
                return f"{name} зона {z:o}", b
    sys.exit("### протокола КОНСУЛа нет")


where, b = sheet(sys.argv[1])
raw = "--raw" in sys.argv
ptr = b[1] & 0o1777
print(f"# {where}: указатель {ptr:o}, байт {b[1] >> 15 & 7}, слово 1 = {b[1]:o}")
words = b[2:ptr + (b[1] >> 15 & 7 != 5)]
if b[ptr + 2 & 0o1777]:                 # кольцо пройдено: старые записи впереди
    words = b[ptr + 1:] + words
codes = [w >> s & 0xFF for w in words for s in range(40, -1, -8)]
txt = "".join("\n" if c == 0o377 else G.get(c, f"<{c:o}>") for c in codes)
if not raw:
    # запись кончается числом и временем (6 цифр после ее конца)
    txt = re.sub(r"\n\d{6}", "\n******", re.sub(r"\d{2}([.:]\d{2})+", "**.**", txt))
print(txt)
