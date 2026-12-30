#!/usr/bin/env python3
"""Задачи на запросы, которые исполняет НЕРЕЗА: Э63 (функции 02, 16, 17, 20-25, 27, 65, 66) - бюджеты,
администраторы, смена шифра, уничтожение областей, зоны каталога. Сценарии sim/ner*.scr,
диски - tools/mkarch.py, прогон с ARCH=build/arch.

    sim/nerdeck.py КАТАЛОГ     ner_*.job

Печатаются ответы (РЕЗ - сумматор и М16), сведения о бюджете (функция 24), суммы зон каталога.
ner_bud - администратор архива: дерево бюджетов, ресурсы, группы, ключи, уничтожение, отказы;
ner_low - хозяин 419997: администратор своего бюджета, чужие ключи, смена шифра, отказы;
ner_key - администратор архива меняет ключ бюджета, шифр; ner_sub - новый администратор бюджета;
ner_del, ner_cat - много областей и подобластей, уничтожение в другом порядке;
ner_sea - зоны каталога (функция 65) глазами администратора; ner_see - глазами хозяина;
ner_bus - снять занятость (функция 66); ner_vt - область, вытолкнутая на вторичный том (gid_adm ее выталкивает);
ner_lot - зона бюджетов почти полна, томов больше, чем вмещает зона каталога;
ner_oK - отказы, кончаются авостом.
"""
import random
import sys

from e64deck import text, words
from gidrdeck import ADMIN, D, TOP
from obrdeck import Obr
from radeck import OWNER, PER, scale

ALL = 0xEEEEEE


class Ner(Obr):
    def __init__(self, name, volumes=""):
        super().__init__(name, volumes)
        self.data += [" PAGE:   ,BSS , 2047", " ZINF:   ,BSS , 1"] if name in ("NERSEE", "NERSEA") else []

    def ask(self, fn, rmr, bits=0, key=None, what=""):
        """Функция без имени; key - ключ администратора вторым словом."""
        kl, = words(text("КЛЮЧАР"))
        self.title(f"Э63 {fn:o} {rmr >> 24:06X} {what}".replace("E", ".").replace("A", "А"))
        inf = [fn << 42 | bits, words(text(key))[0] if key else 0]
        self.code += [f"         ,XTA , {self.lit(rmr)}", "         ,AEX ,", f"         ,XTA , {self.lit(kl)}",
                      f"         ,*63 , {self.label(inf)}"]
        self.answer()

    def adm(self, who, key):
        self.ask(0o16, who << 24, key=key, what=key or "")

    def key(self, who, new, key):
        self.ask(0o17, who << 24, new, key, f"{new:06X} {key}")

    def make(self, who, new=0):
        self.ask(0o20, who << 24, new, what=f"{new:06X}")

    def res(self, who, kind, n):
        self.ask(0o21, who << 24, kind << 24 | n, what=f"{kind} {n:o}")

    def group(self, who, g):
        self.ask(0o22, who << 24, g << 36, what=f"{g:o}")

    def kill(self, who):
        self.ask(0o23, who << 24)

    def bud(self, who, n=12, first=0, groups=0):
        self.code += ["         ,XTA ,", "       1 ,VTM , -95", f" Z{self.t:03d}: 1,ATX , LIST+95", f"       1 ,VLM , Z{self.t:03d}"]
        kl, = words(text("КЛЮЧАР"))
        self.title(f"Э63 24 {who:06X} {n} {first} {groups}".replace("E", "."))
        self.code += ["      14 ,VTM , LIST+1", "         ,ITA , 14", f"         ,AOX , {self.lit(who << 24)}", "         ,AEX ,",
                      f"         ,XTA , {self.lit(kl)}", f"         ,*63 , {self.label([0o24 << 42 | groups << 41 | n << 24 | first])}"]
        self.answer()
        self.show("LIST", n + 2)

    def zone(self, z):
        """Прочесть зону каталога: сумма слов и начало."""
        n = f"{self.t:03d}"
        kl, = words(text("КЛЮЧАР"))
        self.title(f"Э63 65 {z:o}")
        self.code += [f" P{n}:   ,XTA ,", "       1 ,VTM , -1023", f" Q{n}: 1,ATX , PAGE+1023", f"       1 ,VLM , Q{n}",
                      "      14 ,VTM , PAGE+1023", "         ,ITA , 14", "         ,ASN , 64+10", "         ,ASN , 64-30",
                      f"         ,AOX , {self.lit(0o65 << 42 | z)}", "         ,ATX , ZINF", "         ,XTA ,", "         ,AEX ,",
                      f"         ,XTA , {self.lit(kl)}", "         ,*63 , ZINF"]
        self.answer()
        self.code += ["         ,XTA ,", "       1 ,VTM , -1023", "      14 ,VTM , PAGE+1023", "         ,ITA , 14", "         ,ASN , 64+10",
                      "         ,ASN , 64-10", "         ,ATI , 2", "       1 ,UTM , 1023", "       2 ,UTM , 0", "         ,XTA ,",
                      "       1 ,VTM , -1023", f" S{n}: 2,ARX , 0", "       2 ,UTM , 1", f"       1 ,VLM , S{n}", "         ,ATX , RES"]
        self.show("RES", 1)


