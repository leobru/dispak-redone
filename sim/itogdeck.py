#!/usr/bin/env python3
"""Колоды для СЧЕТа - программы "ИТОГ" (статистика по задачам) - tools/itogcheck.sh.

    sim/itogdeck.py КАТАЛОГ ИТОГ.bin

Программа из трех частей: ИТОГ (лист 0), НАСТР (разбор задания) и на его месте, с 2000, СЧЕТ. ИТОГ.bin - шесть зон,
собранных tools/itoglink.py.
Пишутся рабочие тома: 2222 (НУ 42) - с зоны 1160 программа; 2223 (НУ 41 и 43) - с зоны 21 записи о задачах,
как их оставляет НАКЗАД, в зоне 1165 названия отделов. Задание - пакет с листа 76000 (Dispak-sysprog-guide.md, разд. 11.2.8).
Слово ЭВМ (ВЛЭВМ в НАСТР) и зона названий - такие, какими их делает генерация с терминала под dispak.
"""
import os
import random
import subprocess
import sys
from pathlib import Path

from e64deck import GOST

VOLODYA = 0o1042705313422076            # ключ зоны с записями
KEY = 0o7777777677775777                # он же в кольце зон системного тома
EMPTY = 0o5252525252525252              # зона размечена, записей нет
VLEVM = 0o2105310022045                 # ответ dispak на Э50 165 (слово ЭВМ) без старших разрядов
NAMES = {1: "ВЫЧИСЛИТЕЛЬНЫЙ ЦЕНТР", 5: "ТЕОРИЯ", 41: "ОТДЕЛ МАТЕМАТИЧЕСКОГО ОБЕСПЕЧЕНИЯ БЭСМ-6"}
SYS = os.environ.get("BESM6_PATH", "/usr/local/share/besm6")

CAUSES = ((5, "411277000001"), (17, "990103000002"), (40, "050177000000"))   # причина снятия - шифр замены

HEAD = """ШИФР 419999^
ОЗУ 32^ВРЕ 200^АЦП 64^РОС 0^ТРА 64^ВХО 76000^ЛЕН 42(2222)41({vol})^Е
В 76003
К 00 170 6005 00 22 00000
К 00 30 00001
С 0010 0000 0042 1160
В 76010
Б{work}
БНАКСТА
В 76016
Б{kind}
В 76024
А1
"""


def zone(recs):
    w = [0] * 1024
    w[0] = (len(recs) - 1) % 84 if len(recs) < 85 else 0
    w[1] = VOLODYA
    for i, r in enumerate(recs):
        w[4 + 12 * i:16 + 12 * i] = r
    return w


def bcd(s):
    return int(s.ljust(12, "0"), 16)


