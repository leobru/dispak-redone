#!/usr/bin/env python3
"""Директивы СЕРПа под dispak: диалог, сформированные задачи и тома против эталона.

    tools/serpcheck.py [--save] [--image build/2053.bin] [СЕАНС ...]

СЕРП грузится колодой, как его грузит ОС по ключу СП (см. tools/baccheck.py). Сеанс - строки терминала на своей копии томов
(build/serp/СЕАНС). Сверяются протокол терминала, параметры сформированных задач и измененные зоны томов. Задачи переписи (ПЕР) сеанс затем пускает сам из очереди ввода dispak (HOME у каждого сеанса свой). Эталон - sim/serp-out.ref.
Дата постоянная (tools/fixdate.c). Непройденные команды: tools/gencov.py serp5, остальные модули - tools/serpcov.py.
"""
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import baccheck
import mkarch
from mkarch import M48, ZONE, checksum, load, save

TOP = baccheck.TOP
RUN = os.path.join(TOP, "build/serp")
REF = os.path.join(TOP, "sim/serp-out.ref")
# Начало СЕРПа берет номер системного тома из ОБЛ+9 (70011); обычно его кладет туда запуск по ключу СП.
DECK = baccheck.DECK.replace("ЕКОНЕЦ", "В 70011\nС 0000 0000 0002 0123\nЕКОНЕЦ")
FIXDATE = os.path.join(TOP, "build/fixdate.so")
VOLS = (2054, 2055, 2056)
PHYS = 4                                # логическая зона 0 тома - четвертая

