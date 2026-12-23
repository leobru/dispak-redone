#!/usr/bin/env python3
"""Колоды для проверки Э62 (функция - исполнительный адрес: 001-057 в ЭКГДР,
060-136 в КАНАЛе) и Э63 (время, КАНАЛ) - tools/deckcheck.sh gdr.

    sim/gdrdeck.py КАТАЛОГ    по колоде на вызов: gFFF[_K].job, wFFF[_K].job (Э63)
    GDRONLY=g60,w2 ...        только эти

Случаи одной функции идут в одной колоде подряд; с предшествующими вызовами,
паспортом или авостом (solo) - в своей. Свободные номера - вместе, колода g0.
Печатается
сумматор после экстракода, М15, М16 и буфер. Подчиненной задачи здесь нет:
функции для нее проверяются на отказ и на работу с самой задачей (СМ = 0).
"""
import os
import sys

from e64deck import Deck, info
from ekdeck import ALL, DISK, NBUF

B = "BUF"
S = 1 << 47


class C:
    """Вызов: сумматор, М15, буфер, предшествующие вызовы (экстракод, функция,
    сумматор, М15), mask - что оставить от ответа (время зависит от прогона),
    bmask - то же для слов буфера."""
    def __init__(self, acc=0, m15=B, buf=(), pre=(), mask=None, bmask=None,
                 passport="", solo=False):
        self.__dict__.update(locals())
        self.solo = solo or bool(pre) or bool(passport)


# Есть ли подчиненная: разбор номера общий (ЕСПОД), все его ветви - на 54
SUBALL = [0, C(1), C(0o56), C(0o77), C(0x419999), C(0x777777)]
SUB = [0, C(1), C(0x777777)]
OPEN = (62, 0o10, 0, 0)
WRITE = (62, 0o5, 0o1234, 1)

E62 = {
    0o1: [0], 0o2: [5], 0o3: [5], 0o4: [5],
    # буфера обмена задачи: 5 - занять канал, 6 - выдать, 7 - снять, 10 - начать,
    # 31 - дать страницу, 32 - отдать, 30 - занять указанную
    0o5: [C(0o1234, 0), C(0o1234, 1), C(0o1234, 7), C(0o1234, 0o77),
          C(0o4321, 1, pre=[OPEN, WRITE]), C(0o4321, 2, pre=[OPEN, WRITE])],
    0o6: [C(0, 1), C(0, 0o77), C(0o20000001, 1, pre=[OPEN, WRITE])],
    0o7: [C(0, 1), C(1, 0), C(1, 0o77), C(0, 1, pre=[OPEN, WRITE])],
    0o10: [0, C(0, pre=[OPEN]), C(0, pre=[OPEN, WRITE])],
    0o11: [0, 1, ALL, 1 << 30], 0o12: [5], 0o13: [0], 0o14: [5], 0o15: [5],
    0o16: [C(0, mask=0)], 0o17: [5], 0o20: [5], 0o21: [5], 0o22: [C(0, mask=0)],
    0o23: [5], 0o24: [5], 0o25: [5], 0o26: [5], 0o27: [5],
    0o30: [0, 1, 0o37, C(1, pre=[(62, 0o30, 1, 0)])],
    0o31: [0, C(0, pre=[(62, 0o31, 0, 0)]), C(0, pre=[(62, 0o31, 0, 0)] * 40)],
    0o32: [0, 1, 0o37, C(1, pre=[(62, 0o30, 1, 0)])],
    0o33: [5], 0o34: [5], 0o35: [5], 0o36: [5], 0o37: [0],
    # 40 - состояние задачи: время решения и остаток не печатаются
    0o40: [0, 1, 0o377, C(0x777777), C(0x419999, mask=0o7777777777777400, bmask=0),
           C(0x419999, 0o76000)],
    0o41: [*[C(t << 18 | 0o2 << 12 | z) for t in (0, 1, 2, 4, 3) for z in (0, 1)],
           C(0o37 << 12, solo=True), C(0o377 << 24 | 0o2 << 12)],
    0o42: [0], 0o43: [0], 
    # отказ от потока печати (тип 1) у самой задачи гасит и печать колоды
    0o44: [*[t << 18 for t in (2, 4)], 0o377 << 24 | 1 << 18],
    0o45: [0],
    0o46: [*SUB, C(1, 0o10001), C(1, 0o50000)],
    0o47: [*SUB, C(1, 0o76000)], 0o50: SUB, 0o51: SUB, 0o52: SUB,
    0o53: [*SUB, C(0, 0), C(0, 0o3777, solo=True)], 0o54: SUBALL, 0o55: SUB, 0o56: [0],
    0o57: [0, S, 1, 1 << 30],
    # КАНАЛ
    0o60: [0], 0o61: [0], 0o62: [0],
    0o63: SUB, 0o64: SUB, 0o65: SUB, 0o66: SUB, 0o67: SUB,
    0o70: [*SUB, C(0, 0o76000)], 0o71: SUB, 0o72: SUB, 0o73: [*SUB, C(1, 0o37)],
    0o74: SUB, 0o75: [*SUB, C(1, 0o76000)], 0o76: SUB, 0o77: [C(0, solo=True), *SUB[1:]],
    0o100: [0, 1], 0o101: [0, 1, 0o56, 0o77], 0o102: [0, 1, 2, 0o60, 0o77],
    0o103: [0, 1, 0o377], 0o104: [0, 1, 0o56, 0o77, 1 << 24 | 1],
    0o105: [0, 0o30, 0o77, C(0o40, passport=DISK), C(S | 0o40, passport=DISK),
            C(S | 0o40, pre=[(62, 0o105, 0o40, 0)], passport=DISK), C(0o41, passport=DISK)],
    0o106: [5], 0o107: [0, 1, 0o56], 0o110: [5],
    0o111: SUB, 0o112: [C(0, 0), C(0, 1), C(1, 1)],
    0o113: [C(0, 0), C(0, 0o71717), C(1, 0o71717)], 0o114: [C(0, 0), C(0, 0o71717), C(1, 0o71717)],
    0o115: [0, 1], 0o116: [5], 0o117: [C(0, 0), C(0, 1), C(1, 1)],
    0o120: [0, 1, 0o100001, 0o7700001, 0o5600001, 0o100000],
    0o121: [*[C(0, m, [S]) for m in range(4)], C(1, 0, [S]), C(0o56, 0, [S])],
    0o122: [*[C(0, m) for m in range(4)], C(1, 0), C(0, 1, pre=[(62, 0o121, 0, 1)])],
    0o123: [0, 1, 1 << 40, 1 << 40 | 1],
    0o124: [0, 1, 0o542, 0o6705, 0o5450, 0o1743, 0o3607],
    0o125: [C(0, 0), C(0, 1), C(0, 0o37), C(1, 0), C(0o56, 0), C(0o77, 0)],
    0o126: [*SUB, C(1, 0o40001), C(1, 0o60001)],
    0o127: [0], 0o130: [0, 1, 0o37], 0o131: [0],
    0o132: [0], 0o133: [0], 0o134: [0], 0o135: [0], 0o136: [0],
}
JUNK = 0o0100200400  # не текст


