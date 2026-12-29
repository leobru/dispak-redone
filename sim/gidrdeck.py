#!/usr/bin/env python3
"""Задачи на запросы, которые исполняет ГИДРА: Э63 (функции 04, 06, 07, 13, 63) - сценарии
sim/gid*.scr, диски - tools/mkarch.py, прогон с ARCH=build/arch.

    sim/gidrdeck.py КАТАЛОГ     gid_*.job

gid_own - хозяин: список допущенных до отказа, замена и удаление, общие права, сведения, имена;
gid_user - то же глазами другого шифра; gid_adm - администратор архива: сведения без сокращений,
внести первичный том и убрать, отказы; gid_sec - внести вторичный том, gid_unt - убрать его;
gid_hold - захватить область и держать;
gid_back - вернуть вытолкнутую область;
gid_oK - отказы, кончаются авостом.
"""
import sys

from e64deck import text, words
from radeck import CH, ONLY, OTHER, OWNER, PER, Ra, scale

ADMIN = "419900"
TOP = 0xEEEEEE                  # шифр "......"
D, N = 1 << 17, 1 << 18         # вид тома: первичный, вторичный
A = "МАЛАЯ/419997"


class Gid(Ra):
    def __init__(self, name, volumes):
        super().__init__(name, volumes)
        self.data += [" IDENT:  ,BSS , 1", " BUF:    ,BSS , 16"]

    def buf(self, fn, n, *a, **kw):
        """Функция с буфером; печатается и он (перед вызовом - нули)."""
        self.code.append("         ,XTA ,")
        self.code += [f"         ,ATX , BUF+{i}" for i in range(n)]
        self.f(fn, *a, rmr="BUF", **kw)
        self.show("BUF", n)

    def access(self, who, rights, nu=0o41, **kw):
        self.f(4, nu, rmr=who << 24 | rights, what=f"{who:06X} {rights}".replace("E", "."), **kw)

    def lists(self, nu=0o41, **kw):
        self.buf(6, 4, nu, **kw)

    def admin(self):
        self.title("Э63 16")
        key, code = words(text("КЛЮЧАР"))[0], words(text("ВЕНЕРА"))[0]
        self.code += [f"         ,XTA , {self.lit(TOP << 24)}", "         ,AEX ,", f"         ,XTA , {self.lit(key)}",
                      f"         ,*63 , {self.label([0o16 << 42, code])}"]
        self.answer()

    def volume(self, fn, vol, kind=0, size=0):
        self.f(fn, bits=size << 24 | kind | vol, what=f"{vol:X} {size:o}".replace("A", "А"))


def own(d):
    d.lists()
    SIX = 0x419998, 0x419996, 0x41EEEE, 0x555555, 0x123456, 0x654321
    for n, who in enumerate(SIX):
        d.access(who, 1 + n % 2)
    d.lists(), d.access(0x777777, 1), d.access(0x777777, 0)             # места нет
    d.access(SIX[0], 2), d.access(SIX[3], 0), d.lists()                 # левая и правая половины
    d.access(0x777777, 3), d.access(SIX[1], 0), d.access(SIX[4], 0), d.lists()
    d.access(0x888888, 1), d.access(0x999999, 2), d.lists()
    d.access(0, 1), d.lists(), d.access(0, 0), d.lists(), d.access(0, 3)
    d.f(4, name="НЕТУ/419997", rmr=1), d.f(4, name=PER, rmr=1 << 24 | 1)
    d.buf(6, 4, name=A), d.buf(6, 4, name=PER, old=0o1234), d.buf(6, 4, name=PER)
    d.f(7, 0o41), d.f(7, name=PER), d.buf(7, 14, 0o41), d.buf(7, 14, name=PER)
    for n in 0o41, 0o42:
        d.f(0o13, n), d.buf(0o13, 5, n)
    d.buf(0o13, 5, name="ARFA.ПЕРЕХВАТ/999999"), d.ident(0o42), d.buf(0o13, 5, name="ИДЕНТ")
    d.f(3, 0o42, new=0o1111), d.f(7, 0o42), d.buf(7, 14, 0o42)
    d.access(0x419998, 1, 0o42), d.access(0x419998, 1, 0o42, old=0o1111), d.f(3, 0o42, old=0o1111)
    d.access(0x419998, 1, 0o42, old=0o1111)


