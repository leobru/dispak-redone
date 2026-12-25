#!/usr/bin/env python3
"""СЛОЙКА: опознание и разбор карт на случайных картах и цепочках карт, для сравнения двух сборок.

    sim/slojka.py ОБРАЗ КАТАЛОГ_TAB КАТАЛОГ_ПРОГОНА [СЛУЧАЕВ_НА_ВИД] > протокол

Система останавливается после загрузки (как в sim/avmd.py), СЛОЙКА ставится на
20000, данные В1К - на 24000, Э60Д (перекодировка УПДК) - на 26000; ТБУФ и ФИЗОБМ
заменены заглушками. В протоколе после каждой карты - змейка (БУФПР), колонки
(ПОЛЕПК), ЯЧВСТ, СТПАСП, РЕЖА5, регистры. Рядом с КАТАЛОГ_TAB должен быть каталог
lst той же сборки. Сравнение и эталон (sim/slojka.sum) - tools/avmcheck.sh.
"""
import concurrent.futures as cf
import os
import random
import re
import struct
import subprocess
import sys

image, tabs, run = map(os.path.abspath, sys.argv[1:4])
count = int(sys.argv[4]) if len(sys.argv) > 4 else 30
sim = os.path.dirname(os.path.abspath(__file__))
M48 = (1 << 48) - 1
JOBS = 4


def table(name):
    res = {}
    for line in open(f"{tabs}/{name}.tab", encoding="utf-8", errors="replace"):
        f = line.split()
        if len(f) >= 3 and re.fullmatch("[0-7]{5}", f[0]):
            res[f[2].upper()] = int(f[0], 8)
    return res


def placed(name, marks):
    """Модуль из образа (внешние метки разрешены) по соседним словам листинга."""
    lst = open(f"{tabs}/../lst/{name}.lst", encoding="utf-8", errors="replace").read()
    at = {int(a, 8): int(w, 8) for a, w in re.findall(r"^.{0,30}\s([0-7]{5})\s\s?([0-7]{16})\s", lst, re.M)}
    size = int(re.search(r"ДЛИНА ПРОГ=([0-7]+)", lst)[1], 8)
    for a in sorted(at):
        seq = [at.get(a + i) for i in range(marks)]
        if None in seq or len(set(seq)) < marks:
            continue
        hits = [i for i in range(len(words) - marks) if words[i] == seq[0] and words[i:i + marks] == tuple(seq)
                and i % 1032 >= 8 and (i % 1032 - 8 - a) % 256 == 0]
        if len(hits) == 1:
            pos = hits[0] - (a - 0o10000)
            return words[pos:pos + size]
    raise SystemExit(f"{name}: не найден в образе")


img = open(image, "rb").read()
words = tuple(w & M48 for w in struct.unpack(f"<{len(img) // 8}Q", img))
code, updk = placed("slojka", 5), placed("e60d", 5)
sym = table("disp70")
sym["ФИЗОБМ"] = table("vzu")["ФИЗОБМ"]
v1k = {n: a + 0o14000 for n, a in table("v1k").items()}
BASE, V1K, E60D, RET, FREE = 0o20000, 0o24000, 0o26000, 0o27777, 0o7700
REGS = [f"M{r:o}" for r in range(1, 16)]


def e(n):
    return 1 << (n - 1)


# --- карты: 80 колонок по 12 разрядов: 9 8 7 6 5 4 3 2 1 0 - + ---
def punch(s):
    r = 0
    for c in s:
        r ^= 1 if c == "+" else 2 if c == "-" else 4 << int(c)
    return r


LATIN = {c: punch(z + str(d)) for z, first, letters in (("+", 1, "ABCDEFGHI"), ("-", 1, "JKLMNOPQR"), ("0", 2, "STUVWXYZ"))
         for d, c in enumerate(letters, first)}


