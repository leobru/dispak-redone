#!/usr/bin/env python3
"""«Сервис архива» (СИПРОГ, IО, ГЕН) под dispak: сеансы с разными ответами против эталона.

    tools/gencheck.py [--save] [--image build/2053.bin] [СЕАНС ...]

Сеанс - цепочка запусков на своих копиях томов 2053, 2054, 2055 (build/gen/СЕАНС). Перед запуском
можно поправить слово тома: так получаются каталоги прежних версий. Сверяются протокол терминала,
измененные зоны и параметры архива тома 2053 (зона 0751) и суммы ненулевых зон томов 2054 и 2055 - sim/gen-out.ref.
Чистый том готовится один раз. Команды, не пройденные ни одним сеансом, печатает tools/gencov.py.
"""
import os
import re
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor

import mkarch
from mkarch import M48, PARAMS, ZONE, checksum, load, save

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
RUN = os.path.join(TOP, "build/gen")
REF = os.path.join(TOP, "sim/gen-out.ref")
CAT = 0o210                             # здесь в листе параметров номера томов каталогов
CATALOG = 4                             # первая зона каталогов

FULL = mkarch.DIALOG.format(v=2054).split("\n")[:-1]
START = FULL[:2]                        # СЕРВИС, ГЕН
SAVE = FULL[-2:]                        # ЗАП, КНЦ


def patch(vol, zone, words):
    """Правка слов зоны: слово -> значение."""
    def edit(d):
        name = os.path.join(d, f"{vol}.bin")
        w = load(name)
        for word, value in words.items():
            i = zone * ZONE + 8 + word
            w[i] = w[i] & ~M48 | value
        checksum(w, zone)
        save(name, w)
    return edit


# Номера томов каталогов не известны: иначе задача архива не пускает в сервис с терминала.
FORGET = patch(2053, PARAMS, {CAT: 0})
FULLVOL = patch(2054, 0o12, {i: M48 for i in range(4, 0o130)})    # на томе нет свободных зон


def old(version, *more, **words):
    """Каталог прежней версии; words - w4=... слова первой зоны каталогов."""
    def edit(d):
        FORGET(d)
        patch(2054, CATALOG, {14: version, **{int(k[1:], 8): v for k, v in words.items()}})(d)
        for m in more:
            m(d)
    return edit


ASK = [*START, "2054", "2054"]          # вход с каталогом на томе
SHOW = ["ВЫД", "ИДТИ"]                  # после 23 строк экрана ввод ждет ИДТИ
SESSIONS = {
    # разметка тома и запись параметров; повторный вход, выдача, неверные имена
    "gena": [(None, FULL), (FORGET, [*ASK, "НЕТ", *SHOW, "ЧТО", "", "ЗАП", "КОН", "ГЕН", "НЕТ", "КОН", "КНЦ"]),
             (FORGET, [*ASK, "Я", "ДА", *["1"] * 14, "НЕТ", "1", "НЕТ", "НЕТ", "НЕТ", "КОН", "КОН"])],
    # дубли на другом томе, отказы на вопросы, неверные тома
    "genb": [(None, [START[0], "НЕТ ТАКОЙ", "", "ГЕН", "ААА", "9999", "1234", "2054", "ДА", "0", "2055", "НЕТ", "2054", "",
                     "НЕ", "ДА", "НЕТ", "2055", "", "НЕТ", "2054", "2055", "НЕТ", "2054", "2055", "ДА", "НЕТ", "УСТ", "Я", "4", "1,2", "", "УСТ", "", "4", "3",
                     "ТРА", "1,2054,10,20", "2,2055,1,2", "", *SHOW, *SHOW, "КАТ", "2054", "2055", "НЕТ", "ЗАП", "КНЦ"]),
             (FORGET, [*START, "2054", "2055", "НЕТ", *SHOW, "КНЦ"])],
    # все параметры с ошибками ввода; шифры - отдельно: с их проверкой покрытие считается заново
    "genc": [(None, [*ASK, "ДА", "НЕТ",
                     "ЭВМ", "9", "1,2,3", "5", "1,2", "2,3", "", *SHOW,
                     "ДЛИ", "Я", "1000", "УСТ", "Я", "1,2", "40", "3,5", "УПР", "Я", "9", "3",
                     "КТЧ", "ДА", "Я", "1Ч30М", "5М10С", *SHOW, "КТЧ", "ДА", "", "", "КТЧ", "НЕТ",
                     "БАЦ", "Я", "40", "1,2,3", "ВЫТ", "Я", "ДА", "Я", "10", "Я", "20М", *SHOW, "ВЫТ", "НЕТ",
                     "ВЫТ", "ДА", "0", "10С", "ЗАП", "КНЦ"])],
    "gend": [(None, [*START, "2054", "", "ДА", "НЕТ", "ЭВМ", "1,2,3", "1,2", "", "ЗАХ", "Я", "1Ч", "ЗАХ", "", "РЕС", "Я", "50:1", "2,1", "4:1", "3:1,9", "3:2,3", "4:1", "", "СУБ", "ДА", "СУБ", "Я", "НЕТ", "СУБ", "ДА",
                     "ОТЛ", "1", "ОТЛ", "8,Я", "", "ОТЛ", "2,3", "ТРА", "9,1", "1,5000", "1,2054,10,7", "1,2054,10,20",
                     "2,2055,Я", "2,2055,1,2", "", "БОШ", "9", "1,5", "2,Я", "3", "3,17", "", *SHOW, "ЗАП", "КОН", "КНЦ"])],
    # каталоги прежних версий, в том числе с начатым списком и без места на томе
    "gene": [(None, FULL), (old(3), [*ASK, "ДА", "НЕТ", *SHOW, "ЗАП", "КНЦ"]),
             (old(2), [*ASK, "Я", "ДА", "НЕТ", *SHOW, "ЗАП", "КНЦ"])],
    "genf": [(None, FULL), (old(1), [*ASK, "ДА", "НЕТ", *SHOW, "ЗАП", "КНЦ"])],
    "geng": [(None, FULL), (old(5), [*ASK, "КНЦ"]), (old(1), [*ASK, "НЕТ", "", "КНЦ"]),
             (old(2, FULLVOL), [*ASK, "ДА", "НЕТ", "ЗАП", "КНЦ"])],
    "genh": [(None, FULL), (old(1, w4=0o1001), [*ASK, "ДА", "НЕТ", "ЗАП", "КНЦ"])],
    # полная генерация с двумя ЭВМ и включенными возможностями
    "geni": [(None, [*START, "2054", "2055", "ДА", "ДА", "1,2", "1,2", "", "123456", "1234", "12", "7000", "1", "2", "3",
                     "ДА", "1Ч", "10М", "5", "ДА", "30", "15М", "1Ч", "ДА", "ИДТИ", "ДА", "КНЦ"])],
    "genj": [(None, [*ASK, "ДА", "НЕТ", "ШИФ", "12", "118999", "12", "1234", "1", "21", "ШИФ", "999999", "9999", "99",
                     *SHOW, "ШИФ", "Я", "777777", "", "ШИФ", "777777", "7777", "", "ЗАП", "КНЦ"])],
}


