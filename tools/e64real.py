#!/usr/bin/env python3
"""Точность печати вещественных в Э64 (вид 3) на собранном образе.

    tools/e64real.py [ОБРАЗ]     по умолчанию build/2053.bin

Печатает через Э64 целые, десятичные дроби и случайные числа по всему
диапазону при L = 9, 12, 14, 15 и сравнивает с точным значением слова БЭСМ-6,
округлённым до L-4 цифр. Каждый прогон - в своей копии sim (build/real/).
"""
import concurrent.futures as cf
import glob
import os
import random
import re
import shutil
import subprocess
import sys
from fractions import Fraction

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, f"{TOP}/sim")
from e64deck import Deck, info, real  # noqa: E402

random.seed(64)
SETS = {
    "целые": [random.randrange(1, 100000) for _ in range(160)],
    "дроби": [Fraction(random.randrange(1, 100000), 1000) for _ in range(160)],
    "любые": [Fraction(random.uniform(1, 10)) * Fraction(10) ** random.randrange(-18, 18)
              for _ in range(160)],
}
LENS = (9, 12, 14, 15)


def value(w):
    """Точное значение положительного слова."""
    return Fraction(w & (1 << 40) - 1, 1 << 40) * Fraction(2) ** ((w >> 41) - 64)


def digits(v, n):
    """(цифры, порядок) v = 0.ЦИФРЫ * 10**порядок, округление к ближайшему."""
    e = 0
    while v >= 1:
        v, e = v / 10, e + 1
    while v < Fraction(1, 10):
        v, e = v * 10, e - 1
    d = int(v * 10 ** n + Fraction(1, 2))
    return (d // 10, e + 1) if d == 10 ** n else (d, e)


def run(name, image):
    d = f"{TOP}/build/real/{name}"
    os.makedirs(f"{d}/sim")
    for f in glob.glob(f"{TOP}/sim/*.sh") + glob.glob(f"{TOP}/sim/*.ini") + [f"{TOP}/sim/boot_dispak.b6"]:
        shutil.copy(f, f"{d}/sim")
    ws = [real(x) for x in SETS[name]]
    deck = Deck("REAL")
    lab = deck.label(ws)
    for l in LENS:
        deck.call(lab, f"{lab}+{len(ws) - 1}", [info(3, l=l, d=25, k=5, last=1)])
    open(f"{d}/real.job", "w", encoding="utf-8").write(deck.job())
    for _ in range(2):
        subprocess.run([f"{d}/sim/run.sh", f"{d}/real.job"], capture_output=True,
                       env=dict(os.environ, IMAGE=image, TIMEOUT="60"))
        text = open(f"{d}/sim/run/output.txt", encoding="utf-8").read() \
            if os.path.exists(f"{d}/sim/run/output.txt") else ""
        got = re.findall(r"[+-](\d+)⏨([+-]\d\d)", text.split("КОНЕЦ ЗАДАЧИ")[0])
        if len(got) >= len(ws) * len(LENS):
            break
    res = []
    for i, l in enumerate(LENS):
        part = got[i * len(ws):(i + 1) * len(ws)]
        bad = [(s, e, digits(value(w), l - 4)) for (s, e), w in zip(part, ws)
               if (int(s), int(e)) != digits(value(w), l - 4)]
        worst = max((abs(int(s) - t[0]) for s, e, t in bad if int(e) == t[1]), default=0)
        ex = "; ".join(f"{s}e{e} вместо {t[0]}e{t[1]:+03d}" for s, e, t in bad[:2])
        res.append(f"{name} L={l}: неверно {len(bad)} из {len(part)}, ошибка до {worst} ед. {ex}")
    return res


if __name__ == "__main__":
    image = os.path.realpath(sys.argv[1] if len(sys.argv) > 1 else f"{TOP}/build/2053.bin")
    shutil.rmtree(f"{TOP}/build/real", ignore_errors=True)
    with cf.ThreadPoolExecutor(3) as ex:
        for lines in ex.map(lambda n: run(n, image), SETS):
            print("\n".join(lines))
