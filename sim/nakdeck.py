#!/usr/bin/env python3
"""Колоды для НАКОПЛ (накопление статистики за день и сводка за смену в программе
СБОР80) - tools/vydcheck.sh nak.

    sim/nakdeck.py КАТАЛОГ

Устройство то же, что у sim/vyddeck.py: СБОР80 и НАКОПЛ из build/dump, записи статистики
отдает подпрограмма вместо ЧТБУФ. Своя программа стоит в листе 34 (70000), остальные листы
занимает НАКОПЛ. Тома 40 (накопленное) и 51 (база) - рабочие, сначала обнуляются.
После НАК печатаются управляющие ячейки 71700-71757 и суммы всех зон 1200-1757 тома 40
(слово на зону), после ВЫДСМ - сводка, ячейки и зоны базы.
"""
import random
import sys
from pathlib import Path

import vyddeck
from vyddeck import (CIKL, PB, RECS, SCH, SLC, SLIA, TAB, UIA, ZP, Task, cmd, record)

vyddeck.START, vyddeck.DATA = START, DATA = 0o70000, 0o71000
FIRST, LAST = 0o1200, 0o1757            # зоны тома 40 с накопленным
SUMS = 0o52000                          # суммы зон
BASE = range(0o41, 0o76)               # зоны базы на томе 51: (число - 1) * 2; в 40 - ячейки 717xx


