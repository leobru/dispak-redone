#!/usr/bin/env python3
"""Какие команды Э64 проходят колоды sim/e64deck.py.

    tools/e64cover.py          прогон колод, затем список непройденных команд
                               листинга build/lst/e64.lst
    tools/e64cover.py --list   только список по прошлому прогону

Считает копия эмулятора build/simh (исходники - SIMH=~/git/besm6/simh, сам он
не меняется) со вставкой HOOK. Нерезидент может работать в любом листе, поэтому
команда засчитывается, если подряд не меньше 6 команд совпали с листингом по
смещению в листе, регистру и коду операции.
"""
import concurrent.futures as cf
import glob
import os
import re
import shutil
import subprocess
import sys

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
WORK = f"{TOP}/build/cover"
# Последняя альтернатива - заполнитель правой половины слова ("00 22" без адреса).
HEAD = re.compile(r'^(\d\d) (\d\d \d{5}|\d\d  \d{4}|\d{3} \d{4}|\d\d |\d\d$)')


def listing():
    """{(адрес, половина): (регистр и код операции, строка исходника)}"""
    res, addr, half = {}, None, 0
    for ln in open(f"{TOP}/build/lst/e64.lst", encoding="utf-8"):
        ln = ln.rstrip("\n")
        if "‾" in ln[:31] or "_" in ln[:31]:
            continue
        a = ln[25:30]
        if re.fullmatch(r"[0-7]{5}", a):
            addr, half = int(a, 8), 0
        elif addr is None:
            continue
        else:
            half = 1
        m = HEAD.match(ln[31:])
        if not m:
            continue
        f = ln[31:].split()
        op = int(f[1], 8) << 3 if len(f[1]) == 2 else int(f[1], 8) & 0o77
        res[addr, half] = (int(f[0], 8) << 8 | op, ln[49:].strip())
    return res


HOOK = r"""
    {   /* tools/e64cover.py */
        static short want[65536]; static char hit[65536];
        static int init, n, last[6], mask = 01777; static FILE *out;
        int k, i;
        if (! init) {
            FILE *f = fopen (getenv ("COVER_TAB"), "r"); int key, val;
            init = 1;
            if (getenv ("COVER_FULL")) mask = 077777;     /* модуль длиннее листа */
            while (f && fscanf (f, "%d %d", &key, &val) == 2) want[key] = val + 1;
            if (f) fclose (f);
            out = fopen (getenv ("COVER_OUT"), "w");
        }
        k = (PC & mask) << 1 | ((RUU & RUU_RIGHT_INSTR) ? 1 : 0);
        if (want[k] == (reg << 8 | opcode) + 1) {
            last[n++ % 6] = k;
            if (n >= 6) for (i = 0; i < 6; i++) if (! hit[last[i]]) {
                hit[last[i]] = 1;
                fprintf (out, "%05o %d\n", (last[i] >> 1) + (mask == 01777 ? 010000 : 0), last[i] & 1);
                fflush (out);
            }
        } else n = 0;
    }
"""


def simulator():
    """Путь к копии эмулятора со счётчиком; собирается один раз."""
    d = f"{TOP}/build/simh"
    exe = f"{d}/BIN/besm6"
    if os.path.exists(exe):
        return exe
    src = os.environ.get("SIMH", os.path.expanduser("~/git/besm6/simh"))
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    subprocess.run(f"git -C {src} ls-files -z | tar -C {src} --null -T - -cf - | tar xf - -C {d}",
                   shell=True, check=True)
    cpu = f"{d}/BESM6/besm6_cpu.c"
    text = open(cpu, encoding="utf-8").read()
    mark = "    if (trace_counter && PC != 04440) {"
    assert text.count(mark) == 1
    open(cpu, "w", encoding="utf-8").write(text.replace(mark, HOOK + mark))
    with open(f"{TOP}/build/simh.log", "w") as log:
        subprocess.run(["make", "-C", d, "besm6"], check=True, stdout=log, stderr=log)
    return exe


def run(deck, exe):
    name = os.path.basename(deck)[:-4]
    d = f"{WORK}/{name}/sim"
    os.makedirs(d)
    for f in glob.glob(f"{TOP}/sim/*.sh") + glob.glob(f"{TOP}/sim/*.ini") + [f"{TOP}/sim/boot_dispak.b6"]:
        shutil.copy(f, d)
    out = f"{WORK}/{name}.hit"
    env = dict(os.environ, IMAGE=f"{TOP}/build/2053.bin", TIMEOUT="120", BESM6=exe,
               COVER_TAB=f"{WORK}/table", COVER_OUT=out)
    log = subprocess.run([f"{d}/run.sh", deck], env=env, capture_output=True).stdout
    open(f"{WORK}/{name}.log", "wb").write(log)
    return name, b"### PRINTED" in log, {(int(a, 8), int(h)) for a, h in map(str.split, open(out))}


def main():
    code = listing()
    save = f"{WORK}/hit.txt"
    if "--list" not in sys.argv:
        shutil.rmtree(WORK, ignore_errors=True)
        os.makedirs(WORK)
        subprocess.run([f"{TOP}/sim/e64deck.py", WORK], check=True)
        with open(f"{WORK}/table", "w") as f:
            for (a, h), c in code.items():
                f.write(f"{(a & 0o1777) << 1 | h} {c[0]}\n")
        exe = simulator()
        decks = sorted(glob.glob(f"{WORK}/*.job"))
        hit = set()
        with cf.ThreadPoolExecutor(min(len(decks), max(1, os.cpu_count() - 2))) as ex:
            for name, ok, h in ex.map(lambda p: run(p, exe), decks):
                print(f"#### {name}: {len(h)} команд{'' if ok else ', ПРОГОН НЕ КОНЧИЛСЯ'}")
                hit |= h
        open(save, "w").write("".join(f"{a:05o} {h}\n" for a, h in sorted(hit)))
    hit = {(int(a, 8), int(h)) for a, h in (ln.split() for ln in open(save))}
    code = {k: c for k, c in code.items() if c[1]}
    print(f"### пройдено {len(hit & code.keys())} из {len(code)}")
    for k in sorted(code):
        if k not in hit:
            print(f"{k[0]:05o}{'ЛП'[k[1]]} {code[k][1]}")


if __name__ == "__main__":
    main()
