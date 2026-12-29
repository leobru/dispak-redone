#!/usr/bin/env python3
"""Копия дисков архива (tools/mkarch.py), где в ТАФ помещается таблица МЛ только одной задачи:
проверка ожидания места в ТАФ при включении задачи (АРХИН, ПОБОП; sim/bob4.scr).

    tools/taffull.py ИЗ В [СЛОВ]    каталоги; СЛОВ (дес., 8) - сколько слов ТАФ считать доступными

Меняется адрес в одной команде ВСТТАФ АРФЫ (СЛИА -КОНТАФ(М16)); ее место - из build/lst/arfa.lst.
"""
import os
import re
import shutil
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mkarch import ZONE, checksum, load, save  # noqa: E402

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def equ(name):
    for ln in open(f"{TOP}/src/komar.be", encoding="utf-8"):
        m = re.match(rf"{name}\s+ЭКВ\s+'([0-7]+)'", ln)
        if m:
            return int(m.group(1), 8)
    sys.exit(f"taffull: нет {name}")


def main():
    src, dst = sys.argv[1:3]
    size = int(sys.argv[3]) if len(sys.argv) > 3 else 8
    addr = [int(m.group(1), 8) for ln in open(f"{TOP}/build/lst/arfa.lst", encoding="utf-8")
            for m in [re.search(r"\s([0-7]{5}) 16 25 .*СЛИА\s+-КОНТАФ\(М16\)", ln)] if m]
    if len(addr) != 1:
        sys.exit("taffull: команда ВСТТАФ не найдена")
    zone = 0o721 + 4 + (addr[0] - 0o70000 >> 10)
    os.makedirs(dst, exist_ok=True)
    shutil.copy(f"{src}/2054.bin", dst)
    w = load(f"{src}/2053.bin")
    i = zone * ZONE + 8 + (addr[0] & 0o1777)
    if w[i] >> 24 & 0o77777 != -equ("КОНТАФ") & 0o77777:
        sys.exit(f"taffull: в слове {addr[0]:o} не та команда: {w[i] & (1 << 48) - 1:016o}")
    w[i] = w[i] & ~(0o77777 << 24) | (-(equ("АТАФ") + size) & 0o77777) << 24
    checksum(w, zone)
    save(f"{dst}/2053.bin", w)


if __name__ == "__main__":
    main()
