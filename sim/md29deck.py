#!/usr/bin/env python3
"""Обмен с пакетами МД 29 Мбайт - задачи для tools/md29check.py.

    sim/md29deck.py КАТАЛОГ     md29.job и md29oK.job (отказы, кончаются авостом)

Номера: 42 - живой том 2248 (29 Мбайт, только чтение), 43 - пустой 2101 (29 Мбайт),
44 - пустой 2102 (7,25 Мбайт). Печатаются Э50 156 (тип набора данных), начало и конец
прочитанных зон; в записанной зоне - номера, по которым ее писали.
"""
import sys

from bobdeck import Bob, PAGE

LIVE, BIG, SMALL = 0o42, 0o43, 0o44
VOLUMES = "42(2248)43(2101-ЗП)44(2102-ЗП)"
# четные и нечетные, по обе стороны границы пакета 7,25 Мбайт (1743), последняя - 7633
ZONES = [0, 1, 0o100, 0o101, 0o1743, 0o1744, 0o2001, 0o3777, 0o4000, 0o4001, 0o7632, 0o7633]
ZONES7 = [0, 1, 0o100, 0o1743]
# сдвиг, зона: на 29 Мбайт сдвиг считается кусками по 040 зон
SHIFTS = [(1, 0), (5, 3), (0o100, 1), (0o174, 0o20)]
SHIFTS7 = [(1, 0), (5, 3), (0o100, 1)]


def tag(nu, zone, shift=0):
    """Первое слово записанной зоны; последнее - его дополнение."""
    return 0o7777 << 36 | shift << 24 | nu << 12 | zone


class Md(Bob):
    def ends(self):
        """Слова 0, 1, 1022, 1023 листа обмена."""
        for i, a in enumerate((0, 1, 1022, 1023)):
            self.code += [f"      14 ,VTM , {(PAGE << 10) + a}", "      14 ,XTA ,", f"         ,ATX , RES+{i}"]
        self.show("RES", 4)

    def read(self, nu, zone):
        self.title(f"ЧТ {nu:o} {zone:o}")
        self.exchange(nu, zone, 1)
        self.ends()

    def write(self, nu, zone, shift=0):
        w = tag(nu, zone, shift)
        for a, x in ((0, w), (1023, w ^ (1 << 48) - 1)):
            self.code += [f"      14 ,VTM , {(PAGE << 10) + a}", f"         ,XTA , {self.lit(x)}", "      14 ,ATX ,"]
        self.exchange(nu, zone, 0)

    def clear(self):
        self.code += [f"      14 ,VTM , {PAGE << 10}", "         ,XTA ,", "      14 ,ATX ,",
                      f"      14 ,VTM , {(PAGE << 10) + 1023}", "      14 ,ATX ,"]


def main():
    d = Md("MD29", VOLUMES)
    for nu in (LIVE, BIG, SMALL):
        d.step(0o156, 1 << 23 | nu << 12, ext=50)
    for z in ZONES:
        d.read(LIVE, z)
    for nu, zones in ((BIG, ZONES), (SMALL, ZONES7)):
        for z in zones:
            d.write(nu, z)
        d.clear()
        for z in zones:
            d.read(nu, z)
    # сдвиг ставится по очереди Э50 112 и Э62 (сдвиг по набору данных)
    for nu, shifts in ((BIG, SHIFTS), (SMALL, SHIFTS7)):
        for i, (s, z) in enumerate(shifts):
            if i & 1:
                d.shift(nu, s)
            else:
                d.step(0o112, nu << 12 | s, ext=50)
            d.step(0o113, nu << 12, ext=50)
            d.write(nu, z, s)
            d.clear()
            d.read(nu, z)
        d.step(0o112, nu << 12, ext=50)
        d.read(nu, 1)
    return d


# номер, зона, сдвиг, чтение, проходит ли обмен: зоны у конца пакета, запись без права
ERRORS = [(BIG, 0o7634, 0, 1, False), (BIG, 0o33, 0o174, 1, True), (BIG, 0o34, 0o174, 1, False), (BIG, 0, 0o175, 1, False),
          (SMALL, 0o1744, 0, 1, False), (SMALL, 0o3, 0o1741, 1, False), (LIVE, 0, 0, 0, False)]


def errors():
    for nu, zone, shift, rd, _ in ERRORS:
        d = Md("MD29O", VOLUMES)
        if shift:
            d.step(0o112, nu << 12 | shift, ext=50)
        d.title(f"{'ЧТ' if rd else 'ЗП'} {nu:o} {zone:o}")
        d.exchange(nu, zone, rd)
        d.line("ОБМЕН ПРОШЕЛ")
        yield d


if __name__ == "__main__":
    for name, d in [("md29", main()), *((f"md29o{i}", d) for i, d in enumerate(errors(), 1))]:
        open(f"{sys.argv[1]}/{name}.job", "w", encoding="utf-8").write(d.job())
