#!/usr/bin/env python3
"""Том 2153 для разметки ленты ЕС-5017 (tools/fmtcheck.sh): паспорт ЗС. директивы РЗЕ заказывает том 2153, зоны 0616-0617.

    sim/fmtdeck.py ОБРАЗ_2053 ВЫХОД [ПРОГРАММА]

ВЫХОД - копия тома 2053 с номером 2153; ПРОГРАММА (по 6 байтов в слове, tools/itoglink.py) - вместо зон 0616-0617.
"""
import os
import sys

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
from mkarch import M48, ZONE, checksum, load, save

VOL, PLACE = 2153, 0o616 + 4          # физическая зона = логическая + 4


def main():
    w = load(sys.argv[1])
    for z in range(len(w) // ZONE):
        for i in (1, 5):
            w[z * ZONE + i] = w[z * ZONE + i] & ~(0o7777 << 12) | VOL << 12
    if len(sys.argv) > 3:
        prog = open(sys.argv[3], "rb").read()
        words = [int.from_bytes(prog[i:i + 6], "big") for i in range(0, len(prog), 6)]
        words += [0] * (2048 - len(words))
        for i, x in enumerate(words[:2048]):
            at = PLACE * ZONE + (8 if i < 1024 else 16) + i
            tag = 1 if x else 2      # контроль команд, как на штатном томе
            w[at] = x | tag << 48
        for z in (PLACE, PLACE + 1):
            checksum(w, z)
    save(sys.argv[2], w)


main()
