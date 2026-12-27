#!/usr/bin/env python3
"""АВМД: обработка сбоев МД на случайных данных, для сравнения двух сборок.

    sim/avmd.py ОБРАЗ КАТАЛОГ_TAB КАТАЛОГ_ПРОГОНА [СЛУЧАЕВ_НА_ВХОД] > протокол

То же, что sim/avm.py для АВМЛ: система останавливается внутри Э70 (обмен с
внешней памятью), и каждый вход модуля вызывается со случайными таблицами
дисков. Внешние подпрограммы заменены заглушками, модуль стоит на своем месте
(20000). В протоколе - вызовы заглушек с регистрами, выход и измененные ячейки
(чужие и свои рабочие); адреса внутри модуля заменены на имена или "@".
Сравнение - tools/avmcheck.sh.
"""
import concurrent.futures as cf
import os
import random
import re
import struct
import subprocess
import sys

image, tabs, run = map(os.path.abspath, sys.argv[1:4])
count = int(sys.argv[4]) if len(sys.argv) > 4 else 150
sim = os.path.dirname(os.path.abspath(__file__))
LAT = str.maketrans("ABCEHKMOPTXY", "АВСЕНКМОРТХУ")


def norm(s):
    return s.upper().translate(LAT)


def table(name):
    res = {}
    for line in open(f"{tabs}/{name}.tab", encoding="utf-8", errors="replace"):
        f = line.split()
        if len(f) >= 3 and re.fullmatch("[0-7]{5}", f[0]) and not re.fullmatch(r"М\d+", norm(f[2])):
            res[norm(f[2])] = int(f[0], 8)
    return res


# Модули одной группы РВС кладет подряд, адрес в их СТАРТ - только для листинга.
shift = {}
for group in ("dmlmb", "khlam"), ("kachka", "kit", "gruppa", "diski"):
    addr = None
    for name in group:
        text = open(f"{tabs}/../lst/{name}.lst", encoding="utf-8", errors="replace").read()
        start, length = (int(re.search(rf"{key}=([0-7]+)", text)[1], 8) for key in ("НАМ", "ДЛИНА ПРОГ"))
        addr = start if addr is None else addr
        shift[name] = addr - start
        addr += length
own = table("avmd")
sym = {}                                # внешние
for name in ("disp70", "diski", "kit", "khlam", "vzu", "dmlmb", "visp", "sostav", "mott"):
    for k, a in table(name).items():
        sym.setdefault(k, a + shift.get(name, 0))

BASE, IPZ, SHEET, SME = own["АВМД"], 0o25 << 10, 0o26 << 10, 0o24 << 10
SPARE, RET = 0o27, 0o24777              # лист для очистки через приписку; "вызвавший"
PAGES = SPARE * 0o102041                # РП0: все четыре листа - SPARE
img = open(image, "rb").read()
words = [w & (1 << 48) - 1 for w in struct.unpack(f"<{len(img) // 8}Q", img)]


def upp(a):                             # слово текста причав для поиска модуля в образе
    lst = open(f"{tabs}/../lst/avmd.lst", encoding="utf-8", errors="replace").read()
    return int(re.search(rf"\s{a:05o}\s+([0-7]{{16}})", lst)[1], 8)


text = [upp(own["ПРИЧАВ"] + i) for i in range(2)]   # одно слово бывает и в мусоре
hits = [i for i, w in enumerate(words) if w == text[0] and words[i + 1:i + 2] == text[1:] and i % 1032 == 8 + (own["ПРИЧАВ"] & 1023)]
assert len(hits) == 1, hits
pos = hits[0] - (own["ПРИЧАВ"] - BASE)
code = words[pos:pos + 1024]


def e(n):
    return 1 << (n - 1)


def cmd1(op, addr=0, reg=0):
    return reg << 20 | op << 12 | addr


def ret(reg):                           # ПБ (Мreg)
    return reg << 20 | 0o30 << 15


