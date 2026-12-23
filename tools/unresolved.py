#!/usr/bin/env python3
"""Имена в ВНЕШ, которых нет среди входов названного модуля (ошибка сборки).

    tools/unresolved.py          все src/*.be; печатает МОДУЛЬ: ХОЗЯИН ИМЯ

БЕМШ и РВС о такой ссылке не сообщают: адрес молча получается неверным (так было
с Е26П14 из КИТ). Входы берутся из build/tab (нужна сборка); похожие буквы и
регистр не различаются. Код возврата 1, если что-то нашлось.
"""
import glob
import re
import sys

LAT = str.maketrans("ABCEHKMOPTXY", "АВСЕНКМОРТХУ")


def norm(s):
    return s.upper().translate(LAT)


entry, ext = {}, []
for path in glob.glob("build/tab/*.tab"):
    for line in open(path, encoding="utf-8", errors="replace"):
        f = line.split()
        if "entry" in f:
            entry.setdefault(norm(f[f.index("entry") + 1]), set()).add(norm(f[2]))
for path in sorted(glob.glob("src/*.be")):  # эквивалентности в tab попадают не все - из ВХОД
    own = None
    for line in open(path, encoding="utf-8"):
        f = line.split()
        if not line.startswith("*") and len(f) > 1:
            if norm(f[1]) == "СТАРТ":
                own = norm(f[0])
                entry.setdefault(own, set()).add(own)
            k = 0 if line[0].isspace() else 1
            if norm(f[k]) in ("ВХОД", "ВХОДН") and len(f) > k + 1:
                entry.setdefault(own, set()).update(map(norm, f[k + 1].split(",")))
        if not line.startswith("*") and len(f) > 2 and norm(f[1]) == "ВНЕШ":
            for alias, real, plain in re.findall(r"\(([^,()]+),([^,()]+)\)|([^,()]+)", f[2]):
                ext.append((path[4:-3], norm(f[0]), norm(real or plain)))
bad = [(m, h, n) for m, h, n in ext if n not in entry.get(h, ())]
for m, h, n in bad:
    print(f"{m}: {h} {n}" + ("" if h in entry else "   (нет такого модуля)"))
sys.exit(bool(bad))
