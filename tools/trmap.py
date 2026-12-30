#!/usr/bin/env python3
"""Сличить две трассы архива (tools/archtrax.py), пересчитав адреса сдвинутого модуля.

    tools/trmap.py МОДУЛЬ СТАРЫЙ_LST ТРАССА_СТАРАЯ ТРАССА_НОВАЯ

Команды двух листингов (СТАРЫЙ_LST - файл, новый - build/lst/МОДУЛЬ.lst) сопоставляются по тексту исходника;
в каждом слове трассы сравниваются поля 48-31, 30-16 и 15-1 разрядов: они равны или старый адрес слова перешел
в новый. Остальные отличия печатаются. Адрес возврата на перенесенный кусок (подпрограмму) - тоже отличие.
"""
import difflib
import re
import sys


def words(path):
    res, addr = [], None
    for ln in open(path, encoding="utf-8"):
        a = ln[25:30]
        if re.fullmatch(r"[0-7]{5}", a) and ln[24] == " ":
            addr = int(a, 8)
        m = re.search(r"\d{4}  \d{4} (.*)$", ln)
        if m and addr is not None and not m.group(1).startswith("*") and "‾" not in ln[:31] and "_" not in ln[:31]:
            res.append((addr, " ".join(m.group(1)[7:].split())))
    return res


def main():
    mod, old, a, b = sys.argv[1:]
    x, y = words(old), words(f"build/lst/{mod}.lst")
    to = {}
    for op, i, j, k, _ in difflib.SequenceMatcher(None, [w[1] for w in x], [w[1] for w in y], False).get_opcodes():
        if op == "equal":
            for n in range(j - i):
                to.setdefault(x[i + n][0], set()).add(y[k + n][0])
    p, q = open(a).read().split("\n"), open(b).read().split("\n")
    bad = moved = 0
    if len(p) != len(q):
        print(f"строк: {len(p)} и {len(q)}")
        bad += 1
    for n, (s, t) in enumerate(zip(p, q), 1):
        s, t = s.split(), t.split()
        if len(s) != len(t):
            bad += 1
            print(n, "разное число слов")
            continue
        for i, (u, v) in enumerate(zip(s, t)):
            if u == v:
                continue
            ok = re.fullmatch("[0-7]{16}", u) and re.fullmatch("[0-7]{16}", v)
            if ok:
                u8, v8 = int(u, 8), int(v, 8)
                for sh, mask in ((0, 0o77777), (15, 0o77777), (30, 0o777777)):
                    f, g = u8 >> sh & mask, v8 >> sh & mask
                    ok = ok and (f == g or g & 0o77777 in to.get(f & 0o77777, ()) and f >> 15 == g >> 15)
            moved += bool(ok)
            if not ok:
                bad += 1
                print(f"строка {n}, слово {i}: {u} -> {v}")
    print(f"пересчитано слов {moved}, необъясненных {bad}")
    return bool(bad)


if __name__ == "__main__":
    sys.exit(main())