def gost_updk(ch):
    upper, lower = ("", "+0", "-0", "+-"), (
        ("0", "1", "2", "3", "4", "5", "6", "7", "8", "9", "082", "083", "084", "085", "086", "087"),
        ("390", "391", "392", "39210", "394", "395", "396", "397", "398", "39801", "39802", "39821", "39804", "39805",
         "39806", "39807"))
    return punch(upper[ch >> 4 & 3]) ^ punch(lower[ch >= 0o100][ch & 15])


def snake(cols):
    """Как читает В1К: разряд за разрядом (с младшего), 12 четверок в слово."""
    bits = [cols[i] >> r & 1 for r in range(12) for i in range(80)]
    return [int("".join(map(str, bits[i:i + 48])), 2) for i in range(0, 960, 48)]


def columns(sn):
    bits = "".join(f"{w:048b}" for w in sn)
    return [sum(int(bits[r * 80 + i]) << r for r in range(12)) for i in range(80)]


def from_bytes(b):
    b = (list(b) + [0] * 120)[:120]
    return columns([int.from_bytes(bytes(b[i:i + 6]), "big") for i in range(0, 120, 6)])


def odd(c):
    return c | (0 if bin(c).count("1") & 1 else 0x80)


def column(rnd):
    s = rnd.choice(("", "", "+", "-", "0"))
    d = rnd.choice(("", *"1234567899", "82", "83", "84", "85", "86", "87"))
    return punch(s + d)


FON = [0xFFFF2F8184, 0x84212F8184, 0x2108421086, 0x2108401086]
PAIRS = [0x322222226663 >> 2 * i & 3 for i in range(23, -1, -1)]
KEY, WORD79 = 0x484, {"IBM": 0o5000400100210102, "CDC": 0o5000004101010041, "GE": 0o5000100102010000,
                      "ICT": 0o5000400100410044, "A5": 0o5000001102000000}


def split(w):
    return [w >> s & 0xFFF for s in (36, 24, 12, 0)]


