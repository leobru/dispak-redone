#!/usr/bin/env python3
"""Задачи на запросы, которые исполняет ОБРАЗ: Э63 (функции 01, 10, 11, 32, 64) - создать область,
каталоги, изменить длину, занять зоны тома. Сценарии sim/obr*.scr, диски - tools/mkarch.py.

    sim/obrdeck.py КАТАЛОГ     obr_*.job

Вызовы идут таблицей; печатаются коды ответа (М16) по 8 в строке. Что вышло на томе, видно
по каталогам архива (tools/regions.py -k) и по сведениям (функция 07).
obr_own - хозяин 419997: отказы, виды, каталог с подобластями, случайные создания, удлинения и
          укорачивания в пределах бюджета, списки имен;
obr_adm, adm2, adm3 - администратор архива: то же с большим бюджетом; раздробленное место, до отказа
          "нет места"; второй первичный том, занять зоны;
obr_ord - удлинение заказанных областей (кусков становится больше), обмен с добавленными зонами;
obr_far - чужой шифр 999999: свои области, списки, отказы;
obr_oK  - отказы, кончаются авостом;
obr_hid - задача с областями, которую упрятывают и восстанавливают (УПР).
"""
import random
import sys

from e64deck import text, words
from gidrdeck import ADMIN, D, OTHER, OWNER, Gid
from regions import UPP

N = 7                           # слов на вызов: инф. слово, имя (5), РМР


class Obr(Gid):
    def __init__(self, name, volumes=""):
        super().__init__(name, volumes)
        self.data += [" CODES:  ,BSS , 64", " LIST:   ,BSS , 96"]

    def batch(self, title, calls):
        """calls - (функция, имя, разряды, РМР); не больше 64."""
        for k in range(0, len(calls), 64):
            part = calls[k:k + 64]
            tab = []
            for fn, name, bits, rmr in part:
                ws = [fn << 42 | bits | (0o10 if name else 0)]
                if name:
                    ws += words(text(*[UPP.index({"A": "А"}.get(c, c)) for c in name], 0o377))
                assert len(ws) < N
                tab += ws + [0] * (N - 1 - len(ws)) + [rmr]
            self.title(f"{title} {len(part)}")
            key, = words(text("КЛЮЧАР"))
            lab, loop = self.label(tab), f"L{self.t:03d}"
            self.code += ["       1 ,VTM , 0", f"       2 ,VTM , {1 - len(part)}", "       3 ,VTM , 0",
                          f" {loop}: 1,XTA , {lab}+{N - 1}", "         ,AEX ,", f"         ,XTA , {self.lit(key)}",
                          f"       1 ,*63 , {lab}", "         ,ITA , 14", "       3 ,ATX , CODES",
                          f"       1 ,UTM , {N}", "       3 ,UTM , 1", f"       2 ,VLM , {loop}"]
            self.show("CODES", len(part))

    def names(self, fn, first, n, name=None, bits=0, wide=0, who=0):
        """Список имен: первое, сколько. Без имени - области шифра who (0 - свои)."""
        self.code += ["         ,XTA ,", "       1 ,VTM , -95", f" Z{self.t:03d}: 1,ATX , LIST+95", f"       1 ,VLM , Z{self.t:03d}"]
        key, = words(text("КЛЮЧАР"))
        inf = [fn << 42 | bits | (0o10 if name else 0)]
        if name:
            inf += words(text(*[UPP.index({"A": "А"}.get(c, c)) for c in name], 0o377))
        else:
            inf += [who, 0]
        self.title(f"Э63 {fn:o} {first} {n} {bits:o} {wide}")
        self.code += ["      14 ,VTM , LIST", "         ,ITA , 14", f"         ,AOX , {self.lit(n << 36 | first << 24 | wide << 15)}",
                      "         ,AEX ,", f"         ,XTA , {self.lit(key)}", f"         ,*63 , {self.label(inf)}"]
        self.answer()
        self.show("LIST", min(2 * n + 2, 48))


