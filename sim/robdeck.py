#!/usr/bin/env python3
"""Задачи с длинной печатью для РОБОТа (выдача с буфера вывода на АЦПУ) - сценарий
sim/rob.scr.

    sim/robdeck.py КАТАЛОГ     rob1.job, rob2.job, rob3.job

rob1 - 700 строк, rob2 - 250, rob3 - одна; в каждой строке - ее номер, поэтому по
печати видно, какие зоны повторены или пропущены.
"""
import sys

from evdeck import Ev

if __name__ == "__main__":
    for name, lines in (("rob1", 700), ("rob2", 250), ("rob3", 0)):
        d = Ev(name.upper())
        d.title("НАЧАЛО " + name[-1])
        if lines:
            d.many_lines(lines, "СТРОКИ")
        d.title("КОНЕЦ " + name[-1])
        with open(f"{sys.argv[1]}/{name}.job", "w", encoding="utf-8") as f:
            f.write(d.job())
