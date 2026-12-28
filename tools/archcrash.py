#!/usr/bin/env python3
"""Обрыв посреди работы архива с каталогом: откатывает ли ее журнал.

    tools/archcrash.py ОБРАЗ [--at nereza:G76023] [--n 300] [--hit 2] [--step 4000] [--shots 60]

Задачи sim/arcdeck.py создают и уничтожают n каталогов. Метка НЕРЕЗЫ - обрыв при
уничтожении, метка ОБРАЗА (obraz:ДАЙЗОН) - при создании. Адрес берется из build/lst.
На проходе hit через метку том снимается каждые step команд
(build/run-fill-crash-МЕТКА-HIT/cN.bin). Для каждого нового состояния каталога (контрольные
суммы целы) печатается, открыта ли работа в журнале. Затем с каждого (не больше 4
одновременно, всего 12) ОС загружается заново: журнал откатывает работу, те же n каталогов
создаются (часть уже есть) и уничтожаются. После этого список зон должен быть цел, места не
потеряны, карта тома - сходиться с ККУС. Том свежего образа делает tools/archfill.py.
"""
import argparse
import os
import re
import shutil
import sys
from concurrent.futures import ThreadPoolExecutor
from types import SimpleNamespace

import archfill
from archfill import TOP, Volume
from mkarch import ZONE, checksum


def intact(name):
    v = Volume(name)
    for z in range(4, archfill.ZONES + 4):
        old = v.w[z * ZONE:z * ZONE + 8]
        if any(v.w[z * ZONE + 8:(z + 1) * ZONE]):
            checksum(v.w, z)
            if v.w[z * ZONE:z * ZONE + 8] != old:
                return None
    return v


def gk_zones(v):
    return [z for z, _, kind in v.kus() if kind == archfill.GK]


ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
ap.add_argument("image")
ap.add_argument("--at", default="nereza:G76023")
ap.add_argument("--tag", default="", help="к имени каталога прогона")
ap.add_argument("--n", type=int, default=300)
ap.add_argument("--hit", type=int, default=2)
ap.add_argument("--step", type=int, default=4000)
ap.add_argument("--shots", type=int, default=60)
a = ap.parse_args()
module, label = a.at.split(":")
lst = open(os.path.join(TOP, f"build/lst/{module}.lst"), encoding="utf-8", errors="replace").read()
addr = re.search(rf"(7[67]\d{{3}}) \d\d \d+ +\d+ +\d+ +\d+ {label} ", lst)[1]
job = "arcnew1" if module == "obraz" else "arcdel1"
name = f"crash-{label}-{a.hit}{a.tag}"
crash = f"break {addr}\n" + "continue\n" * a.hit + f"echo ### CRASH\nnobreak {addr}\n" + "".join(
    f"step {a.step}\n!cp 2054.bin c{i}.bin\n" for i in range(a.shots))
opt = SimpleNamespace(n=a.n, cycles=1, last=job, timeout=100)
base, run, _, p = archfill.start(a.image, name, opt, crash)
if p.wait():
    sys.exit("прогон до обрыва не закончен")
fresh = Volume(f"{base}/fresh.bin")
chosen, seen = [], []
for i in range(a.shots):
    v = intact(f"{run}/c{i}.bin")
    # Без журнала (зоны 17-46) и дублей: только то, что читает архив.
    state = v and [v.at(0, 2) >> 47, v.at(0, 3)] + [
        v.at(z, k) for z in (1, 6, 7, *gk_zones(v)) for k in range(88)]
    if v is None or state in seen:
        continue
    seen.append(state)
    print(f"c{i}: работа {'ОТКРЫТА' if v.at(0, 2) >> 47 else 'закрыта'}, свободно {v.at(6, 3)}, строк ККУС {len(v.kus())}")
    chosen.append(i)


def recover(i):
    out = f"{base}-c{i}"
    shutil.copytree(base, out, dirs_exist_ok=True)
    shutil.copy(f"{run}/c{i}.bin", f"{out}/2054.bin")
    _, r, jobs, p = archfill.start(a.image, f"{name}-c{i}", SimpleNamespace(n=a.n, cycles=1, timeout=100))
    code, last = p.wait(), f"{r}/v{len(jobs)}.bin"
    now = Volume(last) if os.path.exists(last) else None
    ok = code == 0 and now and now.sound(fresh)
    print(f"после c{i}:", "каталог цел" if ok else f"НЕ СОШЛОСЬ ({code}), свободно {now and now.at(6, 3)}", flush=True)
    return ok


with ThreadPoolExecutor(4) as pool:
    bad = not chosen or not all(list(pool.map(recover, chosen[:12])))
print("### CRASH", "FAILED" if bad else "OK")
sys.exit(bad)
