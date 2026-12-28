#!/usr/bin/env python3
"""Редактор СЕРПа (БАЦ, директива ТЕК) под dispak: сеансы команд против эталона.

    tools/baccheck.py [--save] [--image build/2053.bin] [СЕАНС ...]

СЕРП грузится колодой, как его грузит ОС по ключу СП; текст лежит на томе 2054 с зоны 100. Сеанс - цепочка запусков на своей
копии тома (build/bac/СЕАНС). Сверяются протокол терминала и слова зон текста - sim/bac-out.ref.
Непройденные команды: tools/gencov.py bac.

После каждой строки БАЦ заказывает второй ввод и снимает его (Э62 102); dispak в этом вводе берет следующую строку, поэтому
за каждым ответом идет пустая.
"""
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import mkarch
from mkarch import M48, ZONE, checksum, load, save

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUN = os.path.join(TOP, "build/bac")
REF = os.path.join(TOP, "sim/bac-out.ref")
PHYS = 4                                # логическая зона 0 тома - четвертая
TEXT = 0o100                            # первая зона текста

DECK = """ШИФР 419999ЗС5^
ЛЕН 55(2053)30(2054-ЗП)‾
ОЗУ 0-37‾
ВРЕ 95959‾
ВХО 76000‾
Е
В 76000
К 00 170 6004 00 22 00000
К 00 170 6005 00 22 00000
К 00 170 6006 00 22 00000
К 00 30 00003 00 22 00000
К 00 010 0000 00 055 0731
К 00 010 0100 00 055 0732
К 00 010 0200 00 055 0733
ЕКОНЕЦ
"""


def text(n, width=30, first=0):
    """Команда В и n строк разной длины."""
    return ["В"] + [f"СТРОКА {i} " + "АБВГДЕЖЗИК"[i % 10] * (i * 7 % width) for i in range(first, first + n)] + [""]


def program(*lines):
    return ["В", *lines, ""]


# Начало файла: шаг номеров и первое свободное слово.
def empty(step=10):
    return {0: step << 24 | 1}


THREE = program("ПЕРВАЯ СТРОКА", "ВТОРАЯ СТРОКА ABC", "ТРЕТЬЯ   С ПРОБЕЛАМИ")
# Сеанс: (правка слов текста перед запуском или None, команды).
SESSIONS = {
    # пустой файл, вставка, выдача, неверные команды и операнды
    "baca": [(empty(), ["Л", "И 1", "ЩЩЩ", "", "Н", *THREE, "Л", "Л 1 2", "Л 20", "Л 20 30", "Л 30 20", "Л 99", "Л Я", "Л 10 Я",
                        "Л Б", "Л 20 Б", "И Б", "В 15", "ВСТАВКА", "", "В 15 1", "ПОВТОР", "ЕЩЕ", "", "Л", "В Я", "В 10 Я",
                        "И", "И 15", "И 16 20", "И 15", "Л", "К"])],
    # поиск и замена
    "bacb": [(empty(), [*THREE, "З /ВТОРАЯ/2-Я/", "З /СТРОКА/СТР/ 1 99", "Л", "Н /СТР/", "Н /С СР/", "Н /С/ 20 40", "Н /А",
                        "З /Р/РРРРРРРР/", "З /РРРР//", "Л", "Н/С/", "Н /ТРЕ/ 30", "З /П/ДЛИННАЯ ЗАМЕНА/", "Л", "Н 20 /РР/", "Н 20 30 /РР/", "Н 30 20 /Р/", "Н 20",
                        "З 20 20 /РРР/Ъ/", "Н Я", "Н /РР", "Н /1234567890/", "Л", "К"])],
    # копирование, перенумерация, включение и выключение печати
    "bacc": [(empty(), [*THREE, "С 10 30 50", "С 10 30 25 2", "С 10", "С 30 10 5", "С 10 20", "С 10 20 Я", "Л", "П", "Л", "П 100 10",
                        "Л", "П 5 0", "П 1 Я", "И 110 130", "Л", "А", "Л", "А", "V", "Л", "V", "Л", "К"])],
    # длинные строки и пробелы
    "bacd": [(empty(100), ["В", "Я" * 60, "  ОТСТУП", "М   В     М", " " * 100 + "К", "", "Л", "В", "Ж" * 140, "В", "Ж" * 100 + " " * 100, "Л", "В", "Ж" * 127 + "  К", "Л", "Н /ЯЯЯЯ/", "З /ЯЯ/ЮЮЮЮ/", "Л", "К"])],
    # много строк: несколько блоков и зон
    "bace": [(empty(), [*text(150), "Л 1200 1300", "И 100 1000", "Н /149/", "П 1 1", "Л 40 60", *text(30), "Л", "К"]),
             (None, ["Л 1 5", "С 1 20 500", "И 1 400", "Л", "К"])],
    # файл в несколько зон: переполнение листа при вставке, удаление и копирование через границу, свободные места
    "baci": [(empty(), [*text(70, 113), "П 100 10", "В 305 1", *("ВСТАВКА " + "Э" * 100 for _ in range(8)), "", "И 400 600", "С 100 380 2000",
                        "Л 280 310", "Л 700 720", "Л 2000 2030", "З 100 300 /СТРОКА/ЗАМЕНА СТРОК/", "Л 100 120", "П 1 1", "Л 1 20", "К"]),
             (None, [*text(40, 113), "И 5 90", *text(40, 100), "Н /СТРОКА 39/", "Л 95 100", "К"])],
    "bacj": [(empty() | {1024 * z: 0o2000 for z in range(1, 32)}, [*text(60, 113), "Л 500", "К"])],    # все зоны, кроме первой, заняты
    # вывод на трансляцию (Ф)
    "bacf": [(empty(), [*program(" НАЧ СТАРТ 1", " СЧ А", "А КОНД 1", " ФИНИШ"), "Ф", "К"])],
    "bacl": [(empty(), [*program("*NАМЕ АВС", " ,ХТА, 1", "КНЦ", " ,END,", "*ВЕМSН", " НАЧ СТАРТ 1", " ФИНИШ", "ЕКОНЕЦ", "*NАМЕ Д", "ЕКОНЕЦ"), "Ф", "К"])],
    "bacm": [(empty(), [*program("*NАМЕ АВС", "///***", " ,ХТА, 1", "///(((", " ,А,", "///)))", " ,END,", "ЕКОНЕЦ"), "Ф", "К"])],
    "back": [(empty(), [*text(75, 60), "Ф", "К"])],
    # испорченный файл
    "bacg": [({0: 10 << 24 | 0o3000}, ["Л", "К"]), ({0: 10 << 24 | 3, 1: 0o7777}, ["Л", "В 10", "СТР", "", "К"]),
             ({0: 10 << 24 | 9, 1: 0o0000020000040001 | 3}, ["Л", "К"])],
    # отказ посреди замены: сделанные замены должны остаться в файле
    "bacn": [(empty(), [*text(110, 113), "З 100 300 /СТРОКА/ЗАМЕНЕННАЯ СТРОКА/", "П 1 1", "Л", "К"])],
    # номера у самого предела
    "bach": [(empty(0o400000), [*text(6), "Л", "П 1 6000000", "Л", "К"])],
}


