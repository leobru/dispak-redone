#!/usr/bin/env python3
"""Пульт (линия 1, tty1) - телетайп напрямую, а не видеотон.

ttline.py ИЗ В

Во всех непустых вариантах зоны 0750 гасится разряд 24 ШКVТ (слово 036; ГЕНС1
сдвигает его в разряд 48 ШКВИД). В SIMH - set tty1 tt. Контрольная сумма зоны -
как в sim/muxvt.py.
"""
import struct
import sys

M48 = (1 << 48) - 1
CONF = (0o750 + 4) * (8 + 1024) * 8
SHKVT = 0o36

data = bytearray(open(sys.argv[1], "rb").read())


def get(i):
    return struct.unpack_from("<Q", data, CONF + 8 * i)[0]


def put(i, value):
    struct.pack_into("<Q", data, CONF + 8 * i, (get(i) & ~M48) | (value & M48))


for v in range(16):
    first = 8 + v * 0o40
    if get(first) & M48:
        put(first + SHKVT, get(first + SHKVT) & M48 & ~(1 << 23))
cs = 0
for i in range(8, 8 + 1024):
    cs += get(i) & M48
    if cs > M48:
        cs = (cs + 1) & M48
put(3, cs)
put(7, cs)
open(sys.argv[2], "wb").write(data)
