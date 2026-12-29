#!/usr/bin/env python3
"""Пакеты МД 29 Мбайт под SIMH: обмен, сдвиги, отказы (задачи - sim/md29deck.py).

    tools/md29check.py [ОБРАЗ] [--debug]     каталог прогона - build/run-md29

Признак 29 Мбайт ОС берет не от устройства, а из конфигурации (УСТРМД ГЕНСа): в 2053.bin
это линейка 0 4-го направления, поэтому в SIMH нужно set md4 EC-5061. На md40 - живой том
2248 (копия, только чтение), на md41 - пустой 2101, на md03 - пустой 2102 (7,25 Мбайт).
Рядом идет сценарий sim/ritm29.scr: РИТМ пишет текст на другой том (build/run-ritm29).
Прочитанное сверяется с файлами томов, записанное ищется по всему тому. --debug - обмен
4-го направления в log.txt.
"""
import os
import re
import shutil
import subprocess
import sys

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [f"{TOP}/tools", f"{TOP}/sim"]
import md29deck as deck
from mkarch import M48, ZONE, load

RUN = f"{TOP}/build/run-md29"
PHYS = 4
DISKS = os.environ.get("DISKS", os.path.expanduser("~/git/besm6.github.io/download/disks"))


def simulate(image, debug):
    os.makedirs(f"{TOP}/build/tmp", exist_ok=True)
    ini = f"{TOP}/build/tmp/md29.ini"
    t = open(f"{TOP}/sim/prik.ini", encoding="utf-8").read()
    # alt2048.bin - это и есть том 2248, на устройстве 7,25 Мбайт он тут не нужен
    t, n = re.subn(r"(?m)^attach -e md02 .*$", "set md4 EC-5061\nattach -e -r md40 2248.bin\nattach -n md41 2101.bin\nattach -n md03 2102.bin", t)
    assert n == 1
    jobs = ["md29", *(f"md29o{i}" for i, _ in enumerate(deck.errors(), 1))]
    t += "".join(f'send "{s}\\r"\nstep 20000000\n' for s in ("СМЕ 1", "ДАТ 1912", "ВРЕ 1200"))
    t += "d 6 10\nd 5 1\nset cpu req\nstep 20000000\n"          # ONL A0
    if debug:
        t += "set md4 debug\nset cpu nodebug\n"
    for j in jobs:
        t += f"det fs0\nat -t fs0 {j}.job\nd 6 1\nd 5 10\nset cpu req\nstep {250000000 if j == 'md29' else 60000000}\n"
    open(ini, "w", encoding="utf-8").write(t + 'send "СКВ\\r"\nstep 20000000\ndet all\nquit\n')
    env = dict(os.environ, RUNDIR=RUN, IMAGE=image, here=f"{TOP}/sim", ini=ini)
    subprocess.run(["sh", "-ec", f'. sim/setup.sh; mv alt2048.bin 2248.bin; touch input.txt; '
                    f'python3 "{TOP}/sim/md29deck.py" .; timeout -k 5 90 nice "$besm6" boot.ini < /dev/null > sim.out 2>&1'], cwd=TOP, env=env)


def zone(disk, z):
    return [w & M48 for w in disk[(z + PHYS) * ZONE + 8:(z + PHYS + 1) * ZONE]]


def ritm(image):
    """Пустить сценарий РИТМа; итог - ritm_check."""
    env = dict(os.environ, RUNDIR=f"{TOP}/build/run-ritm29", IMAGE=image, TIMEOUT="60")
    return subprocess.Popen(["nice", "sim/prik.sh", "sim/ritm29.scr"], cwd=TOP, env=env, stdout=subprocess.DEVNULL)


