#!/usr/bin/env python3
"""Диски архива со вторичным томом 2055 для sim/gid2.scr - gid4.scr.

    tools/archvt.py АРХИВ      из АРХИВ (tools/mkarch.py) делает
        АРХИВ-vt     срок хранения истек, том 2055 внесен (sim/gidvt.scr), область СЕКРЕТ будет вытолкнута
        АРХИВ-vt1    ОС оборвана, когда копия на 2055 сделана, а в главном каталоге область еще на месте
        АРХИВ-vt2    то же, но главный каталог уже исправлен, а отметка НОВО на 2055 не снята:
                     2054 - из более позднего снимка, 2055 - из того же, что в -vt1

Готовые диски не делаются заново, пока не изменилось ничего из того, от чего они зависят (АРХИВ-vt/key).

Два последних состояния - снимки томов через каждые STEP команд при выталкивании (gid2.scr без задач).
"""
import hashlib
import os
import shutil
import subprocess
import sys

from mkarch import M48, ZONE, aging, load

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
TVT, GK, KOB = 4 + 4, 4 + 1, 4                  # физические зоны: вторичные тома, ГК; оглавление 2055
STEP, SHOTS = 90000, 130


def run(arch, name, scr):
    d = f"{arch}-run-{name}"
    env = dict(os.environ, ARCH=os.path.abspath(arch), RUNDIR=os.path.abspath(d), TIMEOUT="100")
    for v in "IMAGE", "TTY", "TYPE":
        env.pop(v, None)
    subprocess.run([f"{TOP}/sim/prik.sh", scr], env=env, stdout=subprocess.DEVNULL, check=True)
    return d


def word(name, zone, n):
    return load(name)[zone * ZONE + 8 + n] & M48


def digest(names):
    h = hashlib.sha256()
    for n in names:
        with open(n, "rb") as f:
            h.update(hashlib.file_digest(f, "sha256").digest())
    return h.hexdigest()


def key(arch):
    """Сумма исходных данных и готовых дисков; пусто, если дисков нет."""
    disks = os.environ.get("DISKS", os.path.expanduser("~/git/besm6.github.io/download/disks"))
    h = hashlib.sha256()
    for v in 2053, 2054:                        # без служебных слов зон: в них время изготовления
        w = open(f"{arch}/{v}.bin", "rb").read()
        for z in range(0, len(w), ZONE * 8):
            h.update(w[z + 64:z + ZONE * 8])
    src = [os.environ.get("BESM6", os.path.expanduser("~/git/besm6/simh/BIN/besm6"))]
    src += [f"{disks}/{d}.bin" for d in ("krab2063", "sbor2048", "svs2048", "alt2048", "svs2113")]
    src += [f"{TOP}/sim/{n}" for n in ("prik.sh", "setup.sh", "prik.ini", "boot_dispak.b6", "gidvt.scr", "gid_sec.job", "gid2.scr")]
    src += [f"{TOP}/tools/archvt.py", f"{TOP}/tools/mkarch.py"]
    out = [f"{arch}-vt{n}/{v}.bin" for n in ("", 1, 2) for v in (2053, 2054, 2055)]
    return h.hexdigest() + digest(src + out) if all(map(os.path.exists, out)) else ""


def main(arch):
    stamp = f"{arch}-vt/key"
    if os.path.exists(stamp):
        if open(stamp).read() == key(arch):
            return
        os.remove(stamp)
    d = run(arch, "vt", f"{TOP}/sim/gidvt.scr")
    if not word(f"{d}/2054.bin", TVT, 4):
        sys.exit("том 2055 не внесен")
    shutil.copy(f"{arch}/2053.bin", d)          # с ним и были сделаны каталоги
    aging(d, f"{arch}-vt")
    shutil.copy(f"{d}/2055.bin", f"{arch}-vt")

    scr = f"{arch}-run-vt/shots.scr"
    text = open(f"{TOP}/sim/gid2.scr", encoding="utf-8").read().split("@simh attach -e md02")[0]
    text += "@simh attach -e md02 2055.bin\n@step 4000000\n"
    text += "".join(f"@step {STEP}\n@simh ! cp 2054.bin a{i}.bin; cp 2055.bin b{i}.bin\n" for i in range(SHOTS))
    open(scr, "w", encoding="utf-8").write(text)
    d = run(f"{arch}-vt", "shots", scr)
    before = after = None
    for i in range(SHOTS):
        a, b = f"{d}/a{i}.bin", f"{d}/b{i}.bin"
        busy = word(a, TVT, 5) >> 17 & 7        # СВЕВТ, 20-18 р.: какой ЭВМ занят том
        if busy and before is None and word(b, KOB, 6):
            before = a, b
        if busy and before and word(a, GK, 0o345) & 0o7777 == 0:
            after = a, before[1]
            break
    if not after:
        sys.exit("момент выталкивания не пойман")
    for n, (a, b) in enumerate((before, after), 1):
        out = f"{arch}-vt{n}"
        os.makedirs(out, exist_ok=True)
        shutil.copy(f"{arch}-vt/2053.bin", out)
        shutil.copy(a, f"{out}/2054.bin")
        shutil.copy(b, f"{out}/2055.bin")
    shutil.rmtree(d)
    with open(stamp, "w") as f:
        f.write(key(arch))


if __name__ == "__main__":
    if len(sys.argv) != 2:
        sys.exit(__doc__)
    main(sys.argv[1])
