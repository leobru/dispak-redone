#!/usr/bin/env python3
"""Какие команды модулей проходят колоды sim/ИМЯdeck.py.

    tools/deckcover.py ИМЯ МОДУЛЬ[:АДРЕС]...          прогон колод, затем по
                                                      каждому модулю -
                                                      непройденные команды
    tools/deckcover.py ИМЯ МОДУЛЬ[:АДРЕС]... --list   только список по
                                                      прошлому прогону
    -q    только счёт пройденных

АДРЕС (восьм.) - где модуль работает, по умолчанию - адрес сборки (НАМ).
Оверлеи экстракодов работают в окне Э+01400:
    tools/deckcover.py ek ek2:11400 ek3:11400 ek4:11400 ek5:11400 ek6:11400 ekst:11400

Как tools/e64cover.py, но модулей несколько (до 8): оверлеи работают в одном
окне, поэтому таблица и правило засчёта (не меньше 6 команд подряд совпали с
листингом по смещению в листе, регистру и коду операции) - у каждого модуля
свои. Копия эмулятора - build/simh-multi.
"""
import concurrent.futures as cf
import glob
import os
import re
import shutil
import subprocess
import sys

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from e64cover import HEAD  # noqa: E402

HOOK = r"""
    {   /* tools/deckcover.py */
        static short want[8][2048]; static char hit[8][2048];
        static int init, nmod, n[8], last[8][6]; static FILE *out;
        int k = (PC & 01777) << 1 | ((RUU & RUU_RIGHT_INSTR) ? 1 : 0), i, m;
        if (! init) {
            FILE *f = fopen (getenv ("COVER_TAB"), "r"); int mm, key, val;
            init = 1;
            while (f && fscanf (f, "%d %d %d", &mm, &key, &val) == 3) {
                want[mm][key] = val + 1;
                if (mm >= nmod) nmod = mm + 1;
            }
            if (f) fclose (f);
            out = fopen (getenv ("COVER_OUT"), "w");
        }
        for (m = 0; m < nmod; m++) {
            if (want[m][k] == (reg << 8 | opcode) + 1) {
                last[m][n[m]++ % 6] = k;
                if (n[m] >= 6) for (i = 0; i < 6; i++) if (! hit[m][last[m][i]]) {
                    hit[m][last[m][i]] = 1;
                    fprintf (out, "%d %05o %d\n", m, last[m][i] >> 1, last[m][i] & 1);
                    fflush (out);
                }
            } else n[m] = 0;
        }
    }
"""


def listing(mod):
    """НАМ и {(адрес, половина): (регистр и код операции, строка исходника)}"""
    res, addr, base = {}, None, 0
    for ln in open(f"{TOP}/build/lst/{mod}.lst", encoding="utf-8"):
        ln = ln.rstrip("\n")
        m = re.search(r"НАМ=([0-7]+)", ln)
        if m:
            base = int(m.group(1), 8)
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
        if not m or re.search(r"\s(КОНК|КОНД|ТЕКСТ)\s", ln[49:], re.I):
            continue
        f = ln[31:].split()
        op = int(f[1], 8) << 3 if len(f[1]) == 2 else int(f[1], 8) & 0o77
        res[addr, half] = (int(f[0], 8) << 8 | op, ln[49:].strip())
    return base, res


def simulator():
    d = f"{TOP}/build/simh-multi"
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
    with open(f"{TOP}/build/simh-multi.log", "w") as log:
        subprocess.run(["make", "-C", d, "besm6"], check=True, stdout=log, stderr=log)
    return exe


def run(work, deck, exe):
    name = os.path.basename(deck)[:-4]
    d = f"{work}/{name}/sim"
    os.makedirs(d)
    for f in glob.glob(f"{TOP}/sim/*.sh") + glob.glob(f"{TOP}/sim/*.ini") + [f"{TOP}/sim/boot_dispak.b6"]:
        shutil.copy(f, d)
    out = f"{work}/{name}.hit"
    env = dict(os.environ, IMAGE=f"{TOP}/build/2053.bin", TIMEOUT="120", BESM6=exe,
               COVER_TAB=f"{work}/table", COVER_OUT=out)
    log = subprocess.run([f"{d}/run.sh", deck], env=env, capture_output=True).stdout
    open(f"{work}/{name}.log", "wb").write(log)
    hits = set()
    if os.path.exists(out):
        hits = {(int(m), int(a, 8), int(h)) for m, a, h in map(str.split, open(out))}
    return name, b"### PRINTED" in log, hits


def main():
    args = [a for a in sys.argv[1:] if a != "--list"]
    name, mods = args[0], args[1:]
    work = f"{TOP}/build/cover-{name}"
    save = f"{work}/hit.txt"
    lists, shifts = [], []
    for i, m in enumerate(mods):
        m, _, load = m.partition(":")
        mods[i] = m
        lists.append(listing(m))
        shifts.append(int(load, 8) - lists[-1][0] if load else 0)
    if "--list" not in sys.argv:
        shutil.rmtree(work, ignore_errors=True)
        os.makedirs(work)
        subprocess.run([f"{TOP}/sim/{name}deck.py", work], check=True)
        with open(f"{work}/table", "w") as f:
            for i, (_, code) in enumerate(lists):
                for (a, h), c in code.items():
                    f.write(f"{i} {((a + shifts[i]) & 0o1777) << 1 | h} {c[0]}\n")
        exe = simulator()
        decks = sorted(glob.glob(f"{work}/*.job"))
        hit = set()
        with cf.ThreadPoolExecutor(min(len(decks), max(1, os.cpu_count() - 1))) as ex:
            for dn, ok, h in ex.map(lambda p: run(work, p, exe), decks):
                if not ok:
                    print(f"#### {dn}: ПРОГОН НЕ КОНЧИЛСЯ")
                hit |= h
        open(save, "w").write("".join(f"{m} {a:05o} {h}\n" for m, a, h in sorted(hit)))
    hit = {(int(m), int(a, 8), int(h)) for m, a, h in (ln.split() for ln in open(save))}
    for i, (mod, (base, code)) in enumerate(zip(mods, lists)):
        code = {k: c for k, c in code.items() if c[1]}
        mine = {(base + ((a - base - shifts[i]) & 0o1777), h) for m, a, h in hit if m == i}
        print(f"### {mod}: пройдено {len(mine & code.keys())} из {len(code)}")
        if "-q" in sys.argv:
            continue
        for k in sorted(code):
            if k not in mine:
                print(f"{mod} {k[0]:05o}{'ЛП'[k[1]]} {code[k][1]}")


if __name__ == "__main__":
    main()
