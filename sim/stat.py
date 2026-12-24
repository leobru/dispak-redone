#!/usr/bin/env python3
"""Почасовая статистика (НОМБОБ - СТАТ1С - СТАТ2С - НОМБОБ) при заданных дате и времени.

    sim/stat.py ОБРАЗ КАТАЛОГ_TAB КАТАЛОГ_ПРОГОНА > протокол

В каждом случае система загружается, подставляются ГОД, ВРЕМЯ и счетчики
сбоев, ВРЕЗП доводится до переполнения, и разрядом 26 ШКИВ вызывается НОМБОБ.
Его лист каждый раз другой, поэтому останов - на резидентном ОТКАЗН, куда он
уходит в конце с Е26 на сумматоре. В протоколе - ячейки ОС на останове и слова зон статистики
(30-67 тома 2053), измененные за прогон, кроме счетчиков времени, наработки МБ и сбоев телетайпа.
Случаи CHAIN идут друг за другом на одном диске, SECOND - на диске после них с
испорченной и с почти полной зоной.
"""
import concurrent.futures as cf
import os
import re
import struct
import subprocess
import sys
import time

image, tabs, run = map(os.path.abspath, sys.argv[1:4])
sim = os.path.dirname(os.path.abspath(__file__))
LAT = str.maketrans("ABCEHKMOPTXY", "АВСЕНКМОРТХУ")
Z, M48 = 1032, (1 << 48) - 1


def table(name):
    res = {}
    for line in open(f"{tabs}/{name}.tab", encoding="utf-8", errors="replace"):
        a, _, n, *_ = line.split()
        res.setdefault(n.upper().translate(LAT), int(a, 8))
    return res


disp, zone = table("disp70"), table("sostav")
mott = table("mott")
bcd = lambda n: n // 10 << 4 | n % 10


def date(d, m, y, mach):                # разряды ГОД: число 35-30, месяц 29-25, год 24-21 (единицы) и 20-17, машина 3-1
    return bcd(d) << 29 | bcd(m) << 24 | y % 10 << 20 | y // 10 << 16 | mach


HOUR = 0o537440
DAY = 0o203654 << 6                     # СУТКИ в СТАТ1С
D = lambda name, d, m, y, t: (name, {"date": (d, m, y), "ВРЕМЯ": t})
DATES = [D("час", 5, 3, 82, HOUR * 9), D("конец суток", 5, 3, 82, DAY + 100)]
DATES += [D(f"{d:02}.{m:02}.{y}", d, m, y, DAY + 5) for d, m, y in (
    (9, 3, 82), (19, 11, 82), (29, 1, 82), (30, 3, 82), (30, 4, 82), (31, 1, 82), (30, 9, 82), (31, 10, 82), (28, 2, 82),
    (28, 2, 84), (29, 2, 84), (31, 12, 82), (31, 12, 89), (31, 12, 99))]
BOBS = [(0o7777 - i) << 30 | 5 + i for i in range(16)]
CHAIN = [("сбои", {"date": (6, 3, 82), "ВРЕМЯ": HOUR * 9, "ОБРМБ": range(1, 9), "СБОИМБ": range(0o400001, 0o400021),
                   "СТУСТР+6": [0o11], "СТУСТР+7": [0o22], "СТМГ": range(1 << 45, (1 << 45) + 3), "СТМД": range(0o1001, 0o1021)}),
         ("замена бобин", {"date": (6, 3, 82), "ВРЕМЯ": HOUR * 11, "СТМД": BOBS}),
         ("те же бобины", {"date": (6, 3, 82), "ВРЕМЯ": HOUR * 12, "СТМД": BOBS})]
SECOND = [D("порча", 7, 3, 82, HOUR * 9),
          ("полная", {"date": (6, 3, 82), "ВРЕМЯ": HOUR * 13, "СТМГ": range(1 << 45, (1 << 45) + 6)})]
CELLS = [("ГОД", 1), ("СТЗОН", 1), ("ОАС", 1), ("ПРЕДЕЛ", 1), ("ВРЕЗП", 1), ("ОБРМБ", 8),
         ("СБОИМБ", 16), ("СТУСТР", 10), ("СТМГ", 32), ("СТМД", 64), ("АЗУ", 2), ("ШКТАС", 5)]
addr = lambda n: (disp.get(n) or mott[n])
stop, E26, STOPS = disp["ОТКАЗН"], 1 << 25, 12


# При загрузке ОС берет дату и время хоста: ночью у нее другие сутки статистики (пусть
# всегда полдень), а дата остается в словах 0 и 016 зон (в протоколе - нули).
UTC = time.gmtime()
NOON = f"XXX{UTC.tm_hour - 12:+d}"
TODAY = bcd(UTC.tm_mday) << 5 | bcd(UTC.tm_mon)


