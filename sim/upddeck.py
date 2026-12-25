#!/usr/bin/env python3
"""Колода карт УПДК для проверки Э60 с перекодировкой (Э60Д): tools/deckcheck.sh
upd, образ с УПДК ДА в генерации делает sim/esprn.py.

    sim/upddeck.py КАТАЛОГ     пишет туда upd.job: программа в кодах читает карты
                               по Э60 и печатает образ каждой

Карта УПДК - колонки с нечетным числом пробивок. Ее
строка - 10 символов текста, поэтому колонки собраны подбором из символов.
"""
import itertools
import random
import sys
from functools import reduce

A = "0123456789+-/,.()=*АБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЫЬЭЮЯDFGIJLNQRSUVWZ"
# Пробивки символов: слова образа карты с этим алфавитом
WORDS = ("0010000100501404 0010260601604211 0010501343006416 0011102305214440 0012064210722045 "
         "0002324752024452 0012545453327057 0013006114531464 0013266615634271 "
         "0013507357036476 0013750060341103 0014210521543710 0004451262646000").split()
BITS = "".join(f"{int(w, 8) & (1 << 40) - 1:040b}" for w in WORDS)
HOLES = {c: int(BITS[8 * i:8 * i + 8], 2) for i, c in enumerate(A)}
THREE = {}      # тройки символов по сумме пробивок
for t in itertools.combinations(A, 3):
    THREE.setdefault(reduce(int.__xor__, (HOLES[c] for c in t)), []).append(t)


def upd(rnd, blocks=10, even=False, wild=None):
    """Карта: blocks полос по 8 колонок, остальное - пробелы (они с пробивками, это не УПДК); even - в двух
    колонках пробивок четное число; wild - полоса пробелов в середине."""
    strips = []
    for b in range(10):
        if b >= blocks or b == wild:
            strips.append(" " * 12)
            continue
        while True:
            s = rnd.choices(A, k=9)
            need = 0xFF ^ reduce(int.__xor__, (HOLES[c] for c in s)) ^ (3 if even and b == 3 else 0)
            if need in THREE:
                break
        s += rnd.choice(THREE[need])
        rnd.shuffle(s)
        strips.append("".join(s))
    return "".join("".join(st[r] for st in strips) for r in range(12)).rstrip()


def main():
    rnd = random.Random(60)
    cards = [upd(rnd) for _ in range(4)] + [upd(rnd, n) for n in (9, 5, 1)]
    cards += [upd(rnd, even=True), upd(rnd, wild=4), "", "ТЕСТ", "А" * 120, upd(rnd)]
    code = "".join("К00 22 00000 00 060 3000К00 22 00000 00 064 3100" for _ in range(2 * len(cards)))
    words = "ЕВ3100С0000300000003027С{:016o}".format(2 << 44 | 16 << 24 | 1 << 23 | 20 << 12 | 5)
    with open(f"{sys.argv[1]}/upd.job", "w", encoding="utf-8") as f:
        f.write(f"ШИФР 419999 ЗС5^\nЛИС 0-2^\nВХО 2000^\nВРЕ 10^\nЕВ2000{code}К00 074 0000 00 074 0000\n"
                f"{words.replace('ЕВ', 'В', 1)}ЕВ1А3\n\x1d" + "".join(c + "\n" for c in cards) + "\x1dЕКОНЕЦ\n")


if __name__ == "__main__":
    main()
