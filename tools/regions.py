#!/usr/bin/env python3
"""Что записано в области архива: зоны тома, изменившиеся за прогон.

    tools/regions.py [-t] [-k] ТОМ_ДО ТОМ_ПОСЛЕ      напр. build/arch/2054.bin build/run-per/2054.bin

    tools/regions.py -n ТОМ            новый том целиком: ненулевые слова (подряд одинаковые - одной строкой)

Каталоги архива (зоны до 050) показываются только с -k: изменившиеся слова
первых экземпляров (зона/слово, было, стало), без журнала; области тогда не
показываются. Слова печатаются восьмерично,
с -t - по одному и знаками УПП; даты, времена, сумматор в
строке КОНЕЦ ЗАДАЧИ и имена областей по времени (АДДММЧЧММ) закрыты (*)
и в тексте УПП, и в кодах АЦПУ (БАЦ А: код УПП + 1). Если сумматор и РМР в
кодах АЦПУ сжаты (повторы), длина их разная: они вырезаются, хвост зоны
сдвигается на место, а слово 0 (длина текста) закрывается. После Э64
(печать) это случайный остаток, он зависит от времени ответа архива.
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


def catalogs(a, b):
    runs = []       # зона, слово, шаг, число, было, стало: одинаковые изменения через равный шаг
    for z in (4, 5, 6, 7, 0o10, 0o12, 0o13):
        for i in range(8, ZONE):
            old, new, w = a[z * ZONE + i], b[z * ZONE + i], i - 8
            if old == new:
                continue
            r = runs[-1] if runs else None
            if r and r[0] == z and r[4:] == [old, new] and (r[3] == 1 or w == r[1] + r[2] * r[3]):
                r[2] = r[2] if r[3] > 1 else w - r[1]
                r[3] += 1
            else:
                runs.append([z, w, 0, 1, old, new])
    for z, w, step, n, old, new in runs:
        print(f"{z:02o}/{w:04o} {old:016o} {new:016o}" + (f" и еще {n - 1} через {step}" if n > 1 else ""))


def whole(b):
    runs = []       # зона, слово, число, значение
    for z in range(len(b) // ZONE):
        for w, x in enumerate(b[z * ZONE + 8:(z + 1) * ZONE]):
            if x and runs and runs[-1][3] == x and runs[-1][0] == z and runs[-1][1] + runs[-1][2] == w:
                runs[-1][2] += 1
            elif x:
                runs.append([z, w, 1, x])
    for z, w, n, x in runs:
        print(f"{z:02o}/{w:04o} {x:016o}" + (f" x {n}" if n > 1 else ""))


def cut(codes):
    """Вырезать сжатые сумматор и РМР из строки КОНЕЦ ЗАДАЧИ в кодах АЦПУ."""
    prn = "".join(UPP[c - 1] if 1 <= c < len(UPP) + 1 else "·" for c in codes)
    m = re.search(r"КОНЕЦ·ЗАДАЧИ·([+-][^А]{1,60}?)··АП", prn)
    if not m or re.fullmatch(r"[+-]\d{12}⏨.{4}[0-7]{16}", m[1]):
        return codes, False
    codes = codes[:m.start(1)] + codes[m.end(1):]
    fill = max(re.finditer(rb"\0+", codes), key=lambda f: f.end() - f.start()).start()
    tail = codes[fill - 24:fill].replace(b"\0", b"")        # конец текста - без нулей выравнивания по слову
    pad = m.end(1) - m.start(1) + 24 - len(tail)
    return codes[:fill - 24] + tail + bytes(pad) + codes[fill:], True


def main():
    if sys.argv[1] == "-n":
        return whole(load(sys.argv[2]))
    if sys.argv[1] == "-k":
        return catalogs(load(sys.argv[2]), load(sys.argv[3]))
    show = sys.argv[1] == "-t"
    if show:
        del sys.argv[1]
    a, b = load(sys.argv[1]), load(sys.argv[2])
    for z in range(FIRST, len(b) // ZONE):
        old, new = (w[z * ZONE + 8:(z + 1) * ZONE] for w in (a, b))
        if old == new:
            continue
        print(f"### зона {z:o}")
        codes, short = cut(b"".join(w.to_bytes(6, "big") for w in new))
        new = [int.from_bytes(codes[i:i + 6], "big") for i in range(0, len(codes), 6)]
        text, prn = ("".join(UPP[c - k] if k <= c < len(UPP) + k else "·" for c in codes) for k in (0, 1))
        hide = [False] * len(text)
        for m in [m for t in (text, prn) for m in re.finditer(r"\d\d\.\d\d\.\d\d|А\d{6,8}|\d\d\.\d\d\*|[+-]\d{12}⏨.{4}[0-7]{16}", t)]:
            hide[m.start():m.end()] = [True] * (m.end() - m.start())
        hide[:6] = [short or h for h in hide[:6]]
        out = ["*" * 16 if any(hide[i * 6:i * 6 + 6]) else format(w, "016o") for i, w in enumerate(new)]
        if show:
            shown = "".join("*" if h else c for h, c in zip(hide, text))
            lines = [f"{i:04o} {out[i]} {shown[i * 6:i * 6 + 6]}" for i in range(1024) if new[i]]
        else:
            lines = [f"{i:04o} " + " ".join(out[i:i + 4]) for i in range(0, 1024, 4) if any(new[i:i + 4])]
        print("\n".join(lines))


if __name__ == "__main__":
    main()