def bud(d):
    A, AR = 0x419900, "МАРС00"
    d.bud(ALL), d.admin(), d.bud(ALL), d.bud(0x4199EE), d.bud(0x999999)
    for who, new in ((0x43EEEE, A), (0x4311EE, A), (0x4312EE, 0), (0x43111E, A), (0x431111, 0x431111), (0x431112, 0x419997),
                     (0x431211, 0), (0x43111E, A), (0x431EEE, A), (0x4313EE, A), (0x555555, 0), (ALL, 0), (0x4E1111, 0)):
        d.make(who, new)
    for who in ALL, 0x43EEEE, 0x4311EE, 0x43111E, 0x431111:
        d.bud(who)
    for args in ((0x43EEEE, 1, 100), (0x43EEEE, 2, 50), (0x43EEEE, 3, 40), (0x4311EE, 1, 60), (0x4311EE, 1, 101), (0x4311EE, 2, 5),
                 (0x43111E, 1, 30), (0x431111, 1, 31), (0x431111, 1, 30), (0x431111, 1, 10), (0x431112, 1, 25), (0x431112, 1, 20),
                 (0x43111E, 1, 29), (0x4311EE, 0, 10), (0x222222, 1, 10), (ALL, 1, 100), (0x4199EE, 1, 100), (0x4311EE, 1, 60)):
        d.res(*args)
    for who, g in ((0x43EEEE, 12), (0x4311EE, 8), (0x4311EE, 2), (0x4311EE, 15), (0x43111E, 8), (0x431111, 8), (0x431112, 8), (ALL, 1),
                   (0x333333, 1)):
        d.group(who, g)
    for who in ALL, 0x43EEEE, 0x4311EE, 0x43111E, 0x431111:
        d.bud(who)
    d.bud(ALL, 40, 0, 1), d.bud(0x43EEEE, 3, 2), d.bud(0x43EEEE, 6, 5), d.bud(0x4311EE, 20, 6, 1), d.bud(0x431111, 6, 5), d.bud(0x777777)


