#!/usr/bin/env python3
"""Задачи, работающие с заказанными областями архива (АРХИН: ПОБОП, ПОКЗ, Э53, Э62, Э72) -
сценарии sim/bob*.scr, диски - tools/mkarch.py, прогон с ARCH=build/arch.

    sim/bobdeck.py КАТАЛОГ     bob_*.job

В начало каждой зоны области пишется, чья она и какая; после каждого действия печатается, что
видно по каждому номеру - по этому слову и ясно, какая область где и с каким сдвигом.
bob_new - создать индивидуальную область А0001; bob_a - сдвиги (Э62), перестановки, смена
номера и отказ (Э72), временный отказ от прав (Э62 105); bob_two - одна область на двух номерах;
bob_one - индивидуальная область; bob_hold - долго держит области; bob_oK - отказы, кончаются авостом;
bob_none, bob_alien - области нет, нет прав на нее;
bob_son, bob_dad - передача номеров между главной и подчиненной (Э53 37).
"""
import sys

from calls import S
from e64deck import info, words, text
from evdeck import Ev

PAGE = 0o14
KSON = 0o56
DAD = 0x419997000000


class Bob(Ev):
    def __init__(self, name, volumes=""):
        super().__init__(name)
        if volumes:
            self.passport = f"ЛЕНТ {volumes}^"
        self.data += [" RES:    ,BSS , 8"]

    def exchange(self, nu, zone, read):
        self.code.append(f"         ,*70 , {self.lit(read << 39 | PAGE << 30 | nu << 12 | zone)}")

    def mark(self, nu, zones):
        for z in zones:
            self.code += [f"      14 ,VTM , {PAGE << 10:o}B", f"         ,XTA , {self.lit(0o7777 << 24 | nu << 12 | z)}",
                          "      14 ,ATX ,"]
            self.exchange(nu, z, 0)

    def look(self, nus, zone=0):
        """Первые слова зоны по номерам nus."""
        for i, nu in enumerate(nus):
            self.exchange(nu, zone, 1)
            self.code += [f"      14 ,VTM , {PAGE << 10:o}B", "      14 ,XTA ,", f"         ,ATX , RES+{i}"]
        self.call("RES", f"RES+{len(nus) - 1}", [info(2, l=16, d=20, k=4, last=1)])

    def e72(self, code, *pos):
        w = code << 42 | 0o77 << 36 - 6 * len(pos)
        for i, p in enumerate(pos):
            w |= p << 36 - 6 * i
        self.title(f"Э72 {w:016o}")
        self.code += [f"      14 ,VTM , {self.lit(w)}", "      14 ,*72 ,"]

    def shift(self, nu, n):
        self.title(f"Э62 {nu:o}{n:03o}")
        self.code += [f"      14 ,VTM , {nu:o}{n:03o}B", "      14 ,*62 ,"]

    def arch(self, name, inf, rmr):
        self.title(name)
        key, = words(text("КЛЮЧАР"))
        self.code += [f"         ,XTA , {self.lit(rmr)}", "         ,ASN , 64+48", f"         ,XTA , {self.lit(key)}",
                      f"         ,*63 , {self.label(inf)}", "         ,ATX , RES", "         ,ITA , 14", "         ,ATX , RES+1"]
        self.show("RES", 2)


def new(d):
    name, = words(text("А0001/"))
    owner, = words(text("419997"))
    inf = [1 << 42 | 0o10, name, owner, 0o377 << 40]
    d.arch("СОЗДАТЬ ИНДИВИДУАЛЬНУЮ", inf, 1 << 16 | 5)


def main_(d):
    for nu, n in (0o41, 4), (0o42, 1), (0o43, 4):
        d.mark(nu, range(n))
    ALL = (0o41, 0o42, 0o43, 0o44)
    d.look(ALL)
    d.shift(0o41, 2), d.look(ALL)
    d.e72(0o30, 0o41, 0, 0o43), d.look(ALL)
    d.shift(0o41, 1), d.look(ALL)
    d.e72(0o30, 0o41, 0, 0o43, 0o42, 0, 0o41), d.look(ALL)
    d.e72(0o30, 0o42, 0, 0o44), d.look(ALL)
    d.e72(0o30, 0o44, 0o10, 0o42), d.look(ALL)
    d.e72(0o30, 0o43, 1, 0o41), d.look(ALL)
    d.shift(0o41, 0), d.shift(0o43, 0), d.look(ALL)
    d.e72(0o37, 0o41, 0, 0o45), d.look((0o45, 0o42, 0o43, 0o44))
    d.e72(0o37, 0o42, 0, 0o46, 0o44, 0o10, 0o47), d.look((0o45, 0o46, 0o43, 0o47))
    d.e72(0o37, 0o47, 0, 0o41, 0o45, 0o10, 0o42), d.look((0o42, 0o46, 0o43, 0o41))
    for acc in 0o43, S | 0o43:
        d.step(0o105, acc, ext=62)
    d.look((0o42, 0o46, 0o43, 0o41))
    d.e72(0o20, 0o42, 0o41), d.look((0o46, 0o43))
    d.shift(0o43, 0o777), d.look((0o46,))
    d.e72(0o37, 0o46, 0, 0o41), d.look((0o41,))


