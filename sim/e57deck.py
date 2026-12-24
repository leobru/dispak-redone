#!/usr/bin/env python3
"""Колоды для Э57 600 и 601 (подключение листов; БОЭК1) - tools/deckcheck.sh e57.

    sim/e57deck.py КАТАЛОГ

В листы P=20 и Q=21 обычной памяти и модификаций пишутся свои метки, затем листы
переключаются и печатается: ответ, слово листа P, слово листа Q.
"""
import sys

from evdeck import Ev

P, Q = 0o20, 0o21


def scale(*pages):
    """17 р. - лист 0, 48 р. - лист 37."""
    return sum(1 << (16 + p) for p in pages)


class D(Ev):
    def __init__(self, name):
        super().__init__(name)
        self.passport = "ЛИС 1-37^ОЗУ 60^"
        self.data += [" RES:    ,BSS , 3"]

    def mod(self, k, *pages):
        self.ex(57, 0o600, scale(*pages) | k)
        self.code.append("         ,ATX , RES")

    def one(self, math, virt):
        self.ex(57, 0o601, math << 12 | virt)
        self.code.append("         ,ATX , RES")

    def put(self, page, mark):
        self.code += [f"      14 ,VTM , {page * 1024:o}B", f"         ,XTA , {self.lit(mark)}", "      14 ,ATX ,"]

    def see(self, what, *pages):
        """Метки листов; не указанные в pages не трогаются - печатается 7777."""
        self.title(what)
        for i, p in enumerate((P, Q), 1):
            if p in (pages or (P, Q)):
                self.code += [f"      14 ,VTM , {p * 1024:o}B", "      14 ,XTA ,"]
            else:
                self.code.append(f"         ,XTA , {self.lit(0o7777)}")
            self.code.append(f"         ,ATX , RES+{i}")
        self.show("RES", 3)

    def fill(self):
        """Метки: обычная память 100+лист, модификация К - К00+100+лист."""
        for p in (P, Q):
            self.put(p, 0o100 + p)
        for k in (1, 2):
            self.mod(k, P, Q)
            for p in (P, Q):
                self.put(p, 0o100 * (k + 1) + p)
        self.mod(0, P, Q)


def basic():
    d = D("E57A")
    d.fill()
    d.see("ОБЫЧНЫЕ")
    for k in (1, 2, 1, 0, 2, 0):
        d.mod(k, P, Q)
        d.see(f"МОДИФИКАЦИЯ {k}")
    return d


def partial():
    d = D("E57B")
    d.fill()
    d.mod(1, P)
    d.see("1 ЛИСТ 20")
    d.mod(1, Q)
    d.see("1 ЕЩЕ ЛИСТ 21")
    d.mod(0, P)
    d.see("0 ЛИСТ 20")
    d.mod(2, P)
    d.see("2 ЛИСТ 20 ПОСЛЕ 1 ЛИСТ 21")
    return d


def fresh(k1, first, k2, second, touch=()):
    """Смена модификации, листы первой еще не образованы (touch - кроме этих)."""
    def make(name):
        d = D(name)
        for p in (P, Q):
            d.put(p, 0o100 + p)
        d.mod(k1, *first)
        for p in touch:
            d.put(p, 0o100 * (k1 + 1) + p)
        d.mod(k2, *second)
        d.see("ПОСЛЕ СМЕНЫ")
        for p in (P, Q):
            d.put(p, 0o1000 + p)
        d.see("ЗАПИСАНО")
        for k in (0, k1, k2):
            d.mod(k, P, Q)
            d.see(f"МОДИФИКАЦИЯ {k}")
        return d
    return make


def single():
    d = D("E57S")
    d.fill()
    for math, virt in ((P, 0o40 + P), (P, 0o100 + P), (Q, 0o40 + P), (P, P), (Q, Q)):
        d.one(math, virt)
        d.see(f"ЛИСТ {math:o} НА {virt:o}")
    return d


def bad():
    d = D("E57O")
    d.ex(57, 0o602, 0)
    return d


def twice():
    d = D("E57P")
    d.fill()
    d.one(P, 0o40 + P)
    d.one(Q, 0o40 + P)
    d.see("ОДИН ЛИСТ НА ДВА МЕСТА")
    return d


if __name__ == "__main__":
    out = sys.argv[1]
    decks = {"e57a": basic(), "e57b": partial(), "e57s": single(), "e57o": bad(), "e57p": twice(),
             "e57c": fresh(1, (P, Q), 2, (P,))("E57C"), "e57d": fresh(1, (P, Q), 2, (P,), (P,))("E57D"),
             "e57e": fresh(1, (P, Q), 2, (P,), (Q,))("E57E"), "e57f": fresh(1, (P, Q), 2, (P, Q))("E57F")}
    for name, d in decks.items():
        open(f"{out}/{name}.job", "w", encoding="utf-8").write(d.job())
