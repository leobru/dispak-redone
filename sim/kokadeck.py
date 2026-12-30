#!/usr/bin/env python3
"""Томы архива для программы КОКА (проверка каталога областей) - tools/kokacheck.sh.

    sim/kokadeck.py КАТАЛОГ КОКА.bin [ЧИСЛО SEED]   (с числом - случайно испорченные каталоги вместо стенда)

Том собран из каталога областей настоящего тома 2248: зона 0 (голова свободных - слово 3, корни - с 1000), зона 7 (куски
каталогов, вид 1 - области), сами куски: 1, 21 (был 3161) и два пустых, 22 и 23. Кусок - 030 слов шапки (слово 2 -
следующий кусок со свободными и шкала свободных квантов) и 25 квантов по 050 слов; в кванте три элемента по 015 слов
(имя; ссылка вниз; хозяин) и слово 047 (отец; продолжение). Ссылка - зона * 0400 + квант, квант - (зона, номер).
"""
import os
import random
import struct
import subprocess
import sys
from pathlib import Path

SYS = os.environ.get("BESM6_PATH", "/usr/local/share/besm6")
PASS = """шифр 419900^ОЗУ 7^ВХО 1^ЛЕН 50(2222)44(2054)^ВРЕ 20^РОС 0^АЦП 99^
ЕВ1К000700002С0010000000500014
ЕКОНЕЦ
"""
M24 = (1 << 24) - 1
M48 = (1 << 48) - 1
MOVED = {0o3161: 0o21}
CAT = (1, 0o21, 0o22, 0o23)
FREE = (1 << 25) - 1


def dump(vol, zone, tmp):
    subprocess.run(["besmtool", "dump", str(vol), f"--start=0{zone:o}", "--length=1", f"--to-file={tmp}"], check=True,
                   stdout=subprocess.DEVNULL, env={**os.environ, "BESM6_PATH": SYS})
    d = Path(tmp).read_bytes()
    return [int.from_bytes(d[i:i + 6], "big") for i in range(0, 6144, 6)]


def put(disk, vol, zone, data):
    disk.mkdir(parents=True)
    (disk / vol).touch()
    (disk / "zone.bin").write_bytes(data)
    subprocess.run(["besmtool", "write", vol, f"--start=0{zone:o}", f"--length={len(data) // 6144}",
                    f"--from-file={disk}/zone.bin"], env=dict(os.environ, BESM6_PATH=f"{disk}:{SYS}"), check=True,
                   stdout=subprocess.DEVNULL)


def ref(r):
    return MOVED.get(r >> 8, r >> 8) << 8 | r & 0o377 if r else 0


def both(w):
    return ref(w >> 24) << 24 | ref(w & M24)


def base(tmp):
    z = {n: dump(2248, n, tmp) for n in (0, 7)}
    for old in (1, 0o3161):
        c = z[MOVED.get(old, old)] = dump(2248, old, tmp)
        c[0], c[2] = (ref(c[i] >> 24) << 24 | c[i] & M24 for i in (0, 2))
        for q in range(0o30, 0o2000, 0o50):
            c[q + 0o47] = both(c[q + 0o47])
            for e in (1, 0o16, 0o33):
                c[q + e] = c[q + e] & ~M24 | ref(c[q + e] & M24)
    for i in range(0o1000, 0o1777):
        z[0][i] = both(z[0][i])
    z[0][3] = ref(z[0][3] >> 24) << 24 | z[0][3] & M24
    k = next(i for i in range(3, 1024) if z[7][i] >> 32 == 0o3161)
    z[7][k] = 0o21 << 32 | z[7][k] & 0xffffffff
    end = next(i for i in range(3, 1024) if not z[7][i])
    head, z[0][3] = z[0][3] >> 32, 0o22 << 32
    for n, nxt in ((0o22, 0o23), (0o23, head)):
        z[n] = [0] * 1024
        z[n][2] = nxt << 32 | FREE
        z[7][end] = n << 32 | 0o125241
        end += 1
    return z


def at(q, w=0):
    return 0o30 + 0o50 * q + w


def half(z, zone, i, left, v):
    s = 24 if left else 0
    z[zone][i] = z[zone][i] & ~(M24 << s) & M48 | v << s


def used(z):
    return [(n, q) for n in CAT for q in range(25) if any(z[n][at(q, w)] for w in (0, 0o15, 0o32))]


