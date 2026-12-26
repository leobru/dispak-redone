#!/usr/bin/env python3
"""
Проверка ВЫЗОВДа: пуск с 02000 в SIMH по файлам tools/mkboot.py, без ОС.

    tools/bootcheck.py --check | --save           сравнить с sim/boot.ref, записать его
    tools/bootcheck.py КАТАЛОГ [ОБРАЗ ЛИСТИНГ]   (по умолчанию build/2053.bin и
                                                 build/lst/vyzovd.lst)
Печатает для каждого вида пуска, куда пришел ВЫЗОВД и что оставил: на входе ГЕНС
(70000) - регистры, ячейки связи и верно ли прочитаны ее зоны; при отказе - сообщение,
выданное на пульт (метка шести слов в М5).  Адреса даны метками, поэтому печать
старого и нового модуля сравнима: diff двух прогонов должен быть пуст.
Виды пуска - CASES: тройка в ИНФО или в 72000, ТР2, ТР4, на каком МД диск.
"""
import difflib
import os
import re
import struct
import subprocess
import sys

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
if sys.argv[1] in ("--check", "--save"):
    ref = TOP + "/sim/boot.ref"
    got = subprocess.run([sys.executable, __file__, TOP + "/build/boot"], capture_output=True, text=True)
    if got.returncode or "НЕТ КОНЦА" in got.stdout:
        sys.exit(got.stderr + got.stdout + "### BOOT FAILED")
    if sys.argv[1] == "--save":
        open(ref, "w", encoding="utf-8").write(got.stdout)
        sys.exit()
    diff = list(difflib.unified_diff(open(ref, encoding="utf-8").read().splitlines(), got.stdout.splitlines(), lineterm=""))
    print("\n".join(diff + ["### BOOT DIFFERS" if diff else "### BOOT OK"]))
    sys.exit(bool(diff))
work = os.path.abspath(sys.argv[1])
image = os.path.abspath(sys.argv[2] if len(sys.argv) > 2 else TOP + "/build/2053.bin")
lst = os.path.abspath(sys.argv[3] if len(sys.argv) > 3 else TOP + "/build/lst/vyzovd.lst")
BESM6 = os.environ.get("BESM6", os.path.expanduser("~/git/besm6/simh/BIN/besm6"))
# имя: ТР2, ТР4, МД с диском, тройка в 72000, {слово тройки 3: значение}, команды SIMH
# ("ЖДУ" - разряд КМД 3 в ГРП не виден, пока не начнется выдача «ЖДУ 3»)
# "ПОРЧА зона" - на диске изменен разряд одного слова зоны
# Слова 1 и 2 тройки 3: 48-33 р. слова 1 - есть МД 00-17, 16-9 и 8-1 р. - признаки
# 29 Мб линеек 0 (md0) и 4 (md4).
T = "0000030300000000"
CASES = {
    "обычный": (T, 0, "md07", False, {}),
    "тройка в 72000": ("0000000300000000", 0, "md07", True, {}),
    "тройка 11, последняя": ("0000130300000000", 0, "md07", False,
                             {24: 0o3000000000004005, 25: 0o7777740000000377, 26: 0o7760000000000000}),
    "4-е направление": (T, 0, "md40", False, {1: 0o7777740000000000}),
    "4-е направление, в тройке 29 Мб": (T, 0, "md40", False, {}),
    "4-е направление, диск 29 Мб": (T, 0, "md40", False, {}, "set md4 EC-5061"),
    "md07, в тройке 29 Мб": (T, 0, "md07", False, {1: 0o7777740000177777}),
    "второй диск по ТР4": (T, 1, "md07 md05", False, {}),
    "КМД 3 занято, диск на 3-м": (T, 0, "md07", False, {}, "ЖДУ"),
    "КМД 3 занято, диск на 4-м": (T, 0, "md40", False, {1: 0o7777740000000000}, "ЖДУ"),
    "испорчена 1-я зона ГЕНС": (T, 0, "md07", False, {}, "ПОРЧА 551"),
    "испорчена 2-я зона ГЕНС": (T, 0, "md07", False, {}, "ПОРЧА 552"),
    "нет диска": (T, 0, "", False, {}),
    "нет варианта ГЕНС": ("0000031700000000", 0, "md07", False, {}),
}
CELLS = ["1027-1033", "1773-1777", "3500-3537"]

labels = {0o2000: "ВЫЗОВД"}
at = None
for line in open(lst, encoding="utf-8", errors="replace"):
    m = re.match(r"\s+(?:\d{3} +)?(?:(0[0-7]{4}) )?.*?\s\d{4}  \d{4} ([^\s*]\S*)?\s+(\S+)", line)
    if m:
        at = int(m[1], 8) if m[1] else at
        if m[2] and m[3] != "ЭКВ" and at is not None:
            labels.setdefault(at, m[2])


def name(a):
    """Адрес внутри модуля - метка+смещение."""
    if not 0o2000 <= a < 0o3000:
        return "%05o" % a
    b = max(x for x in labels if x <= a)
    return labels[b] + ("+%o" % (a - b) if a > b else "")


def addr(label):
    return next(a for a, n in labels.items() if n == label)


def zone(z):
    with open(image, "rb") as f:
        f.seek(((z + 4) * 1032 + 8) * 8)
        return [w & (1 << 48) - 1 for w in struct.unpack("<1024Q", f.read(8192))]