# Заглушки: имя -> (регистр возврата, результат: ячейка в SPARE не годится, только 0-7777)
STUBS = {"ВШГП": 13, "ПЕРЕВ": 13, "МДНАП": 2, "ЗАПВЕТ": 14, "ТБУФ": 13, "ФИЗОБМ": 14, "ЗСС": 5, "ЧР2": 5,
         "ГАШПРП": 13, "УСТПРП": 13, "ПРЛСЧА": 5, "ДСЛ": 3, "СБ0": 7, "СЧРС": 8, "ВЗВБУФ": 8, "ПРУ12": 8,
         "ВЫБРЗК": 9, "АНКОБМ": 8, "ПОК": 11}
FREE = 0o7700                           # ячейки результатов: в ВЗУ за кодом, система стоит
RESULT = {n: FREE + i for i, n in enumerate(("ПЕРЕВ", "ТБУФ", "ДСЛ", "ЗСС"))}
EXITS = ["НАВ", "Д7В", "ДКО", "ЗАН", "ДКК", "Д3А1", "Д3", "ОСС", "ДИСВХ1", "КС5", "ЗН"]
JUMPS = {"СМЕ": 0, "СМЕ1": 1, "МДЕСТ": table("sme")["МДЕСТ"] - table("sme")["СМЕ"],
         "ВСМЕ": table("sme")["ВСМЕ"] - table("sme")["СМЕ"]}
REGS = ["ACC"] + [f"M{r:o}" for r in range(1, 16)]
POINTERS = ("ТУС", "ТУСП", "НЗАД")
# Чужие ячейки, которые модуль читает или меняет, и сколько слов в них
CELLS = {"НГД": 2, "ОТВАВ": 2, "АЗУ": 2, "БУДАВ": 2, "ВРЕМЯ": 1, "ВЫК": 2, "ГОД": 1, "ЗАВ": 1, "ЗАНМД": 2, "ЗНЕВЫП": 1, "ЗУС": 2,
         "КОПЗ": 2, "КУС2": 6, "МД29М": 2, "МДНЕИС": 2, "НЕГТБ": 1, "НЗ": 2, "НЗАД": 17, "НМ": 4, "НОМЛД": 1,
         "НОММБ1": 1, "НОМРМД": 2, "ОСУ": 2, "ОЧКУСД": 17, "ОЧЛИСД": 17, "ПАВ": 1, "ПРР": 1, "РАЗЛ": 1,
         "РАЗМГ": 3, "РМД1": 2, "РМЛ": 1, "РМР": 1, "РС": 1, "РУ": 2, "РЯД": 1, "РЯД1": 1, "РЯД2": 1,
         "СБМГМД": 32, "СИСТ": 1, "СОД": 2, "СТМД": 64, "ТАБЛО": 1, "ТЗНМД": 64, "ТИПКОМ": 2, "ТИПОШ": 2,
         "ШАРСИС": 1, "ШЗЗ": 1, "ШЗПОМД": 1, "ШЗРАЗМ": 2, "ШКЗЗП": 2, "ШКИВ": 1, "ШКОШ": 1, "ШКСВН": 1,
         "ШОЧЛ": 8, "ШОЧНМД": 2, "ШОЧМД": 64, "ТУС": 17}
# Свои рабочие ячейки: имя -> (адрес, длина); до переименования шрасп, ксрасп и
# адвоз назывались иначе, места те же
old = "АДВОЗ" not in own
zg = own["ЗГ"] - old
OWN = {n: (own[n], c) for n, c in (("С16", 1), ("НМД", 2), ("ПР", 2), ("ДР", 2), ("ВТОР", 1), ("РИ", 1),
                                    ("ПРИЗ", 1), ("ТМЛ1", 1), ("Р", 2), ("НТЗНМД", 64), ("ВЫ", 1), ("БУР", 1),
                                    ("БУР1", 1), ("БУФМД", 8))}
OWN |= {"ЗГ": (zg, 2), "ШРАСП": (zg + 3, 2), "ВРЕМЯД": (zg + 5, 1), "КСРАСП": (zg + 6, 2),
        "АДВОЗ": (own["ВЫ"] + 1, 2), "БУФРАС": (own["БУР1"] + 1, 32)}
# Входы: (название, адрес, М5); би (проверка буфера КМД) без оборудования не идет
ENTRY = [(f"вызов {i}", BASE, i) for i in range(4)]
ENTRY += [(n.lower(), own[n], 5) for n in ("ПОС", "ОП", "ПОСЛЕ", "НОВ", "НОВД", "ОПДИ", "ПЕРЕСТ", "ВКЛ",
                                          "НВ2", "НОВ1", "ЭТОТ")]
