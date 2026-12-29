#!/usr/bin/env python3
"""Задачи на запросы к архиву, которые исполняет РА: Э63 (функции 03, 05, 12, 14, 15, 26, 30, 31, 33)
и Э50 105, 112, 113, 115, 116, 120, 121, 127, 131 над областью вместо тома - сценарии sim/ra.scr,
ra2.scr, диски - tools/mkarch.py, прогон с ARCH=build/arch.

    sim/radeck.py КАТАЛОГ     ra_*.job

После каждого вызова печатаются сумматор и М16 (код ответа).
ra_main - хозяин областей: все функции и их отказы; ra_own - индивидуальная область, права и пароли на область СЕКРЕТ;
ra_user - чужая задача подтверждает эти пароли и дозаказывает область; ra_hold, ra_wait - две задачи
захватывают одну область; ra_oK - отказы, кончаются авостом.
"""
import sys

from bobdeck import Bob, new
from e64deck import GOST, text, words

sys.path.insert(0, f"{sys.path[0]}/../tools")
from regions import UPP  # noqa: E402

CH = 1 << 11                    # пароль чтения (Э63); в Э50 - 15 р. М15
CH50 = 0o40000
ONLY = 1 << 23                  # Э63 30: монопольно
NOWAIT = 1 << 22                # занято - ответить 10, а не ждать (в описании наоборот)
PER = "СЕКРЕТ/419997"            # пароль чтения 1234 (sim/arch.scr)


def scale(*nus):
    return sum(1 << (47 - n + 0o30) for n in nus)


class Ra(Bob):
    def f(self, fn, nu=0, name=None, bits=0, old=0, new=0, rmr=0, what=""):
        """rmr - число или имя буфера (его адрес)."""
        inf = [fn << 42 | nu << 36 | old << 24 | new << 12 | bits]
        if name == "ИДЕНТ":
            inf.append(0)
        elif name:
            inf[0] |= 0o10
            inf += words(text(*[UPP.index({"A": "А"}.get(c, c)) for c in name], 0o377))
        title = f"Э63 {fn:02o} {f'{nu:o}' if nu else name or ''} {what}".strip()
        if name == "ИДЕНТ":
            lab = self.label(inf)
            self.code += ["         ,XTA , IDENT", f"         ,ATX , {lab}+1"]
            inf = None
        self.title("".join(c if c in GOST else "." for c in title))
        key, = words(text("КЛЮЧАР"))
        self.code += ([f"      14 ,VTM , {rmr}", "         ,ITA , 14"] if isinstance(rmr, str) else [f"         ,XTA , {self.lit(rmr)}"])
        self.code += ["         ,AEX ,", f"         ,XTA , {self.lit(key)}", f"         ,*63 , {lab if inf is None else self.label(inf)}"]
        self.answer()

    def answer(self):
        self.code += ["         ,ATX , RES", "         ,ITA , 14", "         ,ATX , RES+1"]
        self.show("RES", 2)

    def e50(self, fn, acc=0, ident=False, m15=0, what=""):
        """acc - что добавить к идентификатору (ident) или весь сумматор."""
        self.title(f"Э50 {fn:o} {acc:o} М15 {m15:o} {what}")
        self.code.append(f"      13 ,VTM , {m15:o}B")
        self.code.append(f"         ,XTA , {self.lit(acc)}")
        if ident:
            self.code.append("         ,AOX , IDENT")
        self.code.append(f"         ,*50 , {fn:o}B")
        self.answer()

    def ident(self, nu):
        self.e50(0o105, nu << 12)
        self.code += ["         ,XTA , RES", "         ,ATX , IDENT"]

    def order(self, nu, only=0, ident=True):
        self.e50(0o131, nu << 42 | 0o77 << 36 | only << 16, ident)


