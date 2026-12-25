#!/usr/bin/env python3
"""Колоды для Э72 (отказ от листов, трактов, томов и их переименование, перехват
Э74; РЕСУРС) - tools/deckcheck.sh e72.

    sim/e72deck.py КАТАЛОГ

good - все вызовы без авоста: листы (коды 00, 10), тракты МБ (40, 47, 50), наборы данных
(20, 30, 37, 70); p* - перехват; o* - отказы, каждый кончается авостом. После вызова
печатаются сумматор и М16, затем состояние: для листов - резерв, шкала необразованных
листов и метки, для трактов - резерв и образованные тракты барабанов 10-13, для
томов - ответы Э50 105 (идентификатор) и 156 (тип) по номерам 40-44. Код 62 - только отказ. Группы t - код 71,
обмен с барабаном по физическому адресу: он пишет на свободный тракт в файле барабана,
который у каждого прогона свой.
"""
import sys

from evdeck import Ev
from e64deck import info

Q = 1 << 47
LEAF = range(0o20, 0o27)
DRUMS = (0o10, 0o11, 0o12, 0o13)
VOLS = range(0o40, 0o45)
G = 0o40                        # признак группы (листы, тракты), всех трактов (барабан)
KEY = 0o71717                   # ключ 71 в М3
READ, LEAF1, SERV = 1 << 12, 1 << 13, 1 << 15   # 71: чтение, лист целиком, служебные слова
NOSERV, RAW, ANY = 1 << 11, 1 << 10, 1 << 9     # без переписи их в лист, без проверки, любой тракт
KONS = 0o2264253121233462


def word(code, *pos):
    """Код и до семи шестерок: 42-37, 36-31, ..."""
    w = code << 42
    for i, p in enumerate(pos):
        w |= p << 36 - 6 * i
    return w


def test(dev, tract, leaf, bits=0):
    """Код 71: напр. и барабан физические."""
    return word(0o71, dev) | tract << 24 | leaf << 18 | bits


class D(Ev):
    def __init__(self, name, kind):
        super().__init__(name)
        self.kind = kind
        self.passport = "ЛИС 0-26^ОЗУ 30^ТРА 64^\nЛЕНТ 40(2063)41(2048)42(2С)^"
        self.data += [" RES:    ,BSS , 16"]

    def res(self, i):
        self.code.append(f"         ,ATX , RES+{i}")

    def octal(self, n):
        self.call("RES", f"RES+{n - 1}", [info(2, l=16, d=20, k=4, last=1)])

    def e72(self, w, what="", key=True):
        self.title(f"Э72 {w:016o} {what}".strip())
        self.code += [f"         ,XTA , {self.lit(1)}", f"      14 ,VTM , {self.lit(w)}",
                      f"       3 ,VTM , {KEY if w >> 42 == 0o71 and key else 0}", "      14 ,*72 ,"]
        self.res(0)
        self.octal(1)
        self.state()

    def free(self, kind):
        """Резерв задачи; свободное в ОС (старшая половина) зависит от прогона."""
        self.ex(50, 0o177, kind << 18)
        self.code.append(f"         ,AAX , {self.lit(0o77777777)}")

    def state(self):
        getattr(self, "state_" + self.kind)()

    def state_l(self):
        self.free(0)
        self.res(0)
        self.ex(50, 0o201, 0)
        self.res(1)
        self.octal(2)
        for i, p in enumerate(LEAF):    # метка образованного листа
            lab = f"S{self.n:03d}{i}"[:6]
            self.code += ["         ,XTA ,", f"         ,ATX , RES+{i}",
                          f"         ,XTA , {self.lit(p * 1024)}", "         ,*50 , 200B",
                          f"         ,AAX , {self.lit(2)}", "         ,AOX ,", f"         ,U1A , {lab}",
                          f"      14 ,VTM , {p * 1024}", "      14 ,XTA ,", f"         ,ATX , RES+{i}", f" {lab}:  ,XTA ,"]
        self.octal(len(LEAF))

    def state_m(self):
        self.free(1)
        self.res(0)
        for i, m in enumerate(DRUMS, 1):
            self.code += [f"      13 ,VTM , {m:o}B", "         ,XTA ,", "         ,*62 , 125B"]
            self.res(i)
        self.octal(1 + len(DRUMS))

    def state_n(self):
        for i, v in enumerate(VOLS):
            self.ex(50, 0o105, v << 12)
            self.res(i)
            self.ex(50, 0o156, 1 << 23 | v << 12)
            self.res(i + 5)
        self.octal(10)

    def state_t(self):
        """Метки начала абзацев листа 20, затем лист 21 и начало 22 (служебные слова)."""
        for i, a in enumerate((0o20 * 1024, 0o21 * 1024)):
            for k in range(4):
                self.code += [f"      14 ,VTM , {a + 256 * k}", "      14 ,XTA ,"]
                self.res(4 * i + k)
        for k in range(8):
            self.code += [f"      14 ,VTM , {0o22 * 1024 + k}", "      14 ,XTA ,"]
            self.res(8 + k)
        self.octal(16)

    def fill(self):
        """Листы 20, 21: метка в начале каждого абзаца; 22 - нули."""
        for p, m in ((0o20, 0o4000), (0o21, 0)):
            for k in range(4):
                self.code += [f"         ,XTA , {self.lit(m + k if m else 0)}",
                              f"      14 ,VTM , {p * 1024 + 256 * k}", "      14 ,ATX ,"]
        self.code.append("         ,XTA ,")
        for k in range(8):
            self.code += [f"      14 ,VTM , {0o22 * 1024 + k}", "      14 ,ATX ,"]

    def mark(self, *pages):
        for p in pages:
            self.code += [f"         ,XTA , {self.lit(0o7000 + p)}", f"      14 ,VTM , {p * 1024}", "      14 ,ATX ,"]

    def tracts(self, **_):
        for drum, tr in ((0o10, (0, 1, 2, 5, 6, 0o37)), (0o11, (2, 3)), (0o12, (7,))):
            for t in tr:
                self.code.append(f"         ,*70 , {self.lit(0o20 << 30 | drum << 12 | t)}")


