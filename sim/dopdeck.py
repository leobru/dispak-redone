#!/usr/bin/env python3
"""Колоды для ДОПРЕЗа: ввод двоичной перфоленты по Э77 (tools/deckcheck.sh dop).

    sim/dopdeck.py КАТАЛОГ     пишет туда колоды и ленту tape.bin

Лента стоит на втором ФСМ (fs1): с первого вводится сама колода. Информационное слово
Э77 - по адресу М15: 48-46 р. - ФСМ (0 - первый), 15-1 р. - адрес массива, он же в М14.
В слово 0 массива ДОПРЕЗ пишет длину, дальше - байты ленты по 6 в слове, без начальных
нулей. М16 (адрес Э77): 1 - останов, 2-8 - ввод, больше 8 - авост.
"""
import os
import sys

from e64deck import info
from ekdeck import start

KEYDOP = 0o65656                # Э50 167 - загрузить ДОПРЕЗ
KEY77 = 0o0007070700000000      # сумматор Э77
TAPE = bytes(20) + bytes(range(1, 41)) + b"\0\0\x7f\xff" + bytes(20)


def load(d):
    d.code += [f"         ,XTA , {d.label([KEYDOP])}", "         ,*50 , 167B"]


def e77(d, fn):
    """Вызов с известными М13-М15; печать сумматора, М13-М15 и начала массива."""
    d.title(f"Э77 {fn}")
    res = d.label([0] * 4)
    word = d.label([0])
    # Регистры - восьмеричные, как в БЕМШ; Мадлен понимает номера как десятичные.
    d.code += [f"      {0o14} ,VTM , BUF", f"         ,ITA , {0o14}", f"         ,AOX , {d.lit(1 << 45)}",
               f"         ,ATX , {word}", f"      {0o13} ,VTM , 12345B", f"      {0o15} ,VTM , {word}",
               f"         ,XTA , {d.lit(KEY77)}", f"         ,*77 , {fn}", f"         ,ATX , {res}"]
    for i, r in enumerate((0o13, 0o14, 0o15), 1):
        d.code += [f"         ,ITA , {r}", f"         ,ATX , {res}+{i}"]
    # М14, М15 печатаются как разность с тем, что было: 0 - сохранен
    for i, r, what in (2, 0o14, "BUF"), (3, 0o15, word):
        d.code += [f"      {r} ,VTM , {what}", f"         ,ITA , {r}", f"         ,AEX , {res}+{i}",
                   f"         ,ATX , {res}+{i}"]
    d.code.append("      14 ,VJM , RST")
    d.call(res, f"{res}+3", [info(2, l=16, d=20, k=4, last=1)])
    d.call("BUF", "BUF+11", [info(2, l=16, d=20, k=4, last=1)])


def deck(name, *fns):
    d = start(name, "")
    d.lit = lambda w: d.label([w])
    d.data.append(" BUF:    ,BSS , 1024")
    load(d)
    for fn in fns:
        e77(d, fn)
    return d


# Ввод (dop2) зависает: errors.md, ДОПРЕЗ. DOPREAD=1 - выдать и эту колоду.
DECKS = {"dop1": (1,), "dop9": (9,), **({"dop2": (2,)} if os.environ.get("DOPREAD") else {})}

if __name__ == "__main__":
    out = sys.argv[1]
    open(f"{out}/tape.bin", "wb").write(TAPE)
    for name, fns in DECKS.items():
        open(f"{out}/{name}.job", "w", encoding="utf-8").write(deck(name, *fns).job())
