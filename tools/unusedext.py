#!/usr/bin/env python3
"""Лишние имена в ВНЕШ и ВХОД модуля.

unusedext.py МОД...        - внешние, которых нет в тексте модуля, и входы,
                             которые не берет ни один модуль src/*.be
unusedext.py --fix МОД...  - убрать их из src/МОД.be (ВНЕШ и ВХОД без остатка
                             удаляются)
Сравнение без различия регистра и сходных букв латиницы и кириллицы.
"""
import glob
import re
import sys

LAT = str.maketrans("ABCEHKMOPTXY", "АВСЕНКМОРТХУ")


def norm(s):
    return s.upper().translate(LAT)


def fields(line):
    """(метка, операция, остаток) строки или None для комментария."""
    if line.startswith("*") or not line.strip():
        return None
    m = re.match(r"(\S*)\s+(\S+)\s*(.*)", line)
    return m and (norm(m.group(1)), norm(m.group(2)), m.group(3))


def names(arg):
    """Элементы списка ВНЕШ: (текст, внешнее имя, свое имя)."""
    arg = re.match(r"(?:\([^)]*\)|[^\s(])*", arg).group(0)
    for t in re.findall(r"\([^)]*\)|[^,()]+", arg):
        p = [norm(x) for x in t.strip("()").split(",")]
        yield t, p[-1] if len(p) > 1 else p[0], p[0]


def imported():
    """{модуль: {внешние имена}} по всем ВНЕШ и ВНЕШН МОДУЛЬ.ИМЯ."""
    res = {}
    for f in glob.glob("src/*.be"):
        for l in open(f, encoding="utf-8"):
            x = fields(l)
            if x and x[1] == "ВНЕШ":
                # порядок имен в скобках не важен: берутся оба
                for _, a, b in names(x[2]):
                    res.setdefault(x[0], set()).update((a, b))
            elif x and x[1] == "ВНЕШН" and "." in x[2]:
                m, a = norm(x[2].split()[0]).split(".", 1)
                res.setdefault(m, set()).add(a)
    return res


def main():
    args = sys.argv[1:]
    fix = "--fix" in args
    imp = imported()
    for mod in [a for a in args if a != "--fix"]:
        path = f"src/{mod}.be"
        lines = open(path, encoding="utf-8").read().split("\n")
        code, name = [], None
        for l in lines:
            x = fields(l)
            if not x:
                continue
            if x[1] == "СТАРТ":
                name = x[0]
            if x[1] == "ВНЕШ":
                continue
            code.append(norm(l))
        words = set(re.findall(r"[0-9A-ZА-ЯЁ]+", "\n".join(code)))
        out = []
        for l in lines:
            x = fields(l)
            if x and x[1] in ("ВНЕШ", "ВХОД"):
                keep, drop = [], []
                for t, a, b in names(x[2]):
                    if x[1] == "ВНЕШ":
                        used = a in words or b in words
                    else:
                        used = a in imp.get(name, ())
                    (keep if used else drop).append(t)
                if drop:
                    print(f"{mod}: {x[0]} {x[1]} лишние: {','.join(drop)}")
                    if not keep:
                        continue
                    head = re.match(r"\S*\s+\S+\s+", l).group(0)
                    l = head + ",".join(keep)
            out.append(l)
        if fix:
            open(path, "w", encoding="utf-8").write("\n".join(out))


main()
