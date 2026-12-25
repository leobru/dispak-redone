#!/usr/bin/env python3
"""Группы задач: Э62 6200-6203 (ГРУППА) и пуск подчиненной Э53 31 (ВХ31).

    sim/grudeck.py КАТАЛОГ     пишет grudad.job, gruson1.job и gruson2.job

Главная (419999) объявляет себя главной групп 1 и 2. Первая подчиненная (419998)
входит в обе (Э62 6203), после каждого входа она остановлена до Э53 31, и кончается.
После этого ее номер в обеих группах ждет подтверждения главной (ставит КЗ).
Вторая (419997) занимает тот же номер, просится в группу 1 и ждет, пока главная
не разрешит (Э62 6202, сразу для двух групп). Печатаются СМ, РМР, шкала событий и М16.
Сценарий ввода - sim/gru.scr: порядок задан временем ввода и паузами Э50 7700.
"""
import sys

from e64deck import Deck, info

E48 = 1 << 47
G1, G2, G3 = (E48 >> g for g in (1, 2, 3))      # группа в шкале групп


class Job:
    def __init__(self, name, cipher):
        self.d, self.cipher, self.lits, self.n = Deck(name), cipher, {}, 0

    def lit(self, w):
        if w not in self.lits:
            self.lits[w] = self.d.label([w])
        return self.lits[w]

    def call(self, ext, fn, acc, title=None, son=False):
        """son - добавить к СМ номер подчиненной (его нашел wait)."""
        self.d.title(title or f"{ext:o} {fn:o} СМ {acc:o}{' + ПОДЧ' if son else ''}")
        self.d.code += [f"         ,XTA , {self.lit(acc)}", *(["         ,AOX , SON"] if son else []),
                        f"         ,*{ext:o} , {fn:o}B", "      12 ,VJM , PRINT"]

    def pause(self, times):
        self.n += 1
        self.d.code += [f"      11 ,VTM , {1 - times}", f" P{self.n}:     ,XTA , {self.lit(2)}",
                        "         ,*50 , 7700B", f"      11 ,VLM , P{self.n}"]

    def wait(self, group, member):
        """Ждать, пока в группе появится (исчезнет) подчиненная."""
        self.n += 1
        self.d.code += [f" P{self.n}:     ,XTA , {self.lit(2)}", "         ,*50 , 7700B",
                        f"         ,XTA , {self.lit(group)}", "         ,*62 , 6201B",
                        "         ,AOX ,", f"         ,{'UZA' if member else 'U1A'} , P{self.n}",
                        *(["         ,ANX ,", "         ,ATX , SON"] if member else [])]

    def job(self):
        d = self.d
        d.code += ["         ,*74 ,",
                   " PRINT:  ,ATX , RES", "         ,YTA , 64", "         ,ATX , RES+1",
                   "         ,ITA , 14", "         ,ATX , RES+3",
                   "         ,*53 , 16B", "         ,ATX , RES+2"]
        d.call("RES", "RES+3", [info(2, l=16, d=20, k=4, last=1)])
        d.code.append("      12 ,UJ  ,")
        d.data += [" RES:    ,BSS , 4", " SON:    ,BSS , 1"]
        return d.job().replace("ШИФР 419999", f"ШИФР {self.cipher}")


def dad():
    j = Job("GRUDAD", 419999)
    for acc in (0o1, 0o3101, 0o501, 0o501, 0o602):      # событие 0, 31, 5; занято; 6
        j.call(0o62, 0o6200, acc)
    for g in (1, 2, 3):
        j.call(0o62, 0o6201, g)
    for acc in (0, 0o60, G1 | 0o77):
        j.call(0o62, 0o6202, acc)
    for acc in (1, E48 | 3):                            # в свою группу; нет главной
        j.call(0o62, 0o6203, acc)
    for g in (1, 2):                                    # первая входит в 1, потом в 2
        j.wait(g, True)
        j.call(0o62, 0o6201, g)
        j.call(0o62, 0o6202, G3, son=True)
        j.call(0o53, 0o31, G3 if g == 1 else 0, son=True)
        j.call(0o62, 0o6201, g)
        if g == 1:
            j.call(0o53, 0o31, G1, son=True)
            j.call(0o62, 0o6201, g)
    j.wait(1, False)
    j.call(0o62, 0o6201, 1, "6201 ГРУППА 1 ПОСЛЕ КОНЦА")
    j.call(0o62, 0o6201, 2, "6201 ГРУППА 2 ПОСЛЕ КОНЦА")
    j.pause(600)                                        # вторая вошла и ждет
    j.call(0o62, 0o6202, G1 | G2, son=True)
    j.call(0o62, 0o6201, 1)
    j.call(0o62, 0o6201, 2)
    j.call(0o62, 0o6202, G1 | G2, son=True)
    j.call(0o62, 0o6201, 2)
    j.call(0o53, 0o31, 0, son=True)
    j.wait(1, False)
    j.call(0o62, 0o6201, 1, "6201 В КОНЦЕ")
    return j.job()


def son1():
    j = Job("GRUSON1", 419998)
    j.pause(3)
    j.call(0o62, 0o6202, G1 | 1)                        # не главная
    j.call(0o62, 0o6200, 0o501)                         # главная уже есть
    j.call(0o62, 0o6203, 1)
    j.call(0o62, 0o6203, 2)
    return j.job()


def son2():
    j = Job("GRUSON2", 419997)
    j.call(0o62, 0o6203, E48 | 1)                       # ждать не хочет
    j.call(0o62, 0o6203, 1)
    return j.job()


if __name__ == "__main__":
    for name, text in (("grudad", dad()), ("gruson1", son1()), ("gruson2", son2())):
        open(f"{sys.argv[1]}/{name}.job", "w", encoding="utf-8").write(text)
