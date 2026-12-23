#!/usr/bin/env python3
"""Задачи для проверки конца задачи (КЗ, КЗ1) - сценарий sim/kz.scr.

    sim/kzdeck.py КАТАЛОГ     kzres.job, kzwait.job, kzink.job, kzrep.job

kzres  - занимает все, что КЗ1 отдает: том, рабочий диск (С), барабан,
         листы в ОЗУ и на трактах; потом пауза и обычный конец;
kzwait - ЖДЕМ kzres: кончается после нее;
kzink  - ИНКОГНИТО, пауза, конец по авосту; пока она стоит, сценарий меняет ей шифр:
         для 4199 КЗ1 статистику не пишет, а другие шифры не зарегистрированы;
kzrep  - ПОВТОР, конец по авосту (до ПОВТ в КЗ не доходит).
"""
import sys

from evdeck import Ev


def job(name, cipher, passport, body):
    d = Ev(name)
    d.passport = passport
    body(d)
    d.data.append(" RES:    ,BSS , 1")
    return d.job().replace("ШИФР 419999", f"ШИФР {cipher}")


def title(d, text):
    # После Э64 (печать) сумматор случайный: там то, что ОС сохранила последним
    d.title(text)
    d.code.append("         ,XTA ,")


def pause(d, n):
    d.code += [f"         ,XTA , {d.lit(n)}", "         ,*50 , 7700B"]


def res(d):
    pages = range(0o14, 0o24)
    for p in pages:
        d.code += [f"      14 ,VTM , {p << 10:o}B", f"         ,XTA , {d.lit(p)}", "      14 ,ATX , 5"]
    # запись листов на барабан и на рабочий диск, чтение тома
    for word in [*[p << 30 | 0o21 << 12 | p for p in pages], *[p << 30 | 0o41 << 12 | p for p in pages],
                 1 << 39 | 0o14 << 30 | 0o40 << 12 | 1]:
        d.code.append(f"         ,*70 , {d.lit(word)}")
    title(d, "РЕСУРСЫ ЗАНЯТЫ")
    pause(d, 900)
    title(d, "КОНЕЦ")


def wait(d):
    title(d, "ДОЖДАЛАСЬ")


def ink(d):
    pause(d, 600)
    crash(d)


def crash(d):
    title(d, "АВОСТ")
    d.code.append("         ,*53 , 53B")


JOBS = {
    "kzres": ("419997", "ЛЕНТ 40(2063-ЗП)41(2С)^\nТРА 90^", res),
    "kzwait": ("419996", "ЖДЕМ 419997^", wait),
    "kzink": ("419995", "ИНК^", ink),
    "kzrep": ("419994", "ПОВ^", crash),
}

if __name__ == "__main__":
    for name, (cipher, passport, body) in JOBS.items():
        open(f"{sys.argv[1]}/{name}.job", "w", encoding="utf-8").write(job(name.upper(), cipher, passport, body))