# Ячейки ОС, которые читает Э65: (модуль, метка, слова).
KERNEL = (("disp70", "МПЗ", [0o1111 * i + (i << 24) for i in range(9)]), ("kit", "МПРЗ", [(i % 8) << 24 | i * 0o101 for i in range(1, 10)]))
# Сеанс: (строки терминала, номер зоны, на которой обрывается том 2054, или 0).
SESSIONS = {
    # несколько частей; вторая пересекает границу восьмерки
    "pera": ("ПЕР/2054/2055/0/20/10/30/40/5/200/1/2//КОН", 0),
    # одна зона, ответы одной строкой, та же зона того же тома, ошибки в ответах
    "perb": ("ПЕР/2054/2055/5/5/1//ПЕР/2054/2054/1/2/3//ПЕР/ЫЫ/2054/2055/9/8/7/1/1//ПЕР/2054/2055//ПЕР//КОН", 0),
    # запись с пересечением; много частей
    "perc": ("ПЕР/2054/2055/" + "/".join(f"{i * 2:o}/{i * 3 + 7:o}/{i % 5 + 1:o}" for i in range(12)) + "//КОН", 0),
    # варианты директивы
    "perp": ("ПЕРП/2054/2055/0/20/10//КОН", 0),
    "pert": ("ПЕРТ/2054/2055/0/20/10//КОН", 0),
    "peru": ("ПЕРТ/2054/2055/0/20/3/100/110/41//ДА/ПЕРТ/2054/2056/3/4/1//КОН", 0),
    "perq": ("ПЕРБ/27/2055/5/5/5//КОН", 0),
    "perr": ("ПЕРБ/7/30/10/2055/0/20/10/3/40/1//КОН", 0),
    # не читаются зоны с 7; с 0; последняя; обе из пары
    "perx": ("ПЕР/2054/2055/0/20/14/3/100/2//КОН", 7),
    "pery": ("ПЕР/2054/2055/0/20/21//ПЕР/2054/2055/5/100/2//КОН", 1),
    "perz": ("ПЕРТ/2054/2055/0/20/10//КОН", 3),
    "perv": ("ПЕР/2054/2055/6/20/1/5/100/2/4/110/3//ПЕРП/2054/2055/0/20/10//КОН", 6),
    "perk": ("ПЕР/2054/2055/0/20/10//ПЕРП/2054/2055/0/20/10/5/50/3//КОН", 5),
    # вид прежней переписи остается: ПЕР после ПЕРБ и после ПЕРП
    "pers": ("ПЕРБ/10/2055/0/20/10//ПЕР/2054/2055/0/20/10//ПЕРП/2054/2055/1/2/1//ПЕР/2054/2055/3/4/1//КОН", 0),
    # нет тома; системный том
    "perw": ("ПЕР/2099/2098/0/20/1//ПЕР/2054/2053/0/20/1//КОН", 0),
    # протокол терминала оператора: ЭВМ, поиск, дата, время, ошибки в них
    "opta": ("ОПТ/ЭВМ 2/ВЫД" + "/" * 15 + "НЕТ/НАЙ ЖДУ МД/ВЫД//НЕТ/НАЙ/ЭВМ/ААА/ДАТ/ВРЕ/КОН", 0),
    "optb": ("ОПТ/ДАТ 24.07/ВРЕ 10.00-12.00/ДАТ/ВРЕ/ВЫД/СНЯ/ДАТ/НАЙ КЛ. 12/ВРЕ 22.10/ВРЕ/ВЫД//////ДАТ 2.07/КОН", 0),
    "optc": ("ОПТ/ВРЕ 10.00-12.00/ВЫД/ДАТ 15.07/ВРЕ 9.00/ВЫД/ДАТ 33.07/ДАТ 15.13/ВРЕ 25.00/ВРЕ 12.60/ВРЕ 10.00-9.99/ЭВМ 3/ВРЕ 0.00-23.59/ВЫД/КОН", 0),
    "optd": ("ОПТ/КОН", 0),
    "optf": ("ОПТ/ДАТ 30.06/ВРЕ 10.00/ВЫД/ДА/////КОН", 0),
    "optg": ("ОПТ/НАЙ СБОЙ/ЭВМ 1/ВЫД/НЕТ/ДАТ 21.12/ВРЕ 5.00-7.30/ВЫД/КОН", 0),
    "opth": ("ОПТ/ЭВМ 3/ДАТ 22.09/ВЫД/НЕТ/КОН", 0),
    "opte": ("ОПТ/ДАТ/ДАТ 24.07/ВРЕ 10.00/СНЯ/ДАТ/ВРЕ/ЭВМ 1/НАЙ ВКН/ВРЕ 0.00-9.00/ВЫД/ДА/////СНЯ/ВЫД/////КОН", 0),
    "vera": ("ВЕР/ВЕР/ВЕР  ТНОВЫЙ1/ВЕР/КОН", 0),
    # приоритеты: рабочий вариант, новое имя, правка, выдача, гашение, снятие имени
    "pria": ("ПРИО/ААА/РАБОТА/ПКП/121000....../3/12/4/121000....../8/0/9/121001....../25/99/29/1/ААА/12/ПКП/ОКП 121001....../ОКП 777........./ПКП/ЗАП/ИВАН/КОН", 0),
    "prib": ("ПРИО/ААА/РАБОТА/ЗАП/ИВАН/141000....../1/1/1/ЗАП/ПЕТР/151000....../1/1/1/ЗАП/ИВАН/ОКП 141000....../ЗАП/ПЕТР/КОН", 0),
    "pric": ("ПРИО/ААА/ГОТОВО/ПКП/ЗАП/СИДОР/ЗАП/РАБОТА/КОН", 0),
    "prid": ("ПРИО/ААА/РАБОТА/ЗАП/ИВАН/ЗАП/ПЕТР/ЗАП/ГОТОВО/КОН", 0),
    "prie": ("ПРИО/ААА/УБР/ИВАН/КОН", 0),
    "prif": ("ПРИО/ААА/РАБОТА/ЗАП/ИВАН/ЗАП/ПЕТР///ПРИО/ААА/ПЕТР/121000....../3/12/4/ПКП/ЗАП/ИВАН///ПРИО/ААА/ИВАН/ПКП//УБР/ИВАН/ПЕТР/НЕТУ/КОН", 0),
    "prig": ("ПРИО/ААА/РАБОТА/121000....../15/99/1/121001....../3//1/121002....../3/12//ПКП/ЗАП/ГОТОВО/ПКП//ИВАН//ИВАН/КОН", 0),
    # пустые ответы - класс 2, квант 30, признаки 1
    "prik": ("ПРИО/ААА/РАБОТА/121000......////ПКП/КОН", 0),
    # имя с таблицей длиннее прежней; переполнение файла
    "prii": ("ПРИО/ААА/РАБОТА/ЗАП/ИВАН/ЗАП/ПЕТР/171000....../3/12/4/171001....../3/12/4/171002....../3/12/4/171003....../3/12/4/ЗАП/ИВАН//ПЕТР/ПКП//ИВАН/ПКП//УБР/ИВАН//ПЕТР/ПКП//КОН", 0),
    "prij": ("ПРИО/ААА/РАБОТА/" + "/".join(f"17100{i % 10}{i // 10}...../3/12/4" for i in range(24)) + "/" + "/".join(f"ЗАП/ИМ{i}" for i in range(18)) + "/ПКП//КОН", 0),
    # файл приоритетов и планов еще не размечен
    "prih": ("ПРИО/ААА/ГОТОВО/ПКП/ЗАП/ИВАН///ПЛАН/ААА/РАБОТА/ВЫД/ЗАП/ИВАН/2/КОН", 0),
    # планы
    "plna": ("ПЛАН/ААА/РАБОТА/ВЫД/0/3/1 2 3/РЕЗ 5/ВЫД/2/9/6/70/12 А 41/ВЫД 2/СТ/0//ВЫД/ЗАП/ИВАН/КОН", 0),
    "plnb": ("ПЛАН/ААА/ГОТОВО/2/ВЫД/3/5/1 6/ВЫД/РЕЗ 10/ЗАП/ПЕТЯ/ЗАП/ИВАН/КОН", 0),
    "plnc": ("ПЛАН/ААА/РАБОТА/3/5/1 6/ЗАП/ГОТОВО/ЗАП/РАБОТА/КОН", 0),
    "plnd": ("ПЛАН/ААА/РАБОТА/3/5/1 6/ЗАП/ИВАН/2//ИВАН/2/ВЫД/4/3/1 7/ЗАП/ПЕТР/1//ИВАН/3/ВЫД/ЗАП/ИВАН/3//ИВАН/2/ВЫД//ПЕТР/1/ВЫД"
             "//УБР/ИВАН/НЕТУ//ПЕТР/1/ВЫД//ИВАН//КОН", 0),
    "plne": ("ПЛАН/ААА/ГОТОВО/1/ВЫД/ЗАП/ИВАН/2//ИВАН/1/ВЫД//УБР/ИВАН///ПРИО/ААА/РАБОТА/ЗАП/ПЕТР/ПКП/ЗАП/ИВАН/КОН", 0),
    "plnf": ("ПЛАН/ААА/ГОТОВО/1/ВЫД/ЗАП/ИВАН/2//ИВАН/2/ЗАП/ГОТОВО/2/ВЫД//ИВАН/2/ЗАП/РАБОТА/ВЫД/КОН", 0),
    "plng": ("ПЛАН/ААА/РАБОТА/ЗАП/" + "//РАБОТА/ЗАП/".join(f"ПЛ{i}/1" for i in range(16)) + "//УБР/ПЛ3//РАБОТА/ЗАП/ПЛЦ/5//ПЛ7/1/ВЫД//КОН", 0),
    # в одном сеансе то и другое: лист каталога и таблицы переходят из рук в руки
    "plnh": ("ПРИО/ААА/РАБОТА/ЗАП/ИВАН///ПЛАН/ААА/РАБОТА/ЗАП/ИВАН/2///ПРИО/ААА/ИВАН/ПКП/ЗАП/ПЕТР///ПЛАН/ААА/ИВАН/2/ВЫД//УБР/ПЕТР/ИВАН///"
             "ПРИО/ААА/ПЕТР/ПКП//УБР/ИВАН///ПЛАН/ААА/ИВАН/КОН", 0),
    # маска вывода
    "vyva": ("ВЫВ/ААА/ВЫД/12/171000...3/5/3А1/КОН", 0),
    "vyvb": ("ВЫВ/ААА/171000.../3 5/9/7АЦПУ/2ПИ/КОН", 0),
    "vyvc": ("ВЫВ/ААА/УБР 999....../УБР 1/УБР 131000.../КОН", 0),
    "vyvd": ("ВЫВ/ААА//ВЫД//ВЫД//9А0/1ЯЯ/1А0 3ПЛ 7КЛК/КОН", 0),
    "vyve": ("ВЫВ/ААА//УБР/КОН", 0),
    "vyvf": ("ВЫВ/ААА/171000... 12 3ГП/КОН", 0),
    "vyvh": ("ВЫВ/ААА//ВЫД//171000.../ВЫД//ВЫД/КОН", 0),
    "vyvg": ("ВЫВ/ААА//5ГП/КОН", 0),
}
# Протокол для директивы ОПТ: сколько листов заполнено, какой из них последний.
JOURNAL = {"opta": (2, 1), "optb": (6, 2), "opte": (3, 1), "optf": (6, 2), "optg": (2, 1), "opth": (2, 1)}
# Другой день вместо 28.07.92: записи с числом больше сегодняшнего относятся к прошлому месяцу (5 января и 5 октября).
TODAY = {"optg": "694612800", "opth": "718286400"}
# Зоны, которые сеанс застает пустыми.
# Файл приоритетов и планов (0751): слово 0777 - разметка. В образе ее нет, первый ПЛАН переразмечает файл и портит имена
# приоритетов (errors.md), поэтому сеансы с именами начинают с размеченного.
MARKED = ("plnd", "plng", "plnh", "prif", "prii", "prij")
EMPTY = {"optd": range(0o72, 0o101), "prih": [0o751], "plne": [0o751]}