def card(kind, rnd):
    """Карта и слова В1К: 80 колонок и правка состояния."""
    st = {"СТПАСП": rnd.choice((0, rnd.randrange(4) << 23, rnd.randrange(4) << 23 | rnd.getrandbits(48) & ~(3 << 23))) & ~(e(27) | e(28)),
          "ЯЧВСТ": rnd.getrandbits(48) & ~(e(39) | e(38)) | rnd.choice((0, e(38))), "РЕЖА5": 0, "ПРЕДЕЛ": 0}
    n = rnd.randrange(1, 121)
    if kind == "упп":
        cols = from_bytes(odd(rnd.randrange(0o140)) for _ in range(n))
    elif kind == "упп-ошибки":
        cols = from_bytes(rnd.choice((odd(rnd.randrange(0o140)),) * 12 + (rnd.randrange(256), 0)) for _ in range(n))
    elif kind == "поколонная":
        cols = [column(rnd) for _ in range(min(n, 80))]
    elif kind == "бэсм4":
        while True:                         # строка БЭСМ-4 - две пятерки байтов, маркер - 23-й разряд первой
            rows = [(rnd.getrandbits(40) | rnd.getrandbits(40)) & ~FON[k] if rnd.random() < 0.7 else 0 for k in PAIRS]
            for i in range(0, 24, 2):
                if rows[i] >> 22 & 1 == 0:
                    rows[i:i + 2] = 0, 0
            if any(rows):
                break
        rows[18] = rnd.choice((0x7BDE, 0x7BDE, 0)) << 24 | rows[18] & 0xFFFFFF
        cols = from_bytes(b"".join(r.to_bytes(5, "big") for r in rows))
    elif kind in ("двоичная", "управление"):
        st["СТПАСП"] |= rnd.choice((0, e(27), e(28), e(27) | e(28)))
        if kind == "двоичная":
            first = rnd.choice((0o0622250557707642, 0o0632130221220307, 0o0624244013022617))
            cols = columns([first] + [rnd.choice((0, int.from_bytes(bytes(odd(rnd.randrange(0o140)) for _ in range(6)), "big")))
                                      for _ in range(19)])
        else:
            cols = split(rnd.choice((*WORD79.values(), 5 << 43, 0o21 << 43 & M48, 5 << 45 & M48)))
            cols += [column(rnd) for _ in range(rnd.choice((0, 76)))]
    elif kind.startswith("а5"):
        st["ЯЧВСТ"] |= e(39)
        st["РЕЖА5"] = rnd.choice((1, 0o14000, 0o15000, 0o10000, 0o2000)) << 33
        key, end = KEY, 0
        if kind != "а5" and rnd.random() < 0.8:     # параметры уже заданы картой
            key, end = column(rnd) or KEY, column(rnd)
            length = rnd.randrange(2)
            st["РЕЖА5"] |= rnd.randrange(3) | length << 2 | (rnd.randrange(81) if length else end) << 3
            st["РЕЖА5"] |= rnd.randrange(2) << 15 | key << 16
        if kind == "а5-упп":
            cols = from_bytes(odd(rnd.randrange(0o140)) for _ in range(rnd.randrange(60, 90)))
        elif kind == "а5-управление":
            digits = [punch(str(rnd.randrange(10))) for _ in range(rnd.randrange(12))]
            for _ in range(rnd.randrange(5)):
                digits.insert(rnd.randrange(len(digits) + 1), rnd.choice((0, 0, column(rnd))))
            cols = split(rnd.choice((WORD79["A5"],) * 6 + (*WORD79.values(), 5 << 45 & M48))) + digits
        else:
            cols = []
            while len(cols) < min(n, 78):
                r = rnd.random()
                pair = rnd.choice(("LE", "GE", "OR", "IM", "NO", "DI", "EQ", "VE", "HO", "DG", "DF", "XX", "LX"))
                cols += ([column(rnd)] if r < 0.6 else [key, *(punch(str(rnd.randrange(10))) for _ in range(rnd.randrange(1, 4)))]
                         if r < 0.75 else [key, *(LATIN[c] for c in pair)] if r < 0.9 else [key, column(rnd)] if r < 0.98
                         else [end])
    elif kind.startswith("упдк"):
        st["ПРЕДЕЛ"] = e(33)
        cols = [gost_updk(rnd.randrange(0o140)) for _ in range(min(n, 80))]
        if kind != "упдк":
            for _ in range(rnd.randrange(1, 4)):
                cols[rnd.randrange(len(cols))] = rnd.choice((0, rnd.randrange(1, 4096)))
    else:
        cols = [rnd.getrandbits(12) & rnd.getrandbits(12) if rnd.random() < 0.7 else 0 for _ in range(80)]
        st["ПРЕДЕЛ"] = rnd.choice((0, e(33)))
    cols = (cols + [0] * 80)[:80]
    return cols, st


KINDS = ("упп", "упп-ошибки", "поколонная", "бэсм4", "двоичная", "управление", "а5", "а5-ключ", "а5-упп", "а5-управление",
         "упдк", "упдк-ошибки", "шум")
CASES = [(k, i) for k in KINDS for i in range(count * (3 if k.startswith("а5") else 1))]
CASES += [("цепочка", i) for i in range(2 * count)]


def digits(s):
    return [LATIN[c] if c in LATIN else KEY if c == "_" else punch(c) if c != " " else 0 for c in s]


# Примеры из инструкции к вводу по А5 в конце модуля (_ - ключевая колонка)
A5 = split(WORD79["A5"])


def binary(mark, num):
    """Двоичная карта Дубны (STAPUNCH): вид, номер, контрольная сумма, признак конца, восьмерки колонок с пустой после каждой."""
    rnd = random.Random(f"{mark}/{num}")
    cols = [mark, num, 0, 0]
    for _ in range(8):
        cols += [rnd.getrandbits(12) for _ in range(8)] + [0]
    for c in (0o7777, *cols[:2], *cols[4:]):
        cols[2] ^= c
    return cols