CASES = [(n, a, m5, k) for n, a, m5 in ENTRY for k in range(count * (6 if n == "вызов 2" else 1))]


def case(name, m5, k):
    """Память и регистры случая."""
    rnd = random.Random(f"{name}/{k}")
    m = {}
    for n, c in CELLS.items():
        p = rnd.choice((0, 0.1, 0.3, 0.5, 0.5, 1))
        for i in range(c):
            m[sym[n] + i] = sum(e(b) for b in range(1, 49) if rnd.random() < p)
    m16, m4 = rnd.choice((3, 4)), rnd.randrange(8)
    group, order = rnd.randrange(4), rnd.randrange(1, 17)
    m3 = group
    for n in POINTERS:
        for i in range(CELLS.get(n, 17)):
            m[sym[n] + i] = IPZ + 0o40 * (i % 16) | rnd.choice((0, 0, e(36), e(40)))
    for i in range(0o1000):
        m[IPZ + i] = rnd.getrandbits(48)
    for n, (a, c) in OWN.items():
        if n not in ("БУР", "ТМЛ1", "БУФМД") and rnd.random() < 0.6:
            p = rnd.choice((0, 0.1, 0.5))
            for i in range(c):
                m[a + i] = sum(e(b) for b in range(1, 49) if rnd.random() < p)
    for n in ("НМД", "ПР", "ДР"):       # шкалы устройств 0-31, старшие разряды
        for i in range(2):
            m[own[n] + i] = m.get(own[n] + i, 0) >> 16 << 16
    m[own["ВТОР"]] = rnd.choice((0, 0, own["НТЗНМД"] - sym["ТЗНМД"]))
    m[own["БУР"]] = 8 * rnd.randrange(4)
    for i in range(2):                  # возврат после смещения - на б1 или б3
        m[own["ВЫ"] + 1 + i] = rnd.choice((own["Б1"], own["Б3"]))
    # половина случаев: разумные признаки состояния РС
    if rnd.random() < 0.6:
        m[sym["РС"]] = rnd.choice((0, *(e(rnd.randrange(9, 25)) for _ in range(3)), e(9), e(9) | e(18)))
    for i in range(2):
        m[sym["ТИПОШ"] + i] = rnd.choice((0, 2, 4, 8, e(9), e(11), e(25), e(38)))
    m[sym["ЗНЕВЫП"]] = e(rnd.randrange(9, 30))
    m[sym["ЗАВ"]] = BASE
    if rnd.random() < 0.6:
        m[sym["НЗ"] + m16 - 3] = order
    if rnd.random() < 0.5:
        m[sym["МШГ"]] = (1 << 48) - 1
    if rnd.random() < 0.7:              # есть опознаваемые пакеты
        m[sym["НОМРМД"] + m16 - 3] = (1 << 48) - 1
        d = sum(e(b) for b in rnd.sample(range(25, 33), 2))
        m[sym["РМД"] + m16 - 3] = d
        m[sym["РМД1"] + m16 - 3] = rnd.choice((0, d & -d))
    m[sym["ВРЕМЯ"]] = rnd.randrange(1 << 23)
    # после ДСЛ в РМР номер (индекс СБМГМД); со случайным запись попадала в сам модуль
    m[sym["РМР"]] = m[sym["РМР"]] >> 15 << 15 | rnd.randrange(32)
    m[RESULT["ТБУФ"]] = SME >> 8
    m[RESULT["ПЕРЕВ"]] = rnd.choice((0, 0x1234, rnd.randrange(1 << 16)))
    m[RESULT["ДСЛ"]] = rnd.choice((0, 0, 1, rnd.randrange(1, 31)))
    m[RESULT["ЗСС"]] = rnd.choice((0, (1 << 48) - 1, rnd.getrandbits(48)))
    regs = {i: 0o1000 + i for i in range(1, 16)}
    unit = (m16 - 3) * 32 + group * 8 + m4
    regs |= {1: unit % 64, 2: RET, 3: m3, 4: m4, 5: m5, 6: m16, 7: BASE, 10: rnd.choice((0, 32)), 11: RET,
             12: order, 13: rnd.randrange(3, 7), 14: m16, 8: rnd.randrange(3, 7), 9: rnd.randrange(8)}
    if name.startswith("вызов"):
        regs[8] = regs[13]
    if name in ("перест", "вкл", "нв2", "нов1", "этот"):
        i = rnd.choice((-1, 0))
        regs |= {3: i & 0o77777, 14: BASE + i, 6: SME, 2: rnd.randrange(0, 33, 32), 4: -rnd.randrange(32) & 0o77777,
                 8: rnd.randrange(32), 10: 32 * (i + 1), 9: -rnd.randrange(2) & 0o77777}
    if name in ("нов", "новд"):
        regs[13] = m16
    if name == "опди":
        regs[2] = RET
    return m, regs


