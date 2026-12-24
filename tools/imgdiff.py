#!/usr/bin/env python3
"""Чем отличаются два образа 2053: зона, слово и оба значения.

    tools/imgdiff.py СТАРЫЙ.bin [НОВЫЙ.bin]     новый по умолчанию build/2053.bin

Слова данных (без служебных) по 48 разрядов; больше 8 отличий в зоне
сворачиваются в одну строку. Для проверки «код не изменился» после замены имён.
"""
import struct
import sys

a = open(sys.argv[1], "rb").read()
b = open(sys.argv[2] if len(sys.argv) > 2 else "build/2053.bin", "rb").read()
M = (1 << 48) - 1
for z in range(min(len(a), len(b)) // 8256):
    x, y = (struct.unpack("<1024Q", t[z * 8256 + 64:(z + 1) * 8256]) for t in (a, b))
    d = [i for i in range(1024) if (x[i] ^ y[i]) & M]
    if len(d) > 8:
        print(f"зона {z - 4:04o}: отличаются {len(d)} слов, {d[0]:04o}-{d[-1]:04o}")
    else:
        for i in d:
            print(f"зона {z - 4:04o} слово {i:04o}: {x[i] & M:016o} -> {y[i] & M:016o}")
