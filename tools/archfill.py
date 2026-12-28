#!/usr/bin/env python3
"""Заполнение каталога архива: создать много каталогов (областей длины 0) и
уничтожить их вперемешку. Зоны каталога тому не возвращаются (почему - errors.md),
но ни одно место в них не должно теряться, а второй круг с теми же именами (--n 10000) -
брать у тома новые зоны.

    tools/archfill.py ОБРАЗ[=ИМЯ] ... [--n 10000] [--cycles 1] [--timeout С]

Образы прогоняются одновременно, каждый со свежим томом (tools/mkarch.py, каталог
build/arch-fill-ИМЯ, прогон - build/run-fill-ИМЯ). Задачи - sim/arcdeck.py.
Том снимается после каждой задачи (vN.bin в каталоге прогона). Для него печатаются:
  свободно  - совсем свободные зоны по карте КБОБ;
  каталог   - зоны каталогов (ККУС; дубль лежит на том же томе), из них зон ГК;
  пустых    - зоны ГК, где не осталось ни одной записи, а тому они не возвращены;
  кванты    - свободные места в зонах ГК, и сколько из них в списке КВАС,
              откуда их берет ОБРАЗ (остальные потеряны).
До первой и после последней задачи СВОДКА (том 2113, зона 1702; описание -
dispak-tools/arfa/README.md) печатает карту тома: svodka1.txt и svodka2.txt там же.
Генератор под dispak считает том диском на 29 Мб (4000 зон), в SIMH он на 7,25:
карта исправляется до 996 зон.
"""
import argparse
import filecmp
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path[:0] = [os.path.join(TOP, "tools"), os.path.join(TOP, "sim")]
from mkarch import M48, ZONE, checksum, load, save  # noqa: E402
import arcdeck  # noqa: E402

ZONES = 996                     # логических зон на диске 7,25 Мб
GK = 0o125241
# Пароль администратора в ячейке 2001 - из sim/arch.scr
SVODKA = """ШИФР 419900^
ЛЕН 65(2113)^РОС 0^ВРЕ 500^ОЗУ 32^ТРА 9^ВХО 1^АЦП 60^Е
В1К000700002С0010000000651702
В2000Б002054БВЕНЕРА
ЕКОНЕЦ
"""


class Volume:
    def __init__(self, name):
        self.w = load(name)

    def at(self, z, i):
        return self.w[(z + 4) * ZONE + 8 + i] & M48

    def kus(self):
        """Зоны каталогов: (зона, дубль, вид)."""
        n = self.at(7, 1) & 0o1777
        res = [(self.at(7, i) >> 32, self.at(7, i) >> 16 & 0xFFFF, self.at(7, i) & 0xFFFF)
               for i in range(2, n)]
        return [r for r in res if r[2]]

    def bits(self):
        return "".join(f"{self.at(6, 4 + i):048b}" for i in range(84))

    def sound(self, fresh):
        """Все каталоги уничтожены: список цел, места не потеряны, занятых столько же, что в
        fresh, а на карте прибавились только зоны каталога и их дубли."""
        self.report()
        def used(v):
            gk = {1} | {z for z, _, kind in v.kus() if kind == GK}
            return sum(25 - bin(v.at(z, 2) & 0x1FFFFFF).count("1") for z in gk)
        bits = list(fresh.bits())
        for z, d, _ in self.kus():
            bits[z] = bits[d] = "1"
        return not self.bad and not self.lost and used(self) == used(fresh) and "".join(bits) == self.bits()

    def report(self):
        kus = self.kus()
        gk = [1] + [z for z, _, kind in kus if kind == GK and z != 1]
        scale = {z: self.at(z, 2) for z in gk}
        free = {z: bin(s & 0x1FFFFFF).count("1") for z, s in scale.items()}
        listed, z, bad = [], self.at(0, 3) >> 32, ""
        while z and not bad:
            if z in listed or z not in scale:
                bad = f"; СПИСОК ИСПОРЧЕН: зона {z:o} " + ("повторяется" if z in listed else "не в ККУС")
                break
            listed.append(z)
            z = scale[z] >> 32
        self.bad = bad
        self.lost = sum(free.values()) - sum(free[z] for z in listed)
        assert self.at(6, 3) == self.bits().count("0"), "счетчик тома не сходится с картой"
        empty = sum(n == 25 for n in free.values())
        return (f"свободно {self.at(6, 3):4}; каталог: зон {len(kus):4}, ГК {len(gk):4}, пустых {empty:4}; "
                f"кванты: свободно {sum(free.values()):5}, в списке {sum(free[z] for z in listed):5}{bad}")


