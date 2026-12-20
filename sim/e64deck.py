#!/usr/bin/env python3
"""Колоды для проверки экстракода печати Э64 (tools/e64check.sh).

    sim/e64deck.py КАТАЛОГ     пишет туда e64.job (все виды печати и
                               управляющие символы) и e64a1.job ... e64aN.job
                               (по одному авосту Э64 в каждой)

Формат слов разметки - besm6.github.io/wiki/Extracode-064.md.
Каждая проверка печатает сначала свой номер (T01 ...), потом сама выдача.
"""
import sys
from fractions import Fraction

GOST = {c: i for i, c in enumerate("0123456789+-/,. ")}
GOST.update({c: 0o40 + i for i, c in enumerate("АБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЫЬЭЮЯ")})
LAST = 1          # признак последнего слова разметки


def text(*parts):
    """Строки и числовые коды -> байты."""
    out = []
    for p in parts:
        out += [p] if isinstance(p, int) else [GOST[c] for c in p]
    return out


def words(codes, fill=0o17):
    codes = codes + [fill] * (-len(codes) % 6)
    res = []
    for i in range(0, len(codes), 6):
        w = 0
        for c in codes[i:i + 6]:
            w = w << 8 | c
        res.append(w)
    return res


def info(fmt, a=0, l=0, d=0, k=1, last=0, skip=0):
    """Слово разметки: вид, позиция, цифр, интервал, элементов, конец, протяжка."""
    return (fmt << 44 | a << 36 | l << 24 | last << 23 | skip << 20
            | d << 12 | (k - 1))


def real(x):
    """Нормализованное число БЭСМ-6, мантисса округлена к ближайшему."""
    x = Fraction(x)
    if x == 0:
        return 0
    e, neg = 0, x < 0
    m = -x if neg else x
    while m >= 1:
        m /= 2
        e += 1
    while m < Fraction(1, 2):
        m *= 2
        e -= 1
    m = round(m * 2**40)
    if m == 2**40:
        m, e = m // 2, e + 1
    if neg:
        m = 2**41 - m
        if m == 2**40 + 2**39:      # -0.5 -> -1.0 с меньшим порядком
            m, e = 2**40, e - 1
    return (e + 64) << 41 | m


class Deck:
    def __init__(self, name, passport=""):
        self.passport = passport
        self.name, self.code, self.data, self.n, self.t = name, [], [], 0, 0

    def label(self, ws):
        self.n += 1
        lab = f"D{self.n:03d}"
        for i, w in enumerate(ws):
            self.data.append(f" {lab + ':' if i == 0 else '':8},LOG , {w:016o}")
        return lab

    def call(self, start, end, infos, columns=False, r1="  ", r2="  "):
        """Э64 с указателем массива (start, end) и словами разметки."""
        self.n += 1
        lab = f"D{self.n:03d}"
        self.data.append(f" {lab + ':':6}{r1} ,{'20' if columns else '  '} , {start}")
        self.data.append(f"       {r2} ,   , {end}")
        for w in infos:
            self.data.append(f"         ,LOG , {w:016o}")
        self.code.append(f"         ,*64 , {lab}")

    def line(self, *parts):
        lab = self.label(words(text(*parts, 0o172)))
        self.call(lab, lab, [info(0, last=1)])

    def title(self, what):
        self.t += 1
        self.line(f"Т{self.t:02d} {what}")

    def test(self, what, ws, infos, **kw):
        self.title(what)
        lab = self.label(ws)
        self.call(lab, f"{lab}+{len(ws) - 1}", infos, **kw)

    def many_lines(self, n, what, mode=None):
        """n строк по 6 разных восьмеричных слов; mode - Э64 0/1 перед циклом."""
        self.title(what)
        if mode is not None:
            self.code.append(f"         ,*64 , {mode}")
        cnt = self.label([0] * 6)
        loop = f"L{self.n:03d}"
        self.code.append(f"       4 ,VTM , {1 - n}")
        self.code.append(f" {loop + ':':8},ITA , 4")
        for i in range(6):
            self.code.append(f"         ,ATX , {cnt}+{i}")
            self.code.append("         ,ASN , 64-3")
        self.call(cnt, f"{cnt}+5", [info(2, l=16, d=20, k=6, last=1)])
        self.code.append(f"       4 ,VLM , {loop}")

    def job(self):
        return "\n".join(["ШИФР 419999 ЗС5^", *filter(None, [self.passport]), "EEВ1А3", f"\x1d*NAME {self.name}",
                          "*NO LIST", "*NO LOAD", "*ASSEM",
                          " PROGRAM: ,NAME,", *self.code, "         ,*74 ,",
                          *self.data, "         ,END ,", "*EXECUTE",
                          "*END FILE", "\x1dЕКОНЕЦ", ""])


