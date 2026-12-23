#!/usr/bin/env python3
"""Две задачи для проверки функций Э62 над подчиненной задачей (КАНАЛ, ЭКГДР).

    sim/pzdeck.py КАТАЛОГ     пишет pzson.job и pzdad.job

Подчиненная (шифр 419998) гасит свою печать (Э62 44), объявляет главной задачу
419999 (Э53 25, повторяя, пока та не появится; между пробами - пауза Э50 7700) и обращается к ней (Э53 27) - после
этого она остановлена. Главная ждет остановленную подчиненную (Э62 101) и
вызывает для нее функции по списку CALLS; печатаются сумматор, М15, М16 и буфер.
Э62 72 отпускает подчиненную, она подчиняется снова; в конце в ней возбуждается
авост (Э62 77). Сценарий ввода - sim/pz.scr.
"""
import sys

from e64deck import Deck, info
from gdrdeck import B, S

SON, DAD = 0x419998000000, 0x419999000000
N = 12

# (функция, М15, буфер, где в слове буфера 0 адрес второй половины буфера:
#  None - нет, 1 - в 15-1 р., 2 - в 30-16 р.[, сумматор])
CODE = 0o1000                   # слово подчиненной: первое слово ее программы
CALLS = [
    (0o54, B), (0o55, B), (0o65, B), (0o66, B),
    (0o64, B, [0o77777777]), (0o66, B), (0o67, B, [1 << 6]), (0o65, B), (0o65, B),
    (0o67, B, [1 << 6]), (0o67, B, [S | 1 << 6]), (0o65, B), (0o64, B, [0]), (0o66, B),
    (0o64, 0o76000), (0o67, 0o76000),
    (0o63, "FIELD"), (0o65, B), (0o71, 0), (0o71, 0o3777), (0o71, 0), (0o53, 0o1), (0o53, 0),
    *[(0o73, k) for k in (0, 1, 2, 0o20, 0o36, 0o37)],
    (0o74, B), (0o75, B), (0o76, B),
    *[(0o46, k) for k in (0, 0o10001, 0o20000, 0o30001, 0o40000, 0o50000, 0o10077)],
    *[(0o121, k, [0o1234000000000000 >> k]) for k in range(4)],
    *[(0o122, k) for k in range(4)],
    # М34, М35: чтение, запись, снова чтение
    *[(0o47, B, [S | k << 15]) for k in (1, 2, 4, 0, 7)],
    (0o47, B, [1 << 15 | 0o7000]), (0o47, B, [S | 1 << 15]), (0o47, B, [1 << 15]),
    (0o47, B, [2 << 15 | 0o7001]), (0o47, B, [S | 2 << 15]), (0o47, B, [2 << 15]), (0o47, 0o76000),
    # модификаторы 1-7, запись в 5, чтение; неверный номер
    (0o50, B, [S | 7 << 6 | 1]), (0o50, B, [1 << 6 | 5, 0o1234]), (0o50, B, [S | 1 << 6 | 5]),
    (0o50, B, [S | 3 << 6 | 0o16]), (0o50, B, [S | 1 << 6]), (0o50, 0o76000),
    (0o51, B, [S], 1), (0o51, B, [S | 0o76000]), (0o51, 0o76000),
    # слово: из подчиненной числом и командой, чужие адреса
    (0o52, B, [S | 1 << 30 | CODE], 2), (0o52, B, [S | CODE], 2),
    (0o52, B, [S | 1 << 30 | 0o76000], 2), (0o52, B, [S | 0o76000 << 15 | CODE]), (0o52, 0o76000),
    (0o52, B, [1 << 30 | 0o1100], 2), (0o52, B, [S | 1 << 30 | 0o1100], 2),
    (0o111, B, [1 << 30 | 0o1100]), (0o111, B, [0o1100]), (0o111, B, [0o76000]), (0o111, 0o76000),
    (0o113, 0o71717), (0o113, 0), (0o114, 0o71717), (0o114, 0),
    (0o117, 0), (0o117, 1), (0o70, "FIELD"), (0o70, 0o76000),
    (0o126, 0), (0o126, 0o37), (0o126, 0o40001), (0o126, 0o60001), (0o126, 0o40777), (0o126, 0o60777),
    (0o126, 0o1),
    (0o101, B, [], None, 0), (0o101, B, [], None, SON), (0o54, B, [], None, 0x419997000000),
    (0o72, 0o76000), (0o72, B, [0x419997000000]),
]