def ritm_check():
    d = f"{TOP}/build/run-ritm29"
    text = open(f"{d}/prik.txt", encoding="utf-8", errors="replace").read()
    if "CДBИГE" not in text:
        yield "РИТМ: на З 2101 123 нет ответа ОШ. В СДВИГЕ"
    # на 29 Мбайт зона делится на 040 - ошибка РИТМа, не исправлена (errors.md): надо 0100, а не 2
    for v, want in (("2101", [2]), ("2102", [0o123])):
        disk = load(f"{d}/{v}.bin")
        have = [z for z in range(-PHYS, len(disk) // ZONE - PHYS) if any(zone(disk, z))]
        print(f"РИТМ: на {v} записаны зоны {[f'{z:o}' for z in have]}")
        if have != want:
            yield f"РИТМ: на {v} ожидались зоны {[f'{z:o}' for z in want]}"


def main():
    args = [a for a in sys.argv[1:] if a != "--debug"]
    image = os.path.abspath(args[0]) if args else f"{TOP}/build/2053.bin"
    session = ritm(image)
    simulate(image, "--debug" in sys.argv)
    session.wait()
    out = open(f"{RUN}/output.txt", encoding="utf-8", errors="replace").read()
    bad = [*ritm_check()]
    got = {}                    # заголовок -> напечатанные слова, по порядку
    for m in re.finditer(r"(?m)^ *Т\d\d+ (.*?) *$\n((?:[ 0-7]+\n)*)", out):
        got.setdefault(m[1], []).append(re.findall(r"[0-7]{16}|(?<=  )[0-7]+", re.sub(r"(?<=[0-7]{4}) (?=[0-7]{4})", "", "  " + m[2])))
    print(f"заголовков {sum(map(len, got.values()))}")
    # отказы: (номер колоды, прошел ли обмен); проходит только последняя зона пакета
    runs = out.split("*NАМЕ МD29О")[1:]
    ok = ["ОБМЕН ПРОШЕЛ" in x for x in runs]
    print("отказы:", ", ".join("обмен прошел" if "ОБМЕН ПРОШЕЛ" in x else (re.findall(r"(?m)^ (ОШ\.[^+]*?|[А-Я][А-Я. ]+?) +\+", x) or ["?"])[0] for x in runs))
    if ok != [e[4] for e in deck.ERRORS]:
        bad.append(f"отказы: обмен прошел {ok}")
    live = load(f"{DISKS}/alt2048.bin")
    for z in deck.ZONES:
        w = zone(live, z)
        want = [f"{x:016o}" for x in (w[0], w[1], w[1022], w[1023])]
        if got.get(f"ЧТ 42 {z:o}") != [want]:
            bad.append(f"2248 зона {z:o}: {got.get(f'ЧТ 42 {z:o}')} вместо {want}")
    for name, nu, zones, shifts, step, size in (("2101", deck.BIG, deck.ZONES, deck.SHIFTS, 0o40, 4000),
                                              ("2102", deck.SMALL, deck.ZONES7, deck.SHIFTS7, 1, 1000)):
        want = {z: deck.tag(nu, z) for z in zones} | {s * step + z: deck.tag(nu, z, s) for s, z in shifts}
        disk = load(f"{RUN}/{name}.bin")
        assert len(disk) == size * ZONE, len(disk)
        have = {}
        for z in range(-PHYS, size - PHYS):
            w = zone(disk, z)
            if any(w):
                have[z] = w[0]
                if w[1023] != w[0] ^ M48:
                    bad.append(f"{name} зона {z:o}: конец не от того же листа")
            s = [x & M48 for x in disk[(z + PHYS) * ZONE:(z + PHYS) * ZONE + 8]]
            n = (z + PHYS) * (1 if size == 4000 else 2)
            if (s[0] >> 36, s[4] >> 36) != (n, n + 1) or (s[1] >> 12 & 0o7777) != int(name):
                bad.append(f"{name} зона {z:o}: служебные слова {[f'{x:016o}' for x in s]}")
        print(f"{name}: записано зон {len(have)}, ожидалось {len(want)}")
        for z in sorted(set(want) | set(have)):
            if want.get(z) != have.get(z):
                bad.append(f"{name} зона {z:o}: {have.get(z, 0):016o}, ожидалось {want.get(z, 0):016o}")
    print("\n".join(bad + ["### MD29 DIFFERS" if bad else "### MD29 OK"]))
    sys.exit(bool(bad))


if __name__ == "__main__":
    main()
