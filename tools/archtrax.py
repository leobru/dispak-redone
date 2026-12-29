#!/usr/bin/env python3
"""Распечатка трассы архива (ТРАХ) с тома 2056: по записи в строке, время погашено.

    tools/archtrax.py 2056.bin

Запись: слово-заголовок (48-43 р. - вид, 42-37 р. - канал задачи, 10-1 р. - длина), дальше данные.
Диски с включенной трассой - tools/mkarch.py --trace, сценарии - sim/trax.scr, trax2.scr.
"""
import sys

from mkarch import M48, ZONE, load

START, TIME = 0o0443200000000000, 0o1561        # заголовок зоны; запись о пуске


def main(name):
    w = load(name)
    for z in range(len(w) // ZONE):
        d = [x & M48 for x in w[z * ZONE + 8:(z + 1) * ZONE]]
        if d[0] >> 33 != START >> 33:
            continue
        print(f"зона {z}")
        i = 1
        while i < 1024 and (n := d[i] & 0o1777):
            head = d[i] & ~(0o777777 << 12) if d[i] >> 36 == TIME else d[i]
            print(f"{i:04o} {head:016o}", *(f"{x:016o}" for x in d[i + 1:i + n]))
            i += n
        print(f"{i:04o} хвост", sum(1 for x in d[i:] if x))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
