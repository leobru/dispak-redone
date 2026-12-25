#!/usr/bin/env python3
"""Поиск половин слова (24 разряда) или целых слов в образах дисков.

    tools/findcmd.py ШАБЛОН[,ШАБЛОН...] ОБРАЗ...

ШАБЛОН восьмеричный: 8 цифр - любая половина слова, 16 цифр - слово целиком;
точка - любая цифра. Команда «зп '3105'(М3)» - 14003105, «мода '43105'» -
02243105 (4 разряда регистра, затем короткий или длинный формат). Понимает
образы SIMH (зона 8 + 1024 слова по 8 байт) и dispak (сектор 6 байт на слово).
Печатает образ, зону файла, слово и его содержимое.
"""
import re
import sys

M = (1 << 48) - 1


def words(data):
    if len(data) % 8256 == 0 and data[7:8] != b"" and len(data) >= 8256:
        for z in range(len(data) // 8256):
            for i in range(1024):
                o = z * 8256 + 64 + i * 8
                yield z, i, int.from_bytes(data[o:o + 8], "little") & M
    else:
        for z in range(len(data) // 6192):
            for i in range(1024):
                o = z * 6192 + 48 + i * 6
                yield z, i, int.from_bytes(data[o:o + 6], "big")


def main():
    pats = [re.compile(p) for p in sys.argv[1].split(",")]
    for name in sys.argv[2:]:
        for z, i, w in words(open(name, "rb").read()):
            if not w:
                continue
            s = f"{w:016o}"
            for p in pats:
                if p.fullmatch(s) or p.fullmatch(s[:8]) or p.fullmatch(s[8:]):
                    print(f"{name}: зона {z:04o} слово {i:04o}: {s}  {p.pattern}")


if __name__ == "__main__":
    main()