def session(name, image):
    d = os.path.join(RUN, name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "disks"))
    shutil.copy(image, os.path.join(d, "2053.bin"))
    for v in ("2054", "2055"):
        shutil.copy(os.path.join(RUN, f"blank{v}"), os.path.join(d, v + ".bin"))
    for v in ("2053", "2054", "2055"):
        os.symlink(f"../{v}.bin", os.path.join(d, "disks", v))
    out = [f"#### {name}"]
    was = load(image)
    for n, (edit, lines) in enumerate(SESSIONS[name]):
        if edit:
            edit(d)
        log = os.path.join(d, f"log{n}")
        if not mkarch.generate(d, "\n".join(lines + ["КНЦ"] * 9) + "\n", log, [f"--coverage=cov{n}"], 5):
            out.append("### TIMEOUT")
        text = open(log, encoding="utf-8", errors="replace").read()
        out.append(f"-- запуск {n}")
        out += [re.sub(r"^ [0-7]{5}  00", " *****  00", ln.rstrip()) for ln in text.split("\n")
                if "disk_close" not in ln]
        w = load(os.path.join(d, "2053.bin"))
        out.append("2053: изменены зоны " + " ".join(
            f"{z:04o}" for z in range(len(w) // ZONE) if w[z * ZONE:(z + 1) * ZONE] != was[z * ZONE:(z + 1) * ZONE]))
        page = w[PARAMS * ZONE + 8:(PARAMS + 1) * ZONE]
        out += [f"{i:04o} {x & M48:016o}" for i, x in enumerate(page) if x & M48 and i >= 0o200]
        for v in ("2054", "2055"):
            w = load(os.path.join(d, v + ".bin"))
            for z in range(len(w) // ZONE):
                s = 0
                for x in w[z * ZONE + 8:(z + 1) * ZONE] if any(x & M48 for x in w[z * ZONE + 8:(z + 1) * ZONE]) else ():
                    s = (s * 3 + (x & M48)) % ((1 << 48) - 59)
                if s:
                    out.append(f"{v} зона {z:04o} {s:016o}")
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
    for v in (2054, 2055):
        if not os.path.exists(os.path.join(RUN, f"blank{v}")):
            save(os.path.join(RUN, f"blank{v}"), mkarch.blank(v))
    names = args or list(SESSIONS)
    with ThreadPoolExecutor((os.cpu_count() + 1) // 2) as ex:
        res = list(ex.map(lambda n: session(n, image), names))
    text = "".join(res)
    open(os.path.join(RUN, "all.norm"), "w").write(text)
    if write:
        open(REF, "w").write(text)
        print("### GEN REFERENCE SAVED")
        return 0
    ref = open(REF).read()
    want = "".join(p for p in re.split(r"(?=^#### )", ref, flags=re.M) if p[5:].split("\n")[0] in names)
    if text == want:
        print("### GEN OK")
        return 0
    for a, b in zip(want.split("\n"), text.split("\n")):
        if a != b:
            print("<", a, "\n>", b)
            break
    print("### GEN DIFFERS (build/gen/all.norm, sim/gen-out.ref)")
    return 1


if __name__ == "__main__":
    sys.exit(main())
