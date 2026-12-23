#!/usr/bin/env python3
"""Обращения к таблице через имя соседней ячейки: X(Mi), где X - константа.

    tools/misnamed.py МОДУЛЬ...

При восстановлении исходника команда `сч 03030(М14)` могла получить имя константы,
которая оказалась по адресу 03030, хотя имелась в виду ОЧКУСД-1(М14). Пока адреса
не меняются, это работает; после сдвига - нет (КСБФИЗ, Е18П13 в errors.md).
Печатаются обращения к КОНДам по индексу М1-М17, при которых за Х в памяти стоят
другие слова: место, команда, что лежит в Х-1..Х+4. Таблицы констант (E1-Е48,
Е32П25 и т.п.) попадают сюда тоже - судить по списку.
"""
import glob
import re
import sys

LAT = str.maketrans("ABCEHKMOPTXY", "АВСЕНКМОРТХУ")


def norm(s):
    return s.upper().translate(LAT)


addr, kind = {}, {}                     # (модуль, имя) -> адрес; -> ПАМ, КОНД ...
at = {}                                 # (модуль, адрес) -> имена
glob_ = {}                              # имя -> [модуль]
for path in glob.glob("build/tab/*.tab"):
    mod = path[10:-4]
    for line in open(path, encoding="utf-8", errors="replace"):
        f = line.split()
        if len(f) >= 3 and re.fullmatch("[0-7]{5}", f[0]):
            n = norm(f[2])
            addr[mod, n] = int(f[0], 8)
            at.setdefault((mod, int(f[0], 8)), []).append(n)
            if "entry" in f:
                glob_.setdefault(n, []).append(mod)
text = {p[4:-3]: open(p, encoding="utf-8").read().split("\n") for p in glob.glob("src/*.be")}
for mod, lines in text.items():
    for l in lines:
        m = re.match(r"([^\s*]\S*)\s+(конд|пам|текст|конк)\b", l, re.I)
        if m:
            kind[mod, norm(m[1])] = m[2].upper()
            addr.setdefault((mod, norm(m[1])), None)

for mod in sys.argv[1:]:
    ext = {}                            # свое имя -> (модуль, имя)
    for l in text[mod]:
        m = re.match(r"(\S+)\s+внеш\S*\s+(\S+)", l, re.I)
        if m:
            home = {norm(k): k for k in text}
            rus = norm(m[1])
            for own, name, plain in re.findall(r"\(([^,()]+),([^,()]+)\)|([^,()]+)", m[2]):
                own, name = norm(own or plain), norm(name or plain)
                ext[own] = (rus, name)
    seen = {}
    for n, l in enumerate(text[mod], 1):
        if l.startswith("*"):
            continue
        m = re.match(r"\S*\s+(\S+)\s+([^\s,()+-]+)\([MМ]([0-9]+)\)", l)
        if not m or m[3] == "0":
            continue
        x = norm(m[2])
        name = ext.get(x, (None, x))[1]
        homes = [mod] if (mod, x) in kind else glob_.get(name, [])
        for h in homes:
            if kind.get((h, name)) == "КОНД" and addr.get((h, name)):
                seen.setdefault((x, h, addr[h, name]), []).append(f"{n}:{m[1]}(М{m[3]})")
    for (x, h, a), where in sorted(seen.items(), key=lambda t: t[0][2]):
        if re.fullmatch(r"Е\d+", x):
            continue
        near = " ".join(f"{i:+d}={'/'.join(at.get((h, a + i), ['?']))}" for i in range(1, 5))
        print(f"{mod}: {x} [{h} {a:05o}] {near} :: {' '.join(where[:8])}{' ...' if len(where) > 8 else ''}")