def cases(z):
    """Имя -> правка каталога."""
    u = used(z)
    roots = [i for i in range(0o1000, 0o1777) if z[0][i] & M24]
    down = [(n, at(q, e)) for n, q in u for e in (1, 0o16, 0o33) if z[n][at(q, e)] & M24]
    nxt = [(n, at(q, 0o47)) for n, q in u if z[n][at(q, 0o47)] & M24]
    up = [(n, at(q, 0o47)) for n, q in u if z[n][at(q, 0o47)] >> 24]
    n0, d0 = down[0]

    def many(z):
        half(z, 0, roots[0], False, 0)              # потеряно целое дерево
        half(z, *down[-1], False, 0o1234 << 8 | 3)  # нет такой зоны
        z[0o21][2] ^= FREE                          # свободные и занятые кванты перепутаны

    yield "ok", lambda z: None
    yield "root0", lambda z: half(z, 0, roots[0], False, 0)
    yield "rootl", lambda z: half(z, 0, 0o1001, True, 0o22 << 8 | 5)
    yield "root2", lambda z: half(z, 0, 0o1003, True, z[0][roots[0]] & M24)
    yield "nozone", lambda z: (half(z, 0, 0o1776, True, 0o77 << 8), half(z, n0, d0, False, 0o177777 << 8 | 0o37))
    yield "down2", lambda z: half(z, n0, d0, False, z[down[1][0]][down[1][1]] & M24)
    yield "free", lambda z: z[0o21].__setitem__(2, z[0o21][2] | FREE)
    yield "nofree", lambda z: z[0o23].__setitem__(2, z[0o23][2] & ~FREE)
    yield "chain0", lambda z: z[0].__setitem__(3, 0)
    yield "lost", lambda z: z[0o22].__setitem__(2, z[0o22][2] & ~0o1700)
    yield "key", lambda z: [z[n].__setitem__(at(q), z[n][at(q)] ^ 1) for n, q in u]
    yield "owner", lambda z: [z[n].__setitem__(at(q, 2), z[n][at(q, 2)] ^ M48) for n, q in u]
    yield "up", lambda z: [half(z, n, i, True, z[n][i] >> 24 ^ 0o40) for n, i in up]
    if nxt:
        yield "next", lambda z: half(z, *nxt[0], False, 0o22 << 8 | 1)
    yield "nokind", lambda z: [z[7].__setitem__(i, z[7][i] ^ 3) for i in range(3, 1024) if z[7][i] >> 32 == 0o21]
    yield "full7", lambda z: [z[7].__setitem__(i, 0o125240) for i in range(3, 1024) if not z[7][i]]
    yield "many", many
    yield "q37", lambda z: half(z, 0, 0o1001, True, 1 << 8 | 0o37)      # квантов в куске 25, это 6-й квант куска 21

    def back(z):        # 21/10 ссылается вниз на пустой, но не свободный 21/5, который обход уже прошел
        z[0o21][2] &= ~(1 << 19 | 1 << 14)
        half(z, 0, 0o1001, True, 0o21 << 8 | 10)
        z[0o21][at(10)], z[0o21][at(10, 1)] = 1, 0o21 << 8 | 5
    yield "back", back

    def ahead(z):       # то же, но до пустого 21/10 обход еще не дошел
        z[0o21][2] &= ~(1 << 19 | 1 << 14)
        half(z, 0, 0o1001, True, 0o21 << 8 | 5)
        z[0o21][at(5)], z[0o21][at(5, 1)] = 1, 0o21 << 8 | 10
    yield "ahead", ahead
    yield "cycle", lambda z: half(z, 0o21, 2, True, 0o22 << 8 | z[0o21][2] >> 24 & 0o377)
    yield "cycle1", lambda z: half(z, 0o22, 2, True, 0o22 << 8 | z[0o22][2] >> 24 & 0o377)


def spoil(z, r):
    """Несколько случайных порч; список свободных не зацикливается."""
    def link():
        zone = r.choice(CAT + (0o24, 0o1777, 0o177777)) if r.random() < .9 else 0
        return r.choice([0, zone << 8 | r.randrange(25), zone << 8 | r.randrange(0o400), r.randrange(1 << 24)])
    for _ in range(r.choice([1, 1, 2, 3, 5, 9, 20])):
        n, q = r.choice(used(z) or [(1, 0)]) if r.random() < .8 else (r.choice(CAT), r.randrange(25))
        e = r.choice((0, 0o15, 0o32))
        match r.randrange(10):
            case 0: half(z, 0, r.randrange(0o1000, 0o1777), r.random() < .5, link())
            case 1: z[n][2] ^= 1 << r.randrange(25)
            case 2: half(z, n, at(q, e + 1), False, link())
            case 3: half(z, n, at(q, 0o47), False, link())
            case 4: half(z, n, at(q, 0o47), True, link())
            case 5: z[n][at(q, e)] = r.choice([0, r.getrandbits(48)])
            case 6: z[n][at(q, e + 2)] = r.getrandbits(48)
            case 7: z[n][at(q):at(q + 1)] = [0] * 0o50
            case 8:
                i = r.randrange(3, 16)
                z[7][i] = r.choice([z[7][i] ^ 1 << r.randrange(4), r.choice((0o24, 0o25)) << 32 | 0o125241])
            case 9:
                n = r.choice(CAT)
                z[n][2] = z[n][2] & 0xffffffff & (0 if r.random() < .3 else -1)


def main():
    out, prog = Path(sys.argv[1]).resolve(), Path(sys.argv[2])
    (out / "pass.job").write_text(PASS)
    put(out / "prog", "2222", 0o14, prog.read_bytes())
    z0 = base(out / "z")
    jobs = list(cases(z0))
    if len(sys.argv) > 3:
        seed = int(sys.argv[4])
        jobs = [(f"f{i:04d}", lambda z, i=i: spoil(z, random.Random(seed * 100000 + i))) for i in range(int(sys.argv[3]))]
    put(out / "blank", "2054", 0, bytes(6144 * 0o24))       # разметка тома
    tom = bytearray((out / "blank/2054").read_bytes())
    tag = struct.unpack_from("<Q", tom, (4 * 1032 + 8) * 8)[0]
    (out / "blank/2054").unlink()
    for name, edit in jobs:
        z = {n: w[:] for n, w in z0.items()}
        edit(z)
        for n, w in z.items():      # зона тома - 8 служебных слов и 1024, первые 4 зоны служебные
            struct.pack_into("<1024Q", tom, ((n + 4) * 1032 + 8) * 8, *(x | tag for x in w))
        (out / name).mkdir()
        (out / name / "2054").write_bytes(tom)


if __name__ == "__main__":
    main()