def main_deck():
    d = Deck("E64")
    E = 0o172
    # --- виды печати ---
    num = [0o0123456701234567, 0o7777000011112222, 0o5252525252525252, 1, 0]
    cmd = [0o0017005101300132, 0o0606543106040017, 0o7777777700000000]
    d.test("КОМАНДЫ", cmd, [info(1, last=1)])
    d.test("КОМАНДЫ ПО 3 В СТРОКЕ", cmd + cmd, [info(1, a=5, d=0o40, k=3, last=1, skip=2)])
    for l in (1, 5, 12, 15, 16):
        d.test(f"ВОСЬМ {l}", num, [info(2, a=3, l=l, d=20, k=3, last=1)])
    d.test("ВОСЬМ 0", num, [info(2, l=0, d=20, k=3, last=1)])
    for l in (1, 4, 11, 12):
        d.test(f"ШЕСТН {l}", num, [info(7, a=3, l=l, d=20, k=3, last=1)])
    d.test("ШЕСТН ВИД 6", num, [info(6, a=3, l=12, d=20, k=3, last=1)])
    vals = [real(x) for x in ("0", "0.7", "-0.7", "3.141592653589793", "1", "10",
                              "100", "12.5", "0.1", "99999999.5", "9.9999999996",
                              "0.99999999996", "-1", "2061", "1e-5", "1e18", "-9e18",
                              "1e-18", "123456789")]
    vals += [0o7750000000000000 | 0o7777777777777, 0o7760000000000000, 0o0010000000000000]
    for l in (5, 8, 12, 14, 17):
        d.test(f"ВЕЩ {l}", vals, [info(3, a=1, l=l, d=25, k=4, last=1)])
    for l in (4, 20):
        d.test(f"ВЕЩ {l} ВНЕ ПРЕДЕЛОВ", vals[1:5], [info(3, l=l, d=30, k=4, last=1)])
    itm = [0o6310060703710206, 0o4350162243103213, 0o3000000000000000]
    d.test("ИТМ", itm, [info(4, a=1, last=1)])
    d.test("ИТМ С КОДОМ 377", [0o6310 << 36 | 0o377 << 28 | 0o0607 << 16 | 0o300 << 8, itm[2]],
           [info(4, last=1)])
    d.test("ВИД 5", cmd, [info(5, last=1)])
    d.test("ИНТЕРВАЛ ЗА КРАЙ", num, [info(2, a=90, l=5, d=30, k=5, last=1)])
    # --- слова разметки по циклу, регистры, D меньше ширины ---
    d.test("РАЗНЫЕ СЛОВА", num + num,
           [info(2, a=0, l=6, d=10, k=2), info(7, a=30, l=8),
            info(2, a=50, l=16, last=1, skip=3)])
    d.test("ВОЗВРАТ ПОЗИЦИИ", num, [info(2, a=20, l=8), info(2, a=0, l=8, last=1)])
    d.test("ТЕСНО", num, [info(2, a=0, l=16, d=4, k=3, last=1)])
    d.title("ЧЕРЕЗ РЕГИСТРЫ")
    lab = d.label(num)
    d.code.append(f"       2 ,VTM , {lab}")
    d.code.append(f"       3 ,VTM , {lab}+3")
    d.call("1", "1", [info(2, l=16, d=20, k=2, last=1)], r1=" 2", r2=" 3")
    # --- текст и управляющие символы ---
    for c in (0o172, 0o231, 0o377):
        d.test(f"КОНЕЦ {c:o}", words(text("АБВ", c, "ГДЕ")), [info(0, last=1)])
    d.test("ДВА ЭЛЕМЕНТА", words(text("АБВГД", E)) + words(text("ЕЖЗ", E)),
           [info(0, a=2, d=20, k=2, last=1)])
    d.test("БЕЗ КОНЦА", words(text("АБВГДЕЖЗИЙКЛ")), [info(0, last=1)])
    for c in (0o175, 0o214):
        d.test(f"СТРОКА {c:o}", words(text("АБВ", c, "ГДЕ", c, c, "Ж", E)), [info(0, a=4, last=1)])
    for c in (0o173, 0o200):
        d.test(f"ПОЗИЦИЯ {c:o}", words(text("АБ", c, 20, "ВГ", c, 127, "Д", c, 1, "Е", E)),
               [info(0, last=1)])
        d.test(f"ПОЗ НОЛЬ {c:o}", words(text("АБВ", c, 0, "--", E)), [info(0, last=1)])
    for c in (0o174, 0o265):
        for k in (0, 1, 7, 125, 126, 127, 255):
            d.test(f"ПОВТОР {c:o} {k}", words(text("АБ", c, k, "В", E)), [info(0, last=1)])
        d.test(f"ПОВТОР ПРОБЕЛА {c:o}", words(text("А ", c, 9, "В", E)), [info(0, last=1)])
        d.test(f"ПОВТОР УПР {c:o}", words(text("А", 0o175, c, 3, "В", E)), [info(0, last=1)])
    for c in (0o201, 0o210, 0o212, 0o310, 0o143, 0o341, 0o176, 0o242, 0o17,
              0o140, 0o141, 0o177, 0o202, 0o230, 0o300, 0o376):
        d.test(f"КОД {c:o}", words(text("А", c, "ВГ", E)), [info(0, last=1)])
        d.test(f"КОД {c:o} ПЕРВЫЙ", words(text(c, "ВГ", E)), [info(0, last=1)])
    d.test("ПУСТО", words(text(E)), [info(0, last=1)])
    d.test("ПРОТЯЖКА 7", words(text("АБВ", E)), [info(0, last=1, skip=7)])
    tape = ("АБВГДЕЖЗИЙКЛМНОП" * 20)
    for n in (127, 128, 129, 134, 260):
        d.test(f"ДЛИНА {n}", words(text(tape[:n], E)), [info(0, last=1)])
    d.test("ДЛИНА 128 И СТРОКА", words(text(tape[:128], 0o175, "АБВ", E)), [info(0, last=1)])
    d.test("ПОВТОРЫ В СТРОКЕ", words(text("АААААБББ     ВВ", 0o173, 60, "ГГГГ", E)),
           [info(0, last=1)])
    # --- особая форма: ровно 128 символов, 129-й - число протяжек ---
    for k in (0, 1, 3):
        d.title(f"ОСОБАЯ ФОРМА {k}")
        lab = d.label(words(text(tape[k:128 + k], k)))
        d.call(lab, "0", [info(0, last=1)])
    d.line("ПОСЛЕ ОСОБОЙ")
    for fmt, n in ((4, 1), (2, 1), (0, 2)):
        d.title(f"ОСОБАЯ ФОРМА ВИД {fmt} СЛОВ {n}")
        lab = d.label(words(text(tape[:126], 0o172, 0o172, 2)))
        d.call(lab, "0", [info(fmt, l=16, d=20, k=6)] * (n - 1) + [info(fmt, l=16, d=20, k=6, last=1)])
    # --- по столбцам ---
    col = [0o1000 + i for i in range(11)]
    d.test("СТОЛБЦЫ 11 ПО 3", col, [info(2, l=8, d=12, k=3, last=1)], columns=True)
    d.test("СТОЛБЦЫ 11 ПО 4", col, [info(2, l=8, d=12, k=2), info(7, a=30, l=8),
                                    info(3, a=50, l=10, last=1)], columns=True)
    d.test("СТОЛБЦЫ 2 ПО 4", col[:2], [info(2, l=8, d=12, k=4, last=1)], columns=True)
    tc = [words(text(s))[0] for s in ("АБВГДЕ", "ЖЗ    ", "ИКЛМНО", "ПРСТУФ", "ХЦЧШЩЫ")]
    tc += words(text("АБ", E, "ВГД")) + words(text("А", 0o201, 0o175, 0o174, 2, "Б"))
    d.test("СТОЛБЦЫ ТЕКСТ", tc, [info(0, d=10, k=3, last=1)], columns=True)
    # --- много строк: больше абзаца (0400 слов) и тракта (02000 слов) ---
    d.many_lines(260, "ДЛИННАЯ ВЫДАЧА")
    d.many_lines(140, "ЛИСТОВАНИЕ", mode=1)
    d.test("НОВЫЙ ЛИСТ", words(text(0o201, "НОВЫЙ ЛИСТ", E)), [info(0, last=1)])
    d.test("БЕЗ ЛИСТОВАНИЯ", words(text(0o310, "АБВ", E)), [info(0, last=1)])
    d.code.append("         ,*64 , 0")
    d.test("ЛИСТОВАНИЕ СНЯТО", words(text(0o201, "АБВ", E)), [info(0, last=1)])
    d.line("КОНЕЦ ПРОВЕРКИ")
    return d


