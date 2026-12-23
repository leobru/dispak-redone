#!/usr/bin/env python3
"""Сообщения концентратора, которых SIMH не посылает, - разбор их ТЕРМАСом.

    sim/tmgumsg.py ОБРАЗ КАТАЛОГ_TAB КАТАЛОГ_ПРОГОНА > протокол

Терминал за ТМГУ (sim/prik.sh, TTY=tmgu). Каждый набранный знак приводит ТЕРМАС
на АНСООБ; там останов, в БУФВВ кладется сообщение (или меняется адрес команды),
и дальше ТЕРМАС идет сам. В протоколе - байты, выданные концентратору, и таблицы
после каждого сообщения; адресов в нем нет, поэтому протоколы разных сборок
сравнимы: tools/tmgucheck.sh.
"""
import os
import re
import subprocess
import sys

image, tabs, run = map(os.path.abspath, sys.argv[1:4])
sim = os.path.dirname(os.path.abspath(__file__))
sym = {}
for name in ("disp70", "mott", "kit", "termas"):        # свои метки ТЕРМАСа - последние
    for line in open(f"{tabs}/{name}.tab", encoding="utf-8", errors="replace"):
        f = line.split()
        if len(f) >= 3 and re.fullmatch("[0-7]{5}", f[0]) and f[0] != "00000":
            sym[f[2]] = int(f[0], 8)

STATE = [("ТНФ", 1), ("ТНФ+30", 1), ("СЧКРТ", 1), ("СЧКРТ+30", 1), ("ШККРТ", 1), ("ШКЗАВ", 1), ("СТАТ1", 4), ("ППКВВ", 1),
         ("ППКВЫВ", 1), ("ПЗСЛБ", 1), ("БСЛУЖ", 4), ("СБВВ", 1), ("СБВЫВ", 1), ("СЛОN", 1),
         ("ШКАС", 1), ("ТСЛ", 1), ("ТСЛ+30", 1), ("ШКВЫД", 1), ("ШЗПРИМ", 1), ("ТАС+13", 2), ("МВВ", 1)]
# Второму терминалу (физ. 14) достается логический номер 31.
# (название, байты сообщения или метка перехода)
CASES = [("подключение нового, кредит 5", (0, 0o41, 0o14, 0, 5, 0)),
         ("подключение прежнего", (0, 0o41, 0o13, 0, 3, 0)),
         ("подключение, байты кредита", (0, 0o41, 0o14, 1, 2, 3)),
         ("выдача окончена, нет терминала", (0, 0o47, 9, 0, 1, 0)),
         ("выдача окончена, лишняя", (0, 0o47, 1, 0, 1, 0)),
         ("продолжение, кредит 7", (0, 0o50, 1, 0, 7, 0)),
         ("продолжение, кредит в старшем", (0, 0o50, 0o31, 1, 0, 2)),
         ("отключение чужого узла", (1, 0o43, 0o14, 0o31, 0, 0)),
         ("отключение неизвестного", (0, 0o43, 0o15, 5, 0, 0)),
         ("отключение второго", (0, 0o43, 0o14, 0o31, 0, 0)),
         ("отключение второго еще раз", (0, 0o43, 0o14, 0o31, 0, 0)),
         *[(f"терминальный {op:03o}", (0, op, 1, 1, 0, 0))
           for op in (0o40, 0o42, 0o44, 0o45, 0o46, *range(0o51, 0o60))],
         *[(f"служебный {op:03o}", (0, op, 1, 2, 3, 4)) for op in range(5)],
         *[(f"файловый {op:03o}", (0, op, 1, 2, 3, 4)) for op in (0o100, 0o102)],
         *[(f"информационный {op:03o}", (0, op, 1, 2, 3, 4)) for op in range(0o140, 0o151)],
         ("отключение первого", (0, 0o43, 0o13, 1, 0, 0)),
         ("подключение после отключения", (0, 0o41, 0o13, 0, 0, 0))]
# После них концентратор на набранное не отвечает: каждый - в своем сеансе.
LAST = [("ошибка ввода", "ВВОШ"), ("ошибка вывода", "ВЫВОШ"),
        ("нулевой байт, новое подключение", "АВРВВ"),
        ("нет ответа, подключение по таймеру", None)]



def session(cases, run):
    """Сценарий сеанса; возвращает запущенный прогон."""
    ex = [f"break {sym['АНСООБ']:o}"]
    for name, msg in cases:
        ex += [f"echo #### {name}", 'send "1"', "step 6000000"]
        if msg is None:                          # выдача стоит на середине кадра
            ex += [f"d {sym['ВРЕВЫВ']:o} 11", f"d {sym['АПГВЫВ']:o} {sym['ПЕРКБ']:o}"]
        elif isinstance(msg, str):
            ex.append(f"d pc {sym[msg]:o}")
        else:
            for i, w in enumerate((0o201, 6, sum(b << (40 - 8 * k) for k, b in enumerate(msg)))):
                ex.append(f"d {sym['БУФВВ'] + i:o} {w:o}")
        ex += [f"nobreak {sym['АНСООБ']:o}", f"step {6000000 if msg else 40000000}",
               f"break {sym['АНСООБ']:o}", "echo ТАБЛИЦЫ"]
        for cell, n in STATE:
            base, _, off = cell.partition("+")
            a = sym[base] + int(off or "0", 8)
            for k in range(n):                   # одна ячейка - одна строка
                ex += [f"echo .{cell}/{k}", f"e {a + k:o}"]
    open(run + ".in.scr", "w").write("СМЕ 1\nДАТ 1912\nВРЕ 1200\n")
    open(run + ".in.ex", "w").write("\n".join(ex) + "\n")
    return subprocess.Popen(["sh", f"{sim}/prik.sh", run + ".in.scr"], stdout=sys.stderr,
                            env={**os.environ, "IMAGE": image, "TTY": "tmgu", "TRACE": "1",
                                 "RUNDIR": run, "EXTRA": run + ".in.ex", "TIMEOUT": "100"})


def report(run):
    cell, sent = None, None
    for line in open(run + "/sim.out", encoding="utf-8", errors="replace"):
        line = line.strip()
        if line.startswith("####") and line[5:] in names:
            print(line); sent = []
        elif sent is None:
            continue
        elif line == "ТАБЛИЦЫ":
            print("выдано:", *sent)
        elif re.search(r">>> TMGU: [0-7]{3}$", line):
            sent.append(line[-3:])
        elif line.startswith("."):
            cell = line[1:]
        elif cell and (m := re.fullmatch(r"[0-7]+:\s+(.*)", line)):
            print(f"{cell:9} {m[1]}"); cell = None


names = {name for name, _ in CASES + LAST}
runs = [(session(c, f"{run}{i}"), f"{run}{i}") for i, c in enumerate([CASES, *([x] for x in LAST)])]
if any([p.wait() for p, _ in runs]):
    sys.exit("### TMGU RUN FAILED")
for _, r in runs:
    report(r)
