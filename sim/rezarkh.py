#!/usr/bin/env python3
"""РЕЗАРХ: Э70 (обмен с внешней памятью) на область архива - без архива.

    sim/rezarkh.py ОБРАЗ КАТАЛОГ_TAB КАТАЛОГ_ПРОГОНА > протокол

Архивной задачи в проверках нет, поэтому система останавливается внутри
обычного Э70 (АНВО1Е), в листы ФИЗ и ФИЗ+1 кладутся таблицы архива (ТАФ) и ИПЗ
задачи 040, и для каждого случая управление передается на Э70АРХ до выхода из
модуля. Дальше система не продолжается. В протоколе - выход, регистры и
измененные таблицы; адресов модуля в нем нет, поэтому протоколы разных сборок
сравнимы: tools/rezarkhcheck.sh.
"""
import os
import re
import subprocess
import sys

image, tabs, run = map(os.path.abspath, sys.argv[1:4])
sim = os.path.dirname(os.path.abspath(__file__))
sym = {}
# Модули группы КАЧКИ РВС кладет подряд, адрес в их СТАРТ - только для листинга.
shift, addr = {}, None
for name in ("kachka", "kit", "gruppa", "diski", "rezarkh"):
    text = open(f"{tabs}/../lst/{name}.lst", encoding="utf-8", errors="replace").read()
    start, length = (int(re.search(rf"{key}=([0-7]+)", text)[1], 8) for key in ("НАМ", "ДЛИНА ПРОГ"))
    addr = start if addr is None else addr
    shift[name] = addr - start
    addr += length
for name in ("sostav", "kit", "visp", "vzu", "disp70", "rezarkh"):
    for line in open(f"{tabs}/{name}.tab", encoding="utf-8", errors="replace"):
        f = line.split()
        if len(f) >= 3 and re.fullmatch("[0-7]{5}", f[0]) and f[0] != "00000":
            sym[f[2]] = int(f[0], 8) + shift.get(name, 0)


def e(n):
    return 1 << (n - 1)


PAGE = 0o24                             # физический лист ТАФ, за ним - ИПЗ архива
TAF, IPZ = PAGE << 10, (PAGE + 1) << 10
TASK = 5                                # НЗАД
MD = 0o30                               # математический номер НУ
CAT, DSC = 0o200, 0o300                 # каталог задачи и описатель области в листе
PASS = e(40) | e(41) | e(42)            # запись заказана, пароли подтверждены
RD, WR = e(40), 0


def kus(zone, op=RD, nu=MD, extra=0):
    return op | nu << 12 | zone | 0o3 << 29 | extra


def seg(*parts):
    """Куски области (длина, начало) - по 24 разряда, длина в 8-1 р.;
    при длине 0 она в следующих 24 разрядах."""
    h = []
    for ln, start in parts:
        h += [start << 8 | ln] if ln < 256 else [start << 8, ln]
    h += [0] * (len(h) % 2)
    return [h[i] << 24 | h[i + 1] for i in range(0, len(h), 2)]


