#!/usr/bin/env python3
"""АВМЛ: обработка сбоев МЛ на случайных данных, для сравнения двух сборок.

    sim/avm.py ОБРАЗ КАТАЛОГ_TAB КАТАЛОГ_ПРОГОНА [СЛУЧАЕВ_НА_КОД] > протокол

Сбоев лент в проверках почти нет, поэтому, как в sim/rezarkh.py, система
останавливается внутри Э70 (обмен с внешней памятью), модуль кладется в
свободный лист, и на каждый код причины (М5) он вызывается с набором случайных
таблиц МЛ и заказов. Внешние подпрограммы заменены заглушками. В протоколе -
вызовы заглушек с регистрами, выход (ЗН) и измененные ячейки. Адреса самого
модуля заменены на "@", у текстов - на имя, внешних меток - на имя, поэтому протоколы разных сборок
сравнимы: tools/avmcheck.sh.
"""
import concurrent.futures as cf
import os
import random
import re
import struct
import subprocess
import sys

image, tabs, run = map(os.path.abspath, sys.argv[1:4])
count = int(sys.argv[4]) if len(sys.argv) > 4 else 40
sim = os.path.dirname(os.path.abspath(__file__))
sym, own = {}, {}
for name in ("disp70", "vzu", "dmlmb", "kit", "boek1", "visp", "esml", "sostav", "avml"):
    for line in open(f"{tabs}/{name}.tab", encoding="utf-8", errors="replace"):
        f = line.split()
        if len(f) >= 3 and re.fullmatch("[0-7]{5}", f[0]):
            if name == "avml":
                own[f[2]] = int(f[0], 8)
            elif "entry" in f or name == "sostav":
                sym.setdefault(f[2], int(f[0], 8))

BASE, IPZ, SHEET = 0o24 << 10, 0o25 << 10, 0o26 << 10   # модуль, ИПЗ задач, лист обмена
SPARE = 0o27                            # лист, который очищают через приписку
PAGES = SPARE * 0o102041             # РП0: все четыре листа - SPARE
START = own["АВМЛ"]
lst = open(f"{tabs}/../lst/avml.lst", encoding="utf-8", errors="replace").read()
SIZE = int(re.search(r"ДЛИНА ПРОГ\S*=([0-7]+)", lst)[1], 8)
# Слова модуля в образе: зона находится по тексту ТИПРАС
img = open(image, "rb").read()
words = [w & (1 << 48) - 1 for w in struct.unpack(f"<{len(img) // 8}Q", img)]
pos = words.index(0o1320705212636467) - (own["ТИПРАС"] - START)
assert pos % 1032 == 8, pos % 1032
code = words[pos:pos + SIZE]


def e(n):
    return 1 << (n - 1)


def cmd1(op, addr=0, reg=0):            # команда с коротким адресом
    return reg << 20 | op << 12 | addr


def ret(reg):                           # ПБ (Мreg)
    return reg << 20 | 0o30 << 15


# Заглушки: имя -> (регистр возврата, ячейка результата или None: СЧИ М10)
STUBS = {"ЗАНПРП": 13, "ЗАПВЫХ": 13, "ПРИП1С": 8, "ФИЗУР": 14, "ТБУФ": 13, "ДСЛ": 3, "ТВ40": 8,
         "ПРЛСЧА": 5, "ПРЛВОС": 8, "ОЧ3И6": 8, "ВШГП": 13}
RESULT = {"ФИЗУР": sym["ФИЗУР"] + 2, "ДСЛ": sym["ДСЛ"] + 2}
REGS = ["ACC"] + [f"M{r:o}" for r in range(1, 16)]
TEXTS = {"БУФМЛ": 6, "ТСММГ": 2, "ТОШМБ": 2}
# Таблицы, которые модуль читает или меняет: имя -> длина
CELLS = {"БОБ": 1, "ВРЕМЯР": 1, "ГУС": 1, "ЗОНАМЛ": 1, "ЗОНАТР": 1, "ЗОЧ2": 2, "ИСЛОБМ": 1, "КУС2": 6,
         "НОММБ2": 2, "ОЧКСУМ": 16, "ОЧКУС": 16, "ОЧЛИС": 16, "ОШМЛ": 1, "РМР": 1, "РЯО5": 1, "СМЕЩ": 1,
         "СОЛ": 4, "СТМГ": 32, "СУММА": 3, "ТАБЛО": 1, "ТЗНМЛ": 32, "ТЗОНМЛ": 13, "УХО": 1, "ШКЗЗП": 2,
         "ШКОЛП": 1, "ШОЧМГ": 32, "ШОЧНАП": 4, "ШКСВН": 1, "ШКСВМ": 1, "ВРЕМЯ": 1}
sym["СЧЕТЧ"] = 0o77740                  # счетчики сбоев - "или -16" по М5
CELLS["СЧЕТЧ"] = 0o40


