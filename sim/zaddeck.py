#!/usr/bin/env python3
"""Колоды для НАКЗАД (статистика по задачам в программе СБОР80) - tools/vydcheck.sh zad.

    sim/zaddeck.py КАТАЛОГ

СБОР80 и НАКЗАД берутся из build/dump (DUMP=, TABS= - другая сборка). Своя программа стоит в
листе 3. Она пишет на рабочий том 41 (вместо системного диска) кольцо зон 0-27 с записями о
задачах по 12 слов, на том 40 - каталог (зона 20), ставит ячейки и вызывает ПЕРЗАД и ВЫДИНТ.
Потом печатаются суммы зон томов 40 и 51 и конец каталога. Колоды диалога (ПОДГОТ) идут с
паспортом ТЕЛЕ, ответы лежат рядом в ИМЯ.in.
"""
import random
import sys
from pathlib import Path

import nakdeck
import vyddeck
from vyddeck import RECS, SCH, TAB, ZP, Task, zones

vyddeck.START, vyddeck.DATA = 0o6000, 0o7000
EMPTY = 0o5252525252525252              # РАЗКОД: зона размечена, записей не было
KEY = 0o7777777677775777                # КЛЮЧ
PAGES = 0o14                            # отсюда листы с набранными зонами
nakdeck.SUMS = 0o26000


def summ(zone, m4):
    """КОНСУМ: сумма половин слов с 4-го до m4."""
    s = 0
    for w in zone[4:m4]:
        for x in (w >> 24, w & 0xffffff):
            s += x
    return s & 0xffffff


# первый слог шифра и слова, которые НАКЗАД различает
HEADS = (0, 1, 4, 7, 8, 9, 0o61, 0o106, 0o120)
CODES = (0o2102000000000000, 0o2100100000000000, 0o2110000000000000)
CAUSES = (0, 0o161, 0o153, 0o17, 0o60, 0o12, 0o47)


