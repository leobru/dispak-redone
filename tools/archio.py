#!/usr/bin/env python3
"""Обмены архива с дисками: сколько их стоит создание и уничтожение области.

    tools/archio.py ОБРАЗ [--n 40] [--job arcnew1|arcdel1] [--raw] [--parse]

Стенд - как у tools/archcrash.py: задача sim/arcdeck.py создает n каталогов
(arcnew1) или уничтожает их (arcdel1); первые --skip команд не считаются. Перед каждым обменом (АРФА, ВЫПЭ70)
машина останавливается и печатается слово обмена, на входе DЕQ - отметка:
им кончается каждый запрос, меняющий каталог. Адреса берутся из build/lst: листинг и образ должны быть одной сборки.
Печатается среднее число обменов на запрос по видам и зонам и ход одного
среднего запроса (--raw - ход всех).
"""
import argparse
import os
import re
import shutil
import sys
from collections import Counter
from types import SimpleNamespace

import archfill
from archfill import TOP
from mkarch import ZONE, checksum, load, save


def label(module, name):
    lst = open(os.path.join(TOP, f"build/lst/{module}.lst"), encoding="utf-8", errors="replace").read()
    return re.search(rf"(7\d{{4}}) \d\d \d+ +\d+ +\d+ +\d+ {name} ", lst)[1]


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("image")
ap.add_argument("--n", type=int, default=1500)
ap.add_argument("--skip", type=int, default=60000000, help="команд до начала счета")
ap.add_argument("--job", default="arcnew1")
ap.add_argument("--at", default="ВЫПЭ70", help="метка АРФЫ, где снимать слово обмена (ЗАПБУЗ - что пишется в журнал; ОБММД,ОБМАН - что читается, считая из буфера)")
ap.add_argument("--buffers", type=int, help="сколько буферов дать архиву на ЭВМ-3 (в томе mkarch.py - 0, т. е. 5)")
ap.add_argument("--parse", action="store_true", help="разобрать прежний протокол, не считая заново")
ap.add_argument("--raw", action="store_true")
a = ap.parse_args()
ios, req = [label("arfa", x) for x in a.at.split(",")], label("arfa", "DЕQ")
script = ('expect -r "(K|О)З\\(.*\\n" echo ### END\n'
          f"step {a.skip}\n"      # ввод колоды - одним step, иначе она портится
          + "".join(f"break {io} ;echo ##IO;ex ACC;c\n" for io in ios) +
          f"break {req} ;echo ##REQ;c\ncontinue\nstep 100000\n")
opt = SimpleNamespace(n=a.n, cycles=1, last=a.job, timeout=55)
name = f"io-{a.job}" + ("" if a.at == "ВЫПЭ70" else f"-{a.at}") + (f"-{a.buffers}" if a.buffers else "")
run = os.path.join(TOP, f"build/run-fill-{name}")
if a.buffers and not a.parse:
    out = os.path.join(TOP, "build/arch-fill-" + name)
    archfill.volume(os.path.abspath(a.image), name, out)
    w = load(f"{out}/2054.bin")
    for z in (4, 4 + 0o10):         # служебная зона и ее дубль, ЯЭВМ
        w[z * ZONE + 8 + 0o23] = w[z * ZONE + 8 + 0o23] & ~0o77 | a.buffers
        checksum(w, z)
    save(f"{out}/2054.bin", w)
    save(f"{out}/fresh.bin", w)
    shutil.copy(a.image, f"{out}/image.bin")
if not a.parse:
    archfill.start(a.image, name, opt, script)[3].wait()
log = open(f"{run}/sim.out", encoding="utf-8", errors="replace").read()
reqs, cur = [], []
for m in re.finditer(r'\(-> [^\n]*\)\s+(?:##REQ|##IO\s+\S+:\s*([0-7 ]+))', log):
    if m[1] is None:
        reqs.append(cur)
        cur = []
    else:
        w = int(m[1].replace(" ", ""), 8)
        if cur[-1:] != [w]:     # продолжение после останова может повторить команду
            cur.append(w)
reqs = reqs[1:]                 # первый - неполный
if not reqs:
    print(log[-1500:])
    sys.exit(f"обменов в {run} не видно")


def kind(w):
    vol, zone = w >> 12 & 0o77, w & 0o7777
    if vol == 0o32 and zone == 0 or vol == 0o33 and zone == 0o10:
        what = "служебная зона"
    elif vol == 0o44:
        what = "журнал"
    elif vol == 0o41:
        what = "лист 76000"
    elif vol in (0o32, 0o33) and zone < 0o100:
        what = f"каталог, зона {zone:o}"
    elif vol in (0o32, 0o33):
        what = "каталог областей"
    else:
        what = f"том {vol:o}"
    return ("ЧТ " if w >> 39 & 1 else "ЗП ") + what + (", дубль" if vol == 0o33 else "")


print("запросов", len(reqs), "обменов", sum(map(len, reqs)))
if a.raw:
    for r in reqs:
        print(len(r), *(f"{w:016o}" for w in r))
else:
    c = Counter(kind(w) for r in reqs for w in r)
    for k, n in c.most_common(30):
        print(f"{n / len(reqs):6.2f} {k}")
    mid = sorted(reqs, key=len)[len(reqs) // 2]
    print(*(f"{w:016o} {kind(w)}" for w in mid), sep="\n")