SEGS = seg((0o20, 0o100), (0o40, 0o1000), (0o600, 0o3000), (0o10, 0o7000))
# Случай: (название, КУС, изменения). Ключи: rights, shift, cat, n, taf0, len,
# maxz - слова описателя; mem - прочие ячейки {имя или адрес: значение}.
CASES = [
    ("чтение, первый кусок", kus(5), {}),
    ("запись, первый кусок", kus(5, WR), {}),
    ("запись, зона меньше прежней наибольшей", kus(5, WR), {"maxz": 0o55 | e(20)}),
    ("запись, зона больше прежней", kus(0o30, WR), {"maxz": 0o7 | e(20)}),
    ("граница куска, 017", kus(0o17), {}),
    ("граница куска, 020", kus(0o20), {}),
    ("длина в отдельной половине", kus(0o100), {}),
    ("последний кусок", kus(0o667), {}),
    ("за концом области", kus(0o700), {}),
    ("зона 0, области 1 зона", kus(0), {"len": 1}),
    ("сдвиг вперед", kus(5), {"shift": 0o13}),
    ("сдвиг назад", kus(0o25), {"shift": e(17) | 0o13}),
    ("сдвиг назад до минуса", kus(5), {"shift": e(17) | 0o13}),
    ("нет пароля на чтение", kus(5), {"rights": e(40) | e(41)}),
    ("нет пароля на запись", kus(5, WR), {"rights": e(40) | e(42)}),
    ("запись не заказана", kus(5, WR), {"rights": e(41) | e(42)}),
    ("чтение, запись не заказана", kus(5), {"rights": e(42)}),
    ("второй в каталоге", kus(5), {"cat": 2}),
    ("третий в каталоге", kus(5), {"cat": 3}),
    ("нет в каталоге", kus(5, nu=0o31), {}),
    ("каталог пуст", kus(5), {"n": 1}),
    ("нет каталога", kus(5), {"mem": {TAF + 6 + TASK - 1: 0}}),
    ("признак в 20 р.", kus(5), {"rights": PASS | e(20)}),
    ("признак в 22 р.", kus(5), {"rights": PASS | e(22)}),
    ("виртуальная, не открыта", kus(5), {"taf0": e(30)}),
    ("виртуальная, открыта", kus(5), {"taf0": e(30), "mem": {"ШМАРС": e(49 - TASK)}}),
    ("тестовый, зона 3", kus(3, extra=e(36)), {}),
    ("тестовый, зона 4", kus(4, extra=e(36)), {}),
    ("тестовый, зона 030", kus(0o30, WR, extra=e(37)), {}),
    ("ТАФ закрыт", kus(5), {"mem": {"СЕМАРХ": 1}}),
    ("нет листа ТАФ", kus(5), {"mem": {IPZ + 0o37: 0}}),
    ("испорчен ТАФ", kus(5), {"mem": {TAF: 1}}),
    # Физобмен: НУ 0-027, 070-077; ФИЗОБМ - номер МБ (11-7 р.) и НУ (6-1 р.).
    ("физобмен, чтение", kus(5, nu=3, extra=e(39)), {}),
    ("физобмен, запись, сектор и абзац", kus(6, WR, nu=3, extra=e(39) | 0o3 << 24 | 0o3 << 26), {}),
    ("физобмен, следующий МБ", kus(5, nu=4, extra=e(39)), {}),
    ("физобмен, зона с лишними разрядами", kus(0o7745, nu=3, extra=e(39)), {}),
    ("физобмен, НУ 070", kus(5, nu=0o70, extra=e(39)), {}),
    ("физобмен, чужой МБ", kus(5, nu=2, extra=e(39)), {}),
    ("физобмен, не тот НУ", kus(5, nu=3, extra=e(39)), {"mem": {TAF + 0o71 + TASK - 1: 3 << 6 | 0o31}}),
]
EXITS = ("АНВО1", "ТВ206", "ИЗШГП", "СТ")
REGS = ["ACC"] + [f"M{r:o}" for r in range(1, 16)] + ["M21", "M27", "M33"]


def memory(kusw, o):
    """Содержимое памяти перед вызовом: {адрес: слово}."""
    m = {TAF + i: 0 for i in range(0o400)}
    m[TAF] = KEY
    m[TAF + 2] = e(25)
    m[TAF + 3] = 0o77 << 42
    m[TAF + 4] = e(30)
    m[TAF + 5] = 0o177777
    m[TAF + 6 + TASK - 1] = 0o4000 + CAT
    m[TAF + 0o71 + TASK - 1] = 3 << 6 | MD
    pos = o.get("cat", 1)
    m[TAF + CAT] = o.get("n", 2 * pos + 1)
    for i in range(1, pos + 1):
        nu = MD if i == pos else MD + 0o10 + i
        # СВЕДМЛ: НУ, права, описатель; СДВМЛ: НУ носителя, сдвиг
        m[TAF + CAT + 2 * i - 1] = nu << 42 | o.get("rights", PASS) | (0o4000 + DSC)
        m[TAF + CAT + 2 * i] = 0
    d = TAF + DSC
    m[TAF + CAT + 2 * pos] = 0o45 << 42 | o.get("shift", 0)
    m[d] = o.get("taf0", 0)
    m[d + 1] = 0o7 << 24 | o.get("len", 0o670)
    m[d + 2] = o.get("maxz", 0)
    m[d + 3] = 0
    for i, w in enumerate(SEGS):
        m[d + 4 + i] = w
    m[IPZ + 0o37] = PAGE << 10
    m[sym["ТУСП"] + 0o37] = IPZ
    m[sym["НЗАД"]] = TASK
    m[sym["ВРЕМЯ"]] = 0o1234567
    m[sym["ГУС"]] = GUS
    m[sym["ИНФСЛП"] + GUS] = kusw
    for c in ("СЕМАРХ", "ШКЭ70А", "ШМАРС"):
        m[sym[c]] = 0
    for a, w in o.get("mem", {}).items():
        m[sym[a] if isinstance(a, str) else a] = w
    return m