STAN, COSY = 0o1200, 0o5000
RULES = {"ключ и три цифры": ["_175A", "_042A", "_174A", "_377A", "_101A", "_120A", "_111A", "_000A", "_007A", "_140A", "_173A", "_205A", "_178A", "_4AB",
                                "_0_1_", "_0A5", "_1A3", "_2B6", "_185A", "_1 5A"],
         "оборванная тройка": [A5 + digits("010Z_"), "AB_17Z", "_-AB", "_-AB"], "оборванный ключ": ["AB_", "LEAB"],
         "стандартный массив и COSY": [binary(STAN, 0), binary(STAN, 1), "ABC123", binary(COSY, 0), split(WORD79["CDC"]), "A1B2",
                                       binary(COSY, 1), binary(COSY, 2), A5 + digits("010Z_"), "_-A", binary(STAN, 2)],
         "неизвестная карта 7/9": [split(5 << 45 & M48) + [LATIN["X"]], "ABC123"],
         "64 колонки, цифра 4": [A5 + digits("01164_"), "ABC4DEF"],
         "3 колонки": [A5 + digits("01103_"), "ABCDEF"], "без ключа": [A5 + digits("0000_"), "A_175B"],
         "3-1": [A5 + digits("020Z_"), "_A1B_A0B_042_175_GE", "_GEA_XXB_ORC_YYD_174"], "2-1": [A5 + digits("110Z_"), "_-A_A_9_WZAB"]}
CASES += [("правило " + n, 0) for n in RULES]


def cards(kind, k):
    """Карты случая: состояние задается перед первой, модуль и СТПАСП, РЕЖА5 дальше не сбрасываются."""
    rnd = random.Random(f"{kind}/{k}")
    if kind.startswith("правило "):
        st = {"СТПАСП": 0, "РЕЖА5": 1 << 33, "ЯЧВСТ": e(39), "ПРЕДЕЛ": 0}
        res = []
        for c in RULES[kind[8:]]:
            c = c if isinstance(c, list) else digits(c)
            res.append((c + [0] * (80 - len(c)), st, 0))
            st = {"ЯЧВСТ": e(39)}
        return res
    if kind != "цепочка":
        return [(*card(kind, rnd), rnd.choice((0, 20, 60, 80)))]
    res = []
    a5 = rnd.random() < 0.6
    for i in range(rnd.randrange(3, 6)):
        cols, st = card(rnd.choice([n for n in KINDS if n.startswith("а5") == a5]), rnd)
        if i:
            del st["СТПАСП"], st["РЕЖА5"]
        res.append((cols, st, rnd.choice((0, 20, 60, 80))))
    return res


def ret(reg):
    return reg << 20 | 0o30 << 15


RUU = "d RUU 100"                       # режим экстракода, левая команда
stub = {"ТБУФ": (0o10 << 12 | FREE) << 24 | ret(13), "ФИЗОБМ": ret(14) << 24}
prologue = [f"d {FREE:o} {E60D >> 8:o}", *(f"d {sym[n]:o} {w:o}" for n, w in stub.items()), f"break {RET:o}"]
prologue += [f"d {E60D + i:o} {w:o}" for i, w in enumerate(updk)]
SHOW = {"ЯЧВСТ": 1, "СТПАСП": 1, "РЕЖА5": 1, "ПОЛЕПК": 20, "БУФПР": 112}


