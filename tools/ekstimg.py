#!/usr/bin/env python3
"""Образ для веток ЭКСТ, до которых колоды на обычном диске не доходят, и
сравнение зон, записанных колодами.

    tools/ekstimg.py ОБРАЗ НОВЫЙ [N]  образ с заполненными таблицами; N - номер
                                      пары таблицы Э117, которая пуста
    tools/ekstimg.py --cmp КАТ1 КАТ2  зоны ZONES дисков 2053 каждой колоды
                                      двух прогонов deckcheck.sh (build/ek
                                      первого переименовать до второго);
                                      заголовок зоны (в нем дата) не в счет

В новом образе: таблица Э117 полна чужими шифрами (сдвиг таблицы); таблица
Э141 полна; в каталоге паролей (0700, 0701) у томов 4017, 4020, 1000, 1001
стоит признак, который снимает Э173 (48/24 р.), пароль системного тома - 1234.
Номера зон - как в mkdisk.py. Например:

    tools/ekstimg.py build/ekst-base.bin build/tmp/full.bin
    EKONLY=117,141,173 IMAGE=build/tmp/full.bin tools/deckcheck.sh ek
"""
import glob
import os
import struct
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from mkdisk import M48, PARITY_NUM, PHYS_OFFSET, WORD, ZONE, ZONE_WORDS, cyclic_sum48  # noqa: E402

ZONES = (-1, 0o545, 0o700, 0o701)       # Э117, Э141, пароли


def words(img, zone):
    return list(struct.unpack_from(f"<{ZONE_WORDS}Q", img, (zone + PHYS_OFFSET) * ZONE))


def fill(src, dst, hole=None):
    img = bytearray(open(src, "rb").read())
    new = {z: words(img, z) for z in ZONES}

    def put(zone, i, val):
        new[zone][8 + i] = PARITY_NUM << 48 | val
    for k in range(512):
        put(-1, 2 * k, 0o1000000 + k)
        put(-1, 2 * k + 1, 0o2000000 + k)
    if hole is not None:
        put(-1, 2 * int(hole), 0)
        put(-1, 2 * int(hole) + 1, 0)
    for i in range(24):
        put(0o545, 0o1710 + i, 0o3000 + i)
    both = 1 << 47 | 1 << 23
    for zone, i in ((0o701, 7), (0o701, 0o10), (0o700, 0o400)):
        put(zone, i, both)
    put(0o701, 2, 0o1234)
    for z, ws in new.items():
        old = words(img, z)
        for i in range(8):              # контрольные суммы - где они и были
            if old[i] & M48 and old[i] & M48 == cyclic_sum48(old[8:]):
                ws[i] = old[i] & ~M48 | cyclic_sum48(ws[8:])
        struct.pack_into(f"<{ZONE_WORDS}Q", img, (z + PHYS_OFFSET) * ZONE, *ws)
    open(dst, "wb").write(img)


def cmp(a, b):
    bad = 0
    decks = sorted(os.path.basename(p)[:-4] for p in glob.glob(f"{b}/*.job"))
    for d in decks:
        x, y = (open(f"{r}/{d}/sim/run/2053.bin", "rb").read() for r in (a, b))
        for z in ZONES:
            diff = [i - 8 for i, (u, v) in enumerate(zip(words(x, z), words(y, z)))
                    if i >= 8 and u != v]
            if diff:
                bad += 1
                print(f"{d}: зона {z:o}: слова", *(f"{i:o}" for i in diff[:10]))
    print(f"{len(decks)} колод, расхождений: {bad}")
    return bool(bad)


if __name__ == "__main__":
    if sys.argv[1] == "--cmp":
        sys.exit(cmp(*sys.argv[2:4]))
    fill(*sys.argv[1:4])
