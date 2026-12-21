#!/usr/bin/env python3
"""Колоды для проверки экстракодов Э50 '1xx', '2xx' из оверлеев ЭК2-ЭК6 и
ЭКСТ (tools/deckcheck.sh ek).

    sim/ekdeck.py КАТАЛОГ     пишет туда по колоде на вызов: ekNNN[_K].job

Номер функции - адрес Э50 (восьм.), раскладка по модулям - ДЕШЭК в ЭКВВОДе.
Авост кончает задачу, поэтому каждый вызов - в своей колоде. Колода
печатает свой номер, затем сумматор после экстракода (восьм. 16 цифр) и
буфер BUF; сумматор перед вызовом - параметр ACC.
"""
import os
import sys

from e64deck import Deck, info

# Функция -> список значений сумматора; "BUF" - адрес буфера колоды.
# Значения подобраны по tools/deckcover.py из 0, 1, BUF, 0o40000000 и ALL:
# оставлены те, что проходят новые команды. 126, 132, 144, 166 (и
# часть других) - только для АРФА (Е48-1(М2) = ЕЗАР), здесь лишь отказ;
# 174 запрещен всегда.
ALL = 0o7777777777777777
DISK = "ЛЕНТ 40(2063)^"
SYSDISK = "ЛЕНТ 40(2048)^"
V2063 = 0x2063
PW = [(0o120, V2063, {0o15: 0o1234})]
PWR = [(0o120, V2063, {0o15: 0o41234})]
CALLS = {
    # ЭК2
    0o104: [0, 1, ("BUF", "", [0x4199]), ("BUF", "", [0x1234])],
    0o153: [0], 0o155: [0, ALL, (0, "", (), {0o15: 1, 0o17: "BUF"}),
                         (0x4199, "", (), {0o17: "BUF"})],
    0o156: [0, (1 << 23 | 0o40 << 12, DISK), (1 << 23 | 0o41 << 12, DISK),
            (1 << 23 | 0o40 << 12, SYSDISK)],
    0o161: [0, 1, 0o10],
    0o162: [0, (0o40 << 12, DISK), (0o41 << 12, DISK), (0o40 << 12, SYSDISK)],
    0o163: [0, (0o40 << 12, DISK)],
    0o164: [0],
    0o170: [0],
    # ЭК3
    0o142: [0, 0o77],
    0o143: [0, ALL, 0x120100, 0x120600, 0x121100, 0x121600, 0x129999],
    # 056 - канал занятой задачи; ее время зависит от прогона, печатается
    # только 24-13 р. остатка
    0o146: [0, 1, (0o56, "", (), None, 0o77770000)],
    0o150: [0, ALL, 1 << 24, 2 << 24, 3 << 24],
    0o151: [0, 1, 0o56], 0o152: [0],
    0o154: [0, ALL, 1 << 40, 2 << 40, 3 << 40],
    # ЭК4. Э73 - запрос массива N+1 входного потока; пароли - на том 2063
    # (двоично-десятичный номер), PW - поставить пароль на запись перед вызовом
    0o73: [0, 1, 2, 0o66, 0o67],
    0o120: [0, 1, (V2063, "", (), {0o15: 0o1234}),
            (V2063, "", (), {0o15: 0o41234}),
            (0o321 << 36 | V2063, "", (), {0o15: 0o777}, None, PW),
            (0o1234 << 36 | V2063, "", (), {0o15: 0o777}, None, PW),
            (0o1234 << 36 | V2063, "", (), {0o15: 0o40777}, None, PWR)],
    0o121: [0, "BUF", (V2063, DISK), (V2063, DISK, (), {0o15: 0o1234}, None, PW),
            (V2063, DISK, (), {0o15: 0o321}, None, PW),
            (V2063, "", (), {0o15: 0o1234}, None, PW),
            (V2063, DISK, (), {0o15: 0o41234}, None, PWR)],
    0o123: [0, (V2063, DISK), (V2063, DISK, (), None, None, PW)],
    0o144: [0], 0o166: [0],
    0o174: [0],
    # ЭК5
    0o140: [0], 0o147: [0, 1], 0o176: [0, "BUF"], 0o177: [0, 1, ALL],
    # ЭК6
    0o171: [0, 1], 0o202: [0, "BUF"], 0o203: [0], 0o204: [0, 1],
    0o205: [0, 1], 0o206: [0], 0o207: [0], 0o210: [0, ALL], 0o211: [0],
    0o212: [0], 0o213: [0], 0o214: [0], 0o215: [0], 0o216: [0], 0o221: [0],
    # ЭКСТ
    0o117: [0, 0o40000000], 0o122: [0], 0o125: [0], 0o126: [0],
    0o127: [0, "BUF"], 0o130: [0], 0o132: [0], 0o134: [0], 0o135: [0, "BUF"],
    0o141: [0], 0o165: [0], 0o167: [0], 0o173: [0, ALL],
}
NBUF = 8


def deck(fn, k, acc, passport="", buf=(), regs=None, mask=None, pre=()):
    """regs: регистр -> значение или "BUF" (адрес буфера); mask - что
    оставить от ответа, если остальное зависит от времени прогона; pre -
    вызовы (функция, сумматор, регистры) перед проверяемым, без печати.
    fn < 0100 - сам экстракод fn с исполнительным адресом acc (Э73)."""
    d = Deck(f"EK{fn:o}{'' if k == 0 else f'_{k}'}", passport)
    op = "Э50" if fn >= 0o100 else f"Э{fn:o}"
    d.title(f"{op} {fn:o} {'БУФ' if acc == 'BUF' else format(acc, 'o')}")
    buf = d.label((list(buf) + [0] * NBUF)[:NBUF])
    par = buf if acc == "BUF" or fn < 0o100 else d.label([acc])
    res = d.label([0] * 4)
    for pfn, pacc, pregs in pre:
        for r, v in pregs.items():
            d.code.append(f"      {r:2d} ,VTM , {v}")
        d.code += [f"         ,XTA , {d.label([pacc])}",
                   f"         ,*50 , {pfn:o}B"]
    for r, v in (regs or {}).items():
        d.code.append(f"      {r:2d} ,VTM , {buf if v == 'BUF' else v}")
    if fn < 0o100:
        d.code += ["         ,XTA ,", f"         ,*{fn:o} , {acc:o}B"]
    else:
        if acc == "BUF":
            d.code += [f"       1 ,VTM , {buf}", "         ,ITA , 1"]
        else:
            d.code.append(f"         ,XTA , {par}")
        d.code.append(f"         ,*50 , {fn:o}B")
    if mask is not None:
        d.code.append(f"         ,AAX , {d.label([mask])}")
    d.code.append(f"         ,ATX , {res}")
    for i, r in enumerate((0o15, 0o16, 0o17), 1):
        d.code += [f"         ,ITA , {r}", f"         ,ATX , {res}+{i}"]
    d.call(res, f"{res}+3", [info(2, l=16, d=20, k=4, last=1)])
    d.call(buf, f"{buf}+{NBUF - 1}", [info(2, l=16, d=20, k=4, last=1)])
    return d


if __name__ == "__main__":
    out = sys.argv[1]
    only = os.environ.get("EKONLY")
    for fn, accs in CALLS.items():
        if only and f"{fn:o}" not in only.split(","):
            continue
        for k, acc in enumerate(accs):
            d = deck(fn, k, *acc) if isinstance(acc, tuple) else deck(fn, k, acc)
            open(f"{out}/{d.name.lower()}.job", "w", encoding="utf-8").write(d.job())
