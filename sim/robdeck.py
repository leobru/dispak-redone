#!/usr/bin/env python3
"""Задачи с длинной печатью для РОБОТа и ПЕЧАТИ (выдача с буфера вывода на АЦПУ) -
сценарии sim/rob.scr, sim/prn.scr, sim/prnes.scr.

    sim/robdeck.py КАТАЛОГ     rob1.job ... rob5.job

rob1 - 700 строк, rob2 - 250, rob3 - одна, rob4 и rob5 - 60 и 150 строк
с разделом ГРИФ (учтенная выдача, оверлей УЧЕТ); в каждой строке - ее номер, поэтому по
печати видно, какие зоны повторены или пропущены.
"""
import sys

from evdeck import Ev

if __name__ == "__main__":
    for name, lines, grif in (("rob1", 700, ""), ("rob2", 250, ""), ("rob3", 0, ""),
                              ("rob4", 60, "ГРИ 12-А-ОТЧ^"), ("rob5", 150, "ГРИ 7-Б-ОТЧ^")):
        d = Ev(name.upper())
        d.passport = grif
        d.title("НАЧАЛО " + name[-1])
        if lines:
            d.many_lines(lines, "СТРОКИ")
        d.title("КОНЕЦ " + name[-1])
        with open(f"{sys.argv[1]}/{name}.job", "w", encoding="utf-8") as f:
            f.write(d.job())
