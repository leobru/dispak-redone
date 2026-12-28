#!/usr/bin/env python3
"""Сервисные программы архива (dispak-tools/arfa) на копии архивного тома под dispak.

    tools/archsrv.py koka ТОМ.bin                       контроль каталога областей
    tools/archsrv.py mdupla ТОМ.bin НОВЫЙ.bin [--as-is] уплотнение корневого тома
    tools/archsrv.py prorva ТОМ.bin КАТ.bin ОБЛ.bin     перенос областей на рабочий том
    ... --fill                                          сначала заполнить области случайными словами

ТОМ.bin - корень архива 2054 с копиями каталогов на нем же (tools/mkarch.py, tools/archfill.py), сам он не
меняется. После mdupla и prorva содержимое каждой области сверяется с исходным по каталогам.
МДУПЛА берется с 2113 с одной исправленной командой: поиск тома (isarch) начинается со слова 2 зоны КБОБ, иначе он
зацикливается; --as-is - без исправления. ПРОРВА берется с 2248; КАТ.bin - ее каталоги (привод 33), ОБЛ.bin -
области (привод 37).
"""
import os
import random
import shutil
import subprocess
import sys
import tempfile

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.join(TOP, "tools"))
from mkarch import M48, ZONE, checksum, load, save  # noqa: E402

DISKS = "/usr/local/share/besm6"
HEAD = "ШИФР 419900^ОЗУ {ozu}^ВРЕ 3000^РОС 0^АЦП 60^ВХО 1^ЛЕН {vols}^\n"
KOKA = HEAD.format(ozu=7, vols="50(2113)44(2054)") + "ЕВ1К000700002С0010000000501727\nЕКОНЕЦ\n"
MDUPLA = HEAD.format(ozu=15, vols="44(2113)") + """ЕВ1
К000700002
С0010000000441726
В4000
Б002054
Б002055
C {:04o} {:04o} {:04o} {:04o}
ЕКОНЕЦ
""".format(*[(0x2054 << 32 | 0x2054 << 16) >> s & 0o7777 for s in (36, 24, 12, 0)])
PRORVA = HEAD.format(ozu=32, vols="50(2248)") + """DIS 31(2054)32(2055-ЗП)33(2056-ЗП)37(2057-ЗП)40(2054-ЗП)^
ЕВ1
К000700002
С0010000000500116
В2000
БУПЛТОМ
ЕКОНЕЦ
"""
DECKS = {"koka": KOKA, "mdupla": MDUPLA, "prorva": PRORVA}
ISARCH = 0o1157                 # слиа 74000(М1) -> слиа 74002(М1)
PHYS = 4                        # физическая зона логической зоны 0


def at(w, zone, i):
    return w[(zone + PHYS) * ZONE + 8 + i] & M48


def pieces(w, zone, b):
    """Куски приписки области: [(зона, длина)]."""
    x = at(w, zone, b + 4)
    if not x >> 31 & 1:
        return [(x >> 32, at(w, zone, b + 3) & 0xffff)]
    n, i = x >> 32, 2                               # вторичная приписка, запись с тем же ключом
    key = zone << 8 | (b - 24) // 40 | (b - 24) % 40 // 13 << 5
    while at(w, n, i) >> 24 != key:
        i += at(w, n, i) & 0x7fff
        if i > 1000:
            return []
    half = []
    for j in range(1, at(w, n, i) & 0x3ff):
        half += [at(w, n, i + j) >> 24, at(w, n, i + j) & 0xffffff]
    out = []
    while half and half[0] != 0xffffff:
        h = half.pop(0)
        out.append((h >> 8, h & 0xff or half.pop(0)))
    return out


def elements(w):
    """(имя, хозяин, том) -> (зона ГК, слово) для всех элементов каталога областей."""
    gk = {1} | {at(w, 7, i) >> 32 for i in range(2, at(w, 7, 1) & 0o1777) if at(w, 7, i) & 0xffff == 0o125241}
    return {(at(w, z, b), at(w, z, b + 1) >> 24, at(w, z, b + 2) >> 32): (z, b)
            for z in sorted(gk) for b in (24 + 40 * q + 13 * e for q in range(25) for e in range(3))
            if at(w, z, b) and at(w, z, b + 3) & 0xffff}


def words(w, parts):
    return [at(w, s + j, i) for s, n in parts for j in range(n) for i in range(1024)]


