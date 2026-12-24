#!/usr/bin/env python3
"""Адреса резидента в Э65 и Э63 (чтение памяти ядра, сведения о задаче) двух образов.

    tools/e65refs.py СТАРЫЙ.bin TAB_СТАРЫЙ НОВЫЙ.bin TAB_НОВЫЙ

TAB - disp70.tab своей раскладки. Команды Э65/Э63 с адресом 0200-05177 по
порядку сопоставляются между образами (по зонам); печатаются те, чей адрес
не сдвинулся вместе с меткой, - то есть взят числом или вычислен.
"""
import bisect
import re
import struct
import sys


def tab(p):
    d = {}
    for l in open(p, encoding="utf-8"):
        q = l.split()
        if len(q) > 2 and re.fullmatch("[0-7]{5}", q[0]) and int(q[0], 8) < 0o5200:
            d.setdefault(q[2], int(q[0], 8))
    return d


def ext(path):
    d = open(path, "rb").read()
    for z in range(4, min(len(d) // 8256, 0o1000)):
        w = struct.unpack("<1024Q", d[z * 8256 + 64:(z + 1) * 8256])
        yield z - 4, [(i, s, w[i] >> s & 0xffffff) for i in range(1024) for s in (24, 0)
                      if w[i] >> s & 0o2770000 in (0o650000, 0o630000)]


def main():
    ia, ta, ib, tb = sys.argv[1:5]
    ta, tb = tab(ta), tab(tb)
    va = sorted((v, k) for k, v in ta.items() if k in tb)
    keys = [v for v, _ in va]
    bad = n = 0
    for (z, a), (_, b) in zip(ext(ia), ext(ib)):
        if len(a) != len(b):
            print(f"зона {z:04o}: команд {len(a)} и {len(b)}, сравнение по порядку неточно")
        for (i, s, x), (j, _, y) in zip(a, b):
            p, q = x & 0o7777, y & 0o7777
            if not 0o200 <= p < 0o5200 or x >> 12 != y >> 12:
                continue
            n += 1
            m = bisect.bisect_right(keys, p) - 1
            want = tb[va[m][1]] + p - keys[m]
            if q != want:
                bad += 1
                print(f"зона {z:04o} слово {j:04o} Э{x >> 12 & 0o77:o} М{x >> 20:o}: {p:05o} = {va[m][1]}+{p - keys[m]}"
                      f" -> {q:05o}, а метка теперь {want:05o}")
    print(f"всего {n}, подозрительных {bad}")


main()
