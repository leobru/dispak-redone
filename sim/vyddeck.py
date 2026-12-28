#!/usr/bin/env python3
"""Колоды для ВЫДАЧ1 (таблицы статистики по устройствам в программе СБОР80) -
tools/vydcheck.sh.

    sim/vyddeck.py КАТАЛОГ

Задача без монитора: в листе 3 своя программа, в листах 0-2 СБОР80 и ВЫДАЧ1 из
build/dump и build/tab (DUMP=, TABS= - другая сборка; в образ 2053 они не входят). Программа заменяет ЧТБУФ своей подпрограммой, которая отдает записи
статистики, набранные в колоде с адреса 14000, ставит ячейки СБОР80 и вызывает ВЫДУС
(таблицы за смену) или ВЫДМ (начало месяца). Потом печатаются управляющие ячейки
71700-71757 и записанные на диск зоны (сумма и первые слова). Содержимое записей -
псевдослучайное, но с правильными признаками; одна запись - одна ЭВМ.
"""
import os
import random
import re
import sys
from pathlib import Path

from e64deck import info

ROOT = Path(__file__).resolve().parent.parent
TAB = {}
for name in ("sbor80", "vydach1", "nakopl", "nakzad"):
    for ln in (ROOT / os.environ.get("TABS", "build/tab") / f"{name}.tab").read_text().splitlines():
        m = re.match(r"([0-7]{5}) \d (\S+)", ln)
        if m:
            TAB.setdefault(m[2], int(m[1], 8))

DUMP = ROOT / os.environ.get("DUMP", "build/dump")


def zones(name):
    d = (DUMP / name).read_bytes()
    return [int.from_bytes(d[i:i + 6], "big") for i in range(0, len(d), 6)]


START, DATA, RECS = 0o6000, 0o7000, 0o14000
SCH, ZP, UI, SCHI, SLC, NTZ = 0o10, 0o00, 0o40, 0o42, 0o13, 0o12
UIA, SLIA, MODA, PB, PV, PO, CIKL = 0o24, 0o25, 0o22, 0o30, 0o31, 0o26, 0o37
TODAY = 0o1234                          # дата смены: 35-25 р. первого слова записи
ZONE = 0o40                             # зоны рабочего тома 51 для ЗКАТ91 и бюджета


def cmd(op, a=0, m=0):
    if op in (UIA, SLIA, MODA, PB, PV, PO, CIKL):
        return m << 20 | op << 15 | a & 0o77777
    a &= 0o77777
    assert a < 0o10000 or a >= 0o70000, oct(a)
    return m << 20 | (a >= 0o70000) << 18 | op << 12 | a & 0o7777


def card(c):
    """Команда на карте: регистр, операция, адрес."""
    m, long, c = c >> 20, c >> 19 & 1, c & 0o1777777
    if long:
        return f"{m:02o}{0o20 | c >> 15 & 0o17:02o}{c & 0o77777:05o}"
    return f"{m:02o}{c >> 12:03o}{c & 0o7777:04o}"


