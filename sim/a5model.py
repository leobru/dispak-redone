#!/usr/bin/env python3
"""Ввод по А5: протокол стенда sim/slojka.py против модели, написанной по инструкции в конце src/slojka.be.

    MODS=slojka tools/avmcheck.sh; sim/a5model.py [ПРОТОКОЛ (build/run-slojka.txt)]

Модель сама переводит колонки по таблицам ТIВМ, ТСDС, ТGЕ, ТIСТ, ищет сочетания в ТАБКД, обрезает карту и собирает коды из
трех цифр. Карты, где негодных колонок две и больше, могут уйти на другой тип; при расхождении они только считаются.
"""
import os
import re
import sys

here = os.path.dirname(os.path.abspath(__file__))
log = sys.argv[1] if len(sys.argv) > 1 else f"{here}/../build/run-slojka.txt"
text = open(f"{here}/../src/slojka.be", encoding="utf-8").read()
stand = open(f"{here}/slojka.py", encoding="utf-8").read()
sys.argv[1:] = [f"{here}/../build/2053.bin", f"{here}/../build/tab", "-"]
g = {"__file__": f"{here}/slojka.py", "__name__": "stand"}
exec(stand[:stand.index("def ret(reg)")], g)            # карты стенда, без запуска
cards = g["cards"]

lines = re.sub(r"(?ms)^ *АIF \(∧МЫ ЕQ 0\)(\.\S+).*?^\1 АNОР", "", text).split("\n")
CODE = {}
for e, name in enumerate(("ТIВМ", "ТСDС", "ТGЕ", "ТIСТ")):
    i = next(i for i, s in enumerate(lines) if re.match(name + r"\s+КОНД", s))
    tab = []
    while len(tab) < 258:
        m = re.search(r"КОНД\s+([ХВ])’(.*?)’", lines[i])
        i += 1
        if m:
            v = m[2].translate(str.maketrans("АВСЕ", "ABCE"))
            tab += ((1 << 48) - 1 if v == "-1" else int(v, 16 if m[1] == "Х" else 8)).to_bytes(6, "big")
    for c in range(1, 4096):                            # 9 8 0 - + и старшая из пробивок 1-7
        d = max((r for r in range(1, 8) if c >> (r + 2) & 1), default=0)
        v = tab[((c >> 10 & 3) << 3 | (c >> 2 & 1) << 2 | c & 2 | c & 1) << 3 | d]
        CODE[e, c] = 0x7F if v == 255 else g["odd"](v)
T2, T3 = {}, {}
for a, b, c, d in re.findall(r"М40В’(\d+)’М16В’(\d+)’М8В’(\d+)’В’(\d+)’", text):
    T2[int(d, 8)] = int(a, 8)
    T3[int(c, 8), int(b, 8)] = int(a, 8)


def digit(b, last):
    v = 0 if b & 127 == 0o140 else b & 127
    return v if v <= last else None


def model(cols, mode, enc):
    kind, by_len, end, algol, key = mode & 3, mode >> 2 & 1, mode >> 3 & 4095, mode >> 15 & 1, mode >> 16 & 4095
    out, k, first, octal = [], None, None, []
    for n, c in enumerate(cols):
        if n >= end > 0 if by_len else c == end:
            break
        b = CODE[enc, c] if c else 0x8F
        if kind == 0 or k is None:
            if kind and c == key:
                k = b
            else:
                out.append(b)
            continue
        if len(octal) == 1 and digit(b, 7) is not None:
            octal.append(b)
            continue
        if len(octal) == 1:
            out += [k, *octal, b]
        elif octal:
            v = digit(b, 7)
            out += [k, *octal, b] if v is None else [g["odd"](digit(octal[0], 3) << 6 | (octal[1] & 7) << 3 | v)]
        elif first is None and digit(b, 3) is not None:
            octal = [b]
            continue
        elif kind == 2:
            if first is None:
                first = b
                continue
            v = T3.get((first & 127, b & 127))
            out += [k, first, b] if v is None else [v]
        else:
            v = T2.get(b & 127)
            out += [k, b] if v is None else [v]
        k, first, octal = None, None, []
    return [127 if v == 255 else v for v in (out + [0o174] * algol + [0] * 120)[:120]]


good = bad = other = 0
for part in re.split(r"^#### ", open(log, encoding="utf-8").read(), flags=re.M)[1:]:
    name, rest = part.split("\n", 1)
    kind, k = name.rsplit("/", 1)
    deck = cards(kind, int(k))
    if not (deck[0][1]["ЯЧВСТ"] >> 38 & 1 and kind.startswith(("а5", "правило", "цепочка"))):
        continue
    for i, ((cols, _, shift), res) in enumerate(zip(deck, re.split(r"^возврат", rest, flags=re.M)[1:])):
        if cols[0] in (5 << 7, 5 << 9):                 # 5/7 и 7/9
            continue
        cell = {(n, int(a, 8)): int(w, 8) for n, a, w in re.findall(r"  (\S+?)\+([0-7]+): ([0-7]+)", res)}
        got = b"".join(cell.get(("БУФПР", shift + j), 0).to_bytes(6, "big") for j in range(20))
        got = [127 if v == 255 else v for v in got]
        enc = cell["СТПАСП", 0] >> 23 & 3
        if got == model(cols, cell["РЕЖА5", 0], enc):
            good += 1
        elif sum(c > 0 and CODE[enc, c] == 127 for c in cols) >= 2:
            other += 1
        else:
            bad += 1
            print(f"{name}, карта {i + 1}: не совпало")
print(f"карт А5 совпало {good}, не совпало {bad}, другой тип {other}")
sys.exit(bad > 0)
