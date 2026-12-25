#!/usr/bin/env python3
"""Задачи на Э52 (вызов ОСА, связь с ЕС ЭВМ через АС-6) для sim/osa.scr.

    sim/osadeck.py КАТАЛОГ

osa  - функции с именем в сумматоре: 0СКИФ2 (допуск задачи), 0СКИФ3 (сколько слов принято
       в кольцо), СКИФГШ (сброс связи, увв 200); печатается ответ;
osao - обычный запрос с нулевым информационным словом: авост.
Нужен образ с СОЮЗ ДА, см. sim/osa.scr; без ОСА - «Запрещ.экстракод».
"""
import sys

from evdeck import Ev

SKIFGSH, SKIF2, SKIF3 = 0o1422505015021470, 0o3045212032002, 0o3045212032003


def skif():
    d = Ev("OSA")
    for title, w in (("0СКИФ2", SKIF2), ("0СКИФ3", SKIF3), ("СКИФГШ", SKIFGSH), ("0СКИФ3", SKIF3)):
        d.step(0o100, w, title, ext=52)
    d.data.append(" RES:    ,BSS , 1")
    return d


def bad():
    d = Ev("OSAO")
    d.data.append(" INF:    ,LOG , 0")
    d.data.append(" RES:    ,BSS , 1")
    d.ex(52, 0o100, "INF")
    d.code.append("         ,ATX , RES")
    d.show("RES", 1)
    return d


if __name__ == "__main__":
    for name, d in {"osa": skif(), "osao": bad()}.items():
        open(f"{sys.argv[1]}/{name}.job", "w", encoding="utf-8").write(d.job())