def batch(part):
    name, ex = str(part), list(prologue)
    for kind, k in CASES[part::JOBS]:
        ex += [f"echo #### {kind}/{k}"]
        ex += [f"d {BASE + i:o} {w:o}" for i, w in enumerate(code)]
        for cols, st, shift in cards(kind, k):          # shift - место карты в кольце БУФПР
            ex += [f"d {v1k['БУФПР'] + i:o} {0o1234567 + i:o}" for i in range(112)]
            ex += [f"d {v1k['БУФПР'] + shift + i:o} {w:o}" for i, w in enumerate(snake(cols))]
            ex += [f"d {v1k['ПОЛЕПК'] + i // 4:o} {cols[i] << 36 | cols[i + 1] << 24 | cols[i + 2] << 12 | cols[i + 3]:o}"
                   for i in range(0, 80, 4)]
            ex += [f"d {v1k[n]:o} {w:o}" for n, w in st.items() if n != "ПРЕДЕЛ"]
            ex += [f"d {v1k['СТВУ']:o} {shift << 8 | 0o177:o}", f"d {sym['ПРЕДЕЛ']:o} {st.get('ПРЕДЕЛ', 0):o}"]
            ex += [f"d M{r:o} {0o1000 + r:o}" for r in range(1, 16)]
            ex += [f"d M7 {V1K:o}", f"d M14 {BASE:o}", f"d M15 {RET:o}", "d ACC 1", RUU, "d M21 2003", "d MGRP 0", "d GRP 0",
                   f"d pc {BASE:o}", "step 400000", "echo == карта", "ex pc", *(f"ex {r}" for r in REGS)]
            ex += [f"ex -o {v1k[n]:o}-{v1k[n] + c - 1:o}" for n, c in SHOW.items()]
    ini = open(f"{sim}/boot.ini", encoding="utf-8").read().split("echo ### BOOTED")[0]
    open(f"{run}{name}.ini", "w", encoding="utf-8").write(ini + "\n".join(["echo ### BOOTED", *ex, "quit"]) + "\n")
    subprocess.run(["sh", "-ec", f'here={sim}; ini="$1"; . "$here/setup.sh"; cp "$here/prime.job" input.txt; '
                    'timeout 60 "$besm6" boot.ini < /dev/null > sim.out 2>&1', "sh", f"{run}{name}.ini"],
                   env={**os.environ, "IMAGE": image, "RUNDIR": f"{run}{name}"}, check=True)
    out = open(f"{run}{name}/sim.out", encoding="utf-8", errors="replace").read()
    return out.split("### BOOTED", 1)[1].split("#### ")[1:]


with cf.ThreadPoolExecutor(JOBS) as pool:
    parts = list(pool.map(batch, range(JOBS)))
AT = {v1k[n] + i: f"{n}+{i:o}" for n, c in SHOW.items() for i in range(c)}
for i, (kind, k) in enumerate(CASES):
    print(f"#### {kind}/{k}")
    for step in parts[i % JOBS][i // JOBS].split("== карта")[1:]:
        regs, cells, last = [], {}, ""
        for line in step.splitlines():
            if m := re.match(r"([0-7]+): thru ([0-7]+): same as above", line):
                cells |= {a: last for a in range(int(m[1], 8), int(m[2], 8) + 1)}
            elif m := re.match(r"([0-7]{1,5}):\s+(.*)", line):
                last = m[2].replace(" ", "")
                cells[int(m[1], 8)] = last
            elif m := re.match(r"(PC|M\d+):\s+([0-7 ]+)", line):
                v = m[2].strip()
                if m[1] == "PC":
                    regs.append("возврат" if int(v.split()[0], 8) == RET else f"ВЫХОД НЕТ {v}")
                elif int(v, 8) != 0o1000 + int(m[1][1:], 8):
                    regs.append(f"{m[1]}={'@' if m[1] in ('M15', 'M16') and BASE < int(v, 8) < V1K else v}")
        print(*regs)
        for a, w in cells.items():
            if not (AT[a].startswith("БУФПР") and int(w, 8) == 0o1234567 + a - v1k["БУФПР"]):
                print(f"  {AT[a]}: {w}")