def task(rnd, day=None, month=12, late=False, cause=None, machine=None, code=None, short=False):
    f = lambda bits, p=0.9: rnd.getrandbits(bits) if rnd.random() < p else 0
    w = [f(48) for _ in range(12)]
    w[0] = code if code is not None else rnd.choice(HEADS) << 40 | f(40, 1) if rnd.random() < 0.7 \
        else rnd.choice(CODES) | f(34, 1)
    day = rnd.randrange(1, 29) if day is None else day
    w[5] = f(16) << 24 | f(24)
    w[6] = (day // 10 << 4 | day % 10) << 42 | (month // 10 << 4 | month % 10) << 37 | f(4) << 33 \
        | (rnd.randrange(1, 5) if machine is None else machine) << 30 | f(30)
    w[7] = f(24) << 24 | (rnd.choice(CAUSES) if cause is None else cause) << 17 | f(17)
    w[8] = f(12, 0.5) << 36 | f(12, 0.4) << 24 | f(20)
    w[9] = f(14)
    w[10] = (0o60000 if late else rnd.randrange(0o50000)) << 29 | f(5) << 24 | f(20)
    if short:
        w[8], w[10] = 0, w[10] & ~0x1ffffff | 100
    return w


SBOY, WEED = 0o0000006110227051, 0o1422706013237052  # СБОЙ, СОРНЯК
PACK = 0x02000408                       # номер системного пакета в паспорте: 2048
HEAD = ["419999", "Н", "12+", "15", "Н"]


def zone(recs, key=KEY, fill=None):
    w = [0] * 1024
    w[1] = key
    for i, r in enumerate(recs):
        w[4 + 12 * i:16 + 12 * i] = r
    w[0] = 4 + 12 * len(recs) if fill is None else fill
    return w


class Zad(nakdeck.Nak):
    vols = "40(3С)41(2С)51(3С)"
    answers = None

    def load(self):
        for start, name in ((0, "S1311-L1"), (0o2000, "S1312-L2")):
            self.mem.update({start + i: w for i, w in enumerate(zones(name)) if w})
        self.adopt(1, 0o5777)
        self.half.append(0o37 << 12 | 3)        # РЖА 3
        self.stub = 0

    def ring(self, zs):
        """zs: номер зоны тома 41 -> слова; остальные зоны кольца размечены пустыми."""
        for z in range(0o30):
            if z not in zs:
                continue
            page = self.pages.get(id(zs[z]))
            if page is not None:                # та же зона еще раз
                self.disk(True, page, 0o41, z)
                continue
            page = self.pages[id(zs[z])] = PAGES + len(self.pages)
            assert page < 0o34
            for i, x in enumerate(zs[z]):
                if x:
                    self.mem[page << 10 | i] = x
            for i in (0, 0o1777):
                self.mem.setdefault(page << 10 | i, 0)
            self.disk(True, page, 0o41, z)
        self.clear(0o74000, 0o2000)
        self.set(0o74000, EMPTY)
        for z in range(0o30):
            if z not in zs:
                self.disk(True, 0o36, 0o41, z)

    def job(self):
        s = super().job()
        return s if self.answers is None else s.replace("^СПЕЦ", "^ТЕЛ^СПЕЦ")

    def finish(self):
        super().finish()


def zad(name, zs, out=0o21, at=4, pos=(), spec=(), stop=True, base=False,
        answers=None, again=False, before={}):
    """out, at - зона и место в ней, куда писать; pos - места прошлых запусков (номер зоны, конец, верна ли сумма);
    spec - слово 71765 каталога; answers - сначала ПОДГОТ с этими ответами; stop - остановиться при заполнении;
    before - что записать в зоны томов."""
    t = Zad(name)
    t.pages = {}
    t.answers = answers
    t.load()
    if answers:
        t.clear(0o70000, 0o6000)
        t.set(0o70000, PACK)
        t.cell("НОМДИС", 0o4277 << 36)          # 41 занято рабочим томом
        t.call("ПОДГОТ")
    t.clear(0o72000, 0o2000)
    for first, last in ((0o20, 0o37), (0o1074, 0o1101), (0o1300, 0o1310), (0o1452, 0o1532)):
        t.each_zone(first, last, 0o40, True, None)
    t.zero(0, 0o77, 0o51)
    t.ring(zs)
    t.clear(0o70000, 0o2000)
    t.set(0o70000, 1)
    t.set(0o70001, out << 10 | at)
    for i, (n, m4, good) in enumerate(pos):
        t.set(0o71754 + i, n << 39 | m4 << 27 | summ(zs[n], m4) + (not good))
    if spec:
        t.set(0o71765, spec[0] << 10 | spec[1])
    t.cell("ПОЛДАТ", 0o1234 << 24)
    t.cell("ВРЕЗАП", 0x010203040506)
    t.cell("БАЗА", int(base))
    for (vol, z), words in before.items():
        t.clear(0o74000, 0o2000)
        for i, x in words.items():
            t.set(0o74000 + i, x)
        t.disk(True, 0o36, vol, z)
    if not stop:
        t.cell("ЯЯ1", 0)
    for _ in range(1 + again):
        t.set(0o71753, 5)
        t.set(0o71777, 2 << 3)                  # два экземпляра
        t.do(SCH)
        t.call("ПЕРЗАД")
        t.call("ВЫДИНТ")
    t.dump(0o70000, 0o70017)
    t.dump(0o71740, 0o71777)
    for first, last in ((0o20, 0o37), (0o1074, 0o1101), (0o1300, 0o1310), (0o1452, 0o1532)):
        t.check(first, last, 0o40)
    if base:
        t.check(0, 0o77, 0o51)
    t.finish()
    return t


def dialog(name, answers, passport=(0, 0, 0), own=False):
    """ПОДГОТ; answers - строки ответов."""
    t = Zad(name)
    t.answers = answers
    t.vols = "40(3С)51(3С)"
    t.load()
    t.clear(0o70000, 0o6000)
    for i, w in enumerate(passport):
        t.set(0o70000 + i, w)
    if own:                                     # ВЛЭВМ, как у эмулятора
        t.do(0o50, 0o165)
        t.do(0o11, TAB["Е40П1"])
        t.do(ZP, TAB["ВЛЭВМ"])
    t.call("ПОДГОТ")
    t.dump(0o71740, 0o71777)
    for i, c in enumerate(("РЕЖИМ", "ВРЕТЕК", "ШКАЭК1", "ЯЯ1", "НОМДИС", "ВХОД2")):
        t.do(SCH, TAB[c])
        t.do(ZP, 0o71640 + i)
    t.dump(0o71640, 0o71647)
    t.dump(TAB["ЯЯ2"], TAB["ЯЯ2"] + 7)
    t.dump(TAB["ВЫЗДАР"], TAB["ВЫЗДАР"] + 7)
    t.dump(0o2000, 0o2001)
    t.finish()
    return t


def tasks():
    r = random.Random("zad")
    many = lambda n, **kw: [task(r, **kw) for _ in range(n)]
    full = lambda **kw: zone(many(85, **kw))
    # начало не известно: пустые, полные, неполная
    yield zad("zada", {0: full(), 1: full(), 2: zone(many(30))})
    # неполная зона посредине кольца, за ней старые полные и чужая
    yield zad("zadb", {3: zone(many(10)), 4: full(), 5: zone(many(3), key=5), 0o27: full(), 0: full(), 1: full(), 2: full()}, at=1024 - 12)
    # продолжение с прошлого места; повтор; первое из запомненных мест не годится
    zs = {5: full(), 6: zone(many(20))}
    yield zad("zadc", zs, pos=[(6, 100, False), (5, 40, True), (5, 28, True)], again=True)
    zs = {0o27: full(), 0: zone(many(5)), 1: zone([], fill=4)}
    yield zad("zadd", zs, pos=[(0o27, 1024, True)], out=0o1077, at=1000)
    # заполнение поля
    zs = {7: full(), 8: zone(many(40))}
    one = [(7, 16, True)]
    yield zad("zade", zs, pos=one, out=0o1142, at=1000, stop=False)
    yield zad("zadf", zs, pos=one, out=0o1142, at=1000)
    # последняя зона кольца неполная, за ней пустая и чужая; чужая зона в разгаре чтения
    yield zad("zadg", {0o27: zone(many(3)), 1: zone(many(4), key=5), 2: zone(many(5)), 3: full()})
    yield zad("zadl", {7: full(), 8: zone(many(9), key=5), 9: zone(many(2))}, pos=one, base=True)
    # спецзадачи: только названные причины; все; только они
    yield zad("zadh", zs, pos=one, answers=[*HEAD, "2", "161", "153", "17", "60", "", *["1"] * 10, "ДА"], spec=(0o1302, 1000))
    yield zad("zadi", zs, pos=one, answers=[*HEAD, "1", "161", "7", "", *["1"] * 10, "ДА"], spec=(0o1307, 1000), again=True)
    yield zad("zado", {7: zone(many(60, cause=0o161))}, pos=one, answers=[*HEAD, "2", *["161"] * 8, *["1"] * 10, "ДА"])
    # база: граница суток и месяцев
    days = [task(r, day=d, month=m, late=late) for m in (1, 2, 3, 4, 5, 7, 8, 9, 10, 11, 12) for d in (1, 2, 28) for late in (0, 1)]
    yield zad("zadj", {9: zone(days)}, pos=[(9, 16, True)], base=True)
    # ничего нового
    yield zad("zadk", zs, pos=[(8, 4 + 40 * 12, True)])
    # все места прошлых запусков не годятся, начало с полной зоны 27; кольцо прочитано целиком
    yield zad("zadn", {**dict.fromkeys(range(0o27), zone(many(2))), 0o27: full()}, pos=[(3, 16 + i, False) for i in range(8)])
    yield zad("zadr", dict.fromkeys(range(0o30), full()), pos=[(4, 1024, True)])
    # полный список причин
    zs = {7: zone([task(r, code=c, day=5, short=True) for c in (0o111, 0o222, 0o333) for _ in range(20)])}
    yield zad("zads", zs, pos=one, answers=[*HEAD, "2", *["33"] * 8, *["1"] * 10, "ДА"], base=True)
    # базе за 5-е число не хватает места; счетчики зоны 1452 от другой ЭВМ
    yield zad("zadt", zs, pos=one, base=True, before={(0o51, 0o11): {0: SBOY, 1: 1024}, **{(0o40, z): {1: WEED, 512: 0o1234} for z in range(0o1452, 0o1533)}})
    # день 0 в записи - останов
    t = zone([task(r, day=5), task(r, day=0)])
    yield zad("zadm", {7: t}, pos=one, base=True)


def dialogs():
    yes = "ДА"
    head, pack = HEAD, (PACK, 0, 0)
    yield dialog("zadp", [*head, "", *["1"] * 10, yes], passport=pack)
    yield dialog("zadq", ["", "419999З1", yes, "123", "", "", "1", "161", "15", "7", "", *["2"] * 10, "Н",
                          *head, "1", *["3"] * 8, *["1"] * 10, yes], passport=pack)
    yield dialog("zadv", ["2"] * 9 + ["Н"] + ["3"] * 9 + [yes], passport=(0, 0, 1), own=True)
    yield dialog("zadw", ["1", "КНЦ"], passport=(0, 0, 1), own=True)
    yield dialog("zadx", [], own=True)
    yield dialog("zady", None, passport=pack)
    yield dialog("zadz", [], passport=pack, own=True)


if __name__ == "__main__":
    for t in [*tasks(), *dialogs()]:
        Path(sys.argv[1], t.name + ".job").write_text(t.job())
        if t.answers is not None:
            Path(sys.argv[1], t.name + ".in").write_text("\n".join(t.answers) + "\n")