class Task:
    vols = "51(2С)"

    def __init__(self, name):
        self.name, self.half, self.const, self.mem = name, [], [], {}

    def do(self, op, a=0, m=0):
        """Экстракод и ПВ - в правой половине."""
        if op >= 0o50 or op == PV:
            self.right()
        self.half.append(cmd(op, a, m))

    def right(self):
        if len(self.half) % 2 == 0:
            self.half.append(cmd(MODA))

    def here(self):
        if len(self.half) % 2:
            self.half.append(cmd(MODA))
        return START + len(self.half) // 2

    def lit(self, *ws):
        self.const.extend(ws)
        return DATA + len(self.const) - len(ws)

    def set(self, a, v):
        self.do(SCH, self.lit(v))
        self.do(ZP, a)

    def cell(self, name, v):
        self.set(TAB[name], v)

    def disk(self, write, page, vol, zone):
        self.do(0o70, self.lit((not write) << 39 | page << 30 | vol << 12 | zone))

    def dump(self, start, end):
        self.do(0o64, self.lit(start << 24 | end, info(2, l=16, d=20, k=4, last=1)))

    def clear(self, start, n):
        self.do(UIA, start, 1)
        self.do(UIA, 1 - n, 2)
        self.do(SCH)
        loop = self.here()
        self.do(ZP, 0, 1)
        self.do(SLIA, 1, 1)
        self.do(CIKL, loop, 2)
        self.here()

    def adopt(self, start, n):
        """Набранное словами С - числа; при СПЕЦ ЗП задачи пишет команды."""
        self.do(UIA, start, 1)
        self.do(UIA, 1 - n, 2)
        loop = self.here()
        self.do(SCH, 0, 1)
        self.do(ZP, 0, 1)
        self.do(SLIA, 1, 1)
        self.do(CIKL, loop, 2)
        self.here()

    def sums(self, page, n=0o2000):
        """Циклические суммы слов листа и тех же слов вперемежку с суммой."""
        s = self.lit(0, 0)
        self.set(s, 0)
        self.set(s + 1, 0)
        self.do(UIA, page << 10, 1)
        self.do(UIA, 1 - n, 2)
        loop = self.here()
        self.do(SCH, 0, 1)
        self.do(SLC, s)
        self.do(ZP, s)
        self.do(SLC, s + 1)
        self.do(ZP, s + 1)
        self.do(SLIA, 1, 1)
        self.do(CIKL, loop, 2)
        self.here()
        self.dump(s, s + 1)

    def load(self, groups, module="S1315-L2", cells=0o70000):
        """groups - по сколько записей отдавать за вызов ЧТБУФ; cells - откуда до 72000 чистить."""
        for start, name in ((0, "S1311-L1"), (0o2000, module)):
            self.mem.update({start + i: w for i, w in enumerate(zones(name)) if w})
        self.adopt(1, 0o5777)
        self.half.append(0o37 << 12 | 3)        # РЖА 3, как в начале СБОР80
        self.clear(cells, 0o72000 - cells)
        counts = self.lit(*[RECS + 0o2000 * g for g in groups], *[RECS] * 9)
        ptr = self.lit(counts)
        stub = self.lit(*self.words(
            [cmd(SCH, ptr), cmd(UI, 3), cmd(SCH, 0, 3), cmd(UI, 1),
             cmd(SLIA, 1, 3), cmd(SCHI, 3), cmd(ZP, ptr), cmd(PB, 0, 0o17)]))
        self.stub = stub
        self.set(TAB["ЧТБУФ"], cmd(PB, stub) << 24)
        for name in ("ЗКАТ91", "ЧТБЮДЖ", "ЗПБЮДЖ", "ЧТДБЮД", "ЗПДБЮД", "ЗПБАЗ2"):
            n = {"ЗКАТ91": 0, "ЧТБЮДЖ": 1, "ЗПБЮДЖ": 1, "ЧТДБЮД": 2, "ЗПДБЮД": 2, "ЗПБАЗ2": 3}[name]
            page = {"ЗКАТ91": 0o34, "ЗПБАЗ2": 0o37}.get(name, 0o36)
            self.cell(name, (name[0] == "Ч") << 39 | page << 30 | 0o51 << 12 | ZONE + n)
        self.cell("СЕГДАТ", TODAY)

    @staticmethod
    def words(half):
        half = half + [0] * (len(half) % 2)
        return [a << 24 | b for a, b in zip(half[::2], half[1::2])]

    def finish(self):
        self.do(0o74)
        for i, w in enumerate(self.words(self.half)):
            self.mem[START + i] = w
        self.code = {START + i for i in range(len(self.half) + 1 >> 1)} | set(range(self.stub, self.stub + 4))
        for i, w in enumerate(self.const):
            self.mem[DATA + i] = w
        assert START + len(self.half) // 2 < DATA and len(self.const) < 0o1000

    def job(self):
        res = ["ШИФР 419999^", f"ОЗУ 40^ВРЕ 200^ВХО {START:o}^АЦП 77^РОС 0^ТРА 64^СПЕЦ^ЛЕН {self.vols}^Е"]
        prev, line = None, ""
        for a in sorted(self.mem):
            if a != prev or len(line) > 60:
                if line:
                    res.append(line)
                line = f"В{a:o}"
            line += "К" + "".join(map(card, divmod(self.mem[a], 1 << 24))) if a in self.code else f"С{self.mem[a]:016o}"
            prev = a + 1
        return "\n".join(res + [line, "ЕКОНЕЦ", ""])


