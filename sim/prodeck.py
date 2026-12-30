#!/usr/bin/env python3
"""Состояния ОС для программы ПРОАРХ (кто использует архив) - tools/procheck.sh.

    sim/prodeck.py КАТАЛОГ ПРОАРХ.bin [ЧИСЛО SEED]   (с числом - случайные состояния вместо стенда)

Память ядра подставляется эмулятору переменными E65_адрес: ТУСП на 47 каналов (ИПЗ в 15-1) и слова 51 и 65 каждого ИПЗ.
На томе 2053 каждого случая - ГНУС (зона 736, в младшей половине слова 0 - адрес ТУСП) и каталог ввода (зона 546).
"""
import os
import random
import struct
import subprocess
import sys
from pathlib import Path

SYS = os.environ.get("BESM6_PATH", "/usr/local/share/besm6")
PASS = """шифр 419900^ОЗУ 2^ВХО 1^ЛЕН 30(2222)^ВРЕ 5^РОС 0^АЦП 9^
ЕВ1К000700002С0010000000300014
ЕКОНЕЦ
"""
TUSP, IPZ = 0o2223, 0o40000
E47, E40, E25 = 1 << 46, 1 << 39, 1 << 24
WAIT, DENY, READY, PLAIN = "ждет", "запрет", "область", "без"

# имя -> (каналы с областями, каналы без областей, но с архивом, прочие занятые, {номер задачи: вид})
# Решаемая задача остается в буфере ввода, поэтому задач не меньше, чем занятых каналов; один канал занимает сам ПРОАРХ.
CASES = {
    "plain": ((), (), (2,), {1: PLAIN, 2: PLAIN, 77: PLAIN}),
    "wait": ((), (), (1,), {5: PLAIN, **{n: WAIT for n in (1, 7, 8, 31, 32, 63, 64, 65, 96, 127)}}),
    "all": ((1, 39), (47,), (4,), {1: WAIT, 2: DENY, 3: READY, 40: PLAIN, 41: READY, 42: PLAIN, 95: DENY, 100: READY, 126: WAIT}),
    "full": (tuple(range(2, 48)), (), (1,), {1: PLAIN, **{n: READY for n in range(2, 128)}}),
    "deny": ((), (2, 32, 33), (1,), {n: PLAIN if n in (1, 50, 51, 52) else DENY for n in range(127, 0, -1)}),
}


def some(r):
    kind = [r.choice((0, 0, 1, 2, 3)) for _ in range(47)]
    kind[r.randrange(47)] = 3
    regions, used, busy = (tuple(c + 1 for c in range(47) if kind[c] == k) for k in (1, 2, 3))
    running = [READY] * len(regions) + [PLAIN] * len(used + busy)
    kinds = r.sample((WAIT, DENY, READY, PLAIN), r.randrange(1, 5))
    kinds = running + [r.choice(kinds) for _ in range(min(r.choice((0, 1, 5, 30, 127)), 127 - len(running)))]
    return regions, used, busy, dict(zip(r.sample(range(1, 128), len(kinds)), kinds))


def kernel(regions, used, busy, r):
    """Слова памяти ядра; посторонние разряды - случайные."""
    mem = {}
    for c in range(1, 48):
        on = c in regions or c in used or c in busy
        mem[TUSP + c - 1] = r.getrandbits(33) << 15 | (IPZ + 0o100 * c if on else 0)
        if on:
            mem[IPZ + 0o100 * c + 0o51] = r.getrandbits(48) & ~E47 | (0 if c in busy else E47)
            mem[IPZ + 0o100 * c + 0o65] = r.getrandbits(16) | (0 if c in used else 1 << r.randrange(16, 48))
    return mem


def catalog(tasks, r):
    z, prev = [0] * 1024, 0
    for n, kind in tasks.items():
        z[prev + 7] |= n * 8
        prev = n * 8
        area = 1 << 45 - 16 * r.randrange(3)
        z[prev] = r.getrandbits(48) & ~E40 | (E40 if kind == WAIT else 0)
        for i in range(1, 5):
            z[prev + i] = r.getrandbits(48) & ~0o1000004000020000
        if kind != PLAIN:
            z[prev + r.randrange(1, 5)] |= area
        z[prev + 6] = r.getrandbits(48) & ~E25 | (E25 if kind == DENY or kind == WAIT and r.random() < .5 else 0)
        z[prev + 7] = r.getrandbits(38) << 10
    return z


def put(disk, vol, zone, data):
    disk.mkdir(parents=True)
    (disk / vol).touch()
    (disk / "zone.bin").write_bytes(data)
    subprocess.run(["besmtool", "write", vol, f"--start=0{zone:o}", f"--length={len(data) // 6144}",
                    f"--from-file={disk}/zone.bin"], env=dict(os.environ, BESM6_PATH=f"{disk}:{SYS}"), check=True,
                   stdout=subprocess.DEVNULL)


def main():
    out, prog = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
    (out / "pass.job").write_text(PASS)
    put(out / "prog", "2222", 0o14, prog.read_bytes())
    put(out / "blank", "2053", 0, bytes(6144 * 0o740))
    tom = (out / "blank/2053").read_bytes()
    (out / "blank/2053").unlink()
    (out / "blank/zone.bin").unlink()
    tag = struct.unpack_from("<Q", tom, (4 * 1032 + 8) * 8)[0]
    if len(sys.argv) > 3:
        cases = {f"f{i:04d}": some(random.Random(int(sys.argv[4]) * 100000 + i)) for i in range(int(sys.argv[3]))}
    else:
        cases = CASES
    for name, (regions, used, busy, tasks) in cases.items():
        r = random.Random(name)
        (out / name).mkdir()
        with open(out / name / "2053", "wb") as f:              # остальные зоны не нужны: в файле дыры
            for zone, words in ((0o546, catalog(tasks, r)), (0o736, [0o474 << 24 | r.getrandbits(9) << 15 | TUSP] + [0] * 1023)):
                at = (zone + 4) * 1032 * 8
                f.seek(at)
                f.write(tom[at:at + 64] + struct.pack("<1024Q", *(x | tag for x in words)))
        (out / name / "env").write_text(" ".join(f"E65_{a:o}={w:o}" for a, w in kernel(regions, used, busy, r).items()))


if __name__ == "__main__":
    main()
