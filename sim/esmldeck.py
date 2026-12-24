#!/usr/bin/env python3
"""Задачи для ЕСМЛ (ленты ЕС-5017 на направлении 4) - sim/es.scr.

    sim/esmldeck.py [КАТАЛОГ]     esml1.job ... esml3.job (по умолчанию - в sim/)

esml1 - Э70 с лентой ЕС (том 1234, поставлен директивой ЕСМ): все коды операции,
        длинный и короткий блок, абзацы, маркеры, начало ленты, стирание,
        плотность, длина не та; после каждой операции - М16 (особая ситуация и
        число слов), после чтения - слова буфера.
esml2 - запись и чтение ленты в режиме БЭСМ-6 (том 777) на том же направлении: зоны
        вразбивку, вперед и назад.
esml3 - лента ЕС при неготовом накопителе.
"""
import os
import sys

from evdeck import Ev

PAGE = 0o24
BUF = PAGE << 10
LONG, SHORT = 0, 1 << 47
SPEC = 1 << 26
VAR = 1 << 28
WRITE, READ, FWD, BACK, FWDF, BACKF, REWIND, MARK = range(8)
NAME = "ЗАПИСЬ ЧТЕНИЕ БЛОК+ БЛОК- ФАЙЛ+ ФАЙЛ- НАЧАЛО МАРКЕР".split()


class Tape(Ev):
    def fill(self, tag):
        """Лист: слово i = tag, i."""
        self.n += 1
        lab = f"F{self.n:03d}"
        self.code += ["       2 ,VTM , -1023", f" {lab}:  ,ITA , 2", f"         ,AOX , {self.lit(tag << 24)}",
                      f"         ,UTC , {BUF + 1023:o}B", "       2 ,ATX , ", f"       2 ,VLM , {lab}"]

    def clear(self):
        self.n += 1
        lab = f"F{self.n:03d}"
        self.code += ["       2 ,VTM , -1023", f" {lab}:  ,XTA , {self.lit(0o7070707)}",
                      f"         ,UTC , {BUF + 1023:o}B", "       2 ,ATX , ", f"       2 ,VLM , {lab}"]

    def words(self, *offs):
        for i, off in enumerate(offs):
            self.code += [f"         ,UTC , {BUF + off:o}B", "         ,XTA ,", f"         ,ATX , RES+{i}"]
        self.show("RES", len(offs))

    def es(self, op, bits=0, title="", para=0):
        """Операция с лентой ЕС и печать М16 (в нем - ответ)."""
        self.title(f"{NAME[op]} {title}".strip())
        w = bits | op << 39 | PAGE << 30 | para << 24 | 0o31 << 12
        self.code += ["      14 ,VTM , 0", f"         ,*70 , {self.lit(w)}", "         ,ITA , 14", "         ,ATX , RES"]
        self.show("RES", 1)

    def zone(self, zone):
        self.title(f"ЧТЕНИЕ ЗОНЫ {zone:o}")
        self.code.append(f"         ,*70 , {self.lit(READ << 39 | PAGE << 30 | 0o31 << 12 | zone)}")


def esml1():
    d = Tape("ESML1")
    d.passport = "ЛЕНТ 31(1234-ЗП)^"
    d.es(REWIND)
    d.es(BACK, title="ОТ НАЧАЛА")
    for t in (1, 2):
        d.fill(t)
        d.es(WRITE, title=f"ДЛИННЫЙ {t}")
    d.fill(3)
    d.es(WRITE, SHORT, "КОРОТКИЙ АБЗАЦ 2", 2)
    d.es(MARK)
    d.fill(4)
    d.es(WRITE, title="ДЛИННЫЙ 4")
    d.es(MARK)
    d.es(REWIND)
    ends = (0, 1, 0o377, 0o400, 0o1777)
    d.clear()
    d.es(READ, title="ДЛИННЫЙ")
    d.words(*ends)
    d.clear()
    d.es(READ, SHORT, "КОРОТКИЙ ИЗ ДЛИННОГО", 1)
    d.words(0, 0o400, 0o777, 0o1000)
    d.es(BACK)
    d.es(FWD)
    d.clear()
    d.es(READ, title="ДЛИННЫЙ ИЗ КОРОТКОГО")
    d.words(*ends)
    d.es(READ, title="ДО МАРКЕРА")
    d.clear()
    d.es(READ, title="ЗА МАРКЕРОМ")
    d.words(*ends)
    d.es(BACKF)
    d.es(BACKF, title="ДО НАЧАЛА")
    d.es(FWDF)
    d.es(FWD)
    d.es(BACK)
    d.es(MARK, SPEC, "СТИРАНИЕ")
    d.es(REWIND)
    d.es(FWDF, SPEC, "ПЛОТНОСТЬ 8")
    d.es(BACKF, SPEC, "ПЛОТНОСТЬ 32")
    d.fill(5)
    d.es(WRITE, SHORT, "КОРОТКИЙ 5")
    d.es(REWIND)
    d.clear()
    d.es(READ, SHORT, "КОРОТКИЙ АБЗАЦ 3", 3)
    d.words(0, 0o1400, 0o1777)
    d.step(0o156, 0o31 << 12, "ТИП НАБОРА", 50)
    d.es(REWIND)
    d.es(READ, VAR, "ЛЮБОЙ ДЛИНЫ")
    d.es(WRITE, VAR, "ЛЮБОЙ ДЛИНЫ")
    d.data.append(" RES:    ,BSS , 5")
    return d


def esml3():
    d = Tape("ESML3")
    d.passport = "ЛЕНТ 31(1234-ЗП)^"
    d.es(REWIND)
    d.es(FWD)
    d.es(READ)
    d.data.append(" RES:    ,BSS , 5")
    return d


def esml2():
    d = Tape("ESML2")
    d.passport = "ЛЕНТ 31(777-ЗП)^"
    for z in (0o20, 2):
        d.fill(z)
        d.title(f"ЗАПИСЬ ЗОНЫ {z:o}")
        d.code.append(f"         ,*70 , {d.lit(PAGE << 30 | 0o31 << 12 | z)}")
    for z in (0o20, 2, 5, 6, 0, 0o21):
        d.clear()
        d.zone(z)
        d.words(0, 1, 0o1777)
    d.data.append(" RES:    ,BSS , 5")
    return d


if __name__ == "__main__":
    out = sys.argv[1] if len(sys.argv) > 1 else os.path.dirname(os.path.abspath(__file__))
    for deck in (esml1(), esml2(), esml3()):
        with open(f"{out}/{deck.name.lower()}.job", "w", encoding="utf-8") as f:
            f.write(deck.job())
