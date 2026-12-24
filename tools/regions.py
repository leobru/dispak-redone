#!/usr/bin/env python3
"""Что записано в области архива: зоны тома, изменившиеся за прогон.

    tools/regions.py [-t] ТОМ_ДО ТОМ_ПОСЛЕ      напр. build/arch/2054.bin build/run-per/2054.bin

Каталоги архива (зоны до 050) не показываются. Слова печатаются восьмерично,
с -t - по одному и знаками УПП; даты, времена, сумматор в
строке КОНЕЦ ЗАДАЧИ и имена областей по времени (АДДММЧЧММ) закрыты (*)
и в тексте УПП, и в кодах АЦПУ (БАЦ А: код УПП + 1).
"""
import re
import struct
import sys

ZONE = 1032
M48 = (1 << 48) - 1
FIRST = 0o50
UPP = ("0123456789+-/,. ⏨^()x=;[]*‘’#<>:АБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЫЬЭЮЯDFGIJLNQRSUVWZ")


def load(name):
    d = open(name, "rb").read()
    return [x & M48 for x in struct.unpack(f"<{len(d) // 8}Q", d)]


def main():
    show = sys.argv[1] == "-t"
    if show:
        del sys.argv[1]
    a, b = load(sys.argv[1]), load(sys.argv[2])
    for z in range(FIRST, len(b) // ZONE):
        old, new = (w[z * ZONE + 8:(z + 1) * ZONE] for w in (a, b))
        if old == new:
            continue
        print(f"### зона {z:o}")
        codes = b"".join(w.to_bytes(6, "big") for w in new)
        text, prn = ("".join(UPP[c - k] if k <= c < len(UPP) + k else "·" for c in codes) for k in (0, 1))
        hide = [False] * len(text)
        for m in [m for t in (text, prn) for m in re.finditer(r"\d\d\.\d\d\.\d\d|А\d{6,8}|\d\d\.\d\d\*|[+-]\d{12}⏨.{4}[0-7]{16}", t)]:
            hide[m.start():m.end()] = [True] * (m.end() - m.start())
        out = ["*" * 16 if any(hide[i * 6:i * 6 + 6]) else format(w, "016o") for i, w in enumerate(new)]
        if show:
            shown = "".join("*" if h else c for h, c in zip(hide, text))
            lines = [f"{i:04o} {out[i]} {shown[i * 6:i * 6 + 6]}" for i in range(1024) if new[i]]
        else:
            lines = [f"{i:04o} " + " ".join(out[i:i + 4]) for i in range(0, 1024, 4) if any(new[i:i + 4])]
        print("\n".join(lines))


if __name__ == "__main__":
    main()