def son():
    d = Deck("PZSON")
    dad = d.label([DAD])
    d.code += [f"         ,XTA , {d.label([1 << 18])}", "         ,*62 , 44B",
               f" W:      ,XTA , {d.label([2])}", "         ,*50 , 7700B", f"         ,XTA , {dad}", "         ,*53 , 25B", "         ,AOX ,", "         ,U1A , W",
               "         ,*53 , 27B", "         ,UJ  , W"]
    return d.job().replace("ШИФР 419999", "ШИФР 419998")


def dad():
    d = Deck("PZDAD")
    son = d.label([SON])
    lits = {}

    def lit(w):
        if w not in lits:
            lits[w] = d.label([w])
        return lits[w]

    def wait(lab):
        d.code.extend([f" {lab}:     ,XTA , {lit(2)}", "         ,*50 , 7700B", "         ,XTA ,",
                       "         ,*62 , 101B", "         ,AOX ,", f"         ,UZA , {lab}"])
    d.code += ["         ,ITA , 15", "         ,ATX , RES+3"]
    wait("W1")

    def call(fn, m15, words=(), where=None, acc=None):
        shown = m15 if isinstance(m15, str) else format(m15, "o")
        d.title(f"{fn:o} М15 {shown} {' '.join(format(w, 'o') for w in words)}"
                .replace("BUF", "БУФ").replace("FIELD", "ПОЛЕ"))
        d.code.append("      12 ,VJM , FILL")
        for i, w in enumerate(words):
            d.code += [f"         ,XTA , {lit(w)}", f"         ,ATX , BUF+{i}"]
        if where:
            d.code += ["      14 ,VTM , BUF+4", "         ,ITA , 14"]
            if where == 2:
                d.code.append("         ,ASN , 64-15")
            d.code += ["         ,AOX , BUF", "         ,ATX , BUF"]
        d.code.append(f"      13 ,VTM , {'BUF' if m15 == B else 'FLD+9' if m15 == 'FIELD' else m15}")
        if fn == 0o121:             # адрес шкалы - в М17
            d.code.append("      15 ,VTM , BUF")
        d.code += [f"         ,XTA , {son if acc is None else lit(acc)}",
                   f"         ,*62 , {fn:o}B", *(["         ,ATX , RES", "         ,XTA , RES+3", "         ,ATI , 15", "         ,XTA , RES"]
                     if fn == 0o121 else []),
                   # М20 подчиненной случаен (остается от ОС) - не печатать
                   *(["         ,ATX , RES", "         ,XTA ,", "         ,ATX , BUF+10", "         ,XTA , RES"]
                     if fn == 0o51 and where else []),
                   "      12 ,VJM , PRINT"]
    for c in CALLS:
        call(*c)
    wait("W2")                      # после 72 подчиненная подчиняется снова
    call(0o77, B)
    d.code += ["         ,*74 ,",
               # буфер заполняется 05252
               f" FILL:   ,XTA , {lit(0o5252)}", f"      11 ,VTM , {1 - N}",
               f" F1:   11,ATX , BUF+{N - 1}", "      11 ,VLM , F1", "      12 ,UJ  ,",
               " PRINT:  ,ATX , RES", "         ,ITA , 13", "         ,ATX , RES+1",
               "         ,ITA , 14", "         ,ATX , RES+2"]
    d.call("RES", "RES+2", [info(2, l=16, d=20, k=4, last=1)])
    d.call("BUF", f"BUF+{N - 1}", [info(2, l=16, d=20, k=4, last=1)])
    d.code.append("      12 ,UJ  ,")
    d.data += [f" BUF:    ,BSS , {N}", " RES:    ,BSS , 4", " FLD:    ,BSS , 48"]
    return d.job()


if __name__ == "__main__":
    for name, text in (("pzson", son()), ("pzdad", dad())):
        open(f"{sys.argv[1]}/{name}.job", "w", encoding="utf-8").write(text)