def bud2(d):
    d.admin()
    for w in 0x431111, 0x431112, 0x431119, 0x431155, 0x431999:
        d.ask(0o27, w << 24), d.batch("ОБЛАСТИ", [(1, f"Б{i}/{w:X}", 0, n) for i, n in enumerate((2, 3, 20))])
    d.ask(0o27, 0), d.bud(0x43111E), d.bud(0x4311EE), d.bud(0x431111)
    d.res(0x431111, 1, 4), d.res(0x431111, 1, 5), d.res(0x431111, 1, 12), d.res(0x4311EE, 1, 70)
    d.batch("УДАЛИТЬ", [(0o25, "Б0/431111", 0, 0), (0o25, "Б1/431112", 0, 0), (0o25, "Б9/431112", 0, 0), (0o25, "МАЛАЯ/419997", 0, 0)])
    for w in 0x43111E, 0x4311EE, 0x431112, 0x431111, 0x43111E, 0x222222, ALL:
        d.kill(w)
    d.bud(0x43EEEE), d.bud(0x4311EE)
    d.key(0x4313EE, 0x419997, "МАРС00"), d.key(0x4313EE, 0, "МАРС00"), d.key(0x43EEEE, 0, "МАРС00"), d.key(0x222222, 1, "МАРС00")
    d.key(ALL, 0, "ВЕНЕРА"), d.kill(0x4311EE), d.kill(0x43EEEE), d.bud(ALL, 40)
    for w in 0x4312EE, 0x431EEE, 0x4313EE, 0x43EEEE, 0x555555:
        d.kill(w)
    d.bud(ALL, 40)
    for i in range(1, 9):                           # цепочка из многих соседей: уничтожить средний, первый, последний
        d.make(0x600000 + i)
    for i in 4, 8, 1, 5:
        d.kill(0x600000 + i)
    d.bud(ALL, 40)
    d.adm(0, ""), d.bud(ALL), d.make(0x4198EE), d.adm(0x43EEEE, "ВЕНЕРА"), d.adm(0x222222, "ВЕНЕРА")


def low(d):
    d.bud(0x4199EE), d.bud(0x419997), d.bud(ALL), d.adm(ALL, "ВЕНЕРА"), d.adm(0x4199EE, "МАРС00"), d.make(0x419997), d.kill(0x4199EE)
    d.batch("БЕЗ ПРАВ", [(0o25, "МАЛАЯ/419997", 0, 0), (2, "ARFA/999999", 0, 0), (2, "НЕТУ/419997", 0, 0)])
    for who in 0, 0x419998, 0x999999, 0x419997, 1:
        d.ask(0o27, who << 24)
    d.batch("СВОЯ", [(1, "СВОЯ/419997", 0, 2), (2, "СВОЯ/419997", 0, 0), (2, "СВОЯ/419997", 0, 0), (2, "ТЕКСТ/419997", 0, 0)])


def key(d):
    """Администратор архива раздает бюджет и ключ; потом ner_sub им пользуется."""
    d.admin(), d.key(0x4199EE, 0x419997, "ЮПИТЕР"), d.bud(0x4199EE), d.adm(0x4199EE, "ЮПИТЕР")
    for who in 0x419998, 0x999999, 0x419997, 0:
        d.ask(0o27, who << 24)


def sub(d):
    d.adm(0x4199EE, "ЮПИТЕР"), d.adm(0x419998, "ЮПИТЕР")
    d.make(0x419998, 0x419998), d.make(0x4198EE), d.res(0x419998, 1, 20), d.res(0x419998, 1, 7777), d.res(0x4199EE, 1, 10), d.bud(0x419998)
    d.bud(0x4199EE), d.bud(0x999999), d.bud(ALL), d.group(0x4199EE, 1), d.group(0x419998, 1), d.group(0x419998, 0)
    d.batch("ЧУЖИЕ", [(1, "ЧУЖ1/419998", 0, 3), (0o25, "ЧУЖ1/419998", 0, 0), (0o25, "ARFA/999999", 0, 0)])
    d.key(0x419998, 0x419998, "САТУРН"), d.key(0x4199EE, 0x419998, "САТУРН"), d.kill(0x4199EE), d.kill(0x419998)


def dele(d):
    d.admin()
    names = [f"У{i:03d}/{ADMIN}" for i in range(128)]
    d.batch("СОЗДАТЬ", [(1, n, 0, 1 + i % 5) for i, n in enumerate(names)])
    random.Random(7).shuffle(names)
    d.batch("УНИЧТОЖИТЬ", [(2, n, 0, 0) for n in names]), d.bud(0x4199EE)


