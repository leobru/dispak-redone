#!/usr/bin/env python3
"""Колоды для УСТСНЯ - установки и снятия признака архивного тома (tools/deckcheck.sh ust).

    sim/ustdeck.py КАТАЛОГ

Программа берется с рабочего диска сборки и вводится словами с адреса 1; READY=1 - готовая с тома 2113, зона 1701.
Задания - слова "ХzТТТТ" с 70010 (z - знак + или -, ТТТТ - том), конец - нуль. Признаки пишутся в каталог паролей
системного тома (зоны 700 и 701 копии 2053), поэтому колоды идут на настоящем ядре.
"""
import os
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT / "tools"))
import itoglink                                              # noqa: E402
from e64deck import GOST                                     # noqa: E402

OWNER = "419919810623"                                       # шифр архива и номер ЭВМ (в boot.ini - третья)
VOLUMES = "0001 0009 0010 0099 0100 0999 1000 2047 2048 3999 4095"

DECKS = {
    "ustnone": (OWNER, "-2076"),                             # в образе защищен только 2076: список пуст
    # полная строка списка и неполная, переносы в номере, обе зоны; снять; 9999 - такого тома нет
    "ustmany": (OWNER, " ".join("+" + v for v in VOLUMES.split()) + " -0100 -0002 +9999"),
    "ustrow": (OWNER, "+2063 +2064 +2065 +2066 +2067 +2068 +2069 +2070 -2071 -2076"),   # ровно строка
    "ustalien": ("419999", "+2063"),
    "ustevm": (OWNER[:-1] + "1", "+2063"),
}


def program():
    """Слова программы с адреса 1."""
    if os.environ.get("READY"):
        return itoglink.dump(2113, 0o1701, 1)[1:0o272]
    k = dict(x.split(None, 1) for x in open(ROOT / "build/modloc.txt") if x.strip())["устсня"].split()
    m = itoglink.Module(itoglink.dump(2222, int(k[0], 8), int(k[1], 8)))
    image = [0] * 1024
    for a in m.half:
        itoglink.put(image, a, m.value(a, {}))
    return image[1:m.org + m.len]


def main():
    code = "\n".join(f"С{w:016o}" for w in program())
    for name, (cipher, tasks) in DECKS.items():
        words = [int.from_bytes(bytes(GOST[c] for c in " " + t), "big") for t in tasks.split()] + [0]
        data = "\n".join(f"С{w:016o}" for w in words)
        with open(f"{sys.argv[1]}/{name}.job", "w", encoding="utf-8") as f:
            f.write(f"ШИФР {cipher}^\nОЗУ 3^ВРЕ 100^ВХО 2^\nЕВ1\n{code}\nВ70010\n{data}\nЕКОНЕЦ\n")


if __name__ == "__main__":
    main()
