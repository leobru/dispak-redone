#!/usr/bin/env python3
"""Том 2153 для разметки ленты ЕС-5017 (tools/fmtcheck.sh): паспорт ЗС. директивы РЗЕ заказывает том 2153, зоны 0616-0617.

    sim/fmtdeck.py ОБРАЗ_2053 ВЫХОД [ПРОГРАММА]

    sim/fmtdeck.py --scr КАТАЛОГ КАТАЛОГ_ТОМА fmt.tab ИМЯ   сценарий SIMH для sim/prik.sh; без ИМЕНИ - список
    sim/fmtdeck.py --tap ОБРАЗ       что записано на ленте

ВЫХОД - копия тома 2053 с номером 2153; ПРОГРАММА (по 6 байтов в слове, tools/itoglink.py) - вместо зон 0616-0617.
"""
import os
import sys
import zlib

sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "..", "tools"))
from mkarch import M48, ZONE, checksum, load, save

VOL, PLACE = 2153, 0o616 + 4          # физическая зона = логическая + 4


CASES = {
    # имя: (емкость ленты в КБ, [(метка программы, какой раз, регистры)...])
    # Проходы считаются от предыдущего сбоя; на зону их пять: маркер, запись, назад, вперед, чтение.
    # Сбой вносится точкой останова сразу после обмена: ACC - ответ накопителя, M16 - особая ситуация.
    "чистая": (100, []),
    "повтор": (100, [                      # сбой, который снимает повтор обмена: запись, чтение, движение назад
        ("ОТВЕТ", 7, {"ACC": 0o1000}), ("ОТВЕТ", 6, {"ACC": 0o10000}), ("ОТВЕТ", 3, {"ACC": 0o400}),
        ("ОТВЕТ", 5, {"ACC": 0o201}), ("ОТВЕТ", 1, {"ACC": 0o201}), ("ОТВЕТ", 2, {"ACC": 0o20000}),
        ("ОТВЕТ", 3, {"M16": 3})]),
    "дефекты": (170, [                     # не снимает: стирание, список дефектных зон
        ("ОТВЕТ", 32, {"ACC": 0o1000}), *[("ОТВЕТ", 3, {"ACC": 0o1000})] * 3,
        ("СУММА", 3, {"ACC": 0o1234}), ("СУММА", 1, {"ACC": 0o1234}), ("СУММА", 2, {"ACC": 0o77})]),
    "много": (150, [("СУММА", 2, {"ACC": 1}), *[("СУММА", 1, {"ACC": 1})] * 7]),
    "служебные": (100, [                   # не те служебные слова, но заголовок цел; потеря места на ленте
        ("ОТВСС", 3, {"ACC": 0o40}), ("ОТВЕТ", 8, {"M16": 4}), ("ОТВЕТ", 12, {"M16": 5})]),
    "начало": (100, [                      # после стирания лента у начала
        ("СУММА", 2, {"ACC": 5}), ("ОТВЕТ", 1, {"M16": 1}), ("ОТВЕТ", 9, {"M16": 4}), ("ОТВЕТ", 1, {"M16": 1})]),
    "выключен": (100, [("ОТВЕТ", 13, {"ACC": 1 << 47})]),
    "стирание": (100, [("СУММА", 1, {"ACC": 3}), ("ОТВСТ", 1, {"M16": 2})]),
    "перемотка": (100, [("ОТВПЕР", 1, {"M16": 0})] * 11),
    "запрет": (100, [("ОТВПЕР", 1, {"ACC": 1 << 46})]),
    "занят": (100, []),
}


def scr(out, disk, tab, name):
    """Сценарий: разметить ленту 1234 на МГ 40; в print.norm - протокол, tape.tap - образ ленты."""
    addr = {f[2]: int(f[0], 8) for f in (line.split() for line in open(tab, errors="replace")) if len(f) > 2}
    cap, faults = CASES[name]
    t = ["СМЕ 1", "ДАТ 1912", "ВРЕ 1200", f"@simh attach -e md03 {disk}/2153.bin", f"@simh set mg40 capkb={cap}",
         "@simh attach -n mg40 tape.tap", "@simh set mg40 offline", "@step 40000000", "@onl"]
    big = "@step 400000000"

    def upto(label):
        # точка проверяется на обеих половинах слова, а прерывание между ними - еще раз: сразу снимается
        return [f"@simh break {addr[label]:o}", big, f"@simh nobreak {addr[label]:o}"]

    if name == "занят":
        t += ["РЗЕ", "@step 40000000", "РЗЕ"]      # вторая задача: Э70 (заявка на разметку) - занято
    else:
        t += ["РЗЕ", "@step 40000000", "ЗРА 1234 40", "@simh set mg4 debug", "@simh set mg40 online"]
        for i, (label, n, regs) in enumerate(faults):
            for k in range(n):
                if i or k:
                    t += upto("ПРМ" if label == "ОТВПЕР" else "РАБМЛ")
                t += upto(label)
            t += [f"@simh echo #### СБОЙ {label}"] + [f"@simh d {r} {v:o}" for r, v in regs.items()]
    if name != "занят":         # эта кончается сама, еще до останова
        t += upto("КОНЕЦ") + ["@simh echo #### КОНЕЦ, ЗАДАНИЕ УНМЛМД:"]
        t += [f"@simh ex -v {addr['ПЗС'] + i:o}" for i in range(10)]
    t += ["@step 60000000"]
    open(f"{out}/{name}.scr", "w").write("\n".join(t) + "\n")


def tap(name):
    """Что записано на ленте: зоны (длина, свертка), маркеры, стертые промежутки."""
    d, p, out = open(name, "rb").read(), 0, []
    while p + 4 <= len(d):
        n = int.from_bytes(d[p:p + 4], "little")
        p += 4
        if n == 0:
            out.append("маркер")
        elif n >= 0xFFFFFF00:
            if n == 0xFFFFFFFF:
                break
            if out[-1:] != ["промежуток"]:
                out.append("промежуток")
        elif p + n + 4 <= len(d):
            w = [int.from_bytes(d[i:i + 8], "little") & (1 << 48) - 1 for i in range(p, p + n, 8)]
            # служебные слова: 2 - бобина, 3 и 6 - номер зоны, 7 - сумма; слово 4 - часы
            out.append(f"зона {n // 8}: {w[2]:016o} {w[3]:016o} {w[6]:016o} {w[7]:016o}, данные {zlib.crc32(repr(w[8:]).encode()):08x}")
            p += n + (n & 1) + 4
        else:
            out.append(f"обрывок {n}")
            break
    print("\n".join(out))


def main():
    if sys.argv[1] == "--tap":
        return tap(sys.argv[2])
    if sys.argv[1] == "--scr":
        if len(sys.argv) < 6:
            print(*CASES)
        else:
            scr(*sys.argv[2:6])
        return
    w = load(sys.argv[1])
    for z in range(len(w) // ZONE):
        for i in (1, 5):
            w[z * ZONE + i] = w[z * ZONE + i] & ~(0o7777 << 12) | VOL << 12
    if len(sys.argv) > 3:
        prog = open(sys.argv[3], "rb").read()
        words = [int.from_bytes(prog[i:i + 6], "big") for i in range(0, len(prog), 6)]
        words += [0] * (2048 - len(words))
        for i, x in enumerate(words[:2048]):
            at = PLACE * ZONE + (8 if i < 1024 else 16) + i
            tag = 1 if x else 2      # контроль команд, как на штатном томе
            w[at] = x | tag << 48
        for z in (PLACE, PLACE + 1):
            checksum(w, z)
    save(sys.argv[2], w)


main()