def main_(d):
    nu = 0o41
    d.f(0o33, nu), d.f(0o33, name="МАЛАЯ/419997"), d.f(0o33, 0o42)
    # сдвиги складываются со знаком
    d.f(0o15, 0o42)
    for sh, neg in (3, 0), (5, 0), (6, 1), (7, 1), (2, 1), (5, 0), (4, 0):
        d.f(0o14, 0o42, bits=neg << 20 | sh << 4, what=f"{'-' if neg else ''}{sh}"), d.f(0o15, 0o42)
    d.f(0o14, name="МАЛАЯ/419997", bits=1 << 4), d.f(0o15, name="МАЛАЯ/419997"), d.f(0o14, nu)
    d.e50(0o113, 0o42 << 12), d.e50(0o112, 0o42 << 12 | 0o11), d.e50(0o113, 0o42 << 12)
    d.e50(0o112, 0o42 << 12)
    # идентификаторы: области, тома, свободного номера
    for n in 0o45, 0o44, 0o42, nu:
        d.ident(n)
    d.f(0o33, name="ИДЕНТ"), d.f(0o15, name="ИДЕНТ")
    # дозаказ
    d.f(0o12, name="СЕКРЕТ/419997", rmr=scale(0o41, 0o45, 0o46)), d.f(0o12, 0o42, rmr=scale(0o50, 0o51), bits=CH)
    d.f(0o12, name="ИДЕНТ", rmr=scale(0o52)), d.f(0o12, 0o42, rmr=scale(0o41, 0o42)), d.f(0o12, 0o42)
    d.f(0o12, name="НЕТУ/419997", rmr=scale(0o47)), d.f(0o12, name="НЕТУ.ТУТ/419997", rmr=scale(0o47))
    d.f(0o12, name="НЕТУ/555555", rmr=scale(0o47))
    d.f(0o05, 0o45, old=0o1234, bits=CH), d.look((0o41, 0o42, 0o45, 0o50, 0o52))
    d.order(0o53), d.order(0o54, 1), d.order(0o53), d.order(0o07)
    d.e50(0o131, 0o55 << 42 | 0o77 << 36 | 1 << 33 | 0o356, what="НЕТ ТАКОЙ")
    d.shift(0o53, 0o777), d.shift(0o54, 0o777), d.shift(0o50, 0o777), d.shift(0o52, 0o777)
    # пароли: установить, сменить, не задать, снять
    d.f(0o03, nu, new=0o1111), d.e50(0o127, 0, True), d.f(0o03, nu, new=0o222, bits=CH), d.e50(0o127, 0, True)
    d.f(0o03, nu, new=0o1234), d.f(0o03, nu, old=0o1111, new=0o1234), d.f(0o03, name="МАЛАЯ/419997", old=0o222, bits=CH)
    d.e50(0o127, 0, True), d.f(0o05, nu), d.f(0o05, nu, old=0o1234), d.f(0o05, name="ИДЕНТ", old=0o1234)
    d.f(0o05, nu, bits=CH)
    d.e50(0o121, 0, True, 0o1234), d.e50(0o121, 0, True, CH50)
    d.e50(0o120, 0o1234 << 36, True, 0o777), d.e50(0o127, 0, True), d.e50(0o120, 0o777 << 36, True, 0)
    d.e50(0o120, 0, True, CH50 | 0o321), d.e50(0o127, 0, True), d.e50(0o120, 0o321 << 36, True, CH50)
    d.e50(0o127, 0, True)
    d.f(0o26, nu, new=0o1111)
    # захват
    d.f(0o31, nu), d.f(0o30, nu), d.f(0o30, nu), d.f(0o30, 0o42), d.f(0o31, nu)
    d.f(0o30, 0o42, bits=ONLY), d.f(0o31, name="ТЕКСТ/419997"), d.f(0o30, name="ТЕКСТ/419997", bits=ONLY | NOWAIT), d.f(0o31, 0o42)
    d.e50(0o115, 0, True), d.e50(0o116, 0, True), d.e50(0o115, 0, True), d.f(0o31, nu)
    # слишком много номеров
    for n in range(0o50, 0o63):
        d.order(n)