def txt(s):
    return int.from_bytes(bytes(int(c) for c in s), "big")


NEVER = int.from_bytes(b"\x07" * 6, "big")
E63 = {
    0: [C(mask=0)], 1: [C(mask=0)],
    2: [0, C(NEVER, mask=0), C(txt("000100"), mask=0), C(txt("235959")),
        C(NEVER, pre=[(63, 2, txt("000100"), 0)], mask=0),
        C(txt("000050"), pre=[(63, 2, txt("000100"), 0)], mask=0), JUNK],
    3: [0, C(txt("000100"), mask=0), C(txt("235959")),
        C(txt("000050"), pre=[(63, 3, txt("000100"), 0)], mask=0)],
    4: [C(mask=0)], 5: [C(mask=0)], 6: [C(mask=0)],  # 7 - уход в ПЕРЕХ, одиночная задача там висит
    0o10: [0, 5],
}


def add(d, ext, fn, c):
    d.title(f"Э{ext} {fn:o} {c.acc:o} М15 {c.m15 if isinstance(c.m15, str) else format(c.m15, 'o')}"
            .replace("BUF", "БУФ"))
    buf = d.label((list(c.buf) + [0] * NBUF)[:NBUF])
    res = d.label([0] * 4)

    def call(e, f, acc, m15):
        d.code.append(f"      13 ,VTM , {buf if m15 == B else m15}")
        d.code.append(f"         ,XTA , {d.label([acc])}")
        d.code.append(f"         ,*{e} , {f:o}B")
    for p in c.pre:
        call(*p)
    call(ext, fn, c.acc, c.m15)
    if c.mask is not None:
        d.code.append(f"         ,AAX , {d.label([c.mask])}")
    d.code.append(f"         ,ATX , {res}")
    for i, r in enumerate((13, 14), 1):
        d.code += [f"         ,ITA , {r}", f"         ,ATX , {res}+{i}"]
    if c.bmask is not None:
        m = d.label([c.bmask])
        for i in range(NBUF):
            d.code += [f"         ,XTA , {buf}+{i}", f"         ,AAX , {m}", f"         ,ATX , {buf}+{i}"]
    d.call(res, f"{res}+2", [info(2, l=16, d=20, k=4, last=1)])
    d.call(buf, f"{buf}+{NBUF - 1}", [info(2, l=16, d=20, k=4, last=1)])


if __name__ == "__main__":
    out, only = sys.argv[1], os.environ.get("GDRONLY")
    decks = {}
    for ext, pref, calls in ((62, "G", E62), (63, "W", E63)):
        for fn, cases in calls.items():
            for k, c in enumerate(cases):
                c = c if isinstance(c, C) else C(c)
                free = ext == 62 and cases == [5]
                name = "G0" if free else f"{pref}{fn:o}" + (f"_{k}" if c.solo else "")
                if only and name.split("_")[0].lower() not in only.split(","):
                    continue
                add(decks.setdefault(name, Deck(name, c.passport)), ext, fn, c)
    for name, d in decks.items():
        open(f"{out}/{name.lower()}.job", "w", encoding="utf-8").write(d.job())