def record(rnd, n, date=TODAY, vols=0o7777, bobbins=0, both=0):
    """Запись одной ЭВМ: n слов о томах с 0700 (том - 18-7 р., устройство - 6-1 р.)."""
    f = lambda bits, p=0.8: rnd.getrandbits(bits) if rnd.random() < p else 0
    w = [0] * 0o2000
    w[0] = f(13, 1) << 35 | date << 24 | 0o700 + n
    for i in range(3, 11):                          # МБ: чтения, записи
        w[i] = f(16) << 24 | f(15)
    for i in range(16, 48):                         # тракты МБ: разряды ЭВМ, сбои
        w[i] = (f(12, 0.2) << 24 | f(6, 0.2) << 12) << 12 | f(5, 0.3)
    w[48], w[49] = (sum(f(10) << 12 * k for k in range(4)) for _ in range(2))
    w[0o530], w[0o531] = f(20), f(20)
    for a, m, p in ((0o131, 0o400, 0.1), (0o535, 28, 0.5)):   # терминалы
        for i in range(a, a + m - 1):
            if rnd.random() < p:
                w[i] = rnd.randrange(4) << 46 | sum(f(9) << s for s in (0, 11, 22, 34))
    for i in range(0o571, 0o700):                   # терминалы: счетчики по 12 р.
        if rnd.random() < 0.3:
            w[i] = sum(f(7) << 12 * k for k in range(4))
    i = 0o700
    while i < 0o700 + n:
        v, dev, kind = rnd.randrange(1, vols), rnd.randrange(0o100), rnd.random()
        if kind < bobbins:                          # МЛ
            head = 0
        else:
            head = 1 << 47
        if both and v % 16 == 0:                    # один номер у МД и МЛ
            head ^= 1 << 47
        if head == 0:
            dev &= 0o37
        if rnd.random() < 0.5 and i + 1 < 0o700 + n:    # число обменов и сбои в 2 словах
            w[i] = head | 1 << 45 | sum(f(5, 0.3) << s for s in (18, 25, 32)) | v << 6 | dev
            w[i + 1] = sum(f(4, 0.2) << 6 * k for k in range(8))
            i += 2 if head else 1
        else:
            w[i] = head | f(14) << 24 | f(5) << 18 | v << 6 | dev
            i += 1
    if rnd.random() < 0.7:
        w[0o700 + n - 1] = 0o7777777777777777
    return w


def shift(name, copies, groups, vhod=0, n=0o600, last=1, now=None, **kw):
    """ВЫДУС. copies - число экземпляров (1-7): ввод и вывод, НМД, пакеты,
    МБ, устройства МЛ, бобины, терминалы."""
    t = Task(name)
    rnd = random.Random(name)
    recs = [record(rnd, n, **kw) for _ in range(max(groups, default=0))]
    for r, rec in enumerate(recs):
        for i, x in enumerate(rec):
            if x:
                t.mem[RECS + 0o2000 * r + i] = x
    t.load(groups)
    t.clear(RECS + 0o2000 * len(recs), 1)
    t.set(0o71777, sum(c << 9 + 3 * i for i, c in enumerate(copies)))
    t.cell("КОЛЭВМ", last)
    for i in range(last):
        t.set(0o71710 + i, 1 << 47)
    t.cell("ВХОД2", vhod)
    if now:
        t.cell("ВРЕЗАП", now[0])
        t.cell("ВРЕТ", now[1])
    t.do(UIA)
    k = len(t.half) - 1
    t.do(PB, TAB["ВЫДУС"])
    t.half[k] = cmd(UIA, t.here(), 0o11)
    t.dump(0o71700, 0o71757)
    if not vhod:
        t.disk(0, 0o36, 0o51, ZONE)
        t.sums(0o36)
    t.finish()
    return t


