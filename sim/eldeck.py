#!/usr/bin/env python3
"""Колоды для элементарных функций (Э50 0-7, Э51-Э57) - tools/deckcheck.sh el.

    sim/eldeck.py КАТАЛОГ     el - все функции; elo_K - авосты, по одному

По каждому аргументу - строка: ответ, РМР, режим АУ (РЖ), М15, М17 после экстракода.
Аргументы проходят дважды: с нормализацией и округлением и без них (NTR 3).
"""
import sys

from e64deck import Deck, info, real

POS = [0, 1, 2, 4, 1024, "1/2", "1/3", "7/10", "3/1000", 1000000, "314159/100000"]
BOTH = [*POS, -1, "-1/3", "-7/10", -5, "-3/1000", -100]
UNIT = [0, 1, "1/2", "1/3", "7/10", "999/1000", "1/1000000", -1, "-1/2", "-7/10"]
EXP = [0, 1, 2, "1/3", 10, 40, -1, "-1/3", -10, -100]
RAW = [0o4050000000000001, 0o4110000000000000, 0o6400000000001234]    # ненормализованные
NAT = [*POS[1:], *POS[1:4]]                                        # логарифм
CASES = {(50, 0): POS, (50, 1): BOTH, (50, 2): BOTH, (50, 3): BOTH, (50, 4): UNIT, (50, 5): NAT, (50, 6): EXP,
         (50, 7): BOTH, (51, 0): BOTH, (51, 1): BOTH, (52, 0): BOTH, (52, 1): BOTH, (53, 0): BOTH, (54, 0): UNIT,
         (55, 0): NAT, (56, 0): EXP, (57, 0): BOTH, (57, 5): BOTH}
BAD = [(50, 0, -1), (50, 4, 2), (54, 0, -2), (50, 5, 0), (55, 0, -1), (50, 6, 100), (56, 0, 64)]


def add(d, ext, fn, args):
    d.title(f"Э{ext} {fn:o}")
    ws = [real(a) for a in args]
    if (ext, fn) not in ((50, 4), (54, 0), (50, 6), (56, 0)):
        ws += RAW
    n, tab = len(ws), d.label(ws)
    d.code.append("       2 ,VTM ,")
    for k, mode in enumerate((0, 3)):
        lab = f"L{ext}{fn}{k}"
        d.code += [f"       1 ,VTM , {1 - n}", f" {lab}: 1 ,MTJ , 13", f"      13 ,UTM , {0o1000 + n * (k + 1) - 1:o}B",
                   f"         ,NTR , {mode}", f"       1 ,XTA , {tab}+{n - 1}",
                   f"         ,*{ext} , {fn:o}B", "       2 ,ATX , RES", "         ,YTA ,",
                   "       2 ,ATX , RES+1", "         ,RTE , 77B", "       2 ,ATX , RES+2",
                   "         ,ITA , 13", "       2 ,ATX , RES+3", "         ,ITA , 15", "       2 ,ATX , RES+4",
                   "       2 ,UTM , 5", f"       1 ,VLM , {lab}"]
    d.code.append("         ,NTR ,")
    d.call("RES", f"RES+{10 * n - 1}", [info(2, l=16, d=20, k=5, last=1)])


def deck(name, *calls):
    d = Deck(name)
    for c in calls:
        add(d, *c)
    d.data.append(" RES:    ,BSS , 400")
    return d


if __name__ == "__main__":
    out = sys.argv[1]
    decks = {"el": deck("EL", *[(e, f, a) for (e, f), a in CASES.items()])}
    for k, (e, f, a) in enumerate(BAD):
        decks[f"elo_{k}"] = deck(f"ELO{k}", (e, f, [a]))
    for name, d in decks.items():
        open(f"{out}/{name}.job", "w", encoding="utf-8").write(d.job())
