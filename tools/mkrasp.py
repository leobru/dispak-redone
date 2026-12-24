#!/usr/bin/env python3
"""Образ 2053 с терминальным расписанием (ПУСКАЧ, СКОР1, СКОР2).

    tools/mkrasp.py ОБРАЗ НОВЫЙ [СТРОКА ...]

Расписание - зона 1741 тома (ВТТ ПУСКАЧа), по 256 слов на машину (ГОД и 3);
здесь у всех четырех одинаковое. Слово - шкала из 48 получасов суток, старший
разряд - 00:00. Без строк - расписание сценария sim/rasp.scr. Строки:
    т1=12:00-14:00,15:00-15:30      терминал 1, одностаночный режим
    м1=...                          терминал 1, многостаночный
    о41=...                         отдел 41
    с1=...                          смена 1 (1-3) рабочих мест
    р=1/41,1/42/2                   рабочие места: терминал/отдел[/смена]
    ш=419999,...                    приоритетные шифры (до двух)
    п=1,2                           приоритетные терминалы
    ф=РАМФБ                         флаги Е31-Е35: Р - снимать задачи закрытых,
                                    М - "мягкий" вход, Б - без звонков до смены суток
    мягк=МИНУТ                      за сколько минут пускать при флаге М
    кКЛЮЧ=...                       ключ из таблицы ключей (зона 701, ДЕЛ)
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from mkarch import checksum, load, save  # noqa: E402

ZONE = 1032
M48 = (1 << 48) - 1
RASP, KEYS = 0o1741, 0o701
UPP = "0123456789+-/,. ⏨^()x=;[]*‘’#<>:АБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЫЬЭЮЯDFGIJLNQRSUVWZ"
DEFAULT = """т1=00:00-13:00,14:00-24:00 м1=00:00-13:30 т64=00:00-24:00 м64=00:00-24:00
    о40=00:00-15:00 о41=00:00-15:00,16:00-24:00 о42=00:00-24:00 о43=12:30-24:00 о44=00:00-24:00
    с1=12:00-17:30 с2=12:00-12:30,14:00-15:00
    р=1/41,3/42,1/43/1,2/44/1,5/45/1,6/42/2,7/43/3,8/44/2,9/44
    п=2,33 ф=Р кКАЛАХ=00:00-12:30 кАЦП=00:00-24:00""".split()


def text(s):
    v = 0
    for c in s.ljust(6):
        v = v << 8 | UPP.index(c)
    return v


def scale(s):
    v = 0
    for part in s.split(","):
        a, b = (int(x[:2]) * 2 + int(x[3:]) // 30 for x in part.split("-"))
        for q in range(a, b):
            v |= 1 << (47 - q)
    return v


def main():
    src, dst, *lines = sys.argv[1:]
    d = load(src)

    def put(zone, i, v):
        a = zone * ZONE + 8 + i
        d[a] = d[a] & ~M48 | v

    def get(zone, i):
        return d[zone * ZONE + 8 + i] & M48

    w = [0] * 256
    keys = [0] * 128
    names = {get(KEYS, 2 * i): i for i in range(1, 128)}
    for ln in lines or DEFAULT:
        k, v = ln.split("=")
        if k == "ф":
            w[253] = sum(1 << 30 + "РАМФБ".index(c) for c in v)
        elif k == "мягк":
            w[250] |= int(v) * 3000 << 12
        elif k == "п":
            for t in map(int, v.split(",")):
                w[249 + (t - 1) // 48] |= 1 << 47 - (t - 1) % 48
        elif k == "ш":
            for i, c in enumerate(v.split(",")):
                w[(63, 127)[i]] = int(c.ljust(12, "0"), 16)
        elif k == "р":
            for i, c in enumerate(v.split(",")):
                t, o, s = (c + "/0").split("/")[:3]
                w[228 + i // 3] |= (int(s) << 13 | int(t) << 7 | int(o)) << 16 * (i % 3)
        elif k[0] == "к":
            keys[names[text(k[1:])]] = scale(v)
        else:
            w[{"т": 0, "м": 64, "о": 129, "с": 251}[k[0]] + int(k[1:]) - 1] = scale(v)
    w[255] = text("БАЙКАЛ")
    keys[0] = text("БАЙКАЛ")
    for m in range(4):
        for i, v in enumerate(w):
            put(RASP, 256 * m + i, v)
        for i, v in enumerate(keys):
            put(KEYS, 256 + 128 * m + i, v)
    checksum(d, RASP)
    checksum(d, KEYS)
    save(dst, d)


if __name__ == "__main__":
    main()