def two(d):
    ALL = (0o41, 0o42, 0o43)
    d.mark(0o41, range(4)), d.mark(0o43, range(1)), d.look(ALL)
    d.shift(0o42, 3), d.look(ALL)
    d.e72(0o30, 0o41, 0, 0o42), d.look(ALL)
    d.e72(0o30, 0o42, 0, 0o43), d.look(ALL)
    d.shift(0o41, 0o777), d.look((0o42, 0o43))
    d.e72(0o37, 0o43, 0, 0o41), d.look((0o41, 0o42))
    d.e72(0o20, 0o41), d.look((0o42,))


def one(d):
    d.mark(0o41, range(5)), d.mark(0o42, range(1)), d.look((0o41, 0o42))
    d.ex(50, 0o7700, 30)
    d.e72(0o30, 0o41, 0, 0o42), d.look((0o41, 0o42))
    d.e72(0o20, 0o42), d.look((0o41,))
    d.ex(50, 0o7700, 10)


def hidden(d):
    """Права упрятаны (Э62 105) - обмен запрещен."""
    d.look((0o41,)), d.step(0o105, 0o41, ext=62), d.look((0o41,))


def refuse(*pos):
    return lambda d: (d.look((0o41,)), d.e72(*pos))


def hold(d):
    """Держит области долго: пока она жива, другим нет места в тесной ТАФ (bob4.scr)."""
    d.look((0o41,)), d.ex(50, 0o7700, 200)


def second(d):
    """Другая задача с индивидуальной областью: ждет, пока ее отпустит первая."""
    d.look((0o41,), 2)


def son(d):
    d.look((0o42, 0o43))
    d.code.append(" W:      ,BSS ,")
    d.ex(50, 0o7700, 2)
    d.ex(53, 0o25, DAD)
    d.code += ["         ,AOX ,", "         ,U1A , W"]
    d.ex(53, 0o26, 0), d.ex(53, 0o46, DAD)
    d.code.append(" P:      ,BSS ,")
    d.look((0o41,))


def dad(d):
    d.mark(0o41, range(2)), d.mark(0o45, range(1)), d.look((0o41, 0o44, 0o45))
    d.code.append(" W1:     ,BSS ,")
    d.ex(50, 0o7700, 2)
    d.ex(62, 0o101, 0)
    d.code += ["         ,AOX ,", "         ,UZA , W1"]

    def give(nu, back=0, rw=0):
        d.title(f"Э53 37 {nu:o} {'К ГЛАВНОЙ' if back else 'К ПОДЧИНЕННОЙ'}{' ЗАПИСЬ' if rw else ''}")
        d.code.append(f"      13 ,VTM , {back << 14 | rw << 12 | nu:o}B")
        d.ex(53, 0o37, KSON)
        d.code.append("         ,ATX , RES")
        d.show("RES", 1)
    give(0o43), give(0o41), d.look((0o44, 0o45))
    give(0o41, 1), d.look((0o41, 0o44, 0o45))
    give(0o45), give(0o42, 1), give(0o45, 1, 1), d.look((0o41, 0o42, 0o44, 0o45))
    give(0o44), give(0o44, 1), give(0o43, 1), d.look((0o41, 0o43, 0o45))
    give(0o41), d.shift(0o45, 0o777)
    d.ex(53, 0o47, KSON)


JOBS = [
    ("new", "", new), ("a", "41(ТЕКСТ-ЗП)42(МАЛАЯ-ЗП)43(ПЕЧАТЬ-ЗП)44(2063)", main_),
    ("two", "41(ТЕКСТ-ЗП)42(ТЕКСТ-ЗП)43(МАЛАЯ-ЗП)", two), ("one", "41(А0001-ЗП)42(МАЛАЯ-ЗП)", one),
    ("second", "41(А0001)", second), ("hold", "41(МАЛАЯ)42(ПЕЧАТЬ)", hold),
    ("o1", "41(ТЕКСТ-ЗП)42(МАЛАЯ-ЗП)", refuse(0o37, 0o41, 0, 0o42)), ("o2", "41(ТЕКСТ-ЗП)42(МАЛАЯ)", refuse(0o30, 0o41, 0, 0o10)),
    ("o3", "41(ТЕКСТ-ЗП)42(МАЛАЯ)", refuse(0o30, 0o41, 2, 0o42)),
    ("none", "41(ТЕКСТ)42(НЕТУ)43(МАЛАЯ)", second), ("alien", "41(ТЕКСТ/419997-ЗП)", second),
    ("o4", "41(ТЕКСТ-ЗП)", hidden),
    ("son", "42(2048)43(2063)", son), ("dad", "41(ТЕКСТ-ЗП)45(МАЛАЯ-ЗП)44(2063)", dad)]

if __name__ == "__main__":
    for name, volumes, body in JOBS:
        d = Bob("BOB" + name.upper(), volumes)
        body(d)
        with open(f"{sys.argv[1]}/bob_{name}.job", "w", encoding="utf-8") as f:
            f.write(d.job().replace("ШИФР 419999", "ШИФР 419998" if name in ("son", "alien") else "ШИФР 419997"))
