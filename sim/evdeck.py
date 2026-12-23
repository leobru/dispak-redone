#!/usr/bin/env python3
"""Колоды для проверки Э53 (события, порты; ПРОЦЕС) - tools/deckcheck.sh ev.

    sim/evdeck.py КАТАЛОГ     evref, evmask, evcall, evport, evo_K (авосты)

evref  - функции над подчиненной и главной, когда их нет;
evmask - маска и шкала событий без прихода в дешифратор;
evcall - приход события в дешифратор и возврат (Э53 15): печатаются шкала, поле
         упрятывания и регистры после возврата;
evport - таблица портов: открыть, закрыть (Э53 41) и отказы передачи (Э53 23).
Обмен с другой задачей - sim/pedeck.py.
"""
import sys

from e64deck import Deck, info
from gdrdeck import B, C, S, add

SUB = [0, C(1), C(0x777777)]
REF = [(0o25, [0, 0x419999000000, 0x777777000000]), (0o46, [0, 0x419999000000, 0x777777000000]),
       (0o26, [0]), (0o27, [0]),
       *[(f, SUB) for f in (0o24, 0o30, 0o31, 0o33, 0o36, 0o40, 0o42, 0o43, 0o47)],
       *[(f, [*SUB, C(1, 0o76000)]) for f in (0o32, 0o34, 0o35)],
       *[(f, [C(0, 0o20), C(1, 0o40020)]) for f in (0o37, 0o44)],
       (0o45, [0, C(0o77 << 40 | 1 << 24 | 0o56 << 16 | 1), C(0o56 << 40 | 1 << 24),
               C(0o56 << 40 | 1 << 24 | 0o56 << 16 | 1)]),
       (0o52, [0, 1])]
ADDR = 0o1100
MASK = [(0o20, 0), (0o16, 0), (0o17, 0), (0o11, 0), (0o11, 0o76000), (0o11, ADDR), (0o20, 0),
        (0o13, 0), (0o12, 0o77777777), (0o20, 0), (0o12, S | 0o1234), (0o20, 0),
        (0o21, 5), (0o21, 0o40000002), (0o20, 0), (0o16, 0), (0o16, 0),
        (0o21, 7), (0o21, S | 2), (0o16, 0), (0o21, S | 0o77777777), (0o16, 0),
        (0o12, 0), (0o14, 0), (0o16, 0), (0o21, 0o10), (0o16, 0), (0o13, 0), (0o16, 0),
        (0o22, 0), (0o22, 0o76000), (0o22, ADDR)]


def octal():
    return [info(2, l=16, d=20, k=4, last=1)]


class Ev(Deck):
    """Колода с константами по значению и печатью сумматора."""
    def __init__(self, name):
        super().__init__(name)
        self.lits = {}

    def lit(self, w):
        if w not in self.lits:
            self.lits[w] = self.label([w])
        return self.lits[w]

    def show(self, lab, n):
        self.call(lab, f"{lab}+{n - 1}", octal())

    def ex(self, ext, fn, acc=None):
        """acc: число, имя метки (ее адрес) или None - сумматор как есть."""
        if isinstance(acc, str):
            self.code += [f"      14 ,VTM , {acc}", "         ,ITA , 14"]
        elif acc is not None:
            self.code.append(f"         ,XTA , {self.lit(acc)}")
        self.code.append(f"         ,*{ext} , {fn:o}B")

    def step(self, fn, acc=None, title=None, ext=53):
        self.title(title or f"{ext} {fn:o} {'АДРЕС' if isinstance(acc, str) else format(acc or 0, 'o')}")
        self.ex(ext, fn, acc)
        self.code.append("         ,ATX , RES")
        self.show("RES", 1)

    def table(self, name, ports, links=()):
        """Построить таблицу портов: ports - {порт: ((прием, длина), (выдача, длина))}."""
        word = sum(1 << (48 - p) for p in ports)
        self.code += [f"         ,XTA , {self.lit(word)}", f"         ,ATX , {name}"]
        for p, bufs in ports.items():
            for k, (buf, size) in enumerate(bufs):
                self.code += [f"      14 ,VTM , {buf}", "         ,ITA , 14",
                              f"         ,AOX , {self.lit(size << 15)}", f"         ,ATX , {name}+{2 * p + 1 + k}"]


def mask_field(d, word):
    """Младшая половина этого слова поля упрятывания от прогона к прогону разная."""
    d.code += [f"         ,XTA , {word}", f"         ,AAX , {d.lit(0xFFFFFF000000)}", f"         ,ATX , {word}"]


def mask():
    d = Ev("EVMASK")
    for fn, acc in MASK:
        d.step(fn, acc)
    d.data.append(" RES:    ,BSS , 1")
    return d


