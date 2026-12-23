#!/usr/bin/env python3
"""Какие команды модуля проходит стенд на случайных данных (sim/avm.py, sim/avmd.py).

    tools/standcover.py МОДУЛЬ СТЕНД [СЛУЧАЕВ]     например: avmd sim/avmd.py 60

Стенд запускается на build/2053.bin в симуляторе с записью пройденных команд
(как в tools/e64cover.py); листинг берется из build/lst, поэтому образ и листинг
должны быть одной сборки. Печатаются непройденные команды.
"""
import glob
import os
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from cover import listing
from e64cover import simulator

mod, script = sys.argv[1:3]
base, code = listing(mod)
work = os.path.abspath("build/run-standcover")
os.makedirs(work, exist_ok=True)
for f in glob.glob(f"{work}/*.hit"):
    os.remove(f)
with open(f"{work}/table", "w") as f:
    f.writelines(f"{(a & 0o1777) << 1 | h} {c[0]}\n" for (a, h), c in code.items())
text = open(script, encoding="utf-8").read()
assert "**os.environ," in text, "стенд запускает симулятор иначе"
copy = f"{os.path.dirname(os.path.abspath(script))}/standcover.tmp.py"
try:
    with open(copy, "w", encoding="utf-8") as f:
        f.write(text.replace("**os.environ,", '**os.environ, "COVER_OUT": run + name + ".hit",'))
    subprocess.run([sys.executable, copy, "build/2053.bin", "build/tab", f"{work}/r", *sys.argv[3:]], check=True,
                   stdout=subprocess.DEVNULL, env={**os.environ, "BESM6": simulator(), "COVER_TAB": f"{work}/table"})
finally:
    os.remove(copy)
hit = set()
for name in glob.glob(f"{work}/*.hit"):
    for line in open(name):
        a, h = line.split()
        hit.add((int(a, 8) & 0o1777, int(h)))
miss = [k for k in sorted(code) if code[k][1] and (k[0] & 0o1777, k[1]) not in hit]
print("не пройдено", len(miss), "из", len(code))
for a, h in miss:
    print(f"{a:05o}{'ЛП'[h]} {code[a, h][1][:60]}")
