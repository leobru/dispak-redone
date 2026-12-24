#!/usr/bin/env python3
"""Первое расхождение хода команд ядра в двух прогонах на разных раскладках ДИСП70.

    tools/pcdiff.py --trace ОБРАЗ ФАЙЛ [АДРЕС] 'КОМАНДА'  напр. 'sim/run.sh sim/prime.job'
    tools/pcdiff.py ФАЙЛ_А TAB_А ФАЙЛ_Б TAB_Б [СКОЛЬКО]

--trace выполняет сценарий из sim/ на копии эмулятора build/simh-trace и пишет ход
команд ядра (без ЖДУ, до 40 млн команд = 640 МБ; с АДРЕСОМ, восьмеричным, - до первого
прихода на него): по 16 байт на команду - адрес с признаком правой 0100000, М17, РК,
сумматор до нее. TAB - disp70.tab своей раскладки. Адреса ДИСП70 сравниваются как «метка+смещение», вне ДИСП70 -
как есть. После расхождения (прерывание пришло в другой момент) ищется, где ход
снова сошелся; печатаются места, где разошлись надолго или сумматор стал другим.
"""
import bisect
import os
import re
import subprocess
import sys

import numpy as np

T = np.dtype([("pc", "<u2"), ("m17", "<u2"), ("rk", "<u4"), ("acc", "<u8")])


TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
DIR = f"{TOP}/build/simh-trace"
AT = "    nextpc = ADDR(PC + 1);\n    if (RUU & RUU_RIGHT_INSTR) {"
HOOK = """    {   static FILE *pf; static int st, stop = -1; static uint32 cnt;
        struct { uint16 pc, m17; uint32 rk; t_value acc; } r;
        if (!st) { char *n = getenv ("PC_OUT"), *e = getenv ("PC_STOP"); st = 2;
            if (e && *e) stop = strtol (e, 0, 8); if (n && (pf = fopen (n, "wb"))) st = 1; }
        if (st == 1 && IS_SUPERVISOR (RUU) && (PC < 04436 || PC > 04440) && cnt < 40000000) {
            r.pc = PC | ((RUU & RUU_RIGHT_INSTR) ? 0100000 : 0); r.m17 = M[017]; r.rk = RK; r.acc = ACC & BITS48; ++cnt;
            fwrite (&r, sizeof r, 1, pf); if (PC == stop) { fclose (pf); st = 2; }
        }
    }
"""


def trace(image, out, *cmd):
    exe = f"{DIR}/BIN/besm6"
    if not os.path.exists(exe):
        src = os.path.expanduser("~/git/besm6/simh")
        os.makedirs(DIR, exist_ok=True)
        subprocess.run(f"git -C {src} ls-files -z | tar -C {src} --null -T - -cf - | tar xf - -C {DIR}", shell=True, check=True)
        p = f"{DIR}/BESM6/besm6_cpu.c"
        s = open(p, encoding="utf-8").read()
        assert s.count(AT) == 1
        open(p, "w", encoding="utf-8").write(s.replace(AT, HOOK + AT))
        with open(f"{DIR}.log", "w") as log:
            subprocess.run(["make", "-j4", "-C", DIR, "besm6"], check=True, stdout=log, stderr=log)
    env = dict(os.environ, BESM6=exe, IMAGE=os.path.abspath(image), PC_OUT=os.path.abspath(out),
               PC_STOP=cmd[0] if len(cmd) > 1 else "", RUNDIR=f"{TOP}/build/run-trace-{os.getpid()}")
    subprocess.run(cmd[-1], shell=True, cwd=TOP, env=env)


def tab(p):
    d = {}
    for l in open(p, encoding="utf-8"):
        q = l.split()
        if len(q) > 2 and re.fullmatch("[0-7]{5}", q[0]):
            d.setdefault(q[2], int(q[0], 8))
    return d


def main():
    fa, ta, fb, tb = sys.argv[1:5]
    lim = int(sys.argv[5]) if len(sys.argv) > 5 else 15
    ta, tb = tab(ta), tab(tb)
    common = sorted((v, k) for k, v in ta.items() if k in tb and 0o200 <= v < 0o5200)
    keys = [v for v, _ in common]
    # А -> раскладка Б
    m = np.arange(65536, dtype=np.uint16)
    for a in range(0o200, 0o5176):
        i = bisect.bisect_right(keys, a) - 1
        if i >= 0:
            m[a] = tb[common[i][1]] + a - keys[i]
    m[32768:] = m[:32768] | 32768
    inv = {}
    for k, v in sorted(tb.items(), key=lambda x: x[1]):
        inv.setdefault(v, k)
    ik = sorted(inv)

    def name(pc):
        a = pc & 0o77777
        i = bisect.bisect_right(ik, a) - 1
        s = f"{a:05o}{'п' if pc >> 15 else 'л'}"
        return s + (f" {inv[ik[i]]}+{a - ik[i]}" if a < 0o5200 and i >= 0 else "")

    A, B = np.fromfile(fa, T), np.fromfile(fb, T)
    pa, pb = m[A["pc"]], B["pc"]
    print(len(A), len(B))
    i = j = 0
    shown = 0
    while i < len(pa) and j < len(pb) and shown < lim:
        n = min(len(pa) - i, len(pb) - j, 1 << 20)
        ne = np.nonzero(pa[i:i + n] != pb[j:j + n])[0]
        if not len(ne):
            i, j = i + n, j + n
            continue
        i, j = i + int(ne[0]), j + int(ne[0])
        W, S = 40, 6000
        seq = {}
        for x in range(0, min(S, len(pa) - i - W)):
            seq.setdefault(pa[i + x:i + x + W].tobytes(), x)
        best = None
        for y in range(0, min(S, len(pb) - j - W)):
            x = seq.get(pb[j + y:j + y + W].tobytes())
            if x is not None and (best is None or x + y < sum(best)):
                best = (x, y)
                if y > sum(best):
                    break
        print(f"@{i}/{j}: после {name(int(pb[j - 1]))} А {name(int(pa[i]))} Б {name(int(pb[j]))}"
              f"  сумматор {int(A['acc'][i]):016o} {int(B['acc'][j]):016o} сошлись через {best}")
        shown += 1
        if best is None:
            break
        i, j = i + best[0], j + best[1]


if sys.argv[1:2] == ["--trace"]:
    trace(*sys.argv[2:])
else:
    main()