def fill(w):
    """Случайные слова во все области и полная длина записанного, чтобы сверка была не о нулях."""
    r = random.Random(1)
    for z, b in elements(w).values():
        k = (z + PHYS) * ZONE + 8 + b + 11
        w[k] = w[k] & ~0xffff | at(w, z, b + 3) & 0xffff
        for s, n in pieces(w, z, b):
            for zone in range(s + PHYS, s + PHYS + n):
                for i in range(zone * ZONE + 8, (zone + 1) * ZONE):
                    w[i] = w[i] & ~M48 | r.getrandbits(48)
                checksum(w, zone)
        checksum(w, z + PHYS)


def compare(old, cat, data):
    """Области old против каталогов cat с данными на data."""
    x, y = elements(old), elements(cat)
    bad = [k for k in x if k not in y or words(old, pieces(old, *x[k])) != words(data, pieces(cat, *y[k]))]
    for k in x:
        if k in y:
            print("область", pieces(old, *x[k]), "->", pieces(cat, *y[k]), "НЕ СОВПАЛА" if k in bad else "цела")
    print(f"областей {len(x)}, стало {len(y)}, не совпало {len(bad)}; "
          f"журнал с зоны {at(old, 0, 16) >> 32:o} -> {at(cat, 0, 16) >> 32:o}")
    return bad


def run(deck, vol, fix=True, timeout=50):
    """Печать задачи и тома 2054-2057 после нее."""
    os.makedirs(os.path.join(TOP, "build/tmp"), exist_ok=True)
    with tempfile.TemporaryDirectory(dir=os.path.join(TOP, "build/tmp")) as d:
        os.mkdir(f"{d}/disks")
        w = load(os.path.join(DISKS, "2113"))
        if fix:
            i = (0o1726 + PHYS) * ZONE + 8 + ISARCH
            left = w[i] >> 24 & 0o77777 == 0o74000
            assert left or w[i] & 0o77777 == 0o74000, f"{w[i] & M48:016o}"
            w[i] += 2 << 24 if left else 2
            checksum(w, 0o1726 + PHYS)
        save(f"{d}/disks/2113", w)
        for v in range(2054, 2058):
            shutil.copy(vol, f"{d}/disks/{v}")
        with open(f"{d}/t.b6", "w") as f:
            f.write(deck)
        env = dict(os.environ, BESM6_PATH=f"{d}/disks:{DISKS}")
        with open(f"{d}/out", "wb") as f:
            try:
                subprocess.run(["nice", "dispak", "--bootstrap", "--input-encoding=utf8", "t.b6"], cwd=d, env=env,
                               stdin=subprocess.DEVNULL, stdout=f, stderr=f, timeout=timeout)
                late = ""
            except subprocess.TimeoutExpired:
                late = "\n### ПРЕДЕЛ ВРЕМЕНИ"
        with open(f"{d}/out", "rb") as f:               # зациклившаяся КОКА печатает сотни мегабайт
            text = f.read(200000).decode(errors="replace") + late
        text = "\n".join(ln.rstrip() for ln in text.splitlines() if ln.strip())
        return text, {v: load(f"{d}/disks/{v}") for v in range(2054, 2058)}


def main():
    args = [a for a in sys.argv[1:] if not a.startswith("--")]
    if not args or len(args) != {"koka": 2, "mdupla": 3, "prorva": 4}.get(args[0]):
        sys.exit(__doc__)
    old = load(args[1])
    if "--fill" in sys.argv:
        fill(old)
    os.makedirs(os.path.join(TOP, "build/tmp"), exist_ok=True)
    with tempfile.NamedTemporaryFile(dir=os.path.join(TOP, "build/tmp")) as f:
        save(f.name, old)
        text, vols = run(DECKS[args[0]], f.name, "--as-is" not in sys.argv)
    print(text)
    if "ПРЕДЕЛ ВРЕМЕНИ" in text:
        sys.exit(1)
    if args[0] == "koka":
        sys.exit("НЕ ОБНАРУЖЕНЫ" not in text)
    cat, data = (vols[2054],) * 2 if args[0] == "mdupla" else (vols[2056], vols[2057])
    save(args[2], cat)
    if args[0] == "prorva":
        save(args[3], data)
    sys.exit(bool(compare(old, cat, data)))


if __name__ == "__main__":
    main()
