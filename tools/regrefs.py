#!/usr/bin/env python3
"""Обращения к словам ДИСП70, адрес которых складывается с регистром или МОД.

    tools/regrefs.py ОБРАЗ КАТАЛОГ_TAB 'КОМАНДА'      напр.
    tools/regrefs.py build/tmp/before70.bin build/oldtab 'sim/term.sh consuls'

КОМАНДА (сценарий из sim/, понимающий BESM6, IMAGE и RUNDIR) выполняется на копии
эмулятора build/simh-regs, которая записывает в файл каждое чтение и запись без
приписки по адресам 0600-05177, если в команде стоит другой адрес. Печатаются
разные пары: место команды, метка в команде, регистры, куда попало. Если метка в команде
и слово, куда попало, не из одной таблицы, - адрес спрятан (расстояние между
чужими метками, число) и ломается при сдвиге ДИСП70. Старые, еще не сдвинутые
адреса должны соответствовать КАТАЛОГ_TAB.  REGS_ALL=3000-3003 - вместо этого все
обращения к указанным адресам, и прямые тоже; с REGS_MAP=1 - те, что с припиской.
"""
import bisect
import collections
import os
import re
import subprocess
import sys

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
SRC = os.path.expanduser("~/git/besm6/simh")
DIR = f"{TOP}/build/simh-regs"
HOOK = r"""
static void regs_watch (int addr, int wr)
{
    static FILE *f; static uint32 seen[65536]; static int off;
    uint32 h, a = RK & BITS(12);
    static int lo = 0600, hi = 05177, all, map; char *r;
    if (!f && !off && (r = getenv ("REGS_ALL"))) all = sscanf (r, "%o-%o", &lo, &hi), map = !!getenv ("REGS_MAP");
    if (off || !(M[PSW] & PSW_MMAP_DISABLE) != map || addr < lo || addr > hi) return;
    if (RK & 02000000) a = RK & BITS(15); else if (RK & 01000000) a |= 070000;
    if (a == addr && !all) return;
    if (!f) { char *n = getenv ("REGS_OUT"); if (!n || !(f = fopen (n, "a"))) { off = 1; return; } setlinebuf (f); }
    h = (PC * 0x10001u) ^ (addr * 0x9E3779B1u) ^ RK; h ^= h >> 16;
    if (seen[h & 65535] == (h | 1)) return;
    seen[h & 65535] = h | 1;
    fprintf (f, "%05o %08o %05o %c\n", PC, RK & 077777777, addr, wr ? 'w' : 'r');
}
"""


def simulator():
    exe = f"{DIR}/BIN/besm6"
    if os.path.exists(exe):
        return exe
    os.makedirs(DIR, exist_ok=True)
    subprocess.run(f"git -C {SRC} ls-files -z | tar -C {SRC} --null -T - -cf - | tar xf - -C {DIR}", shell=True, check=True)
    p = f"{DIR}/BESM6/besm6_mmu.c"
    s = open(p, encoding="utf-8").read()
    for head, wr in (("void mmu_store (int addr, t_value val)\n{\n    int matching;\n", 1),
                     ("t_value mmu_load (int addr)\n{\n    int matching = -1;\n    t_value val;\n", 0)):
        assert s.count(head) == 1, head
        s = s.replace(head, (HOOK if wr else "") + head + f"\n    regs_watch (addr & BITS(15), {wr});\n")
    open(p, "w", encoding="utf-8").write(s)
    with open(f"{DIR}.log", "w") as log:
        subprocess.run(["make", "-j4", "-C", DIR, "besm6"], check=True, stdout=log, stderr=log)
    return exe


def main():
    image, tabs, cmd = sys.argv[1:4]
    lab = {}
    for l in open(f"{tabs}/disp70.tab", encoding="utf-8"):
        f = l.split()
        if len(f) > 2 and re.fullmatch("[0-7]{5}", f[0]):
            lab.setdefault(int(f[0], 8), f[2])
    keys = sorted(lab)

    def name(a):
        i = bisect.bisect_right(keys, a) - 1
        if a < 0o600 or a > 0o5177 or i < 0:
            return f"{a:05o}"
        return lab[keys[i]] + (f"+{a - keys[i]}" if a != keys[i] else "")

    out = os.path.abspath(f"{TOP}/build/tmp/regs-{os.getpid()}.txt")
    env = dict(os.environ, BESM6=simulator(), IMAGE=os.path.abspath(image), REGS_OUT=out,
               RUNDIR=f"{TOP}/build/run-regs-{os.getpid()}")
    r = subprocess.run(cmd, shell=True, cwd=TOP, env=env, capture_output=True, text=True)
    print("*", cmd, "->", (r.stdout.strip().splitlines() or [""])[-1])
    res = collections.OrderedDict()
    for l in open(out):
        pc, rk, a, w = l.split()
        rk, a = int(rk, 8), int(a, 8)
        base = rk & 0o77777 if rk & 0o2000000 else rk & 0o7777 | (0o70000 if rk & 0o1000000 else 0)
        res.setdefault((name(base), rk >> 20, name(a), w), []).append(pc)
    for (b, m, a, w), pcs in sorted(res.items()):
        print(f"{b:>14}(М{m:o}) {'->' if w == 'w' else '<-'} {a:14} {' '.join(sorted(set(pcs))[:6])}")
    os.unlink(out)


main()
