#!/usr/bin/env python3
"""Слова КОНД В'...' модуля, разобранные как две команды БЕМШа (код, записанный числами).

    tools/kondops.py МОДУЛЬ [С ПО]    адреса восьмеричные, как в листинге build/lst/МОДУЛЬ.lst

Печатает адрес, число и две команды; адреса своих меток заменены именами. Годится ли слово как
код, решать глазами: рядом идут константы и тексты.
"""
import re
import sys

SHORT = "ЗП ЗПМ РЕГ СЧМ СЛ ВЧ ВЧОБ ВЧАБ СЧ И НТЖ СЛЦ ЗНАК ИЛИ ДЕЛ УМН СБР РЗБ ЧЕД НЕД СЛП ВЧП СД РЖ СЧРЖ СЧМР Э32 УВВ СЛПА ВЧПА СДА РЖА УИ УИМ СЧИ СЧИМ УИИ СЛИ Э46 Э47".split()
LONG = dict(zip(range(0o22, 0o40), "МОДА МОД УИА СЛИА ПО ПЕ ПБ ПВ ВЫПР СТОП ПИО ПИНО Э36 ЦИКЛ".split()))


def labels(name):
    lab, words = {}, []
    for ln in open(f"build/lst/{name}.lst", encoding="utf-8", errors="replace"):
        m = re.match(r".*?\s([0-7]{5})\s+(?:[0-7]{16}|[0-7]{2} \S+ \S+)\s+\d+\s+\d+ (\S*)\s+(\S+)\s*(.*)", ln)
        if m:
            a = int(m[1], 8)
            if m[2]:
                lab.setdefault(a, m[2])
            n = re.match(r"В’([0-7]+)’", m[4])
            if m[3] == "КОНД" and n:
                words.append((a, int(n[1], 8)))
    return lab, words


def half(h, lab):
    r = h >> 20
    if h >> 19 & 1:
        op, a = h >> 15 & 0o37, h & 0o77777
        name = LONG.get(op, f"?{op:o}")
    else:
        op, a = h >> 12 & 0o77, h & 0o7777 | (0o70000 if h >> 18 & 1 else 0)
        name = SHORT[op] if op < len(SHORT) else f"Э{op:o}"
    return f"{name} {lab.get(a, oct(a)[2:])}" + (f"(М{r:o})" if r else "")


def main():
    lab, words = labels(sys.argv[1])
    lo, hi = (int(x, 8) for x in sys.argv[2:4]) if len(sys.argv) > 3 else (0, 0o77777)
    for a, w in words:
        if lo <= a <= hi and w >> 24:
            print(f"{a:05o} {lab.get(a, ''):8} {w:016o}  {half(w >> 24, lab):26} {half(w & 0o77777777, lab)}")


if __name__ == "__main__":
    main()