def month(name, base, mark, day=2):
    """ВЫДМ. base - накапливать базу МД, mark - слово 74005 зоны бюджета, day - число."""
    t = Task(name)
    t.load([])
    # зоны 0-36 и 40-43: в слове i зоны z - число, зависящее от i и z
    x, step = t.lit(0), t.lit(3 << 24 | 5)
    for z in [*range(0o37), *range(ZONE, ZONE + 4)]:
        t.set(x, z << 24 | 0o1001 * z + 1)
        t.do(UIA, 0o74000, 1)
        t.do(UIA, -0o1777, 2)
        t.do(SCH, x)
        loop = t.here()
        t.do(ZP, 0, 1)
        t.do(SLC, step)
        t.do(SLIA, 1, 1)
        t.do(CIKL, loop, 2)
        t.here()
        if z == ZONE + 1:
            t.set(0o74005, mark)
        t.disk(1, 0o36, 0o51, z)
    t.cell("БАЗА", base)
    t.cell("СТВЕNS", 0)
    t.cell("ПОЛДАТ", day << 29)
    t.set(0o71750, 0o7777)
    # Э74 в конце ВЫДМ заменяется возвратом: слово ищется по содержимому
    t.do(UIA, 0o2000, 1)
    loop = t.here()
    t.do(SCH, 0, 1)
    t.do(NTZ, t.lit(cmd(MODA) << 24 | cmd(0o74)))
    k = len(t.half)
    t.do(PO)
    t.do(SLIA, 1, 1)
    t.do(PB, loop)
    t.half[k] = cmd(PO, t.here())
    back = t.lit(0)
    t.do(SCH, back)
    t.do(ZP, 0, 1)
    t.do(PB, TAB["ВЫДМ"])
    t.const[back - DATA] = cmd(PB, t.here()) << 24
    t.dump(0o71740, 0o71757)
    for z in range(4):
        t.disk(0, 0o36, 0o51, ZONE + z)
        t.sums(0o36)
    t.finish()
    return t


ALL = (1, 1, 1, 1, 1, 1, 1)
TASKS = [
    lambda: shift("vyda", ALL, [1]),
    lambda: shift("vydb", (2, 1, 2, 1, 2, 1, 1), [3], vols=0o140, bobbins=0.4, both=1, last=2),
    lambda: shift("vydc", ALL, [2], vols=0o1000, bobbins=1),
    lambda: shift("vydd", (0, 0, 0, 0, 0, 0, 0), [1], last=3),
    lambda: shift("vyde", ALL, [2, 1], vhod=1, n=0o40, last=2, date=TODAY - 1),
    lambda: shift("vydf", ALL, [1], n=0o40, now=(0, 1)),
    lambda: shift("vydg", ALL, [1], n=0o40, now=(1 << 32, 0)),
    lambda: shift("vydh", (1, 0, 1, 0, 1, 1, 0), [5], n=0o1070, bobbins=0.5),
    lambda: shift("vydi", (0, 0, 0, 0, 0, 1, 0), [5], n=0o1070, bobbins=1),
    lambda: month("vydm", 0, 0),
    lambda: month("vydn", 1, 0o7777777777777777, day=1),
]

if __name__ == "__main__":
    for make in TASKS:
        t = make()
        Path(sys.argv[1], t.name + ".job").write_text(t.job())