def leaves(name, *words, pages=(0o20, 0o21, 0o22, 0o23, 0o24)):
    d = D(name, "l")
    d.mark(*pages)
    d.title("НАЧАЛО")
    d.state()
    for w in words:
        d.e72(w)
    return d


def tracts(name, *words):
    d = D(name, "m")
    d.mark(0o20)
    d.tracts()
    d.title("НАЧАЛО")
    d.state()
    for w in words:
        d.e72(w)
    return d


def vols(name, *words):
    d = D(name, "n")
    d.title("НАЧАЛО")
    d.state()
    for w in words:
        d.e72(w)
    return d


def intercept(name, how):
    """Перехват Э74: адресом или словом с кодом 7."""
    d = D(name, "l")
    d.title("ПЕРЕХВАТ Э74")

    def setup(addr):
        if how == "addr":
            d.code += [f"         ,XTA , {d.lit(KONS)}", f"      14 ,VTM , {addr}", "      14 ,*72 ,"]
        else:
            d.code += [f"      14 ,VTM , {addr}", "         ,ITA , 14", "         ,ASN , 64-24",
                       f"         ,AOX , {d.lit(7 << 42 | (how if addr != '0' else 0))}", "         ,ATX , RES",
                       f"         ,XTA , {d.lit(KONS)}", "      14 ,VTM , RES", "      14 ,*72 ,"]
    setup("HND")
    d.code += ["         ,*74 ,", " HND:    ,ITA , 14", "         ,ATX , RES"]
    d.octal(1)
    d.title("ПЕРЕХВАЧЕНО")
    setup("0")
    return d


def good():
    """Все вызовы без авоста; в начале каждой группы состояние готовится заново."""
    d = D("E72OK", "n")
    for kind, before, words in GOOD:
        d.kind = kind
        d.title("НАЧАЛО")
        before(d)
        d.state()
        for w in words:
            d.e72(w)
    return d


