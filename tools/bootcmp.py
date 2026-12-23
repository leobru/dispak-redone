#!/usr/bin/env python3
"""Состояние машины после загрузки ОС двумя образами: память, барабаны, диск.

    tools/bootcmp.py СТАРЫЙ.bin НОВЫЙ.bin [--set АДРЕС=СЛОВО] [--bits АДРЕС=СЛОВО]
                     [--key N=СЛОВО] [--then N=СЛОВО] [--at АДРЕС[,АДРЕС]] [--tag ИМЯ] [--ini ФАЙЛ]

Грузит оба образа до выхода из генерации (sim/boot.ini, останов по адресу --at:
вых777 ГЕНСа в старом и новом образе, без него - до "### BOOTED"), печатает
отличия слов памяти, зон барабанов и диска 2053 и последние строки пульта.
--set меняет слово таблицы конфигурации ГЕНСа ('71740'-'71777'), --bits добавляет
в него разряды - в обеих копиях образа: так проверяются ветви генерации, которых
нет в обычной конфигурации. --key - тумблерный регистр до пуска, --then - после
останова, с продолжением. Адреса и слова восьмеричные. Прогоны в build/run-bc*.
"""
import argparse
import os
import re
import struct
import subprocess

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
Z = 1032                    # слов в зоне образа: 8 служебных и 1024
CONFIG_ZONE = 0o754         # зона конфигураций 0750, в 2053.bin на 4 зоны дальше
VARIANTS = 16               # по 040 слов на вариант, меняются все
M48 = (1 << 48) - 1


def words(p):
    d = open(p, "rb").read()
    return struct.unpack(f"<{len(d) // 8}Q", d[:len(d) // 8 * 8])


def start(img, tag, a, at):
    d = bytearray(open(img, "rb").read())
    at_word = lambda i: (CONFIG_ZONE * Z + i) * 8
    get = lambda i: struct.unpack_from("<Q", d, at_word(i))[0]
    put = lambda i, v: struct.pack_into("<Q", d, at_word(i), get(i) & ~M48 | v)
    for lst, orr in ((a.set, 0), (a.bits, 1)):
        for s in lst:
            adr, val = (int(x, 8) for x in s.split("="))
            for i in range(8 + adr - 0o71740, Z, 0o40)[:VARIANTS]:
                put(i, val | (get(i) & M48 if orr else 0))
    if a.set or a.bits:
        cs = 0              # контрольная сумма зоны в словах 3 и 7
        for i in range(8, Z):
            cs += get(i) & M48
            cs = (cs & M48) + (cs >> 48)
        put(3, cs)
        put(7, cs)
    tmp, ini = (f"{TOP}/build/tmp/bc{tag}.{e}" for e in ("bin", "ini"))
    open(tmp, "wb").write(d)
    t = open(a.ini, encoding="utf-8").read().split("echo ### BOOTED")[0]
    if a.key:               # тумблерный регистр: --key 3=10
        t = t.replace("run 2000\n", "".join(f"d {k.replace('=', ' ')}\n" for k in a.key) + "run 2000\n")
    if at:                  # память снимается до ответа ОС на ВРЕ
        t = t.replace("run 2000\n", f"br {at}\nrun 2000\n"
                      + "".join(f"d {k.replace('=', ' ')}\ngo\n" for k in a.then) + "ex state\n").replace('expect -r "BPEMЯ:.*\\n"\n', "")
    open(ini, "w", encoding="utf-8").write(t + "echo ### MEM\nex 0-377777\nquit\n")
    rd = f"{TOP}/build/run-bc{tag}"
    env = dict(os.environ, IMAGE=tmp, RUNDIR=rd, here=f"{TOP}/sim", ini=ini)
    return rd, subprocess.Popen(
        ["sh", "-ec", '. "$here/setup.sh"; : > input.txt; '
         'timeout ${TIMEOUT:-60} "$besm6" boot.ini > ex.txt 2>&1 < /dev/null'], env=env)


def memory(rd):
    mem, last = {}, 0
    for l in open(f"{rd}/ex.txt", errors="replace").read().split("### MEM", 1)[1].split("\n"):
        m = re.match(r"([0-7]+):\s+(.*\S)", l)
        t = re.match(r"([0-7]+): thru ([0-7]+): same", l)
        if t:
            for k in range(int(t[1], 8), int(t[2], 8) + 1):
                mem[k] = last
        elif "same as above" in l:
            mem[int(m[1], 8)] = last
        elif m:
            last = mem[int(m[1], 8)] = m[2]
    return mem


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("old")
    ap.add_argument("new")
    ap.add_argument("--set", action="append", default=[])
    ap.add_argument("--bits", action="append", default=[])
    ap.add_argument("--key", action="append", default=[])
    ap.add_argument("--then", action="append", default=[])
    ap.add_argument("--at", default="")
    ap.add_argument("--tag", default="")
    ap.add_argument("--ini", default=f"{TOP}/sim/boot.ini")
    a = ap.parse_args()
    at = (a.at.split(",") * 2)[:2]
    runs = [start(a.old, a.tag + "1", a, at[0]), start(a.new, a.tag + "2", a, at[1])]
    rc = [p.wait() for _, p in runs]
    r1, r2 = (r for r, _ in runs)
    print("завершение:", *rc)
    for r in (r1, r2):
        t = open(f"{r}/ex.txt", errors="replace").read().split("### MEM")
        print("--- пульт", *[l.rstrip()[:90] for l in t[0].split("\n")][-10:-1], sep="\n   ")
        if len(t) < 2:
            return print("не загрузилась:", r)
    m1, m2 = memory(r1), memory(r2)
    df = [k for k in sorted(set(m1) | set(m2)) if m1.get(k) != m2.get(k)]
    print(f"память: отличается слов {len(df)}")
    pages = {}
    for k in df:
        pages.setdefault(k >> 10, []).append(k)
    for p, ks in pages.items():
        print(f"  лист {p:o}: {len(ks)}")
        for k in ks[:12 if len(ks) < 200 else 0]:
            print(f"    {k:06o}  {m1.get(k)}  {m2.get(k)}")
    for f in ("drum1x.bin", "drum2x.bin", "2053.bin"):
        w1, w2 = words(f"{r1}/{f}"), words(f"{r2}/{f}")
        zs = {}
        for i, (x, y) in enumerate(zip(w1, w2)):
            if x != y:
                zs.setdefault(i // Z, []).append(i % Z)
        print(f"{f}: слов {len(w1)}/{len(w2)}, отличаются зоны",
              " ".join(f"{z:o}({len(v)})" for z, v in zs.items()) or "- нет")


main()
