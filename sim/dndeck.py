#!/usr/bin/env python3
"""Задача для проверки упрятывания (ДНЕПР) с живым архивом - сценарии sim/dn*.scr
(диски - tools/mkarch.py, прогон с ARCH=build/arch).

    sim/dndeck.py КАТАЛОГ     dn.job, dnother.job

Заполняет листы, тракты МБ, временный НД и область ТЕКСТ, отключает два листа
(Э50 175), печатает контрольные суммы и считает в цикле, пока ее упрятывают и
восстанавливают; потом печатает те же суммы. Суммы до и после должны совпасть,
регистры М6-М12, сумматор, РМР и листование Э64 (место новой страницы) - уцелеть.
dnother - такая же задача с другими данными: ее пускают, пока первая упрятана, и
она занимает освободившиеся тракты, листы и временный НД.
"""
import sys

from evdeck import Ev

PAGES = (0o14, 0o15, 0o16, 0o17, 0o21)      # математические листы с данными
VIRT = {0o15: 0o45, 0o21: 0o100}            # какой лист в какой виртуальный
STORE = ((0o14, 0o01, 3), (0o15, 0o02, 0o35), (0o16, 0o42, 1), (0o17, 0o42, 0o77), (0o21, 0o41, 0o10))
TURNS = 1200                                # оборотов по 32 тыс. команд


def body(d, seed0, store):
    def fill(page, seed):
        d.code += [f"       2 ,VTM , {page << 10:o}B", f"         ,XTA , {d.lit(seed << 24 | page)}",
                   "      13 ,VJM , FILL"]

    def exchange(page, nu, zone, read):
        d.code.append(f"         ,*70 , {d.lit(read << 39 | page << 30 | nu << 12 | zone)}")

    def rename(page, virt):
        d.code += [f"         ,XTA , {d.lit(page << 12 | virt)}", "         ,*50 , 175B"]

    def total(page, name):
        d.code += [f"       2 ,VTM , {page << 10:o}B", "      13 ,VJM , SUM", f"         ,ATX , {name}"]

    def check(name):
        for i, p in enumerate(PAGES):
            total(p, f"{name}+{i}")
        for i, (_, nu, zone) in enumerate(store):
            exchange(0o22, nu, zone, 1)
            total(0o22, f"{name}+{i + 5}")
        for i, (p, v) in enumerate(VIRT.items()):
            rename(p, v)
            total(p, f"{name}+{i + 10}")
            rename(p, v)
        exchange(0o22, 0o40, 5, 1)
        total(0o22, f"{name}+12")
        d.show(name, 13)

    for i, p in enumerate(PAGES):
        fill(p, seed0 + i)
    for p, nu, zone in store:
        exchange(p, nu, zone, 0)
    for p, v in VIRT.items():
        rename(p, v)
        fill(p, seed0 * 3 + p)
    d.title("ДО")
    check("BEF")
    d.code.append("         ,*64 , 1")
    d.title("ЛИСТОВАНИЕ")
    d.code += [f"      {r:2} ,VTM , {r * 0o1011:o}B" for r in range(6, 13)]
    d.code += [f"         ,XTA , {d.lit(0o1234567076543210)}", "         ,ASN , 64+20"]
    d.code += [f"       5 ,VTM , {1 - TURNS}", " LP1:    ,BSS ,", "       4 ,VTM , 100001B", " LP2:  4 ,VLM , LP2",
               "       5 ,VLM , LP1", "         ,ATX , REG", "         ,YTA ,", "         ,ATX , REG+1"]
    for r in range(6, 13):
        d.code += [f"         ,ITA , {r}", f"         ,ATX , REG+{r - 4}"]
    d.title("ПОСЛЕ")
    check("AFT")
    d.show("REG", 9)
    d.many_lines(70, "ДЛИННАЯ")
    d.code += ["         ,*74 ,",
               " FILL:   ,ATX , TMP", "       3 ,VTM , -1023", " FL1:    ,XTA , TMP", "         ,ARX , TMP1", "         ,ATX , TMP",
               "       2 ,ATX ,", "       2 ,UTM , 1", "       3 ,VLM , FL1", "      13 ,UJ ,",
               " SUM:    ,XTA ,", "       3 ,VTM , -1023", " SM1:  2 ,ARX ,", "       2 ,UTM , 1", "       3 ,VLM , SM1", "      13 ,UJ ,"]
    d.data += [" TMP1:   ,LOG , 0123456701234567", " TMP:    ,BSS , 1", " REG:    ,BSS , 9", " BEF:    ,BSS , 13", " AFT:    ,BSS , 13"]


if __name__ == "__main__":
    for name, seed, area in (("dn", 0o1234567, "41(ТЕКСТ-ЗП)"), ("dnother", 0o2525252, "")):
        d = Ev(name.upper())
        d.passport = f"ЛЕНТ 40(2063){area}42(2С)^\nТРА 64^ОЗУ 30^"
        body(d, seed, [s for s in STORE if area or s[1] != 0o41])
        with open(f"{sys.argv[1]}/{name}.job", "w", encoding="utf-8") as f:
            f.write(d.job().replace("ШИФР 419999", "ШИФР 419997"))
