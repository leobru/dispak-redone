#!/usr/bin/env python3
"""Сеансы для программы МЕТКИ (метки в загрузочных модулях) - tools/metcheck.sh.

    sim/metdeck.py КАТАЛОГ МЕТКИ.bin [ЧИСЛО SEED]   (с числом - случайные сеансы вместо стенда)

Модули - настоящие, с тома 2113 (оглавление в зонах 1 и 2). Том 2222: в зоне 14 сама программа, со сдвигом 100 - начало 2113
(ответ на «ТОМ-»: том, с 7-го знака - сдвиг, с 13-го - зона оглавления).
"""
import os
import random
import re
import subprocess
import sys
from pathlib import Path

SYS = os.environ.get("BESM6_PATH", "/usr/local/share/besm6")
PASS = """шифр 419900^
ОЗУ 8^ВХО 4000^ВРЕ 56^РОС 0^АЦП 99^ЛЕН 41(2222)^ТЕЛ^Е
В 4004
К 00 070 4010
К 00 070 4011
К 00 30 0{start:04o}
С 4177 0000 0022 0123
С 0010 0000 0041 0014
С 0010 0100 0041 0015
ЕКОНЕЦ
"""
SHIFT = 0o100
# сеанс -> ответы через |, пустая строка - "+"
SESS = {
    "def": "+|О|ТУСП|+|О|ФИЗОБМ|А|О|НЕТТАК|+|О|НЕТТАК|А|О|Е1|А|О|N|+|О|ДLИННАЯМЕТКА|+|К|КНЦ",
    # после АЦПУ - модуль, где метка определена, потом ответы на «ИДТИ?»
    "use": "+|И|ТУСП|+|+|+|+|И|ТУСП|А|+|ДА|И|ФИЗОБМ|А|+|+|И|НЕТТАК|А|+|И|Е48|А|+|ДА|КНЦ",
    "usemod": "+|И|ТУСП|А|ДИСП70|+|+|И|ШТ|+|МОТТ|И|ТУСП|А|НЕТТАК|И|НЕТТАК|+|ДИСП70|И|Е1|А|КОМАР|К|КНЦ",
    # после АЦПУ - до 11 модулей
    "some": "+|ИМ|ТУСП|+|ПЛАН|ЭК6|ПУСКАЧ|+|ИМ|ТУСП|А|ДИСП70|РЕЗОТ|ХЛАМ|+|ИМ|ФИЗОБМ|А|НЕТТАК|+|ИМ|Е48|А|ПЛАН|ПЛАН2|ГЕНС|ГЕНС1|ГЕНС2|"
            "БОЭК1|АВМД|СМЕ|АРХИН|ТРАХ|КОМАР|К|КНЦ",
    "table": "+|ВСЕ|СБОР80|ВСЕ|ПЛАН|ВСЕ|ДИСП70|ВСЕ|РЕЗОТ|К|КНЦ",
    "tables": "+|ВСЕ|+|К|КНЦ",
    "bad": "+|АБВ|ТУСП|+|К|КНЦ",
    "vols": "9999|2113|О|ТУСП|+|К|2113|К|АБВГ|2222  0100  0101|О|ТУСП|+|И|ТУСП|А|+|К|КНЦ",
    "shift": "2222  0100  0101|К|+|О|ТУСП|+|К|КНЦ",           # сдвиг по тому переживает смену тома
    # границы листов: у НОМБОБа и ПРИКАЗа тело кончается ровно с зоной, ОБРАЗ зовет КОЗАД в последнем блоке, у СПЭ66 и ВЕКТОРа
    # меньше пяти входов
    "edge": "+|О|НОМБОБ|+|О|КR|+|О|ПРИКАЗ|+|О|ИСКЛ1|А|О|ВЕКТОР|+|И|НОМБОБ|А|НОМБОБ|+|И|КОЗАД|А|АРФА|+|ИМ|КОЗАД|+|ОБРАЗ|+|"
            "ВСЕ|НОМБОБ|ВСЕ|СПЭ66|ВСЕ|ОБРАЗ|К|КНЦ",
    "none": "КНЦ",
    "drop": "+|О",                              # обрыв ввода
}


def dump(vol, zone, count, tmp):
    subprocess.run(["besmtool", "dump", str(vol), f"--start=0{zone:o}", f"--length={count}", f"--to-file={tmp}"], check=True,
                   stdout=subprocess.DEVNULL, env={**os.environ, "BESM6_PATH": SYS})
    return Path(tmp).read_bytes()


def put(disk, vol, zone, data):
    (disk / vol).touch()
    (disk / "zone.bin").write_bytes(data)
    subprocess.run(["besmtool", "write", vol, f"--start=0{zone:o}", f"--length={len(data) // 6144}",
                    f"--from-file={disk}/zone.bin"], env=dict(os.environ, BESM6_PATH=f"{disk}:{SYS}"), check=True,
                   stdout=subprocess.DEVNULL)


def fuzz(count, seed):
    """Случайные директивы; имена меток и модулей - из листинга таблиц (sim/met-out.ref, сеанс tables)."""
    ref = (Path(__file__).parent / "met-out.ref").read_text(errors="replace")
    ref = ref[ref.index("== tables"):]
    mods = re.findall(r"МЕТОК  МОДУЛЯ +(\S+)", ref)
    labels = [x.strip() for x in re.findall(r"([^\s-]\S{0,5} *)-[ 0-7]{5}", ref)]
    out = {}
    for i in range(count):
        r = random.Random(seed * 100000 + i)
        s = ["+"]
        for _ in range(r.randrange(1, 5)):
            lab = r.choice(labels) if r.random() < .9 else "".join(r.choice("АБВ1Я8QЖ") for _ in range(r.randrange(1, 9)))
            many = [r.choice(mods) if r.random() < .95 else "ЪЪ" for _ in range(r.choice((1, 2, 5, 10, 11)))]
            d = r.choice(("О", "И", "И", "ИМ", "ИМ", "ВСЕ"))
            prt = r.choice("А+")
            if d == "ВСЕ":
                s += [d, r.choice(mods)]
            else:
                s += [d, lab, prt] + {"О": [], "И": [r.choice(("+", r.choice(mods)))], "ИМ": many + ["+"] * (len(many) < 11)}[d]
                s += [r.choice(("+", "ДА")), "+", "+"] if d != "О" else []
        out[f"f{i:04d}"] = "|".join(s + ["К", "КНЦ"])
    return out


def main():
    run, prog, start = Path(sys.argv[1]).resolve(), Path(sys.argv[2]).read_bytes(), int(os.environ.get("START", "1000"), 8)
    (run / "disk").mkdir()
    (run / "pass.job").write_text(PASS.format(start=start))
    put(run / "disk", "2222", 0o14, prog.ljust(2 * 6144, b"\0"))
    put(run / "disk", "2222", SHIFT, dump(2113, 0, 0o100, run / "z"))
    for name, seans in (fuzz(int(sys.argv[3]), int(sys.argv[4])) if len(sys.argv) > 3 else SESS).items():
        (run / f"{name}.in").write_text("".join(("" if x == "+" else x) + "\n" for x in seans.split("|")))


if __name__ == "__main__":
    main()