def user(d):
    d.lists(), d.access(OTHER_, 2)
    d.buf(7, 14, 0o41), d.buf(7, 14, name=PER), d.buf(0o13, 5, 0o41), d.buf(0o13, 5, name="ТЕКСТ/419997")
    d.f(7, name="НЕТУ/419997"), d.ident(0o41), d.buf(0o13, 5, name="ИДЕНТ")


def adm(d):
    d.buf(7, 14, name=A), d.admin(), d.buf(7, 14, name=A), d.buf(7, 14, name=PER), d.buf(0o13, 5, name=PER)
    d.volume(0o63, 0x2063), d.volume(0o61, 0x2063, D, 0o1000), d.volume(0o61, 0x2063, D, 0o1000)
    d.volume(0o61, 0x2064, D, 0o500), d.volume(0o61, 0x2065, D, 0o100), d.volume(0o63, 0x2064), d.volume(0o63, 0x2064)
    d.volume(0o63, 0x2063), d.volume(0o63, 0x2065), d.volume(0o63, 0x20A5)


def hold(d):
    """Держит захваченную область, пока архив падает и поднимается."""
    d.look((0o41, 0o42)), d.f(0o30, 0o41, bits=ONLY), d.ex(50, 0o7700, 300), d.look((0o41, 0o42)), d.f(0o31, 0o41), d.f(7, 0o41)


def back(d):
    """Область СЕКРЕТ вытолкнута: дозаказ просит вернуть ее, через время она на месте."""
    d.f(7, name=PER), d.f(0o12, name=PER, rmr=scale(0o41), bits=CH), d.f(0o05, name=PER, old=0o1234, bits=CH)
    for _ in range(3):
        d.ex(50, 0o7700, 150), d.f(0o12, name=PER, rmr=scale(0o41))
    d.f(0o05, 0o41, old=0o1234, bits=CH), d.look((0o41,))


def step(*a, **kw):
    return lambda d: (d.admin(), d.volume(*a, **kw))


OTHER_ = int(OTHER, 16)
JOBS = [
    ("own", OWNER, "41(МАЛАЯ-ЗП)42(ТЕКСТ-ЗП)", own), ("user", OTHER, f"41({A})", user), ("adm", ADMIN, "", adm),
    ("sec", ADMIN, "", step(0o61, 0x2055, N, 0o1000)), ("unt", ADMIN, "", step(0o63, 0x2055)),
    ("hold", OWNER, "41(МАЛАЯ-ЗП)42(ТЕКСТ)", hold),
    ("back", OWNER, "44(2063)", back),
    ("o1", ADMIN, "", step(0o63, 0x2054)), ("o2", ADMIN, "", step(0o63, 0)),
    ("o3", OWNER, "41(МАЛАЯ)", lambda d: d.volume(0o63, 0x2063)),
    ("o4", OWNER, "41(МАЛАЯ)", lambda d: d.f(6, 0o41, rmr=0o70000)),
    ("o5", OWNER, "41(МАЛАЯ)", lambda d: d.f(0o13, 0o41, rmr=0o70000)),
    ("o6", OWNER, "", lambda d: d.f(4, name=PER, rmr=1, old=0o1))]

if __name__ == "__main__":
    for name, who, volumes, body in JOBS:
        d = Gid("GID" + name.upper(), volumes)
        body(d)
        with open(f"{sys.argv[1]}/gid_{name}.job", "w", encoding="utf-8") as f:
            f.write(d.job().replace("ШИФР 419999", "ШИФР " + who))