def rnd(seed, owner, count, sizes, prefix, steps=(1, 40)):
    """Создать, удлинить, укоротить, задать длину, обрезать по записанному, уничтожить."""
    r, have, res = random.Random(seed), [], []
    size = {}
    for i in range(count):
        op = r.random()
        if op < 0.45 or len(have) < 4:
            name = f"{prefix}{i:03d}/{owner}"
            have.append(name)
            size[name] = r.randrange(*sizes)
            res.append((1, name, 0, size[name]))
        elif op < 0.65:
            res.append((2, have.pop(r.randrange(len(have))), 0, 0))
        else:
            name, mode = r.choice(have), r.choice((0, 0, 0, 1, 2, 2, 3))
            if mode == 1 and size[name] == 1:       # короче одной зоны - авост
                mode = 0
            n = r.randrange(1, size[name]) if mode == 1 else 0 if mode == 3 else r.randrange(*steps)
            res.append((0o32, name, mode << 20 | n << 4, 0))
    return res


def own(d):
    o = "/" + OWNER
    d.batch("СОЗДАТЬ", [(1, "ПЕРВАЯ" + o, 0, 3), (1, "ПЕРВАЯ" + o, 0, 3), (1, "МЕЛКАЯ" + o, 0, 1),
                       (1, "ДИСК2" + o, 0, 2 << 17 | 2), (1, "ЛЕНТА" + o, 0, 4 << 17 | 2), (1, "ВИД7" + o, 0, 7 << 17 | 2),
                       (1, "ВИД1" + o, 0, 1 << 17 | 2), (1, "ГРУППА1" + o, 0, 1 << 20 | 2), (1, "ОГРОМНАЯ" + o, 0, 0o7777),
                       (1, "ПРЕДЕЛ" + o, 0, 0o177777), (1, "ИНД" + o, 0, 1 << 16 | 2),
                       (1, "ЧУЖАЯ/" + OTHER, 0, 1), (1, "НИЧЬЯ/555555", 0, 1),
                       *[(1, f"М{n}" + o, 0, n) for n in (1024, 1025)]])
    d.batch("КАТАЛОГ", [(1, "КАТ" + o, 0, 0), (1, "КАТ.ОДИН" + o, 0, 2), (1, "КАТ.ДВА" + o, 0, 1),
                       (1, "КАТ.ОДИН" + o, 0, 2), (1, "НЕТ.ОДИН" + o, 0, 2), (1, "ПЕРВАЯ.ОДИН" + o, 0, 2),
                       (1, "КАТ.ПОД" + o, 0, 0), (1, "КАТ.ПОД.ТРИ" + o, 0, 1),
                       *[(1, f"КАТ.Ц{i}" + o, 0, 1) for i in range(8)]])
    for args in ((1, 40), (3, 2), (40, 5)):
        d.names(0o10, *args), d.names(0o10, *args, name="КАТ" + o)
    d.names(0o10, 1, 12, bits=0o20), d.names(0o10, 1, 12, wide=1), d.names(0o10, 1, 12, name="КАТ" + o, wide=1)
    for who in 0x419997, 0x419998, 0xEEEEEE:
        d.names(0o10, 1, 5, who=who)
    d.names(0o10, 1, 3, name="ПЕРВАЯ" + o), d.names(0o10, 1, 3, name="НЕТ" + o), d.names(0o11, 1, 5), d.names(0o11, 1, 5, wide=1)
    d.batch("ДЛИНА", [(0o32, "ПЕРВАЯ" + o, m << 20 | n << 4, 0) for m, n in
                     ((0, 1), (0, 5), (1, 2), (2, 12), (2, 12), (2, 9), (2, 14), (3, 0), (0, 0), (1, 0), (0, 0o7777), (2, 1023), (2, 1024))]
            + [(0o32, "КАТ" + o, 1 << 4, 0), (0o32, "НЕТ" + o, 1 << 4, 0)])
    d.batch("СЛУЧАЙНО", rnd(1, OWNER, 128, (1, 9), "С", (1, 9)))
    d.names(0o10, 1, 40), d.names(0o10, 41, 40, wide=1)


def adm(d):
    d.batch("БЕЗ ПРАВ", [(0o64, None, 0x2054, 5)])
    d.admin()
    d.batch("ЗАНЯТЬ", [(0o64, None, 0x2054, n) for n in (3, 1, 0o377)] + [(1, "А1/" + ADMIN, 0, 5)])
    d.batch("СЛУЧАЙНО", rnd(2, ADMIN, 192, (1, 70), "Ф", (1, 60)))