def simulate(ex, name):
    ini = open(f"{sim}/boot.ini", encoding="utf-8").read().split("echo ### BOOTED")[0]
    open(f"{run}{name}.ini", "w", encoding="utf-8").write(ini + "\n".join(["echo ### BOOTED", *ex, "quit"]) + "\n")
    subprocess.run(["sh", "-ec", f'here={sim}; ini="$1"; . "$here/setup.sh"; cp "$here/prime.job" input.txt; '
                    'timeout 60 "$besm6" boot.ini < /dev/null > sim.out 2>&1', "sh", f"{run}{name}.ini"],
                   env={**os.environ, "IMAGE": image, "RUNDIR": run + name}, check=True)
    return open(f"{run}{name}/sim.out", encoding="utf-8", errors="replace").read().split("### BOOTED", 1)[1]


RUU = "d RUU 100"                       # режим экстракода, левая команда: сам d pc признак правой не гасит
prologue = ["d 6 1", "d 5 10", f"break {sym['АНВО1Е'] + 2:o}", "step 100000000", f"nobreak {sym['АНВО1Е'] + 2:o}"]
regs_ex = ";".join(f"ex {r}" for r in REGS)
for name, r in STUBS.items():
    w = cmd1(0o10, RESULT[name]) << 24 | ret(r) if name in RESULT else cmd1(0o42, 8) << 24 | ret(r)
    # точка останова срабатывает на каждой команде слова, поэтому в нем одна ПБ
    prologue += [f"d {sym[name]:o} {ret(0) << 24 | sym[name] + 1 << 24:o}", f"d {sym[name] + 1:o} {w:o}",
                 f"break {sym[name]:o};echo == {name};{regs_ex};step 5000"]
# ДСЛ второй раз отвечает 0 (нет места), иначе при полном счетчике сбоев цикл бесконечен
c, d = RESULT["ДСЛ"], sym["ДСЛ"] + 1
prologue += [f"d {d:o} {cmd1(0o10, c) << 24 | cmd1(0, c + 4):o}", f"d {d + 1:o} {cmd1(0o10) << 24 | cmd1(0, c):o}",
             f"d {d + 2:o} {cmd1(0o10, c + 4) << 24 | ret(3):o}"]
PLACE = {sym[n]: n for n in EXITS} | {SME + a: n for n, a in JUMPS.items()} | {RET: "ВОЗВРАТ"}
# МДНАП оставляет в М15 номер ГРП устройства
prologue += [f"d {sym['МДНАП'] + 1:o} {(13 << 20 | 0o24 << 15 | 3) << 24 | ret(2):o}"]
prologue += [f"break {a:o}" for a in PLACE]
prologue += [f"d {BASE + 0o2000 + i:o} 0" for i in range(0o400)]
prologue += [f"d {RET - 1:o} {cmd1(2, 0o20) << 24:o}", f"d ACC {PAGES:o}", RUU, f"d pc {RET - 1:o}", "step 1"]
JOBS = 4                                # одновременных прогонов


