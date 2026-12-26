#!/usr/bin/env python3
"""Колоды для ТРУБКИ (Э50 1200 ... 1240, графические устройства) -
tools/deckcheck.sh trub.

    sim/trubdeck.py КАТАЛОГ     tNN (функция 12NN с паролем в М3), nNN (без пароля)

Графопостроитель CalComp - устройство CLC (deckcheck.sh подключает его и сравнивает
выданное: 1205 - слово, 1211 - массив из 64 слов); см. PLOTTER.md, sim/clc.sh.
"""
import sys

from evdeck import Ev

PASSWORD = 0o71717
# 1200 - обмен по 7-му каналу, в SIMH его нет (увв '4023'). 1201-1203, 1210, 1220-1237
# читают программу из зоны 0677, которой нет: машина встает; 1217 не кончается.
# 1216 вызывает ДУДКУ; с 0 на сумматоре она сразу кончает, дальше нужно устройство.
FNS = [4, 5, 6, 7, 0o11, 0o12, 0o13, 0o14, 0o15, 0o16, 0o40]
NOPASS = [1, 6, 0o20]
ACC = {5: [0o1234567012345670, 0o7070707070707070], 0o6: [0, 0o2053 << 12]}


def deck(name, fn, password):
    d = Ev(name)
    for acc in ACC.get(fn, [0]):
        d.title(f"12{fn:02o} {acc:o}")
        d.code.append(f"       3 ,VTM , {PASSWORD if password else 0:o}B")
        d.ex(50, 0o1200 + fn, acc)
        d.code.append("         ,ATX , RES")
        d.show("RES", 1)
    d.data.append(" RES:    ,BSS , 1")
    return d


if __name__ == "__main__":
    for kind, fns in (("t", FNS), ("n", NOPASS)):
        for fn in fns:
            name = f"{kind}{fn:02o}"
            with open(f"{sys.argv[1]}/{name}.job", "w", encoding="utf-8") as f:
                f.write(deck(name.upper(), fn, kind == "t").job())