def run(k, case):
    tr2, tr4, mds, nml, triple = case[:5]
    d = "%s/%d" % (work, k)
    os.makedirs(d, exist_ok=True)
    boot = d + "/boot.b6"
    out = subprocess.run([sys.executable, TOP + "/tools/mkboot.py", image, boot, lst] +
                         ["--nml"] * nml, check=True, capture_output=True, text=True).stdout
    info = int(re.search(r"ИНФО ([0-7]+)", out)[1], 8)
    text = open(boot, encoding="utf-8").read()
    text = re.sub(r"(?m)^с 0000 0303 0000 0000", "с " + tr2, text)
    text = text.replace("\nв 02000", "\nв 4\nс %016o\n\nв 02000" % tr4, 1)
    for i, w in triple.items():
        text += "в %o\nс %016o\n" % (info + 6 + i, w)
    open(boot, "w", encoding="utf-8").write(text)
    ini = ["set cpu noidle", "set mmu cache", "set clock nocalibrate", *[c for c in case[5:] if c.startswith("set")]]
    ini += ["attach -e %s disk%d.bin" % (md, i) for i, md in enumerate(mds.split())]
    for i, md in enumerate(mds.split()):
        subprocess.run(["cp", image, "%s/disk%d.bin" % (d, i)], check=True)
    spoil = [int(c.split()[1], 8) for c in case[5:] if c.startswith("ПОРЧА")]
    for z in spoil:
        with open(d + "/disk0.bin", "r+b") as f:
            f.seek(((z + 4) * 1032 + 8 + 0o1234) * 8)
            b = f.read(1)[0]
            f.seek(-1, 1)
            f.write(bytes([b ^ 1]))
    ini += ["d -ml 1 xta, vtm 1777(1)", "d -ml 2 atx (1), utm -1(1)", "d -ml 3 v1m 2(1), stop",
            "run 1", "load boot.b6"]
    if "ЖДУ" in case:
        bit = addr("Е48") + 48 - 29     # Е29 - КМД 3 в ГРП
        ini += ["br %o" % addr("ЗАПР1"), "run 2000", "d %o 0" % bit, "nobr all",
                "br %o" % addr("И"), "step 20000000", "d %o 2000000000" % bit, "nobr all"]
    ini += ["br %o" % addr("НЕТД")] * bool(mds)
    ini += ["br %o" % addr("И")] * bool(spoil)
    ini += ["br 70000", "step 30000000", "echo ==REG", "e state"]
    ini += ["echo ==MEM"] + ["e -o " + c for c in CELLS] + ["e -o 2000-2777"]
    ini += ["echo ==GENS", "e -o 70000-73777", "echo ==END", "quit"]
    open(d + "/run.ini", "w", encoding="utf-8").write("\n".join(ini) + "\n")
    return subprocess.Popen(["timeout", "50", BESM6, "run.ini"], cwd=d, stdin=subprocess.DEVNULL,
                            stdout=open(d + "/out.txt", "w"), stderr=subprocess.STDOUT)


procs = [(n, run(k, c)) for k, (n, c) in enumerate(CASES.items())]
for k, (n, p) in enumerate(procs):
    p.wait()
    text = open("%s/%d/out.txt" % (work, k), encoding="utf-8", errors="replace").read()
    subprocess.run("rm -f %s/%d/disk?.bin" % (work, k), shell=True)
    print("== " + n)
    if "==END" not in text:
        print("НЕТ КОНЦА ПРОГОНА")
        continue
    reg, mem, gens = re.split(r"==REG|==MEM|==GENS|==END", text)[-4:-1]
    r = {m[0]: int(m[1].replace(" ", ""), 8) for m in re.findall(r'"([^"]+)":\s+([0-7 ]+)', reg)}
    m = {int(a, 8): int(re.sub(r"\D", "", w), 8)
         for a, w in re.findall(r"(?m)^([0-7]{3,5}):\s+([0-7 ]+?)\s*$", mem)}
    if r["СчАС"] != 0o70000:
        if r["СчАС"] == addr("НЕТД"):
            print("отказ: диск не найден (НЕТД)")
            continue
        at = r["М5"]
        print("отказ, сообщение %s:" % name(at))
        for a in range(at, at + 6):
            print("  " + format(m.get(a, 0), "048b").replace("0", ".").replace("1", "#"))
        continue
    print("ГЕНС: " + " ".join("М%o=%s" % (i, name(r["М%o" % i])) for i in range(1, 16)))
    print("М21=%05o" % r["М21"])
    for a in sorted(m):
        if not 0o2000 <= a < 0o3000:
            print("%05o %016o" % (a, m[a]))
    # повторы предыдущего слова SIMH не печатает; в 71740-72000 ВЫЗОВД кладет параметры варианта
    got = {int(a, 8): int(re.sub(r"\D", "", w), 8)
           for a, w in re.findall(r"(?m)^(7[0-7]{4}):\s+([0-7 ]+?)\s*$", gens)}
    for a in range(0o70001, 0o74000):
        got.setdefault(a, got[a - 1])
    bad = [a for a, w in enumerate(zone(0o551) + zone(0o552), 0o70000)
           if got[a] != w and not 0o71740 <= a <= 0o72000]
    print("зоны ГЕНС: " + ("прочитаны верно" if not bad else "НЕ ТЕ с %05o" % bad[0]))
