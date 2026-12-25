#!/usr/bin/env python3
"""Колоды для Э65 (чтение памяти ОС и функции архива; ГОША в ВЗУ) - tools/deckcheck.sh e65.

    sim/e65deck.py КАТАЛОГ

Адрес 77777 - функция архива: номер в сумматоре, данные в РМР, М7 - номер задачи или
буфер (функция 0). Кроме архива их дают задаче МАРС (Э50 217 со словом 6666...).
Печатается: ответ, М16, буфер.
"""
import sys

from e64deck import Deck, info

MARS = 0o6666666666666666
FUN = 0o77777


class D(Deck):
    def e65(self, addr, acc=0, rmr=0, m7=0):
        """m7 = None - буфер."""
        self.title(f"Э65 {addr:o} {acc:o} М7 {'БУФ' if m7 is None else format(m7, 'o')}")
        buf, res = self.label([0] * 64), self.label([0] * 2)
        self.code += [f"         ,XTA , {self.label([rmr])}", "         ,ASN , 64+48",
                      f"       7 ,VTM , {buf if m7 is None else format(m7, 'o') + 'B'}",
                      f"         ,XTA , {self.label([acc])}",
                      f"         ,*65 , {addr:o}B",
                      f"         ,ATX , {res}", "         ,ITA , 14", f"         ,ATX , {res}+1"]
        self.call(res, f"{res}+1", [info(2, l=16, d=20, k=2, last=1)])
        if m7 is None:
            self.call(buf, f"{buf}+63", [info(2, l=16, d=20, k=4, last=1)])

    def mars(self):
        self.title("Э50 217")
        res = self.label([0])
        self.code += [f"         ,XTA , {self.label([MARS])}", "         ,*50 , 217B", f"         ,ATX , {res}"]
        self.call(res, res, [info(2, l=16, last=1)])


def decks():
    d = D("CELL")       # ячейки ОС
    for a in (0o76000, 0, 0o1, 0o44, 0o100, 0o1234, 0o1750, 0o7777, 0o70000):
        d.e65(a)
    yield "cell", d
    d = D("USER")       # задача без прав архива
    for f in range(9):
        d.e65(FUN, f)
    yield "user", d
    d = D("MARS")
    d.mars()
    for f in (1, 0o7777000000000001, 2, 3, 4, 5, 6, 7):
        d.e65(FUN, f)
    d.e65(FUN, 0, m7=None)
    d.e65(FUN, 1, m7=0o56)
    yield "mars", d
    d = D("BIG")        # номера больше 7: отказ
    d.mars()
    for f in (0o10, 0o11, 0o14, 0o20, 0o200, 0o204, 0o7777000000000010):
        d.e65(FUN, f)
    yield "big", d


if __name__ == "__main__":
    for name, d in decks():
        open(f"{sys.argv[1]}/{name}.job", "w", encoding="utf-8").write(d.job())