def date(day, month):
    """Дата в записи: двоично-десятичные день (11-6 р.) и месяц (5-1 р.)."""
    return (day // 10 << 4 | day % 10) << 5 | (month // 10 << 4 | month % 10)


class Nak(Task):
    vols = "40(3С)51(2С)"

    def each_zone(self, first, last, vol, write, body):
        """Обмен листа 36 с зонами first-last; body - команды перед записью или после чтения."""
        word = self.lit((not write) << 39 | 0o36 << 30 | vol << 12 | first)
        self.do(UIA, SUMS, 5)
        self.do(UIA, first - last, 4)
        top = self.here()
        if write:
            self.do(0o70, word)
        else:
            self.do(0o70, word)
            body()
        self.do(SCH, word)
        self.do(SLC, self.lit(1))
        self.do(ZP, word)
        self.do(CIKL, top, 4)
        self.here()

    def zero(self, first, last, vol):
        self.clear(0o74000, 0o2000)
        self.each_zone(first, last, vol, True, None)

    def check(self, first, last, vol):
        """Суммы зон: сумма сумм с начала листа, зависит и от порядка слов."""
        def body():
            s = self.lit(0, 0)
            self.set(s, 0)
            self.set(s + 1, 0)
            self.do(UIA, 0o74000, 1)
            self.do(UIA, -0o1777, 2)
            loop = self.here()
            self.do(SCH, 0, 1)
            self.do(SLC, s)
            self.do(ZP, s)
            self.do(SLC, s + 1)
            self.do(ZP, s + 1)
            self.do(SLIA, 1, 1)
            self.do(CIKL, loop, 2)
            self.here()
            self.do(SCH, s + 1)
            self.do(ZP, 0, 5)
            self.do(SLIA, 1, 5)
        self.each_zone(first, last, vol, False, body)
        self.dump(SUMS, SUMS + last - first)

    def call(self, name):
        self.do(UIA)
        k = len(self.half) - 1
        self.do(PB, TAB[name])
        self.half[k] = cmd(UIA, self.here(), 0o11)

    def start(self, recs, groups, vhod, machines, have=None):
        """machines - сколько ЭВМ, have - у каких есть статистика (по умолчанию у всех)."""
        for r, rec in enumerate(recs):
            for i, x in enumerate(rec):
                if x:
                    self.mem[RECS + 0o2000 * r + i] = x
        self.load(groups, "S1314-L1", 0o71640)
        if len(recs) < 8:
            self.clear(RECS + 0o2000 * len(recs), 1)
        self.cell("КОЛЭВМ", machines)
        for i in range(machines):
            if have is None or i in have:
                self.set(0o71710 + i, 1 << 47 | 0o71640 + 4 * i)
                self.set(0o71700 + i, 0o777 + i)
        self.cell("ВХОД2", vhod)

    def end(self):
        self.finish()
        assert len(self.const) < 0o637, len(self.const)
        return self


def entry(rnd, day, month, n, **kw):
    """Запись дня: record и то, что нужно НАКОПЛу, - 7 смен по 5 слов с 50 и общие времена."""
    w = record(rnd, min(n, 0o1077), date=date(day, month), **kw)
    for i in range(50, 85):
        w[i] = rnd.getrandbits(48) & 0o0000377700037777 if rnd.random() < 0.6 else 0
    for i in (11, 12, 15):
        w[i] = rnd.getrandbits(22)
    if n == 0o1100:                         # сведения о МД в последнем слове листа, их продолжение - в слове 11
        w[0] &= ~0o1777
        w[0o1776], w[0o1777] = 0, 1 << 47 | 1 << 45 | 0o345 << 6 | 3
    return w


def nak(name, recs, groups, vhod=0, machines=1, have=None, full=False, today=date(20, 12), again=False, spoil=None):
    """НАК. recs - по списку (день, месяц, число слов, признаки) на запись; full - буферов
    больше, чем входит в память; again - вызвать дважды;
    spoil - испортить перед вторым вызовом номер ЭВМ в этой зоне года."""
    t = Nak(name)
    rnd = random.Random(name)
    t.start([entry(rnd, d, m, n, **kw) for d, m, n, kw in recs], groups, vhod, machines, have)
    t.cell("ПОЛДАТ", today << 24)
    t.zero(FIRST, LAST, 0o40)
    if full:
        t.set(0o71637, 0o1176)
    t.call("НАК")
    if spoil:
        t.disk(0, 0o36, 0o40, spoil)
        t.set(0o75000, 5)
        t.disk(1, 0o36, 0o40, spoil)
    if again or spoil:
        t.call("НАК")
    t.dump(0o71700, 0o71757)
    t.check(FIRST, LAST, 0o40)
    return t.end()


def smena(name, recs, groups, copies=1, machines=1, have=None, vhod=0, base=0, today=date(20, 12)):
    """ВЫДСМ."""
    t = Nak(name)
    rnd = random.Random(name)
    t.start([entry(rnd, d, m, n, **kw) for d, m, n, kw in recs], groups, vhod, machines, have)
    t.cell("СЕГДАТ", today)
    t.cell("БАЗА", base)
    t.zero(BASE[0], BASE[-1], 0o51)
    t.set(0o71777, copies << 6)
    t.call("ВЫДСМ")
    t.dump(0o71640, 0o71757)
    t.check(BASE[0], BASE[-1], 0o51)
    return t.end()


MIX = dict(vols=0o140, bobbins=0.4, both=1)
TASKS = [
    lambda: nak("naka", [(19, 12, 0o600, {})], [1]),
    lambda: nak("nakb", [(19, 12, 0o300, MIX), (20, 12, 0o300, MIX), (1, 1, 0o1100, {})], [3], machines=2),
    lambda: nak("nakc", [(9, 10, 0o100, MIX)] * 8, [8, 1], full=True),
    lambda: nak("nakd", [(5, 6, 0o1070, dict(vols=0o1000, bobbins=1))], [1, 1], machines=3, have=[1], again=True),
    lambda: nak("nake", [(28, 2, 0o1070, dict(vols=0o7777))] * 4, [4]),
    lambda: nak("nakf", [(19, 12, 0o40, {})], [1, 1], spoil=0o1526),
    lambda: nak("nakg", [(19, 12, 0o40, {})], [1], vhod=1),
    # три порции за вызов; те же зоны дают три вызова по одной порции
    lambda: nak("nakh", [(28, 2, 0o200, {}), (28, 2, 0o200, MIX), (1, 3, 0o100, MIX), (2, 3, 0o100, {})] * 2, [8, 8, 1], full=True),
    lambda: smena("sma", [(20, 12, 0o100, {}), (20, 12, 0o100, {})], [2], base=1, today=date(21, 12)),
    lambda: smena("smb", [(19, 11, 0o100, {})], [1, 0], copies=2, machines=2, have=[0, 1]),
    lambda: smena("smc", [(3, 5, 0o100, {})], [1], machines=2, have=[1], vhod=1, base=1, today=date(3, 5)),
]

if __name__ == "__main__":
    for make in TASKS:
        t = make()
        Path(sys.argv[1], t.name + ".job").write_text(t.job())