def cat(d):
    d.admin()
    cats = [f"К{i}/{ADMIN}" for i in range(4)]
    part = [f"К{i % 4}.П{i:02d}/{ADMIN}" for i in range(40)]
    d.batch("КАТАЛОГИ", [(1, c, 0, 0) for c in cats] + [(1, n, 0, 1 + i % 3) for i, n in enumerate(part)])
    d.batch("КАТАЛОГ НЕ ПУСТ", [(2, c, 0, 0) for c in cats])
    random.Random(8).shuffle(part)
    d.batch("ПОДОБЛАСТИ", [(2, n, 0, 0) for n in part])
    d.batch("КАТАЛОГ ПУСТ", [(2, c, 0, 0) for c in cats])
    names = [f"Ш{i:03d}/{ADMIN}" for i in range(60)]
    d.batch("СОЗДАТЬ", [(1, n, 0, 2) for n in names]), d.batch("УНИЧТОЖИТЬ", [(2, n, 0, 0) for n in names])


def see(d):
    for z in 0, 1, 2, 3, 4, 6, 7:
        d.zone(z)


def bus(d):
    n = "ЯЯ/" + ADMIN
    d.admin(), d.batch("СОЗДАТЬ", [(1, n, 0, 3), (1, "ЯЮ/" + ADMIN, 0, 2)]), d.f(0o12, name=n, rmr=scale(0o41)), d.mark(0o41, (0,))
    d.ask(0o66, 0, 1, what="1"), d.f(7, 0o41), d.f(0o30, 0o41), d.f(7, 0o41), d.ask(0o66, 0, 3, what="3"), d.f(7, name=n)


def vt(d):
    """Область СЕКРЕТ вытолкнута на вторичный том: сведения о бюджете, снять занятость, уничтожить область."""
    d.admin(), d.f(7, name=PER), d.bud(ALL), d.bud(0x4199EE), d.ask(0o66, 0, 1, what="1"), d.f(0o25, name=PER), d.f(7, name=PER), d.bud(ALL)


def lot(d):
    """Зона бюджетов почти полна (204 места; 205-й бюджет губит архив - errors.md), томов - больше одной зоны."""
    d.admin()
    who = [0x700000 + int(str(i), 16) for i in range(200)]
    d.batch("БЮДЖЕТЫ", [(0o20, None, 0, w << 24) for w in who])
    for w in who[0], who[195], who[-1]:
        d.res(w, 1, 5), d.group(w, 1), d.make(w), d.make(w, 0x419900), d.bud(w)
    d.batch("УНИЧТОЖИТЬ", [(0o23, None, 0, w << 24) for w in who[100:104] + who[194:198] + who[:2]])
    d.batch("СНОВА", [(0o20, None, 0, w << 24) for w in who[194:198] + who[100:104]]), d.res(who[195], 1, 7), d.bud(who[195])
    tom = [0o61 << 42 | 0o7777 << 24 | D | 0x2060 + i for i in range(10)] + [0o61 << 42 | (1 + 47 * i) << 24 | D | 0x2070 + i for i in range(10)]
    d.batch("ТОМА", [(0o61, None, w & (1 << 42) - 1, 0) for w in tom + tom[-1:] + tom[:1]]), d.bud(ALL)


JOBS = [("bud", ADMIN, bud), ("low", OWNER, low), ("key", ADMIN, key), ("sub", OWNER, sub), ("del", ADMIN, dele), ("cat", ADMIN, cat),
        ("bud2", ADMIN, bud2), ("see", OWNER, see), ("sea", ADMIN, lambda d: (d.admin(), see(d))), ("bus", ADMIN, bus), ("vt", ADMIN, vt), ("lot", ADMIN, lot),
        ("o1", ADMIN, lambda d: d.adm(ALL, "САТУРН")), ("o2", ADMIN, lambda d: (d.admin(), d.ask(0o62, 0))),
        ("o3", OWNER, lambda d: d.ask(0o66, 0, 3))]

if __name__ == "__main__":
    for name, who, body in JOBS:
        d = Ner("NER" + name.upper())
        d.passport += "ВРЕМ 500^"
        body(d)
        with open(f"{sys.argv[1]}/ner_{name}.job", "w", encoding="utf-8") as f:
            f.write(d.job().replace("ШИФР 419999", "ШИФР " + who))
