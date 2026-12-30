#!/usr/bin/env python3
"""Таблицы меток загрузочных модулей прямо по образу тома - независимая проверка программы МЕТКИ (src/metki.be).

    besmtool dump 2113 --start=0 --length=1200 --to-file=ОБРАЗ
    tools/modtab.py ОБРАЗ МОДУЛЬ   - входы (адрес) и внешние метки (сколько ссылок в теле, 8-ричное)
    tools/modtab.py ОБРАЗ --cmp build/met/tables.out   - сличить с печатью директивы ВСЕ (сеанс tables стенда tools/metcheck.sh)

Модуль - записи по 1020 слов в зоне, подряд: заголовок 12 слов (1, имя, .., [5] блоков тела, [7] блоков ТВХ и входов,
[8] внешних), тело блоками по 12 (10 слов кода, последнее - шкала, 28-9: разряд на полуслово, есть ли ссылка на внешнюю метку),
ТВХ парами «имя, адрес», ТВМ парами «модуль, метка».
"""
import re
import sys
from collections import Counter

AL = "АБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЫЬЭЮЯDFGIJLNQRSUVWZ"


def ch(x):
    return str(x) if x < 10 else AL[x - 32] if 32 <= x < 32 + len(AL) else "_" if x == 15 else "?"


T0 = "СВА. GFЕD КJIН ОNМL SRQР WVUТ .ZУХ .... ЦБ.Ю ГФ.Д .ЙИ. ...Л ..ЯП .Ж.. ШЗЫЬ .ЧЩЭ".split()


def name(w):
    """Имя в коде транслятора."""
    r = ""
    for b in w.to_bytes(6, "big"):
        if b == 0o100:
            r += " "
        elif not b & 0o200:
            r += str(b & 15)
        else:
            r += T0[(b >> 2 & 3) + 8 * (b >> 6 == 3) + 4 * (b >> 4 & 1)][3 - (b & 3)]
    return r.rstrip()


def load(path):
    d = open(path, "rb").read()
    return [int.from_bytes(d[i:i + 6], "big") for i in range(0, len(d), 6)]


def modules(w):
    s = "".join(ch(x) if x != 0o115 else "!" for v in w[1024:3072] for x in v.to_bytes(6, "big"))
    return {n.strip("_"): int(z, 8) for n, z in re.findall(r"(?:^|!)МДЛ___(.{6})42(\d{4})", s)}


def body(w, zone):
    """Слова модуля подряд, без хвостов зон."""
    return lambda i: w[(zone + i // 1020) * 1024 + i % 1020]


def tables(w, zone):
    g = body(w, zone)
    blocks, ent, ext = g(5), g(7) & 0o7777, g(8) & 0o77777
    pos, entb = 12 + 12 * blocks, g(7) >> 24
    ents = [(g(pos + 2 * i), g(pos + 2 * i + 1) & 0o77777) for i in range(ent)]
    pos += 12 * entb
    exts = [(g(pos + 2 * i), g(pos + 2 * i + 1)) for i in range(ext)]
    refs = [0] * (ext + 1)
    last = [0] * (ext + 1)
    for b in range(blocks):
        mask = g(23 + 12 * b) >> 8 & 0xFFFFF        # разряды 28-9: по два на слово
        for i in range(20):
            if mask >> 19 - i & 1:
                v = g(12 + 12 * b + i // 2)
                n = (v >> 24 if i % 2 == 0 else v) & 0o77777
                if n <= ext:
                    refs[n] += 1
                    last[n] = b + 1
    return blocks, ents, exts, refs, last


def printed(path):
    """Печать ВСЕ: модуль -> входы {(имя, адрес)}, внешние [(модуль, метка, ссылок)]."""
    res = {}
    for part in re.split(r"ТАБЛИЦЫ  МЕТОК  МОДУЛЯ +", open(path, errors="replace").read())[1:]:
        lines, ents, exts, mod = part.split("\n"), set(), Counter(), None
        for i, ln in enumerate(lines[1:], 1):
            if ln.startswith("-" * 20):
                break
            if ln.startswith("------"):
                mod = lines[i - 1].strip()
                continue
            for q in re.finditer(r"(.{6})-([0-7]+) *", ln):
                if mod is None:
                    ents.add((q[1].strip(), int(q[2], 8)))
                else:
                    exts[mod, q[1].strip(), int(q[2], 8)] += 1
        res[part.split()[0]] = ents, exts
    return res


def compare(w, path):
    out, bad = printed(path), 0
    for mod, zone in modules(w).items():
        blocks, ents, exts, refs, _ = tables(w, zone)
        ents = {(name(n), a) for n, a in ents}
        exts = Counter((name(m), name(n), refs[i]) for i, (m, n) in enumerate(exts, 1))
        got = out.get(mod, (set(), Counter()))
        if got != (ents, exts):
            bad += 1
            print(f"{mod:6} блоков {blocks:3}: входов {len(ents)}, не напечатано {len(ents - got[0])}; внешних {exts.total()}, "
                  f"не сошлось {(exts - got[1]).total()}; лишних {len(got[0] - ents)}, {(got[1] - exts).total()}")
    print("модулей", len(modules(w)), "напечатано", len(out), "не сошлись", bad)


if __name__ == "__main__":
    w = load(sys.argv[1])
    if sys.argv[2] == "--cmp":
        compare(w, sys.argv[3])
        sys.exit()
    blocks, ents, exts, refs, last = tables(w, modules(w)[sys.argv[2]])
    print("блоков", blocks, "входов", len(ents), "внешних", len(exts))
    for n, a in ents:
        print(f"{name(n):6} {a:05o}")
    for i, (m, n) in enumerate(exts, 1):
        print(f"{name(m):6} {name(n):6} {refs[i]:o} (последняя в блоке {last[i]})")
