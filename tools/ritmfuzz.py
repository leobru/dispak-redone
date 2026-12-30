#!/usr/bin/env python3
"""Редактор РИТМ против модели: случайные правки с ЗАП между ними, потом текст читается заново.

    tools/ritmfuzz.py [--image ОБРАЗ] [--once] [ЧИСЛО_СЕАНСОВ [ПЕРВЫЙ]]     (по умолчанию 40 сеансов, build/2053.bin)

--once - без промежуточных ЗАП, только одна в конце. JOBS - сколько сеансов сразу.

Сеанс (номер - начальное значение датчика) - ДОБ в пустой текст, потом ВСТ, ОТМ, ЗАМ и ЗАП вразнобой, в части сеансов программа
вторая в архиве. Обойдены ошибки из errors.md: ДОБ в начатый текст обрывается; после ЗАП на другой том прежний том только на чтение;
правка сразу после ввода отвечает "СТРОКА НЕ НАЙДЕНА", поэтому перед ней ДЛИ. Каталоги - build/ritm/fuzz-ПРОЦЕСС/fN.
"""
import os
import random
import re
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import ritmcheck
from mkarch import load


ONCE = False


def session(seed):
    """Строки терминала и текст, который должен получиться."""
    r = random.Random(seed)
    n = 0
    text = []

    def new(k):
        nonlocal n
        out = []
        for _ in range(k):
            n += 1
            out.append(f" СЧ Я{n} ".ljust(r.choice((9, 20, 40, 60, 78)), r.choice("ЖЩЫ")).rstrip())
        return out
    s = ["РИТМ", "2054"]
    if seed & 1:
        s += ["НОВ", "ПЕРВАЯ", "РАА", "ПЕРВАЯ", "Д", *new(r.randint(5, 60)), "", "З", "НАЧ", "2054"]
    s += ["НОВ", "ПРОБА", "РАА", "ПРОБА"]
    for step in range(r.randint(4, 9)):
        op = r.choice("ВВОЗ") if text else "Д"
        if text:
            s.append("ДЛИ")
        a = r.randint(1, len(text) or 1)
        b = min(len(text), a + r.randint(0, 40))
        if op == "Д":
            x = new(r.randint(1, 90))
            s += ["Д", *x, ""]
            text += x
        elif op == "В":
            x = new(r.randint(1, 60))
            s += [f"ВС {a}", *x, ""]
            text[a - 1:a - 1] = x
        elif op == "З":
            x = new(r.randint(1, 20))
            s += [f"ЗАМ {a}-{b}", *x, ""]
            text[a - 1:b] = x
        elif b - a + 1 < len(text):
            s.append(f"О {a}-{b}")
            del text[a - 1:b]
        if r.random() < 0.6 and not ONCE:
            s.append("З")
    s += ["З", "НАЧ", "2054", "РАА", "ПРОБА", "ДЛИ"]
    s += [f"В {i}-{min(i + 9, len(text))}" for i in range(1, len(text) + 1, 10)]
    return s + ["КНЦ"], text


def one(seed, image):
    s, text = session(seed)
    ritmcheck.SESSIONS[f"f{seed}"] = s
    out = ritmcheck.run(f"f{seed}", image)
    out = out[out.rfind("АП ЗАПИСАНА"):]
    got = [m[1] for m in re.finditer(r"(?m)^[-+≠ ]*\d{4}\) (.*)$", out)]
    return seed, len(text), s.count("З"), got == text, out


def main():
    global ONCE
    a = sys.argv[1:]
    if "--once" in a:
        ONCE = True
        a.remove("--once")
    image = f"{ritmcheck.TOP}/build/2053.bin"
    if "--image" in a:
        i = a.index("--image")
        image = a[i + 1]
        del a[i:i + 2]
    count, first = (int(a[0]) if a else 40), (int(a[1]) if len(a) > 1 else 0)
    ritmcheck.RUN = f"{ritmcheck.TOP}/build/ritm/fuzz-{os.getpid()}"
    os.makedirs(ritmcheck.RUN, exist_ok=True)
    disk = load(image)
    with ThreadPoolExecutor(int(os.environ.get("JOBS", ((os.cpu_count() or 1) + 1) // 2))) as p:
        res = list(p.map(lambda k: one(k, disk), range(first, first + count)))
    bad = [(k, n) for k, n, _, ok, _ in res if not ok]
    print(f"сеансов {len(res)}, строк {sum(x[1] for x in res)}, не сошлись: {bad}")
    if not bad:
        shutil.rmtree(ritmcheck.RUN)
    print("### RITM FUZZ DIFFERS" if bad else "### RITM FUZZ OK")
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