def simulate(ex, name):
    """Загрузка, команды ex после нее; возвращает вывод SIMH."""
    ini = open(f"{sim}/boot.ini", encoding="utf-8").read().split("echo ### BOOTED")[0]
    open(f"{run}{name}.ini", "w", encoding="utf-8").write(ini + "\n".join(["echo ### BOOTED", *ex, "quit"]) + "\n")
    subprocess.run(["sh", "-ec", f'here={sim}; ini="$1"; . "$here/setup.sh"; cp "$here/prime.job" input.txt; '
                    'timeout 60 "$besm6" boot.ini < /dev/null > sim.out 2>&1', "sh", f"{run}{name}.ini"],
                   env={**os.environ, "IMAGE": image, "RUNDIR": run + name}, check=True)
    return open(f"{run}{name}/sim.out", encoding="utf-8", errors="replace").read().split("### BOOTED", 1)[1]


def values(text):
    return dict(re.findall(r"^([^\s:]+):\s+(.*?)\s*$", text, re.M))


ENTER = ["d 6 1", "d 5 10", "set cpu req", f"break {sym['АНВО1Е'] + 2:o}", "step 100000000",
         f"nobreak {sym['АНВО1Е'] + 2:o}", "echo #### START", "ex pc", f"ex -o {sym['ГУС']:o}",
         f"ex -o {sym['КЛЮЧАР']:o}"]
v = values(simulate(ENTER, "0").split("#### START")[1])
num = {int(a, 8): int(w.replace(" ", ""), 8) for a, w in v.items() if re.fullmatch("[0-7]+", a)}
# В старших разрядах ГУСа бывают признаки: на загруженной машине остановка
# приходится на другой Э70
GUS, KEY = num[sym["ГУС"]] & 0o77777, num[sym["КЛЮЧАР"]]
# ИНФСЛП - адрес, совпадающий со смещением в ИПЗ
assert KEY and GUS and not TAF <= GUS < IPZ + 1024, (v, sym["ГУС"])

RUU = "d RUU 100"                       # режим экстракода, левая команда: сам d pc признак правой не гасит
ex = ENTER + [f"break {sym[x]:o}" for x in EXITS]
prev = {}
WATCH = [sym["ИНФСЛП"] + GUS, sym["ШКЭ70А"], *range(TAF + 6, TAF + 0o400)]
mems = []
for name, k, o in CASES:
    m = memory(k, o)
    mems.append(m)
    ex += [f"echo #### {name}"] + [f"d {a:o} {w:o}" for a, w in m.items() if a not in range(TAF, IPZ) or prev.get(a) != w or a >= TAF + CAT]
    prev = m
    ex += [f"d {r} {0o1000 + i:o}" for i, r in enumerate(REGS[1:-3], 1)]
    ex += [f"d M16 {GUS:o}", "d M27 1111", "d M33 2222", f"d {sym['И15']:o} 3333", RUU, "d M21 2003", "d MGRP 0", "d GRP 0",
           f"d pc {sym['Э70АРХ']:o}", "step 3000",
           "echo ==", "ex pc"] + [f"ex {r}" for r in REGS]
    ex += [f"ex -o {sym['ИНФСЛП'] + GUS:o}", f"ex -o {sym['ШКЭ70А']:o}", f"ex -o {TAF + DSC:o}-{TAF + DSC + 3:o}"]
out = simulate(ex, "1")
back = {sym[x]: x for x in EXITS}
own = {sym["Э70АРХ"]: "Э70АРХ", sym["БПУ"]: "БПУ", GUS: "ГУС"}
for (name, *_), part in zip(CASES, out.split("#### ")[2:]):
    print("####", name)
    raw = part.split("==", 1)[1]
    v = values(raw)
    pc = int(re.search(r"([0-7]{5})", raw).group(1), 8)
    print("выход", back.get(pc, "НЕТ"))
    for r in REGS:
        w = v.get(r, "?")
        # БПУ (адрес выхода) бывает только в М15, в М16 то же число - смещение в ТАФ
        known = re.fullmatch("[0-7]{5}", w) and not (r == "M16" and int(w, 8) == sym["БПУ"])
        print(f"{r:4}", own.get(int(w, 8), w) if known else w)
    dump, last = {}, ""
    for line in raw.splitlines():
        if m := re.match(r"([0-7]+): thru ([0-7]+): same as above", line):
            for a in range(int(m[1], 8), int(m[2], 8) + 1):
                dump[a] = last
        elif m := re.match(r"([0-7]{3,5}):\s+(.*)", line):
            dump[int(m[1], 8)] = last = m[2].strip()
    for a, t in [(sym["ИНФСЛП"] + GUS, "ИНФСЛП"), (sym["ШКЭ70А"], "ШКЭ70А"),
                 *((TAF + DSC + i, t) for i, t in enumerate(("ТАФСС", "СЧЭ70", "ЧВН", "СЛСЛ")))]:
        print(f"{t:7}", dump.get(a, "?"))