def batch(part):
    """Прогон части случаев в одной загрузке; вывод по случаям."""
    ex = list(prologue)
    for n, a, m5, k in CASES[part::JOBS]:
        m, regs = case(n, m5, k)
        ex += [f"echo #### {n}/{k}"]
        ex += [f"d {BASE + i:o} {w:o}" for i, w in enumerate(code) if BASE + i not in m]
        ex += [f"d {x:o} {w:o}" for x, w in m.items()]
        ex += [f"d M{r:o} {v:o}" for r, v in regs.items()]
        ex += ["d ACC 1", RUU, "d M21 2003", "d MGRP 0", "d GRP 0", f"d pc {a:o}", "step 60000", "echo == ВЫХОД", "ex pc",
               *(f"ex {r}" for r in REGS)]
        ex += [f"ex -o {sym[x]:o}-{sym[x] + c - 1:o}" for x, c in CELLS.items()]
        ex += [f"ex -o {x:o}-{x + c - 1:o}" for x, c in OWN.values()]
        ex += [f"ex -o {IPZ:o}-{IPZ + 0o777:o}"]
    return simulate(ex, str(part)).split("#### ")[1:]


with cf.ThreadPoolExecutor(JOBS) as pool:
    parts = list(pool.map(batch, range(JOBS)))
out = [parts[i % JOBS][i // JOBS] for i in range(len(CASES))]
CELL = {sym[n] + i: f"{n}+{i}" for n, c in CELLS.items() for i in range(c)}
CELL |= {IPZ + i: f"ИПЗ+{i:o}" for i in range(0o1000)}
CELL |= {a + i: f"свое {n}+{i}" for n, (a, c) in OWN.items() for i in range(c)}
NAMES = dict(PLACE)
for n in ("Д5Г", "Д5А", "ДВ", "ЗАПЭКС"):
    NAMES[sym[n]] = n
NAMES |= {a + i: f"{n}+{i}" for n, (a, c) in OWN.items() for i in range(c)}


NAMES[own["НТЗНМД"] - sym["ТЗНМД"]] = "НТЗНМД-ТЗНМД"


def place(w):                           # слово протокола; адреса - именами
    a = int(w.replace(" ", ""), 8)
    if a in NAMES:
        return NAMES[a]
    for lo, name in ((BASE, "@"), (SME, "СМЕ+")):
        if lo <= a < lo + 1024:
            return name if name == "@" else f"{name}{a - lo:o}"
    # адрес модуля в младшей части слова или адрес относительно А
    return w.replace(" ", "")


unfinished = 0
for (n, _, m5, k), part in zip(CASES, out, strict=True):
    print(f"#### {n}/{k}")
    if "\n== ВЫХОД" in part and place(re.search(r"\nPC:\s+(\d+)", part.split("\n== ВЫХОД")[1])[1]) not in PLACE.values():
        print("не кончился")            # опознание пакета повторяется без конца: ответы заглушек постоянны
        unfinished += 1
        continue
    was = case(n, m5, k)[0]
    for step in part.split("\n== ")[1:]:
        name, *lines = step.splitlines()
        regs, cells, last = [], {}, ""
        for line in lines:
            if m := re.match(r"([0-7]+): thru ([0-7]+): same as above", line):
                cells |= {a: last for a in range(int(m[1], 8), int(m[2], 8) + 1)}
            elif m := re.match(r"([0-7]{1,5}):\s+(.*)", line):
                last = m[2].replace(" ", "")
                cells[int(m[1], 8)] = last
            elif m := re.match(r"(PC|ACC|M\d+):\s+([0-7 ]+)", line):
                v = place(m[2].strip())
                if name == "ПЕРЕВ" and m[1] == "ACC":
                    v = m[2].replace(" ", "")   # число: совпадение с адресом метки случайно
                if m[1] == "PC":
                    name += " " + (v if v in PLACE.values() else f"НЕТ:{v}")
                else:
                    regs.append(v)
        print(name, *regs)
        if name.startswith("ВЫХОД"):
            for a, w in sorted(cells.items(), key=lambda t: CELL[t[0]]):
                if a not in was and "свое" in CELL[a]:
                    was[a] = code[a - BASE]
                if int(w, 8) != was.get(a):
                    # в БУДАВ разряды направлений: совпадение с адресом метки случайно
                    print(f"  {CELL[a]}: {w if CELL[a].startswith('БУДАВ') else place(w)}")
assert unfinished <= len(CASES) // 50, f"не кончились {unfinished} случаев"
