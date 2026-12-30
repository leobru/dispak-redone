#!/usr/bin/env python3
"""Колоды для МЕС86 - программы "МЕСЯЦ" (статистика по устройствам за месяцы) - tools/mescheck.sh.

    sim/mesdeck.py КАТАЛОГ МЕС86.bin [АДРЕС]

МЕС86.bin - три зоны программы (листы 0-2), АДРЕС - где в ней слово ЭВМ (у готовой программы 3123).
Пишется рабочий том 2222 (НУ 40): зоны 14-16 - программа, 1234-1531 - накопленное НАКОПЛом (программа СБОР80):
  1446 + 4*месяц + (ЭВМ-1)/2 - устройства, полузона на ЭВМ;
  1240 + 4*ЭВМ, четыре зоны по три месяца, и 1433 + ЭВМ - терминалы;
  1234 + ЭВМ - терминалы КВУ (по 64 слова на месяц) и время работы.
Задание - слова ММММSN с 5300 (месяцы с-по, S=С - сводно, N - ЭВМ), в 5000 - число экземпляров шести таблиц.
"""
import os
import random
import shutil
import subprocess
import sys
from pathlib import Path

from e64deck import GOST

SYS = os.environ.get("BESM6_PATH", "/usr/local/share/besm6")
VLEVM = 0o2105310022045                 # ответ dispak на Э50 165 (слово ЭВМ) без старших разрядов
DATE = 503064000                        # 10.12.85, секунды с 1970 г. (tools/fixdate.c)
FIRST, LAST = 0o1234, 0o1535


def text(s):
    return int.from_bytes(bytes(GOST[c] for c in s.ljust(6)), "big")


def fields(r, bits, shifts, p=0.7):
    return sum(r.getrandbits(bits) << s for s in shifts if r.random() < p)


def devices(r, year, month, big):
    """Полузона устройств за месяц: поля по НАКОПЛу."""
    w = [0] * 512
    w[0] = 28 // 10 << 34 | 8 << 30 | (month // 10 << 4 | month % 10) << 24 | year
    w[1] = text("СОРНЯК")
    for i in 3, 4, 5:
        w[i] = r.getrandbits(17)
    for i in range(7):                              # семь смен по пять слов
        a = 8 + 5 * i
        t = r.getrandbits(17)
        w[a] = t << 30 | r.getrandbits(18)
        w[a + 1] = r.getrandbits(12) << 30 | r.randrange((w[a] & 0o777777) + 1 if i else 1 << 18)
        for j in 2, 3, 4:
            w[a + j] = r.getrandbits(15) << 24 | r.getrandbits(15)
    if month % 2:                                   # смена без работы
        w[8 + 5 * 5:8 + 5 * 6] = [0] * 5
    for i in range(0o60, 0o70):
        w[i] = r.getrandbits(24 if big else 18) if r.random() < 0.8 else 0
    for i in range(0o100, 0o140):
        w[i] = fields(r, 6, (0, 12, 24, 36), 0.3)
    for i in range(32):                             # МГ: пять счетчиков
        if r.random() < 0.7:
            for j, bits in enumerate((22 if big else 16, 16, 6, 6, 5)):
                w[0o140 + i + 32 * j] = r.getrandbits(bits)
    for i in range(64):                             # МД: обмены и по восемь видов сбоев
        if r.random() < 0.6:
            w[0o400 + i] = r.getrandbits(24 if big else 16)
            w[0o500 + 2 * i] = fields(r, 6, (0, 12, 24, 36), 0.4)
            w[0o501 + 2 * i] = fields(r, 6, (0, 12, 24, 36), 0.4)
    for i in range(0o700, 0o724):
        w[i] = fields(r, 8, (0, 12, 24, 36), 0.5)
    return w


def terminal(r, big):
    b = 11 if big else 7
    return r.randrange(3) << 46 | fields(r, b, (0, 11, 22), 0.8) | fields(r, b, (34,), 0.8)