def shrink(name):
    """Карта тома - на ZONES зон (основная и дубль)."""
    v = Volume(name)
    dup = next(d for z, d, kind in v.kus() if z == 6)
    for zone in (6, dup):
        base = (zone + 4) * ZONE + 8
        for i in range(ZONES, 84 * 48):
            v.w[base + 4 + i // 48] |= 1 << (47 - i % 48)
        used = sum(bin(v.w[base + 4 + i] & M48).count("1") for i in range(84))
        v.w[base + 3] = v.w[base + 3] & ~M48 | 84 * 48 - used
        checksum(v.w, zone + 4)
    save(name, v.w)


def volume(image, name, out):
    r = subprocess.run(["python3", os.path.join(TOP, "tools/mkarch.py"), "--image", image, "--out", out],
                       cwd=TOP, capture_output=True, text=True)
    if r.returncode:
        sys.exit(f"{name}: {r.stdout}{r.stderr}")
    shrink(os.path.join(out, "2054.bin"))


def start(image, name, a, crash=""):
    out = os.path.join(TOP, "build/arch-fill-" + name)
    # Том прежнего прогона годится, если образ с тех пор не менялся.
    fresh = os.path.join(out, "fresh.bin")
    same = os.path.join(out, "image.bin")
    if not (os.path.exists(fresh) and os.path.exists(same) and filecmp.cmp(image, same, False)):
        volume(os.path.abspath(image), name, out)
        shutil.copy(os.path.join(out, "2054.bin"), fresh)
        shutil.copy(image, same)
    with open(f"{out}/svodka.job", "w", encoding="utf-8") as f:
        f.write(SVODKA)
    jobs = [f"{k}{c}" for c in range(1, a.cycles + 1) for k in ("arcnew", "arcdel")]
    for c in range(1, a.cycles + 1):
        for k, func in (("arcnew", 1), ("arcdel", 2)):
            seed = 0 if func == 1 and a.n == 10000 else c
            with open(f"{out}/{k}{c}.job", "w", encoding="utf-8") as f:
                f.write(arcdeck.deck(k, func, seed, a.n))
    with open(f"{out}/fill.scr", "w") as f:
        f.write("СМЕ 1\nДАТ 1912\nВРЕ 1200\n@step 100000000\n@onl\n")
    with open(f"{out}/extra.ini", "w") as f:
        for i, j in enumerate(["svodka", *jobs, "svodka"] if not crash else jobs):
            if crash and j == a.last:
                f.write(f"det fs0\nat -t fs0 {out}/{j}.job\nd 6 1\nd 5 10\nset cpu req\n{crash}")
                break
            # Ввод колоды - одним step, иначе она портится; конец - по КЗ на пульте.
            f.write(f"set env DONE=0\nexpect -r \"(K|О)З\\(.*\\n\" set env DONE=1\ndet fs0\nat -t fs0 {out}/{j}.job\n"
                    f"d 6 1\nd 5 10\nset cpu req\nstep 60000000\nif \"%DONE%\" == \"0\" continue\n"
                    f"noexpect\nstep 60000000\n"
                    f"!cp 2054.bin v{i}.bin\n")
        if not crash:
            f.write("step 400000000\n")     # печать последней СВОДКИ
    env = dict(os.environ, ARCH=out, RUNDIR=os.path.join(TOP, "build/run-fill-" + name),
               EXTRA=f"{out}/extra.ini", TIMEOUT=str(a.timeout))
    env.pop("IMAGE", None)
    return out, env["RUNDIR"], jobs, subprocess.Popen(
        ["nice", os.path.join(TOP, "sim/prik.sh"), f"{out}/fill.scr"], env=env,
        stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def main():
    ap = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("images", nargs="+")
    ap.add_argument("--n", type=int, default=10000)
    ap.add_argument("--cycles", type=int, default=1)
    ap.add_argument("--timeout", type=int, default=3000)
    a = ap.parse_args()
    specs = []
    for spec in a.images:
        image, _, name = spec.partition("=")
        specs.append((image, name or os.path.splitext(os.path.basename(image))[0]))
    with ThreadPoolExecutor() as pool:      # том для каждого образа - одновременно
        runs = [(n, *r) for (_, n), r in zip(specs, pool.map(lambda t: start(*t, a), specs))]
    for name, out, run, jobs, p in runs:
        code = p.wait()
        text = open(os.path.join(run, "output.txt"), encoding="utf-8", errors="replace").read()
        results = re.findall(r"Т01 .*\n(.*)", text)
        print(f"{name}: по {a.n}" + ("" if code == 0 else f"; прогон не закончен ({code})"))
        print(f"  {'свежий том':10}", Volume(f"{out}/2054.bin").report())
        for i, part in enumerate(text.split("АРХИВНЫЙ ТОМ")[1:]):
            with open(f"{run}/svodka{i + 1}.txt", "w", encoding="utf-8") as f:
                f.write("АРХИВНЫЙ ТОМ" + part.partition(" ЭМУЛЯТОР ")[0])
        for i, j in enumerate(jobs):
            snap = f"{run}/v{i + 1}.bin"
            if os.path.exists(snap):
                res = " ".join(results[i].split()) if i < len(results) else "нет печати"
                print(f"  {j:10}", Volume(snap).report(), "; отказы:", res)
        last = f"{run}/v{len(jobs)}.bin"
        if os.path.exists(last):
            was, one, now = Volume(f"{out}/2054.bin"), Volume(f"{run}/v2.bin"), Volume(last)
            # При --n меньше 10000 имена в каждом круге свои, зон может понадобиться больше.
            ok = now.sound(was) and (a.n < 10000 or one.at(6, 3) == now.at(6, 3))
            print(f"  ИТОГ: свободных зон было {was.at(6, 3)}, после первого круга {one.at(6, 3)}, после последнего "
                  f"{now.at(6, 3)}; потеряно мест {now.lost} -", "СОШЛОСЬ" if ok else "НЕ СОШЛОСЬ")


if __name__ == "__main__":
    main()