def abort_decks():
    """Авосты Э64; номер - М12 перед уходом на АВРАСП. Авост 30 (НЕТ КОНЦА
    БЦ.ИНФ) здесь не вызвать: поиск конца должен дойти до адреса 77777 по
    своим листам, а последний лист у задачи монитора чужой."""
    one = info(0, last=1)
    a = Deck("E64A1")                           # 58 ЛИСТ В ЭК.ЧУЖОЙ
    a.title("ЧУЖОЙ ЛИСТ")
    lab = a.label([0o70000 << 24 | 0o70001, info(2, l=16, last=1)])
    a.code.append(f"         ,*64 , {lab}")
    b = Deck("E64A2")                           # текст до символа конца за массивом
    b.title("КОНЕЦ ДАЛЬШЕ МАССИВА")
    lab = b.label(words(text("АБВ")))
    b.call(lab, lab, [one])
    c = Deck("E64A3")                           # 57 ИНФ.СЛ.В ЧУЖ.ЛИС
    c.title("ЧУЖАЯ РАЗМЕТКА")
    c.code.append("         ,*64 , 70000B")
    e = Deck("E64A4")                           # 34 ОШ.В ИНФ.СЛ.ЭКСТ
    e.title("МНОГО ЭЛЕМЕНТОВ")
    lab = e.label([1, 2, 3])
    e.call(lab, f"{lab}+2", [info(2, l=1, d=1, k=128)] * 17 + [one])
    f = Deck("E64A5", "АЦПУ 2^")                # 39 ДАЙ МЕТРЫ АЦПУ
    f.title("КОНЕЦ МЕТРОВ")
    f.many_lines(2000, "МНОГО СТРОК")
    return [a, b, c, e, f]


if __name__ == "__main__":
    out = sys.argv[1]
    open(f"{out}/e64.job", "w", encoding="utf-8").write(main_deck().job())
    for i, d in enumerate(abort_decks(), 1):
        open(f"{out}/e64a{i}.job", "w", encoding="utf-8").write(d.job())