def session(name, c, img):
    base = open(f"{sim}/boot.ini", encoding="utf-8").read().split("echo ### BOOTED")[0]
    ex = ["echo ### BOOTED", "br %o" % stop]
    for k, v in c.items():
        if k == "date":
            ex += [f"d {addr('ГОД'):o} {date(*v, 3):o}"]
            continue
        k, _, off = k.partition("+")
        for i, w in enumerate(v if not isinstance(v, int) else [v]):
            ex += [f"d {addr(k) + int(off or 0) + i:o} {w:o}"]
    ex += [f"d {addr('ВРЕЗП'):o} 3777777777777777", f"d {addr('ШКИВ'):o} {E26:o}"]
    for _ in range(STOPS):          # на ОТКАЗН приходят и другие нерезиденты
        ex += ["step 3000000", "echo == ОСТАНОВ", "ex pc,acc"]
        ex += [f"ex -o {addr(k):o}-{addr(k) + c - 1:o}" for k, c in CELLS]
    ini = f"{run}-{name}.ini"
    open(ini, "w", encoding="utf-8").write(base + "\n".join(ex + ["quit"]) + "\n")
    p = subprocess.Popen(["sh", "-ec", '. "$here/setup.sh"; : > input.txt; exec timeout 40 "$besm6" boot.ini < /dev/null > sim.out 2>&1'],
                         env={**os.environ, "TZ": NOON, "IMAGE": img, "RUNDIR": f"{run}-{name}", "here": sim, "ini": ini})
    log = f"{run}-{name}/sim.out"
    while p.poll() is None:             # SIMH иногда не завершается после Goodbye (диски уже закрыты)
        time.sleep(0.3)
        if os.path.exists(log) and b"Goodbye" in open(log, "rb").read()[-200:]:
            time.sleep(0.5)
            p.terminate()
            p.wait()
    assert b"Goodbye" in open(log, "rb").read()[-200:], f"{name}: прогон не кончился"
    return open(f"{run}-{name}/sim.out", encoding="utf-8", errors="replace").read().split("### BOOTED", 1)[1]


def disk(p):
    d = open(p, "rb").read()
    return [w & M48 for w in struct.unpack(f"<{len(d) // 8}Q", d)]


zone_stmd = 0o700                       # СТМД в зоне статистики
TIME = {zone[n] + i for n, c in (("СМЕ", 7), ("ВРТАС", 0o100), ("ОСДВ", 1), ("СЧЕТЧ", 1), ("НАРМБ", 8), ("СБТКВУ", 1)) for i in range(c)}


def report(name, c, img):
    out = [f"#### {name}"]
    names = {addr(k) + i: f"{k}+{i}" for k, c_ in CELLS for i in range(c_)}
    for body in session(name, c, img).split("== ОСТАНОВ")[1:]:
        pc, acc = (int(re.search(rf"{x}:\s+([0-7 ]+)", body)[1].replace(" ", ""), 8) for x in ("PC", "ACC"))
        if (pc, acc) == (stop, E26) and not re.search(rf"^{addr('ВРЕЗП'):o}:.*[1-7]", body, re.M):
            break
    else:
        raise SystemExit(f"{name}: НОМБОБ не кончил")
    last = ""
    for line in body.splitlines():
        if m := re.match(r"([0-7]+): thru ([0-7]+): same as above", line):
            cells = range(int(m[1], 8), int(m[2], 8) + 1)
        elif m := re.match(r"([0-7]{3,5}):\s+([0-7 ]+)$", line):
            last, cells = m[2].replace(" ", ""), [int(m[1], 8)]
        else:
            continue
        out += [f"{names[a]} {last}" for a in cells if int(last, 8)]
    a, b = disk(img), disk(f"{run}-{name}/2053.bin")
    for z in range(0o34, 0o74):
        for i in range(8, Z):
            if a[z * Z + i] != b[z * Z + i] and i - 8 not in TIME:
                w = b[z * Z + i]
                if i - 8 == zone_stmd + 7:      # системный диск: число обменов зависит от времени
                    w &= ~(0o7777 << 24)
                if i - 8 in (0, 0o16) and w >> 24 & 0o3777 == TODAY and w >> 16 & 0o377 != c["date"][2] % 10 << 4 | c["date"][2] // 10:
                    w &= ~(0o1777777 << 16)
                out.append(f"зона {z - 4:o} {i - 8:04o} {w:016o}")
    return out


def damaged(name):                      # диск после CHAIN: зона 30 без ключа или рабочая зона почти полна
    p = f"{run}-{name}.bin"
    d = bytearray(open(f"{run}-{CHAIN[-1][0]}/2053.bin", "rb").read())
    cur = zone.get("СПЕЦ", 0)
    for z in range(0o34, 0o74):
        at = lambda i: (z * Z + 8 + i) * 8
        old = d[at(0):at(1024)]
        if name == "порча" and z == 0o34:
            struct.pack_into("<Q", d, at(zone["КЛЮЧСТ"]), 1 << 49)
        spec = struct.unpack_from("<Q", d, at(cur))[0]
        if name == "полная" and spec & 0o1777:
            struct.pack_into("<Q", d, at(cur), spec & ~0o1777 | 0o1775)
        if d[at(0):at(1024)] != old:    # контрольная сумма зоны в словах 3 и 7
            cs = 0
            for w in struct.unpack("<1024Q", d[at(0):at(1024)]):
                cs += w & M48
                cs = (cs & M48) + (cs >> 48)
            for i in (-5, -1):
                struct.pack_into("<Q", d, at(i), struct.unpack_from("<Q", d, at(i))[0] & ~M48 | cs)
    open(p, "wb").write(d)
    return p


def chain():
    out, img = [], image
    for n, c in CHAIN:
        out.append(report(n, c, img))
        img = f"{run}-{n}/2053.bin"
    return out + [report(n, c, damaged(n)) for n, c in SECOND]


with cf.ThreadPoolExecutor(5) as pool:
    tail = pool.submit(chain)
    res = list(pool.map(lambda t: report(*t, image), DATES)) + tail.result()
for r in res:
    print(*r, sep="\n")