END = 0o77
FULL = (0o20, 0o21, 0o22, 0o23, 0o24, 0o25, 0o26)
MARKED = (0o20, 0o21, 0o22, 0o23, 0o24)
GOOD = [
    ("l", lambda d: d.mark(*MARKED), [
        word(0o10, 0o20, 0o21, END), word(0o10, 0o21, 0o20, 0o22, 0o23, 0o24, 0o20, END),
        word(0o10, 0o20, 0o20, END), word(0o10, 0o22, 0o25, END), word(0o10, 0o26, 0o23, END)]),
    ("l", lambda d: d.mark(*MARKED), [
        word(0, 0o20, END), word(0, 0o21 | G, 0o23, END), word(0, 0o30, END), word(0, 0o24, 0o25, END),
        word(0, END), word(0o10, 0o30, 0o31, END)]),
    ("m", lambda d: (d.mark(0o20), d.tracts()), [
        word(0o50, 0o10, 0o11, END), word(0o50, 0o11, 0o13, 0o10, 0o12, END), word(0o50, 0o14, 0o15, END),
        word(0o50, 0o10, 0o10, END), word(0o50, 0o12, 0o11, 0o13, 0o10, END)]),
    ("m", lambda d: d.tracts(), [
        word(0o40, 5, END), word(0o40, 0o11 | G, END), word(0o40, 0o10, 1, 0, 0o12, 7, 0, END),
        word(0o40, 0o10, 5 | G, 2, 0, END), word(0o40, 0o10, 0, 0, END), word(0o40, 0o13 | G, END),
        word(0o40, 0o10, 3, 0, END), word(0o47) | 0o777, word(0o47) | 0o20, word(0o47)]),
    # запись 14 тракта, чтение, служебные слова, абзац, без проверки, занятый тракт
    ("t", lambda d: d.fill(), [
        test(0o20, 0o14, 0o20, LEAF1), test(0o20, 0o14, 0o21, LEAF1 | READ | NOSERV),
        test(0o20, 0o14, 0o21, LEAF1 | SERV), test(0o20, 0o14, 0o21, LEAF1 | READ | RAW)]),
    ("t", lambda d: d.fill(), [
        test(0o20, 0o15, 0o20, LEAF1), test(0o20, 0o15, 0o21, READ | NOSERV | 0o11),
        test(0o20, 0o15, 0o21, LEAF1 | READ | ANY | NOSERV), test(0o10, 0, 0o23, LEAF1 | READ | NOSERV),
        word(0o71, 0o40) | 1]),
    ("n", lambda d: None, [
        word(0o70, 0o40, 0, 1), word(0o70, 0o41, 0, 1), word(0o70, 0o44, 0, 1),
        word(0o30, 0o40, 0, 0o41, END), word(0o30, 0o40, 0o10, 0o42, 0o41, 1, 0o40, END),
        word(0o37, 0o40, 0, 0o43, END), word(0o37, 0o43, 0o10, 0o40, 0o42, 0, 0o44, END),
        word(0o20, 0o41, END), word(0o20, 0o41, END), word(0o20, 0o40, 0o44, END)]),
]
CASES = [
    # отказы
    ("oa", leaves, word(0, *FULL)), ("ob", leaves, word(0, 0o23 | G, 0o21, END)),
    ("od", leaves, word(0o10, 0o20, END)),
    ("of", tracts, word(0o40, 0o10, 0o36 | G, 4, 0, END)),
    ("og", tracts, word(0o50, 0o10, 0o30, END)), ("oh", tracts, word(0o50, 0o10, END)),
    ("oi", vols, word(0o20, 0o20, END)), ("oj", vols, word(0o30, 0o40, 0, 0o44, END)),
    ("ok", vols, word(0o37, 0o40, 0, 0o41, END)), ("ol", vols, word(0o37, 0o44, 0, 0o43, END)),
    ("om", vols, word(0o37, 0o40, 2, 0o43, END)), ("on", vols, word(0o31, 0o40, 0, 0o43, END)),
    ("oo", vols, word(0o60, 0o40)), ("op", vols, word(0o62, 0o40)), ("oq", vols, word(0o71, 0o40)),
    ("or", vols, word(0o71, 0o70)), ("os", vols, word(0o71, 0o4)),
]


def main(out):
    decks = {"good": good()}
    for name, make, *words in CASES:
        decks[name] = make("E72" + name.upper(), *words)
    decks["pa"] = intercept("E72PA", "addr")
    decks["pb"] = intercept("E72PB", 0o3777)
    d = D("E72OT", "l")         # 71 без ключа
    d.e72(test(0o20, 0o14, 0o20, LEAF1), key=False)
    decks["ot"] = d
    d = D("E72OX", "l")         # слово не принадлежит памяти задачи
    d.passport = "ЛИС 0-17^"
    d.code += ["         ,XTA ,", "      14 ,VTM , -2048", "      14 ,*72 ,"]
    decks["ox"] = d
    for name, d in decks.items():
        open(f"{out}/{name}.job", "w", encoding="utf-8").write(d.job())


if __name__ == "__main__":
    main(sys.argv[1])