def calls():
    d = Ev("EVCALL")
    d.ex(53, 0o11, "DEC")
    d.ex(53, 0o12, 0o77777777)

    def deliver(what, back, *fns):
        d.title(what)
        d.code += [f"         ,XTA , {d.lit(0)}", "         ,ATX , EVN",
                   *([f"      14 ,VTM , DEC", "         ,ITA , 14"] if back else [f"         ,XTA , {d.lit(0)}"]),
                   "         ,ATX , BACK"]
        for r in range(1, 13):
            d.code.append(f"      {r:2} ,VTM , {r * 0o101:o}B")
        for fn, acc in fns:
            d.ex(53, fn, acc)
        for r in range(1, 15):
            d.code += [f"         ,ATX , REG" if r == 1 else "", f"         ,ITA , {r}", f"         ,ATX , REG+{r}"]
        d.code = [c for c in d.code if c]
        mask_field(d, "FLD+6")
        d.show("EVN", 1)
        d.show("FLD", 11)
        d.show("REG", 15)
    deliver("ЗАПРЕТ, СОБЫТИЕ, РАЗРЕШЕНИЕ", 0, (0o13, 0), (0o21, 2), (0o14, 0))
    deliver("СОБЫТИЕ ПРИ РАЗРЕШЕНИИ", 0, (0o14, 0), (0o21, 0o20))
    deliver("ДВА СОБЫТИЯ", 0, (0o21, 0o1001))
    deliver("ВОЗВРАТ ПО АДРЕСУ", 1, (0o21, 4))
    deliver("БЕЗ МАСКИ", 0, (0o12, 1), (0o21, 4), (0o16, 0))
    deliver("ЖДАТЬ СОБЫТИЯ", 0, (0o17, 0))
    deliver("МАСКА ПОСЛЕ СОБЫТИЯ", 0, (0o21, 0o40), (0o12, 0o40), (0o14, 0))
    d.code += ["         ,*74 ,",
               # перед дешифратором - поле упрятывания, 11 слов
               " SAV:    ,BSS , 16", " DEC:    ,ATX , EVN",
               "      14 ,VTM , -10", " DC1:  14,XTA , DEC-1", "       14,ATX , FLD+10", "      14 ,VLM , DC1",
               "         ,XTA , BACK", "         ,*53 , 15B"]
    d.data += [" EVN:    ,BSS , 1", " BACK:   ,BSS , 1", " FLD:    ,BSS , 11", " REG:    ,BSS , 16", " RES:    ,BSS , 1"]
    return d


def ports():
    d = Ev("EVPORT")
    d.step(0o41, 1, "41 БЕЗ ТАБЛИЦЫ")
    d.step(0o23, 1, "23 БЕЗ ТАБЛИЦЫ")
    d.table("TP", {1: (("RB", 8), ("SB", 8)), 2: (("RB", 4), ("SB", 4)), 16: (("RB", 4), ("SB", 1))})
    d.step(0o22, "TP")
    for fn, acc in [(0o41, p << 9 | n) for p in range(8) for n in (0, 1, 2, 3)] + [
            (0o41, 1 << 9 | 16), (0o41, 40), (0o41, 5 << 9), (0o23, 1), (0o41, 4 << 9), (0o41, 3 << 9 | 1), (0o23, 1),
            (0o41, 2 << 9 | 1), (0o23, 0), (0o23, 3), (0o23, 40), (0o23, 1), (0o23, 7 << 24 | 1)]:
        d.step(fn, acc)
        d.show("TP", 3)
    # сообщение самому себе, несуществующей задаче, слишком длинное
    for what, who, w in (("СЕБЕ", 0, 2 << 36 | 0o56 << 16 | 2), ("НЕТ КАНАЛА", 0, 2 << 36 | 0o77 << 16 | 2),
                         ("НЕТ ШИФРА", 0x777777000000, 2 << 36 | 2), ("СВОЙ ШИФР", 0x419999000000, 2 << 36 | 2),
                         ("ДЛИНА", 0, 0o100 << 36 | 0o56 << 16 | 2), ("ДЛИНА 0", 0, 0o56 << 16 | 2)):
        d.code += [f"         ,XTA , {d.lit(who)}", "         ,ATX , SB", f"         ,XTA , {d.lit(w)}", "         ,ATX , SB+1"]
        d.step(0o23, 1, f"23 {what}")
        d.show("SB", 4)
    d.data += [" RES:    ,BSS , 1", " TP:     ,BSS , 40", " RB:     ,BSS , 12", " SB:     ,BSS , 12"]
    return d


if __name__ == "__main__":
    out = sys.argv[1]
    decks = {"evmask": mask(), "evcall": calls(), "evport": ports()}
    decks["evref"] = ref = Deck("EVREF")
    for fn, cases in REF:
        for c in cases:
            add(ref, 53, fn, c if isinstance(c, C) else C(c))
    for k, (fn, acc) in enumerate([(0o53, 0), (0o15, 0), (0o15, 0o76000), (0o15, 5)]):
        d = decks[f"evo_{k}"] = Ev(f"EVO{k}")
        d.step(fn, acc)
        d.data.append(" RES:    ,BSS , 1")
    for name, d in decks.items():
        open(f"{out}/{name}.job", "w", encoding="utf-8").write(d.job())