def own(d):
    new(d)                      # А0001 - индивидуальная область
    d.f(0o04, name=PER, rmr=2)
    d.f(0o03, name=PER, old=0o1234, new=0o1111, bits=CH), d.f(0o03, name=PER, new=0o2222), d.f(0o05, name=PER, bits=CH)


def user(d):
    d.f(0o12, name=PER, rmr=scale(0o42), bits=CH), d.f(0o12, name=PER, rmr=scale(0o43))
    d.ident(0o42), d.e50(0o127, 0, True)
    d.f(0o05, 0o42, bits=CH), d.f(0o05, 0o42, old=0o1111, bits=CH), d.look((0o42,)), d.f(0o05, name=PER, old=0o2222)
    d.e50(0o121, 0, True, CH50 | 0o1111), d.e50(0o121, 0, True, 0o2222), d.order(0o44, 1), d.order(0o45)
    d.f(0o05, name=PER, old=0o1111, bits=CH), d.look((0o42, 0o43, 0o44, 0o45))
    d.f(0o03, 0o42, new=0o3333), d.f(0o26, 0o42, new=0o3333)
    d.f(0o30, 0o42), d.f(0o31, 0o42)


def hold(d):
    d.ident(0o41)
    d.f(0o30, 0o41, bits=ONLY), d.ex(50, 0o7700, 700), d.f(0o31, 0o41), d.ex(50, 0o7700, 10)
    d.e50(0o115, 0, True), d.ex(50, 0o7700, 80)


def wait(d):
    d.ident(0o41), d.ex(50, 0o7700, 60)
    d.f(0o12, name="А0001/419997", rmr=scale(0o42, 0o43))      # занята первой задачей
    d.f(0o30, 0o41, bits=NOWAIT), d.f(0o30, 0o41, bits=ONLY | NOWAIT), d.f(0o30, 0o41, bits=ONLY), d.f(0o31, 0o41)
    d.ex(50, 0o7700, 40), d.e50(0o115, 0, True), d.e50(0o116, 0, True)


def refuse(*steps):
    return lambda d: [s(d) for s in (lambda d: d.ident(0o41), *steps)]


OWNER, OTHER = "419997", "419998"
JOBS = [
    ("main", OWNER, "41(МАЛАЯ-ЗП)42(ТЕКСТ-ЗП)44(2063)", main_),
    ("own", OWNER, "", own), ("user", OTHER, "", user),
    ("hold", OWNER, "41(МАЛАЯ)42(А0001)", hold), ("wait", OWNER, "41(МАЛАЯ)", wait),
    ("o1", OWNER, "41(МАЛАЯ)", refuse(lambda d: d.e50(0o123, 0, True))),
    ("o2", OWNER, "41(МАЛАЯ)", refuse(lambda d: d.f(0o30, 0o41), lambda d: d.e50(0o115, 0, True))),
    ("o3", OWNER, "41(МАЛАЯ)", refuse(lambda d: d.f(0o30, 0o41), lambda d: d.f(0o31, name="ТЕКСТ/419997"))),
    ("o5", OTHER, "41(СЕКРЕТ/419997)", refuse(lambda d: d.e50(0o121, 0, True, 0o3333))),
    ("o6", OTHER, "41(СЕКРЕТ/419997)", refuse(lambda d: d.e50(0o120, 0, True, 0o3333))),
    ("o7", OTHER, "41(СЕКРЕТ/419997)", refuse(lambda d: d.f(0o05, 0o41, old=0o3333))),
    ("o8", OWNER, "41(МАЛАЯ)", refuse(lambda d: d.f(0o34, 0o41, old=0o5600))),
    ("o4", OWNER, "41(МАЛАЯ)", refuse(lambda d: d.f(0o33, 0o42)))]

if __name__ == "__main__":
    for name, who, volumes, body in JOBS:
        d = Ra("RA" + name.upper(), volumes)
        d.data.append(" IDENT:  ,BSS , 1")
        body(d)
        with open(f"{sys.argv[1]}/ra_{name}.job", "w", encoding="utf-8") as f:
            f.write(d.job().replace("ШИФР 419999", "ШИФР " + who))