def adm2(d):
    d.admin()
    # раздробить свободное место: одиночные зоны через одну, потом длинные области
    d.batch("ПО ОДНОЙ", [(1, f"Р{i:03d}/" + ADMIN, 0, 1) for i in range(128)])
    d.batch("ЧЕРЕЗ ОДНУ", [(2, f"Р{i:03d}/" + ADMIN, 0, 0) for i in range(0, 128, 2)])
    d.batch("ИЗ КУСКОВ", [(1, f"Ч{i}/" + ADMIN, 0, 31) for i in range(4)] + [(0o32, f"Ч{i}/" + ADMIN, 7 << 4, 0) for i in range(4)])
    d.batch("ДО ОТКАЗА", [(1, f"Б{i}/" + ADMIN, 0, 100) for i in range(12)])
    d.names(0o10, 1, 40), d.names(0o10, 1, 20, bits=0o20), d.names(0o11, 1, 5)


def adm3(d):
    d.admin(), d.volume(0o61, 0x2063, D, 0o1000)    # второй первичный том
    d.batch("СЛУЧАЙНО", rnd(3, ADMIN, 128, (1, 30), "Х", (1, 60)))
    d.names(0o10, 1, 40), d.names(0o10, 1, 20, bits=0o20), d.names(0o11, 1, 5)


def far(d):
    o = "/" + OTHER
    d.batch("СОЗДАТЬ", [(1, f"Д{i}" + o, 0, i) for i in range(1, 12)] + [(1, "КАТ.ЧУЖАЯ/" + OWNER, 0, 1)])
    d.batch("ДЛИНА", [(0o32, f"Д{i}" + o, (i > 4) << 20 | 3 << 4, 0) for i in range(1, 12)] + [(0o32, "ПЕРВАЯ/" + OWNER, 1 << 4, 0)])
    d.names(0o10, 1, 20), d.names(0o10, 1, 20, name="КАТ/" + OWNER)


def ord_(d):
    """Удлиняются заказанные области; между делом место за ними занимают другие."""
    o = "/" + OWNER
    d.mark(0o41, (0,))
    for i in range(6):
        d.batch("УДЛИНИТЬ", [(1, f"М{i}" + o, 0, 1), (0o32, "МАЛАЯ" + o, 2 << 4, 0), (1, f"Н{i}" + o, 0, 1),
                            (0o32, "ТЕКСТ" + o, 1 << 4, 0), (0o32, None, 0o42 << 36 | 1 << 4, 0)])
    d.f(0o33, 0o41), d.f(0o33, 0o42), d.f(7, 0o41)
    d.mark(0o41, (0, 1, 2, 3, 6, 10, 12)), d.mark(0o42, (15, 16, 20, 27))
    for z in 0, 1, 2, 3, 6, 10, 12:
        d.look((0o41,), z)
    for z in 16, 27:
        d.look((0o42,), z)


def hid(d):
    d.mark(0o41, (0,)), d.look((0o41, 0o42))
    for _ in range(8):
        d.ex(50, 0o7700, 150)
    d.look((0o41, 0o42)), d.mark(0o41, (0,)), d.look((0o41,))


JOBS = [("own", OWNER, "", own), ("adm", ADMIN, "", adm), ("adm2", ADMIN, "", adm2), ("adm3", ADMIN, "", adm3), ("far", OTHER, "", far),
        ("ord", OWNER, "41(МАЛАЯ-ЗП)42(ТЕКСТ-ЗП)", ord_),
        ("hid", OWNER, "41(МАЛАЯ-ЗП)42(ТЕКСТ)", hid),
        ("o1", OWNER, "", lambda d: d.names(0o10, 0, 5)), ("o2", OWNER, "", lambda d: d.names(0o10, 1, 0)),
        ("o3", OWNER, "", lambda d: d.batch("64", [(0o64, None, 0x2054, 1)])),
        ("o4", ADMIN, "", lambda d: (d.admin(), d.batch("64", [(0o64, None, 0x2063, 1)]))),
        ("o6", OWNER, "", lambda d: d.batch("КОРОЧЕ НУЛЯ", [(0o32, "ТЕКСТ/" + OWNER, 1 << 20 | 0o20 << 4, 0)])),
        ("o5", ADMIN, "", lambda d: (d.admin(), d.batch("64", [(0o64, None, 0x2054, 0o1000)])))]

if __name__ == "__main__":
    for name, who, volumes, body in JOBS:
        d = Obr("OBR" + name.upper(), volumes)
        d.passport += "ВРЕМ 500^"
        body(d)
        with open(f"{sys.argv[1]}/obr_{name}.job", "w", encoding="utf-8") as f:
            f.write(d.job().replace("ШИФР 419999", "ШИФР " + who))