# Пароль всех закрытых директив - ААА: слова ПАРxxx образа заменяются его синусом (ДЕКОД: Э50 1).
PASSWORD = 0o7773134662720755 ^ 0o4022423004677364
PAROLS = ("ПАРФИО", "ПАРПАС", "ПАРПЛА", "ПАРГС", "ПАРВЫВ", "ПАРВКП", "ПАРГЕН", "ПАРКЛЮ", "ПАРТЕР")
SERP = 0o731                            # СЕРП: адреса 0-5777


def labels(name):
    rows = (ln.split() for ln in open(os.path.join(TOP, f"build/tab/{name}.tab")))
    return {f[2]: int(f[0], 8) for f in rows if len(f) > 2}


def unlock(image):
    tab = labels("serp")
    for name in PAROLS:
        z = SERP + PHYS + tab[name] // 1024
        i = z * ZONE + 8 + tab[name] % 1024
        image[i] = image[i] & ~M48 | PASSWORD
        checksum(image, z)
    return image


GOST = {c: i for i, c in enumerate("0123456789+-/,. ")} | {c: 0o40 + i for i, c in enumerate("АБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЫЬЭЮЯDFGIJLNQRSUVWZ")}


def journal(image, sheets, full):
    """Протокол терминала оператора (его ведет КОНСУЛ): зоны с 0072 тракта 54, в каждой ключ, указатель и записи.

    Запись - номер ЭВМ и канал в одном байте, текст, 377, число и время. В листах до последнего указатель - 0.
    """
    minute = 0
    for k in range(sheets):
        z = 0o72 + k + PHYS
        limit = 1022 * 6 if k != full else 700
        data = bytearray()
        while True:
            minute += 7
            day, hour = 21 + minute // 1440, minute // 60 % 24
            ident, chan = minute % 3 + 1, (0, 5, 0o14)[minute % 5 % 3]
            text = ("ВКН 12 1000 ИВАН", "ЖДУ МД 2054 НБ.5", "ЕСТЬ", "СБОЙ МБ 27, ЗОНА 15", "КЛ. 12 ИВАН НЕТ")[minute % 5]
            rec = bytes([ident << 5 | chan] + [GOST[c] for c in text] + [0o377]
                        + [int(c) for c in f"{day:02}{hour:02}{minute % 60:02}"])
            if len(data) + len(rec) > limit:
                break
            data += rec
        size = len(data)
        data += bytes(1022 * 6 - size) if k == full else (b"\17" * (1022 * 6 - size))
        page = [0o77777777, size // 6 + 2 if k == full else 0] + [int.from_bytes(data[i:i + 6], "big") for i in range(0, 1022 * 6, 6)]
        for i, w in enumerate(page):
            j = z * ZONE + 8 + i
            image[j] = image[j] & ~M48 | w
        checksum(image, z)
    return image


def masks(image, rows=5):
    """Маска вывода: по шифрам - начало таблицы ШПРИО, общая - слово ШОЧ."""
    page = (0o550 + PHYS) * ZONE + 8
    tab = labels("robot")
    for i in range(rows):
        j = page + tab["ШПРИО"] % 1024 + i
        image[j] = image[j] & ~M48 | (0x121000EEE + (i % 7 << 28) + (i // 7 << 12)) << 12 | (i + 2) % 8 << 6 | i % 7 + 1 << 3 | i % 6 + 1
    if rows > 5:
        image[page + tab["ШОЧ"] % 1024] |= 0o010203040506
    checksum(image, 0o550 + PHYS)
    return image


def marked(vol):
    """Том, у которого каждая зона своя: в слове - том, зона, номер слова."""
    w = mkarch.blank(vol)
    for z in range(PHYS, 0o304):
        for i in range(1024):
            w[z * ZONE + 8 + i] = w[z * ZONE + 8 + i] & ~M48 | (vol << 24 | z << 12 | i)
        checksum(w, z)
    return w


def dispak(d, deck, inp, options, limit=6):
    env = dict(os.environ, HOME=d, BESM6_PATH=os.path.join(d, "disks") + ":/usr/local/share/besm6",
               E65_0="2000000000062121", E65_1="20000001", LD_PRELOAD=FIXDATE, TZ="UTC", FIXDATE_NOW=TODAY.get(os.path.basename(d), "712324800"))
    for module, label, words in KERNEL:
        a = labels(module)[label]
        env.update({f"E65_{a + i:o}": f"{w:o}" for i, w in enumerate(words)})
    p = subprocess.Popen(["timeout", str(limit), "dispak", "--bootstrap", *options, "--input-encoding=utf8", deck], cwd=d, env=env,
                         stdin=subprocess.PIPE, stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    p.stdin.write(inp.encode())
    p.stdin.close()
    data = []
    for ln in p.stdout:
        data.append(ln)
        if re.match(rb"E[56]\d 0\d", ln):       # экстракода в dispak нет, дальше отладчик: сеанс окончен
            p.terminate()
            break
    p.stdout.close()
    if options.count("-t") > 1:
        open(os.path.join(d, "trace"), "wb").writelines(data)
    text = b"".join(data).decode(errors="replace").replace("\0", "")
    return text[:9000] + f"\n### не кончилось за {limit} с\n" if p.wait() == 124 else text


def words(path):
    """Слова задачи из очереди ввода dispak: адрес - слово. Запись: вид (1 - адрес), байт, слово; первая - адрес 4000."""
    data = open(path, "rb").read()
    out, addr = {}, 0
    for i in range(data.index(b"\1\0" + 0o4000.to_bytes(6, "big")), len(data), 8):
        w = int.from_bytes(data[i + 2:i + 8], "big")
        if data[i] == 1:
            addr = w
        else:
            out[addr] = w
            addr += 1
    return out


def run(name, image, trace=("-t",)):
    lines, short = SESSIONS[name]
    d = os.path.join(RUN, name)
    vols = VOLS if name.startswith("per") else ()       # остальные директивы томов не меняют: общая копия
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "disks"))
    system = journal(image[:], *JOURNAL[name]) if name in JOURNAL else image[:]
    for z in EMPTY.get(name, ()):
        z += PHYS
        system[z * ZONE + 8:(z + 1) * ZONE] = [w & ~M48 for w in system[z * ZONE + 8:(z + 1) * ZONE]]
        checksum(system, z)
    if name == "vyvh":
        masks(system, 32)               # свободных строк нет
    if name in MARKED:
        z = 0o751 + PHYS
        system[z * ZONE + 8 + 0o777:(z + 1) * ZONE] = [w & ~M48 for w in system[z * ZONE + 8 + 0o777:(z + 1) * ZONE]]
        system[z * ZONE + 8 + 0o777] |= 0o177777
        checksum(system, z)
    save(os.path.join(d, "2053.bin"), system)
    for v in vols:
        shutil.copy(os.path.join(RUN, str(v)), os.path.join(d, f"{v}.bin"))
    if short:
        os.truncate(os.path.join(d, "2054.bin"), (short + PHYS) * ZONE * 8 + 800)
    for v in (2053, *vols):
        os.symlink(f"../{v}.bin", os.path.join(d, "disks", str(v)))
    for v in set(VOLS) - set(vols):
        os.symlink(os.path.join(RUN, str(v)), os.path.join(d, "disks", str(v)))
    before = {v: load(os.path.join(d, f"{v}.bin")) for v in vols} | {2053: system}
    open(os.path.join(d, "s.b6"), "w").write(DECK)
    talk = dispak(d, "s.b6", lines.replace("/", "\n") + "\n" + "КОН\n" * 3, [*trace, "--coverage=cov"], 6 if len(trace) == 1 else 40)
    out = [f"#### {name}"]
    # чего нет в dispak и записи в ОС: трасса дает номер, сумматор и слово, адреса убираем
    talk = re.sub(r"[0-7]{5}: \*(50 1[35]4|62 124) .*(\(=\d+\)) (acc=\d+)\n", r"\n-- *\1 \2 \3\n", talk)
    talk = re.sub(r"[0-7]{5}: \*[0-7]{2} .*\n", "", talk)
    for ln in talk.splitlines():
        ln = re.sub(r"^ +[0-7]{3}:ПРОГР", "ПРОГР", ln)      # номер в очереди
        ln = re.sub(r"(‾Е0{4}).*", r"\1*", ln)              # код задачи текстом
        if ln.strip() and not re.match(r"disk_|\s+[0-7]{5}[ :]|\s+acc =", ln):
            out.append(ln.rstrip())
    # копия очереди: dispak удаляет задачу; повтор - HOME=КАТАЛОГ dispak --bootstrap --no-insn-check -t НОМЕР
    shutil.copytree(os.path.join(d, ".besm6/input_queue"), os.path.join(d, "tasks"))
    for n in sorted(os.listdir(os.path.join(d, "tasks"))):
        mem = words(os.path.join(d, ".besm6/input_queue", n))
        if 0o10006 not in mem:
            continue                    # сама колода СЕРПа: сеанс оборван
        out.append("-- перепись, параметры: " + " ".join(f"{mem[a]:o}" for a in sorted(mem) if a >= 0o10000))
        if mem[0o10006] == 3:
            continue                    # ПЕРБ читает барабан чужим трактом (Э72 с кодом 71): в dispak этого нет
        for ln in dispak(d, n, "", ["--no-insn-check", f"--coverage=cov-{n}"]).splitlines():
            if ln.strip() and not re.match(r"disk_|\s+[0-7]{5}[ :]|\s+acc =", ln):     # адреса и регистры
                out.append(re.sub("ОШ ВВД .*", "ОШ ВВД", ln.rstrip()))
    for v in (2053, *vols):
        after = load(os.path.join(d, f"{v}.bin"))
        for z in range(len(after) // ZONE):
            page = after[z * ZONE:(z + 1) * ZONE]
            if page != before[v][z * ZONE:(z + 1) * ZONE]:
                total = 0
                for x in page[8:]:
                    total = (total * 3 + (x & M48)) % ((1 << 48) - 59)
                out.append(f"том {v} зона {z - PHYS:04o}: {page[8] & M48:o} сумма {total:o}")
    return "\n".join(out)


def prepare():
    os.makedirs(RUN, exist_ok=True)
    subprocess.run(["cc", "-shared", "-fPIC", "-o", FIXDATE, os.path.join(TOP, "tools/fixdate.c")], check=True)
    for v in VOLS:
        save(os.path.join(RUN, str(v)), marked(v))


def patched(image):
    return masks(unlock(load(image)))


def main():
    args = sys.argv[1:]
    keep = "--save" in args
    image = os.path.join(TOP, "build/2053.bin")
    if "--image" in args:
        i = args.index("--image")
        image = args[i + 1]
        del args[i:i + 2]
    names = [a for a in args if a != "--save"] or list(SESSIONS)
    prepare()
    image = patched(image)
    with ThreadPoolExecutor((os.cpu_count() + 1) // 2) as pool:
        got = dict(zip(names, pool.map(lambda n: run(n, image), names)))
    text = "\n".join(got.values()) + "\n"
    open(os.path.join(RUN, "all.norm"), "w").write(text)
    if keep:
        open(REF, "w").write(text)
        print("### SERP REFERENCE SAVED")
        return 0
    ref = dict(re.findall(r"^#### (\S+)$(.*?)(?=^#### |\Z)", open(REF).read(), flags=re.M | re.S))
    bad = [n for n in names if ref.get(n, "").strip() != got[n].split("\n", 1)[1].strip()]
    if not bad:
        print("### SERP OK")
        return 0
    for n in bad:
        a, b = ref.get(n, "").strip().splitlines(), got[n].splitlines()[1:]
        for x, y in zip(a + [""] * len(b), b + [""] * len(a)):
            if x != y:
                print(f"{n}\n< {x[:300]}\n> {y[:300]}")
                break
    print("### SERP DIFFERS (build/serp/all.norm, sim/serp-out.ref)")
    return 1


if __name__ == "__main__":
    sys.exit(main())
