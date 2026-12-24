#!/usr/bin/env python3
"""Задачи для проверки перехвата вывода при конце задачи (ПЕРЕХ) с живым архивом
(диски - tools/mkarch.py, прогон с ARCH=build/arch) - сценарии sim/per*.scr.

    sim/perdeck.py КАТАЛОГ     perstat.job и per_*.job

perstat - разметка файлов ARFA.ПЕРЕХВАТ (статистика), ТЕКСТ и МАЛАЯ: слово 0
          зоны 0 - 1, файл пуст; ее пускает sim/arch.scr;
per_*   - перехват: JOBS - имя, раздел паспорта, тело. Области ТЕКСТ, ПЕЧАТЬ,
          МАЛАЯ (одна зона), СЕКРЕТ (с паролем) заводит sim/arch.scr.
"""
import os
import re
import sys

from e64deck import main_deck
from evdeck import Ev

STAR = 0o0620741703607417       # "*     ": сообщение оператору не выдавать


def stat(d):
    zero = d.label([1, 0])
    d.code += ["      14 ,VTM , 30000B", f"         ,XTA , {zero}", "      14 ,ATX ,",
               *[f"         ,*70 , {d.lit(0o14 << 30 | nu << 12)}" for nu in (0o41, 0o42, 0o43)]]
    d.title("ФАЙЛЫ РАЗМЕЧЕНЫ")


def short(d):
    d.title("ПЕЧАТЬ В ОБЛАСТЬ")


def long(d):
    d.many_lines(300, "ТРИСТА СТРОК")


def crash(d):
    d.title("АВОСТ")
    d.code.append("         ,*53 , 53B")


def printer(d, part):
    """Половина колоды e64deck (целая длиннее того, что вводится без искажений)."""
    m = main_deck()
    half = next(i for i in range(len(m.code) // 2, len(m.code)) if "VTM" not in "".join(m.code[i - 12:i]))
    d.code = m.code[:half] if part == 1 else m.code[half:]
    groups, name = {}, None
    for ln in m.data:
        lab = re.match(r" (\w+):", ln)
        name = lab[1] if lab else name
        groups.setdefault(name, []).append(ln)
    need, todo = set(), "\n".join(d.code)
    while todo:
        new = {g for g in groups if g not in need and re.search(rf"\b{g}\b", todo)}
        need |= new
        todo = "\n".join(ln for g in new for ln in groups[g])
    d.data = [ln for g in groups if g in need for ln in groups[g]]


def print1(d):
    printer(d, 1)


def print2(d):
    printer(d, 2)


def dimon(d):
    d.title("ДО ПЕРЕХВАТА")
    blk = d.label([0, 0o1022404112607417, 0o1502005112607417, STAR])
    d.code += [f"       7 ,VTM , {blk}", "         ,*63 , 7"]
    d.title("ПОСЛЕ ЗАКАЗА")
    d.code += [f"         ,XTA , {d.lit(40)}", "         ,*50 , 7700B"]


def write(name, passport, body):
    d = Ev(name.upper())
    d.passport = passport
    body(d)
    with open(f"{sys.argv[1]}/{name}.job", "w", encoding="utf-8") as f:
        f.write(d.job().replace("ШИФР 419999", "ШИФР 419997"))


JOBS = [
    ("baca", "БАЦ А^", short), ("bac", "БАЦ^", short),
    ("pa", "ЛЕНТ 41(ПЕЧАТЬ-БАЦ А)^", crash), ("pt", "ЛЕНТ 41(ТЕКСТ-БАЦ)^", short),
    ("t1", "ЛЕНТ 41(ТЕКСТ-БАЦ)^", print1), ("t2", "БАЦ^", print2), ("a2", "БАЦ А^", print2),
    ("small", "ЛЕНТ 41(МАЛАЯ-БАЦ)^", long), ("smalla", "ЛЕНТ 41(МАЛАЯ-БАЦ А)^", long),
    ("secret", "ЛЕНТ 41(СЕКРЕТ-БАЦ)^", short),
    ("gp", "ЛЕНТ 41(ПЕЧАТЬ-БГП)^", short), ("pl", "ЛЕНТ 41(ПЕЧАТЬ-БПЛ)^", short),
    ("pi", "ЛЕНТ 41(ПЕЧАТЬ-БПИ)^", short), ("raw", "ЛЕНТ 41(ПЕЧАТЬ-БАЦ)^", short), ("dimon", "", dimon)]


if __name__ == "__main__":
    write("perstat", "ЛЕНТ 41(ARFA.ПЕРЕХВАТ/999999-ЗП)42(ТЕКСТ-ЗП)43(МАЛАЯ-ЗП)^", stat)
    for name, passport, body in JOBS:
        write("per_" + name, passport, body)
    # Диалоговая - колода sim/teledeck.py с перехватом
    top = os.path.dirname(os.path.abspath(__file__))
    with open(f"{top}/tele.job", encoding="utf-8") as f:
        text = f.read()
    with open(f"{sys.argv[1]}/per_tele.job", "w", encoding="utf-8") as f:
        f.write(text.replace("ШИФР 419999", "ШИФР 419997").replace("ТЕЛЕ^", "БАЦ А^\nТЕЛЕ^", 1))
