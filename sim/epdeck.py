#!/usr/bin/env python3
"""Задачи для проверки Э50 7710 - запуска задачи с раздела ТЕЛЕ (ПУСКАЧ, ВЭКСТР).

    sim/epdeck.py КАТАЛОГ     пишет epson.job, epson2.job и epdad.job

Подчиненные (шифры 419998 и 419997) с разделом ТЕЛЕ стоят на буфере ввода.
Главная (419999) вызывает Э50 7710 по списку CALLS: ключ 77777777 в 48-25 р.,
адрес пяти слов (ШИФР ..., 377; слово 5 - шифр главной или 0) в 15-1 р.; ответы
печатаются. Запущенная задача ждет (Э50 7700 - пауза), печатает строку и
кончается. Сценарий ввода - sim/ep.scr. Ключ ВСЕЕД в слове 5 (группа 40) не
проверяется: он меняет саму ОС.
"""
import sys

from e64deck import Deck, info, text, words

SON, SON2, DAD = 0x419998000000, 0x419997000000, 0x419999000000
KEY = 0o77777777 << 24
# (что, ключ, текст, слово 5)
CALLS = [
    ("НЕТ КЛЮЧА", 0, "ШИФР 419998", 0),
    ("ЧУЖОЙ ЛИСТ", KEY, None, 0),
    ("НЕ ШИФР", KEY, "КАЛАХ 419998", DAD),
    ("НЕТ ГЛАВНОЙ", KEY, "ШИФР 419998", 0x419990000000),
    ("КОРОТКИЙ ШИФР", KEY, "ШИФР 41", 0),
    ("НЕ ЦИФРА", KEY, "ШИФР АБВ", 0),
    ("НЕТ ЗАДАЧИ", KEY, "ШИФР 419990", 0),
    ("НЕТ ЗАДАЧИ, С ГЛАВНОЙ", KEY, "ШИФР 419990", DAD),
    ("ПОДЧИНИТЬ", KEY, "ШИФР 419998", DAD),
    ("ЕЩЕ РАЗ", KEY, "ШИФР 419998", DAD),
    ("ЗАПУСТИТЬ", KEY, "ШИФР 419997", 0),
    ("ЕЩЕ РАЗ БЕЗ ГЛАВНОЙ", KEY, "ШИФР 419997", 0),
]


def son(name, cipher):
    d = Deck(name, "ТЕЛЕ^")
    d.code += [f"         ,XTA , {d.label([5])}", "         ,*50 , 7700B"]
    d.line("РАБОТАЕТ")
    return d.job().replace("ШИФР 419999", f"ШИФР {cipher}")


def dad():
    d = Deck("EPDAD")
    for what, key, cmd, main in CALLS:
        d.title(what)
        if cmd is None:
            arg = d.label([key | 0o76000])
        else:
            ws = words(text(cmd, 0o377), 0o377)
            ws += [0] * (4 - len(ws)) + [main]
            lab = d.label(ws)
            d.data.append(f" A{d.n:03d}:   ,LOG , {key:016o}")
            arg = f"A{d.n:03d}"
            d.code += [f"      14 ,VTM , {lab}", "         ,ITA , 14", f"         ,AOX , {arg}"]
        if cmd is None:
            d.code.append(f"         ,XTA , {arg}")
        d.code += ["         ,*50 , 7710B", "         ,ATX , RES", "         ,ITA , 14", "         ,ATX , RES+1"]
        d.call("RES", "RES", [info(2, l=16, d=20, k=1, last=1)])
    d.data.append(" RES:    ,BSS , 2")
    d.code += [f"         ,XTA , {d.label([10])}", "         ,*50 , 7700B"]
    return d.job()


if __name__ == "__main__":
    for name, job in (("epson", son("EPSON", 419998)), ("epson2", son("EPSON2", 419997)), ("epdad", dad())):
        open(f"{sys.argv[1]}/{name}.job", "w", encoding="utf-8").write(job)
