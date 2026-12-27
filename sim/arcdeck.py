#!/usr/bin/env python3
"""Задачи, создающие и уничтожающие много каталогов архива (области длины 0)
с именами А0000, А0001 ... - прогоняет tools/archfill.py.

    sim/arcdeck.py КАТАЛОГ [ЧИСЛО]     arcnew.job, arcdel1.job, arcdel2.job ...

arcnew  - Э63 (функция 01, создать) подряд по номерам;
arcdelK - Э63 (функция 02, уничтожить) вперемешку: номера дает датчик
          p = 21p + c (mod 10000), пары цифр еще переставлены случайно; порядок
          проходит все 10000 номеров по одному разу, у каждого K он свой.
С меньшим ЧИСЛОм номера берутся вперемешку уже при создании - те же, что потом
уничтожает arcdelK с тем же K (arcnewK).
Печать: число отказов, код первого отказа, имя, сколько вызовов оставалось.
"""
import random
import sys

from e64deck import info, words, text
from evdeck import Ev


def tables(seed):
    """Слова A[100] и B[100]: пара цифр << 32 | перенос << 15 | следующий номер."""
    if seed == 0:               # p + 1
        na, nb = list(range(100)), [(b + 1) % 100 for b in range(100)]
        k, da, db = [int(b == 99) for b in range(100)], list(range(100)), list(range(100))
    else:
        r = random.Random(seed)
        c = r.randrange(5000) * 2 + 1
        c += 2 * (c % 5 == 0)   # взаимно просто с 10000
        na = [(21 * a + c // 100) % 100 for a in range(100)]
        nb = [(21 * b + c % 100) % 100 for b in range(100)]
        k = [(21 * b + c % 100) // 100 for b in range(100)]
        da, db = r.sample(range(100), 100), r.sample(range(100), 100)

    def word(d, k, n):
        return (d // 10 << 8 | d % 10) << 32 | k << 15 | n
    return ([word(da[i], 0, na[i]) for i in range(100)],
            [word(db[i], k[i], nb[i]) for i in range(100)])


def order(seed):
    """Те же имена, что у задачи (для проверки датчика)."""
    ta, tb = tables(seed)
    a = b = 0
    while True:
        da, db = ta[a] >> 32, tb[b] >> 32
        yield (da >> 8) * 1000 + (da & 15) * 100 + (db >> 8) * 10 + (db & 15)
        a = (ta[a] & 0o77777) + (tb[b] >> 15 & 31)
        a -= 100 * (a >= 100)
        b = tb[b] & 0o77777


def deck(name, func, seed, n):
    d = Ev(name.upper())
    d.passport = "ВРЕМ 5959^"
    ta, tb = (d.label(t) for t in tables(seed))
    key, = words(text("КЛЮЧАР"))
    first, = words(text("А") + [0, 0, 0, 0] + text("/"))
    owner, = words(text("419997"))
    zero = d.lit(0)
    inf = d.label([func << 42 | 0o10, 0, owner, 0o377 << 40])
    res = d.label([0, 0, 0, 0])
    d.code += [f"       3 ,VTM , {1 - n}", "       1 ,VTM , 0", "       2 ,VTM , 0", "       4 ,VTM , 0",
               f" LOOP:  1,XTA , {ta}", "         ,ASN , 64+8", f"         ,ATX , {inf}+1",
               f"       2 ,XTA , {tb}", "         ,ASN , 64+24", f"         ,AOX , {inf}+1",
               f"         ,AOX , {d.lit(first)}", f"         ,ATX , {inf}+1",
               f"         ,XTA , {zero}", "         ,ASN , 64", f"         ,XTA , {d.lit(key)}",
               f"         ,*63 , {inf}", "      14 ,V1M , ERR",
               f" NEXT:  2,XTA , {tb}", "         ,ASN , 64+15", "         ,ATI , 5",
               f"       1 ,WTC , {ta}", "       1 ,VTM ,", "       5 ,MTJ , 6",
               "       1 ,J+M , 6", "       6 ,UTM , -100", "         ,ITA , 6",
               f"         ,AAX , {d.lit(0o40000)}", "         ,U1A , LESS",
               "       6 ,MTJ , 1", "         ,UJ , NEXTB",
               " LESS:  5,MTJ , 6", "       1 ,J+M , 6", "       6 ,MTJ , 1",
               f" NEXTB: 2,WTC , {tb}", "       2 ,VTM ,", "       3 ,VLM , LOOP",
               "         ,UJ , FIN",
               " ERR:   4,V1M , MORE", "         ,ITA , 14", f"         ,ATX , {res}+1",
               f"         ,XTA , {inf}+1", f"         ,ATX , {res}+2",
               "         ,ITA , 3", f"         ,ATX , {res}+3",
               " MORE:  4,UTM , 1", "         ,UJ , NEXT",
               " FIN:    ,ITA , 4", f"         ,ATX , {res}"]
    d.title("ОТКАЗЫ")
    d.show(res, 4)
    return d.job().replace("ШИФР 419999", "ШИФР 419997")


if __name__ == "__main__":
    out, n = sys.argv[1], int(sys.argv[2]) if len(sys.argv) > 2 else 10000
    for seed in range(1, 5):
        g = order(seed)
        assert n < 10000 or sorted(next(g) for _ in range(10000)) == list(range(10000))
        for name, func in (("arcnew", 1), ("arcdel", 2)):
            with open(f"{out}/{name}{seed}.job", "w", encoding="utf-8") as f:
                f.write(deck(name, func, 0 if func == 1 and n == 10000 else seed, n))