def task(r, cipher, day, month, machine, shift, long=False):
    """Запись о задаче: поля по таблицам НОМЯЧ, ЯЧВЫД и ЯЧСДВ ИТОГа, остальное - случайное."""
    f = lambda bits, p=0.7: r.getrandbits(bits) if r.random() < p else 0
    w = [bcd(cipher)] + [f(48) for _ in range(11)]
    w[1] = f(8) << 40 | f(5) << 34 | f(7) << 25 | f(24)
    for i in 2, 3, 4:                   # бобины, по 16 разрядов: номер и признаки
        w[i] = sum((r.randrange(4096) | r.randrange(16) << 12 if r.random() < 0.3 else 0) << 16 * k for k in range(3)) if r.random() < 0.8 else f(48, 1)
    w[5] = f(16) << 24 | f(16)
    w[6] = (day // 10 << 4 | day % 10) << 42 | (month // 10 << 4 | month % 10) << 37 | shift << 34 \
        | f(4) << 30 | f(30)
    w[7] = f(24) << 24 | r.randrange(0o112) << 17 | f(17)     # причин снятия в СЧЕТе 74
    w[8] = f(10) << 36 | f(12) << 24 | f(24)
    w[9] = machine << 45 | f(3) << 42 | f(16) << 26 | f(8) << 17 | f(14)
    w[10] = r.randrange(0o50000) << 29 | f(4) << 25 | (0o177777777 if long else f(20))
    return w


def base():
    """Две полные зоны и неполная: пять отделов, у каждого несколько шифров."""
    r = random.Random("itog")
    ciphers = [f"{d:02}{g:02}{n:02}" for d in (1, 5, 34, 41, 99) for g in (1, 12) for n in (3, 77)]
    recs = [task(r, r.choice(ciphers) + f"{r.randrange(3):06}", 1 + i // 40, 5, 1 + i % 3, 1 + i % 4, i % 50 == 7)
            for i in range(85 + 85 + 31)]
    return [zone(recs[:85]), zone(recs[85:170]), zone(recs[170:])]


def big():
    """Двадцать две зоны, задачи всех отделов: не хватает зон в памяти, итоги идут на МБ."""
    r = random.Random("big")
    recs = [task(r, f"{r.randrange(1, 100):02}{r.randrange(1, 100):02}{r.randrange(100):02}000000", 1 + i // 70, 6,
                 1 + i % 5, 1 + i % 4) for i in range(22 * 85 - 20)]
    return [zone(recs[i:i + 85]) for i in range(0, len(recs), 85)]


def names(mark):
    """Зона названий: с 300 по 8 слов на отдел, с 1740 - замены шифров, в последнем слове -
    признак разметки."""
    w = [0] * 1023 + [mark]
    for d, text in NAMES.items():
        b = bytes(GOST[c] for c in text[:47]) + b"\xff"
        b += bytes(-len(b) % 6)
        for i in range(0, len(b), 6):
            w[0o300 + 8 * (d - 1) + i // 6] = int.from_bytes(b[i:i + 6], "big")
    for i, (cause, cipher) in enumerate(CAUSES):
        w[0o1740 + 2 * i:0o1742 + 2 * i] = [cause, bcd(cipher)]
    return w


def volume(run, image):
    """Рабочие тома в каталоге run/disk."""
    os.makedirs(run / "disk", exist_ok=True)
    for v in 2222, 2223, 2224, 2053:
        (run / f"disk/{v}").write_bytes(b"")
    env = dict(os.environ, BESM6_PATH=f"{run}/disk:{SYS}")

    def tool(*a):
        subprocess.run(["besmtool", *map(str, a)], env=env, check=True, stdout=subprocess.DEVNULL)

    def put(z, data, vol=2222):
        if isinstance(data, list):
            data = b"".join(w.to_bytes(6, "big") for w in data)
        (run / "zone.bin").write_bytes(data)
        tool("write", vol, f"--start=0{z:o}", f"--length={len(data) // 6144}", f"--from-file={run}/zone.bin")

    put(0, [0] * 1024 * 0o30)
    prog = [int.from_bytes(image[i:i + 6], "big") for i in range(0, len(image), 6)]
    prog[0o2017] = VLEVM
    put(0o1160, prog)
    r = random.Random("ring")
    put(0, [0] * 1024 * 0o30, 2053)
    for i in range(0o20):
        n = 85 if i < 3 else 40
        recs = [task(r, "0501" if r.random() < 0.5 else "410277", 9, 5, 1 + j % 3, 1) for j in range(n)]
        w = zone(recs) if i < 4 else [EMPTY] * 1024
        put(i + 1, [4 + 12 * n, KEY] + w[2:] if i < 4 else w, 2053)
    for vol, zones in (2223, base()), (2224, big()):
        put(0, [0] * 1024, vol)
        put(0o1165, names(prog[0o5322]), vol)
        for i in range(24):
            put(0o21 + i, zones[i] if i < len(zones) else [EMPTY] * 1024, vol)


def deck(kind, *lines, work="РАБОТА", vol=2223):
    return HEAD.format(kind=kind, work=work, vol=vol) + "".join(x + "^\n" for x in lines) + "_$ЕКОНЕЦ\n"


TIMES = "ЗВР ЗЭВ ЗДВ ЗЛВ ИЭВ ИДВ ИЛВ"
MOMENTS = "НСЧ КСЧ НВВ РЕШ КМВ ЗАЦ ИАЦ"
COUNTS = "ПЛВ ЗОП ЗТР ИТР ЗБО ЗКУ ЧМД ЧМЛ ЧМБ"
MISC = "УВВ ПКВ ПРМ ИВР ПРО ТРВ МПВ ЧЗД"
CODES = "ДАТ СТП СНЯ МАШ СМЕ НОМ КАН ТЕР"
SUMS = [TIMES, MOMENTS.replace("НСЧ КСЧ НВВ ", ""), COUNTS, MISC]
ALL = [TIMES, MOMENTS, COUNTS, CODES, "МАШ БЧТ ФИО"]


def main_(s):
    return "ПАРАМЕТРЫ : " + s


def variants(*vs):
    return [f"ВАРИАНТ N{i}: {v}" for i, v in enumerate(vs, 1)]


def prints(*ps):
    return [f"ПЕЧАТЬ  N{i}: " + p.replace(" ", ";") for i, p in enumerate(ps, 1)]


P1 = prints("ЧЗД ИВР ПРО ТРВ МПВ")
MASH = variants("МАШ=1", "МАШ=2")
SHIF, OTD = main_("ШИФ=......"), main_("ОТД=01-99")
SHIFS = main_("ШИФ=0101..,05..,411277000001")
KINDS = {"shit": "ШИФИТО", "shif": "ШИФВСЕ", "shhr": "ШИФХРО", "oit": "ОТДИТО", "otd": "ОТДВСЕ", "ohr": "ОТДХРО"}
DECKS = {}
for n, k in KINDS.items():
    otd = n[0] == "o"
    itog = n in ("shit", "oit", "otd")
    DECKS[n] = deck(k, OTD if otd else SHIFS, *MASH, *P1)
    # все параметры печати, один вариант выбора - только основные параметры
    DECKS[n + "p"] = deck(k, main_("ОТД=01,41" if otd else "ШИФ=05..,99.." if itog else "ШИФ=......"), *prints(*(SUMS if itog else ALL)))
    # УБР, ВАР и пять вариантов выбора
    DECKS[n + "u"] = deck(k, OTD if otd else SHIFS, *variants("МАШ=1", "СМЕ=2-3", "ДАТ=02.05.85", "ЗОП=5-20", "НОМ=1-100"),
                          *prints("УБР ЧЗД ИВР", "ВАР=135 ЧЗД ЧМД", "ВАР=24 УБР ЧЗД ЗОП"))
    # шифры и отделы в вариантах
    if n not in ("shif", "shhr"):
        DECKS[n + "v"] = deck(k, main_("СМЕ=1-3"), *variants(*(("ОТД=01-05;МАШ=1", "ОТД=34,41", "ОТД=99") if otd else
                              ("ШИФ=01..;МАШ=1", "ШИФ=0501..,0512..", "ШИФ=99"))), *P1)
# выбор: каждый параметр значением и диапазоном, в основных и в вариантах
SELECT = {
    "a": ("ЗВР=01.00-09.00.00", "ЗЭВ=00.00-04.00", "ЗДВ=00.00.00", "ЗЛВ=00.10-20.00", "ИЭВ=00.00-05.00"),
    "b": ("ИДВ=00.00-03.00", "ИЛВ=00.00", "ИВР=00.30-04.00", "ПРО=01.00-08.00", "НСЧ=08.00-17.30"),
    "c": ("КСЧ=12.00-23.00", "НВВ=00.00-10.00", "РЕШ=01.00-12.00", "ТРВ=00.00-01.30", "КМВ=02.00-09.00"),
    "d": ("МПВ=03.00-15.00", "ЗАЦ=0-30", "ИАЦ=0", "ПЛВ=0-300", "ЗТР=1-64"),
    "e": ("ИТР=0-200", "СТП=0-27", "ЗБО=0-4", "ЗКУ=0-9", "ЧМД=100-2000"),
    "f": ("ЧМЛ=0-1000", "ЧМБ=0-9000", "УВВ=0-900", "ПКВ=0", "ПРМ=0-50000"),
    "g": ("СНЯ=0-40", "КАН=10-40", "ТЕР=0-40", "БЗП=1-1500", "БЧТ=20"),
    "h": ("ТАС=0-77", "ДАТ=02.05.85/03.05.85", "БЧТ=500-3000", "ДАТ=01.05.85-03.05.85", "СМЕ=4"),
}
for n, vs in SELECT.items():
    DECKS["s" + n] = deck("ШИФХРО", SHIF, *variants(*vs), *prints("УБР ЧЗД"))
    DECKS["t" + n] = deck("ОТДИТО", main_("ОТД=01-99;" + vs[0]), *variants(*vs[1:]), *P1)
    DECKS["u" + n] = deck("ШИФИТО", main_("ШИФ=...... " + vs[4]), *variants(*vs[:4]), *P1)
KLA = {
    "a": ("МАШ=1,2,3", "ЗОП=0-3,4-7,8-15,16-31", "ЗВР=00.00-01.00,01.00-02.00,02.00-10.00", "ДАТ=01.05.85,02.05.85-03.05.85"),
    "b": ("СНЯ=0,1-10,11-60", "НСЧ=00.00-08.00,08.00-16.00,16.00-24.00", "БЧТ=1-1000,1001-2000", "ТЕР=0,1-77",
          "СМЕ=1,2,3,4;МАШ=1"),
    "c": ("ЧМД=0-1,2-5,6-30,31-90,91-300,301-1000,1001-3000,3001-9999", "МПВ=00.00-10.00,10.00-90.00"),
}
for n, vs in KLA.items():
    for k, m in (("ОТДИТО", "ОТД=01,34,99"), ("ШИФИТО", "ШИФ=01..,411277......"), ("ОТДВСЕ", "ОТД=05,41")):
        DECKS[f"k{n}{'ОШД'.index(k[0] if k[-1] == 'О' else 'Д')}"] = deck(k, main_(m), *variants(*vs), work="КЛАССЫ")


FIVE = [f"МАШ={i}" for i in range(1, 6)]
DECKS |= {
    "bo": deck("ОТДВСЕ", OTD, *variants(*FIVE), *prints("УБР ЧЗД ИВР ПРО ТРВ МПВ КМВ РЕШ"), vol=2224),
    "bj": deck("ОТДХРО", OTD, *variants(*FIVE), *prints("УБР ЧЗД ИВР"), vol=2224),
    "bi": deck("ОТДИТО", OTD, *variants(*FIVE), *prints("ЧЗД ИВР"), vol=2224),
    "bh": deck("ОТДХРО", main_("ОТД=01-20"), *variants("МАШ=1", "МАШ=2"), *prints("СМЕ БЧТ", "УБР БЗП ЧЗД"), vol=2224),
    "bs": deck("ШИФВСЕ", SHIF, *variants(*FIVE), *prints("УБР ЧЗД"), vol=2224),
    "bx": deck("ШИФХРО", main_("ШИФ=1...,2...,3...,4...,5...,6...,7...,8...,9..."), *variants(*FIVE), *prints("УБР ЧЗД"),
               vol=2224),
    "bl": deck("ШИФИТО", main_("ШИФ=1...,2...,3...,4...,5...,6...,7...,8...,9..."), *variants("МАШ=1,2"), work="КЛАССЫ",
               vol=2224),
    "bk": deck("ОТДИТО", OTD, *variants("МАШ=1,2,3,4,5"), work="КЛАССЫ", vol=2224),
}


# запуск с терминала: на "МДСТАТ" - накопленная статистика
TELE = {
    "dr": "РАБ НАК ШИТ ШИФ=01.. + МАШ=1 + + ЧЗД;ИВР + + КНЦ КНЦ",
    "do": "РАБ НАК ОТД ОТД=01-05 + МАШ=1 + + ФИО;ЧЗД;ИВР ВЫД + + КНЦ КНЦ",
    "dx": "РАБ НАК ОХР ОТД=05 + МАШ=1 + МАШ=2 + + УБР;ЧЗД + ДАТ;ФИО + + КНЦ КНЦ",
    "dk": "КЛА НАК ОИТ ОТД=01-02 + МАШ=1,2 + + КНЦ КНЦ",
}
# замена шифров задач, снятых по заданной причине
for n, k in KINDS.items():
    DECKS["z" + n] = deck(k, (OTD if n[0] == "o" else SHIF) + " ЗАМ", *prints("УБР ЧЗД ИВР"))


def main():
    run = Path(sys.argv[1]).resolve()
    volume(run, Path(sys.argv[2]).read_bytes())
    for name, text in DECKS.items():
        (run / f"{name}.job").write_text(text)
        if name in "oit shhr":                              # текущая статистика: кольцо зон тома 2053
            (run / f"c{name}.job").write_text(text.replace("БНАКСТА", "БТЕКСТА"))
    for name, text in TELE.items():
        head = HEAD.format(kind="", work="", vol=2223)
        (run / f"{name}.job").write_text(head[:head.index("В 76010")].replace("^ВХО", "^ТЕЛ^ВХО") + "ЕКОНЕЦ\n")
        (run / f"{name}.in").write_text(text.replace(" ", "\n").replace("+", "") + "\n")


if __name__ == "__main__":
    main()