def session(name, image):
    d = os.path.join(RUN, name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "disks"))
    save(os.path.join(d, "2053.bin"), image)
    shutil.copy(os.path.join(RUN, "blank"), os.path.join(d, "2054.bin"))
    for v in ("2053", "2054"):
        os.symlink(f"../{v}.bin", os.path.join(d, "disks", v))
    open(os.path.join(d, "s.b6"), "w").write(DECK)
    env = dict(os.environ, BESM6_PATH=os.path.join(d, "disks") + ":/usr/local/share/besm6",
               E65_0="2000000000062121", E65_1="20000001")
    disk = os.path.join(d, "2054.bin")
    out = [f"#### {name}"]
    for n, (words, lines) in enumerate(SESSIONS[name]):
        if words:
            w = load(disk)
            z = TEXT + PHYS
            for i, value in words.items():
                i = z * ZONE + 8 + i % 1024 + i // 1024 * ZONE
                w[i] = w[i] & ~M48 | value
            for i in {i // 1024 for i in words}:
                checksum(w, z + i)
            save(disk, w)
        dialog = "ТЕК\n2054 100\n" + "".join(ln + "\n\n" for ln in lines) + "КОН\n" * 3
        out.append(f"-- запуск {n}")
        try:
            r = subprocess.run([shutil.which("dispak"), "--bootstrap", f"--coverage=cov{n}", "--input-encoding=utf8", "s.b6"],
                               cwd=d, env=env, input=dialog.encode(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT, timeout=8)
            log = r.stdout
        except subprocess.TimeoutExpired as e:
            out.append("### TIMEOUT")
            log = (e.stdout or b"")[:20000]
        log = re.sub(r"\x1b\[(D|\d*m)|\r|\0", "", log.decode("utf-8", "replace"))
        log = re.sub(r"(ТКН0 000000 00000 Ф- ).*?(?=\n- )", r"\1*", log, flags=re.S)    # Ф: dispak печатает память от заказа
        log = re.sub(r"(?m)^ *[0-7]{5}  00 071 [0-7]{4}\t\*71", "*71", log)      # адрес команды в СЕРПе
        out += [ln.rstrip() for ln in log.split("\n") if "disk_close" not in ln]
        w = load(disk)
        last = None
        for z in range(TEXT + PHYS, TEXT + PHYS + 32):
            page = [x & M48 for x in w[z * ZONE + 8:(z + 1) * ZONE]]
            total = 0
            for x in page:
                total = (total * 3 + x) % ((1 << 48) - 59)
            if total != last:           # дальше такие же зоны не печатаются
                out.append(f"зона {z - PHYS:04o} {total:016o} " + " ".join(f"{x:o}" for x in page[:4]))
            last = total
    return "\n".join(out) + "\n"


def main():
    args = sys.argv[1:]
    write = "--save" in args and not args.remove("--save")
    image = os.path.join(TOP, "build/2053.bin")
    if "--image" in args:
        i = args.index("--image")
        image = args[i + 1]
        del args[i:i + 2]
    os.makedirs(RUN, exist_ok=True)
    save(os.path.join(RUN, "blank"), mkarch.blank(2054))
    disk = load(image)
    names = args or list(SESSIONS)
    with ThreadPoolExecutor((os.cpu_count() + 1) // 2) as ex:
        res = "".join(ex.map(lambda n: session(n, disk), names))
    open(os.path.join(RUN, "all.norm"), "w").write(res)
    if write:
        open(REF, "w").write(res)
        print("### BAC REFERENCE SAVED")
        return 0
    want = "".join(p for p in re.split(r"(?=^#### )", open(REF).read(), flags=re.M) if p[5:].split("\n")[0] in names)
    if res == want:
        print("### BAC OK")
        return 0
    for a, b in zip(want.split("\n"), res.split("\n")):
        if a != b:
            print("<", a, "\n>", b)
            break
    print("### BAC DIFFERS (build/bac/all.norm, sim/bac-out.ref)")
    return 1


if __name__ == "__main__":
    sys.exit(main())