def case(rnd, m5):
    """Память и регистры случая."""
    m1, m2, m6 = rnd.randrange(24, 32), rnd.choice((5, 6)), rnd.randrange(3, 7)
    order, task = rnd.randrange(1, 17), rnd.randrange(1, 16)
    m = {}
    for name, n in CELLS.items():
        p = rnd.choice((0, 0.1, 0.3, 0.5, 0.5, 1))
        for i in range(n):
            m[sym[name] + i] = sum(e(b) for b in range(1, 49) if rnd.random() < p)
    low = (1 << 42) - 1
    who = rnd.choice((0, task, task, task)) << 42
    for name, i in [("ОЧКУС", order - 1), ("КУС2", m2 - 1)]:
        m[sym[name] + i] = m[sym[name] + i] & low | who
    m[sym["ОЧЛИС"] + order - 1] = m[sym["ОЧЛИС"] + order - 1] & (1 << 36) - 1 | (SHEET >> 10) << 36
    for name, i in [("ШОЧМГ", m1 - 24), ("ЗОЧ2", m2 - 5)]:
        m[sym[name] + i] = e(49 - order)
    if rnd.random() < 0.5:              # на ленту есть и другой заказ
        m[sym["ШОЧМГ"] + m1 - 24] |= e(49 - rnd.randrange(order, 17))
    # половина случаев - бобина и счетчик накоплений в "законченном" виде
    if rnd.random() < 0.5:
        m[sym["ТЗНМЛ"] + m1 - 24] |= e(26) | e(25)
    if rnd.random() < 0.3:
        m[sym["КУС2"] + m2 - 1] &= ~0o37
        m[sym["ОЧКУС"] + order - 1] &= ~0o37
    m[sym["ВРЕМЯ"]] = rnd.randrange(1 << 23)
    m[sym["ВРЕМЯР"]] = rnd.choice((0, m[sym["ВРЕМЯ"]]))
    for t in range(16):
        m[sym["ТУСП"] + t] = m[sym["ТУС"] + t] = IPZ + 0o40 * t if t else IPZ
    for i in range(0o200):
        m[IPZ + i] = rnd.getrandbits(48)
    m[IPZ + 0o40 * (task - 1) + 22 if task > 1 else IPZ + 22] = rnd.getrandbits(48)
    for a in RESULT.values():
        m[a] = rnd.choice((0, 0, 1, rnd.randrange(1, 31)))
    m[3] = rnd.choice((0, 0, e(5), e(9), e(5) | e(9)))   # тумблеры пульта
    m[sym["ИПЗМЛ"] + 31] = PAGES        # модуль при выходе ставит РП0 отсюда
    # с М14 = 01014 модуль читает СЧ ОЧЛИС-1(М14) за таблицей, в коде резидента
    m[sym["ОЧЛИС"] - 1 + 0o1014] = 0o0010332602203617
    regs = {i: 0o1000 + i for i in range(1, 16)}
    regs |= {1: m1, 2: m2, 5: m5, 6: m6, 7: BASE, 14: order}
    return m, regs


def simulate(ex, name):
    ini = open(f"{sim}/boot.ini", encoding="utf-8").read().split("echo ### BOOTED")[0]
    open(f"{run}{name}.ini", "w", encoding="utf-8").write(ini + "\n".join(["echo ### BOOTED", *ex, "quit"]) + "\n")
    subprocess.run(["sh", "-ec", f'here={sim}; ini="$1"; . "$here/setup.sh"; cp "$here/prime.job" input.txt; '
                    'timeout 60 "$besm6" boot.ini < /dev/null > sim.out 2>&1', "sh", f"{run}{name}.ini"],
                   env={**os.environ, "IMAGE": image, "RUNDIR": run + name}, check=True)
    return open(f"{run}{name}/sim.out", encoding="utf-8", errors="replace").read().split("### BOOTED", 1)[1]


ex = ["d 6 1", "d 5 10", f"break {sym['АНВО1Е'] + 2:o}", "step 100000000", f"nobreak {sym['АНВО1Е'] + 2:o}", "ex pc"]
for name, r in STUBS.items():
    w = cmd1(0o10, RESULT[name]) << 24 | ret(r) if name in RESULT else cmd1(0o42, 8) << 24 | ret(r)
    # точка останова срабатывает на каждой команде слова, поэтому в нем одна ПБ
    ex += [f"d {sym[name]:o} {ret(0) << 24 | sym[name] + 1 << 24:o}", f"d {sym[name] + 1:o} {w:o}"]
