#!/usr/bin/env python3
"""Размеры модулей по листингам build/lst/*.lst.

Для модуля: ДЛИНА ПРОГ (все слова модуля, с литералами), из них рабочих
ячеек (ПАМ) и констант (КОНД, ТЕКСТ) по исходнику src/*.be, остальное - код.

modsize.py [МОД...]                - таблица (по умолчанию ПРИК1-ПРИК8)
modsize.py --save sizes.base [МОД...] - снимок
modsize.py --base sizes.base [МОД...] - с разницей относительно снимка
"""
import re
import sys

PILOT = ["prik1", "prik2", "prik3", "prik4", "prik5", "prik6", "prik7", "prik8"]


def words(n):
    """Число слов в операнде ПАМ: 1, 6, '12'(восьм.), В'12'."""
    n = n.strip()
    m = re.fullmatch(r"[ВB]?[’'](\d+)[’']", n)
    if m:
        return int(m.group(1), 8)
    if re.fullmatch(r"\d+", n):
        return int(n)
    return None


def size(mod):
    lst = open(f"build/lst/{mod}.lst", encoding="utf-8", errors="replace").read()
    m = re.search(r"ДЛИНА ПРОГ=(\d+)", lst)
    total = int(m.group(1), 8)
    pam = kond = 0
    for line in open(f"src/{mod}.be", encoding="utf-8"):
        if line.startswith("*"):
            continue
        f = line.split()
        if not f:
            continue
        op = f[1] if not line[0].isspace() and len(f) > 1 else f[0]
        arg = (f[2] if not line[0].isspace() else f[1]) if len(f) > (2 if not line[0].isspace() else 1) else "1"
        op = op.upper()
        if op == "ПАМ":
            w = words(arg)
            pam += 1 if w is None else w
        elif op in ("КОНД", "ТЕКСТ"):
            kond += 1
    return total, pam, kond


def main():
    args = sys.argv[1:]
    mode = base = None
    if args and args[0] in ("--save", "--base"):
        mode, base = args[0], args[1]
        args = args[2:]
    mods = args or PILOT
    old = {}
    if mode == "--base":
        for line in open(base, encoding="utf-8"):
            f = line.split()
            old[f[0]] = int(f[1], 8), int(f[2])
    rows = [(m, *size(m)) for m in mods]
    if mode == "--save":
        with open(base, "w", encoding="utf-8") as out:
            for m, t, p, k in rows:
                out.write(f"{m} {t:o} {p}\n")
        return
    print("модуль   длина(8) ПАМ КОНД" + ("   было(8) ПАМ  разница" if old else ""))
    st = so = 0
    for m, t, p, k in rows:
        line = f"{m:8} {t:8o} {p:3} {k:4}"
        if m in old:
            ot, op = old[m]
            st += t
            so += ot
            line += f"   {ot:7o} {op:3} {t - ot:+6d}"
        print(line)
    if old:
        print(f"итого: {st} слов, было {so}, разница {st - so:+d}")


if __name__ == "__main__":
    main()