def zones():
    r = random.Random("mes86")
    res = {}
    for m in 1, 2, 3:
        big = m == 2
        for mon in range(12):                       # у третьей ЭВМ - только половина года, один месяц стерт
            if m == 3 and (mon >= 6 or mon == 3):
                continue
            z = res.setdefault(0o1452 + 4 * mon + (m - 1) // 2, [0] * 1024)
            at = 512 * ((m - 1) % 2)
            z[at:at + 512] = devices(r, (0x48 if mon > 8 else 0x58) << 16, mon + 1, big)
        for q in range(4):
            z = [0] * 1024
            if m < 3:
                for i in range(768):
                    if r.random() < (0.1 if q else 0.3):
                        z[i] = terminal(r, big)
            z[-1] = text("КЛЮЧСТ")
            if m != 2 or q != 3:                    # неразмеченная зона
                res[0o1240 + 4 * m + q] = z
        z = [0] * 1024
        for i in range(12 * 28):
            if r.random() < 0.4:
                z[i] = terminal(r, big)
        for i in range(0o1400, 0o1400 + 12 * 12):
            z[i] = fields(r, 7, (0, 12, 24, 36), 0.5)
        z[-1] = text("КЛЮЧСТ")
        res[0o1433 + m] = z
        z = [0] * 1024
        for i in range(12 * 64):
            if r.random() < 0.4:
                z[i] = fields(r, 8, (0, 12, 24, 36), 0.6)
        for i in range(0o1500, 0o1514):
            z[i] = r.getrandbits(22)
        z[-1] = text("КЛЮЧСТ")
        res[0o1234 + m] = z
    return res


HEAD = """ШИФР 419999^
ОЗУ 40^ВРЕ 200^АЦП 77^РОС 0^ТРА 64^{tel}ВХО 76000^ЛЕН 40(2222{zp})^Е
В 76000
К 00 170 6020 00 22 00000
К 00 170 6021 00 22 00000
К 00 170 6022 00 22 00000
К 00 110 6023 00 000 5000
К 01 24 77701 00 22 00000
К 01 110 6177 01 000 5377
К 01 37 76005 00 30 00001
В 76020
С 0010 0000 0040 0014
С 0010 0100 0040 0015
С 0010 0200 0040 0016
С 0000 0000 00{copies}
В 76100
"""


def deck(copies, *tasks, tel=""):
    return HEAD.format(copies=f"{copies[:2]} {copies[2:]}", tel=tel, zp="-ЗП" if tel else "") + "".join(f"Б{t}\n" for t in tasks) + "С0\nЕКОНЕЦ\n"


# порядок таблиц в слове 5000, справа налево: смены, УВВ, НМД, МБ, МГ, терминалы
DECKS = {
    "all1": deck("111111", "0101 1", "0202 2"),
    "all3": deck("111111", "0106С3", "0112С1"),
    "sum": deck("111111", "0112С1", "0112С2"),
    "part": deck("111111", "0305С1", "1212С1", "1112 2", "1012С2"),
    "copy": deck("223231", "0102С1"),
    "smen": deck("000001", "0112 1"),
    "uvv": deck("000010", "0112 2"),
    "nmd": deck("000100", "0103С1"),
    "mb": deck("001000", "0103С2"),
    "mg": deck("010000", "0103С1"),
    "term": deck("100000", "0112 1", "0112 2"),
    "badz": deck("000001", "0303 5"),
    "none": deck("000000", "0101С1"),
    "miss": deck("111111", "0312 3", "0812С3", "0404С3"),
    "err": deck("000001", "0201С1", "1301С1", "0113С1", "0001С1", "АБВГ 1", "0101С0", "0101С8", "0101СА", "2101С1", "01  С1",
                "0101 1"),
    "zero": deck("111111"),
}
# диалог: ответы по строкам, "+" - пустая строка
GO = "|1|1|1|1|1|1|Д"
SESS = {
    # второй сеанс - на уже настроенной программе
    "d1": ["0101 1|0102С1||Н" + GO, "0101С2||Н|0|2|0|0|0|0|Д"],
    # группы терминалов: через АС (номера 1-17) и через КВУ (1-34), у КВУ - еще номера ЭВМ
    "d2": ["0101С1||Д|//АС//1,5-7,17|1-7,30-34|1|//АС//10|1,2,33|1-3,2|//АС//14-17||Н|0|0|0|0|0|1|Д", "0103С1|0101 2||Н|0|0|0|0|0|1|Д",
           "0101С1||Д||Н|0|0|0|0|0|1|Д"],
    # список ЭВМ длиннее слова
    "d5": ["0101 1|0101 3||Д|1|1,2,3-4|2|1,2-3,4|3|1-2,5-6,7|4|2,3,4,5,6|7||Н|0|0|0|0|0|1|Д"],
    # ошибки в группах и повтор вопросов
    "d3": ["0101С1||Д|//АС//|//АС//0|//АС//8|//АС//20|//АС//5-3|//АС//1-2-3|А|0|36|5-|100|1-2,5-6,7|А|8|0|3-1|1+|1,2,3||"
           "Н|0|0|0|0|0|1|Н|0101 1||Н|0|0|1|0|0|0|Д"],
    # все тридцать групп: слово за таблицей портится, видно по номеру зоны в сообщении
    "d4": ["0112С1|0113С1||Д|" + "|".join(f"//АС//{i % 16:o}" if i % 2 else f"{i % 28 + 1:o}|{1 + i % 3}" for i in range(30)) + "|0|0|0|0|0|1|Д"],
}


def main():
    run = Path(sys.argv[1]).resolve()
    prog = bytearray(Path(sys.argv[2]).read_bytes())
    e12 = 0o0500012 .to_bytes(3, "big")                 # Э50 12 (запрос массива входного потока, как Э73) dispak не знает
    k = [i for i in range(3, len(prog), 6) if prog[i:i + 3] == e12]
    assert len(k) == 1
    prog[k[0]:k[0] + 3] = 0o2200000 .to_bytes(3, "big")
    at = 6 * int(sys.argv[3] if len(sys.argv) > 3 else "3123", 8)
    os.makedirs(run / "disk", exist_ok=True)
    (run / "disk/2222").write_bytes(b"")
    env = dict(os.environ, BESM6_PATH=f"{run}/disk:{SYS}")

    def put(z, data):
        (run / "zone.bin").write_bytes(data)
        subprocess.run(["besmtool", "write", "2222", f"--start=0{z:o}", f"--length={len(data) // 6144}",
                        f"--from-file={run}/zone.bin"], env=env, check=True, stdout=subprocess.DEVNULL)

    put(0, bytes(6144 * 0o20))
    data = zones()
    put(FIRST, b"".join(w.to_bytes(6, "big") for z in range(FIRST, LAST + 1) for w in data.get(z, [0] * 1024)))
    for name, seans in SESS.items():                    # своя копия тома: программа запоминает ЭВМ и группы терминалов
        os.makedirs(run / name / "disk", exist_ok=True)
        put(0o14, bytes(prog))
        shutil.copy(run / "disk/2222", run / name / "disk/2222")
        (run / f"{name}.ses").write_text(deck("000000", tel="ТЕЛ^"))
        for i, t in enumerate(seans, 1):
            (run / name / f"{i}.in").write_text("".join(("" if x == "+" else x) + "\n" for x in t.split("|")))
    prog[at:at + 6] = VLEVM.to_bytes(6, "big")
    put(0o14, bytes(prog))
    for name, t in DECKS.items():
        (run / f"{name}.job").write_text(t)


if __name__ == "__main__":
    main()