ex.append(f"d {sym['ЗН']:o} {ret(0) << 24 | sym['ЗН'] << 24:o}")
regs_ex = ";".join(f"ex {r}" for r in REGS)
for name in STUBS:
    text = ";".join(f"ex {BASE + own[t] - START:o}-{BASE + own[t] - START + n - 1:o}" for t, n in TEXTS.items())
    ex.append(f"break {sym[name]:o};echo == {name};{regs_ex}" + (f";{text}" if name == "ТВ40" else "") + ";step 30000")
ex.append(f"break {sym['ЗН']:o}")
data = min(a for n, a in own.items() if n in ("СОХПР",)) - START
ex += [f"d {BASE + i:o} {w:o}" for i, w in enumerate(code)]
RUU = "d RUU 100"                       # режим экстракода, левая команда: сам d pc признак правой не гасит
prologue = ex + [f"d {BASE + 1000:o} {cmd1(2, 0o20) << 24:o}", f"d ACC {PAGES:o}", RUU, f"d pc {BASE + 1000:o}", "step 1"]
CASES = [(m5, k) for m5 in [*range(18), 64] for k in range(count)]


def batch(part):
    """Прогон части случаев в одной загрузке; вывод по случаям."""
    ex = list(prologue)
    for m5, k in CASES[part::JOBS]:
        m, regs = case(random.Random(f"{m5}/{k}"), m5)
        ex += [f"echo #### {m5}/{k}"]
        ex += [f"d {BASE + i:o} {w:o}" for i, w in enumerate(code) if i >= data]
        ex += [f"d {a:o} {w:o}" for a, w in m.items()]
        ex += [f"d M{r:o} {v:o}" for r, v in regs.items()]
        # модуль разрешает прерывания, а система стоит: маски погашены
        ex += [RUU, "d M21 2003", "d MGRP 0", "d GRP 0", f"d pc {BASE:o}", "step 30000", "echo == ВЫХОД", "ex pc", *(f"ex {r}" for r in REGS)]
        ex += [f"ex -o {sym[n]:o}-{sym[n] + c - 1:o}" for n, c in CELLS.items()]
        ex += [f"ex -o {IPZ:o}-{IPZ + 0o777:o}", f"ex -o {sym['ИПЗМЛ'] + 31:o}"]
    return simulate(ex, str(part)).split("#### ")[1:]


JOBS = 4                                # одновременных прогонов
with cf.ThreadPoolExecutor(JOBS) as pool:
    parts = list(pool.map(batch, range(JOBS)))
out = [parts[i % JOBS][i // JOBS] for i in range(len(CASES))]
NAMES = {BASE + own[t] - START: t for t in TEXTS}


# Внешние метки в протоколе - именами: их адреса меняются вместе с другими модулями
NAMES |= {sym[n]: n for n in ("ЗН", "ПРП", "ПРП2", "ВЫХ0", "ОБХОД", "НОРМА", "ЗКМЛ1А", "ЗКМЛ4", "ПОДОШ",
                              "ПРОШ1", "ВЫБМГ", "АНВО8А", "ПРЛСЧМ")}


def place(m):                           # адрес внутри модуля или внешней метки
    a = int(m[0].replace(" ", ""), 8)
    return NAMES.get(a, "@" if BASE <= a < BASE + 1024 else m[0])


CELL = {sym[n] + i: f"{n}+{i}" if c > 1 else n for n, c in CELLS.items() for i in range(c)}
CELL |= {IPZ + i: f"ИПЗ+{i:o}" for i in range(0o1000)} | {sym["ИПЗМЛ"] + 31: "ИПЗМЛ+37"}
CELL |= {BASE + own[t] - START + i: f"{t}+{i}" for t, n in TEXTS.items() for i in range(n)}
for (m5, k), part in zip(CASES, out, strict=True):
    print(f"#### {m5}/{k}")
    was = case(random.Random(f"{m5}/{k}"), m5)[0]
    for step in part.split("\n== ")[1:]:
        name, *lines = step.splitlines()
        regs, cells, last = [], {}, ""
        for line in lines:
            if m := re.match(r"([0-7]+): thru ([0-7]+): same as above", line):
                cells |= {a: last for a in range(int(m[1], 8), int(m[2], 8) + 1)}
            elif m := re.match(r"([0-7]{3,5}):\s+(.*)", line):
                last = m[2].replace(" ", "")
                cells[int(m[1], 8)] = last
            elif m := re.match(r"(PC|ACC|M\d+):\s+(.*)", line):
                v = re.sub(r"^[0-7 ]+$", place, m[2].strip())
                if m[1] == "PC":
                    name += "" if v == "ЗН" else " НЕТ"
                else:
                    regs.append(v.replace(" ", ""))
        print(name, *regs)
        if name.startswith("ВЫХОД"):
            for a, w in cells.items():
                if int(w, 8) != was.get(a):
                    print(f"  {CELL[a]}: {NAMES.get(int(w, 8), w)}")
        elif cells:
            print("  ", *(f"{CELL[a]}={w}" for a, w in cells.items()))
