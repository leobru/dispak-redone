#!/usr/bin/env python3
"""Адреса всех меток всех модулей (по build/tab/*.tab).

labels.py > labels.base        - снимок
labels.py --check labels.base  - метки, сменившие адрес (код возврата 1),
                                 и исчезнувшие/новые метки по модулям
labels.py --check labels.base --allow М1,М2 - то же без модулей М1, М2
                                 (переписанные модули, их метки свободны);
                                 М1:0577 - свободны только метки после 0577
"""
import glob
import sys


def current():
    labels = {}
    for tab in sorted(glob.glob("build/tab/*.tab")):
        mod = tab[len("build/tab/"):-len(".tab")]
        for line in open(tab, encoding="utf-8"):
            f = line.split()
            if len(f) >= 3:
                labels[(mod, f[2])] = f[0]
    return labels


def main():
    cur = current()
    if len(sys.argv) == 1:
        for (mod, name), addr in sorted(cur.items()):
            print(mod, name, addr)
        return 0
    base = {}
    for line in open(sys.argv[2], encoding="utf-8"):
        mod, name, addr = line.split()
        base[(mod, name)] = addr
    allow = sys.argv[4].split(",") if len(sys.argv) > 4 and sys.argv[3] == "--allow" else []
    free = {m: int(a or "-1", 8) for m, _, a in (x.partition(":") for x in allow)}  # после какого адреса
    keys = [k for k in sorted(set(base) | set(cur))
            if k[0] not in free or int(base.get(k, cur.get(k)), 8) <= free[k[0]]]
    moved = [(k, base[k], cur[k]) for k in keys if k in cur and k in base and base[k] != cur[k]]
    for (mod, name), a, b in moved:
        print(f"MOVED {mod} {name} {a} -> {b}")
    for k in keys:
        if k not in cur:
            print(f"gone  {k[0]} {k[1]} {base[k]}")
        elif k not in base:
            print(f"new   {k[0]} {k[1]} {cur[k]}")
    return 1 if moved else 0


if __name__ == "__main__":
    sys.exit(main())
