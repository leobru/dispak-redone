#!/usr/bin/env python3
"""Сборка программы "ИТОГ" (статистика по задачам) со своим СЧЕТом.

    tools/itoglink.py ВЫХОД.bin [ОБЪЕКТ.bin]

Исходник есть только у СЧЕТа, поэтому в сборку ОС (rvs.src) он не входит. Объектный модуль берется с рабочего
диска сборки (или из файла), остальное - с томов: готовые зоны ИТОГа и НАСТРа - 2153:407-411, их объектные
модули, откуда известны метки и ссылки на СЧЕТ, - 2113:1272. ВЫХОД - шесть зон, как они идут в области.
    tools/itoglink.py --check  - проверка самой компоновки: старый СЧЕТ (2113:1300) должен дать зоны 2153:407-414
"""
import os
import subprocess
import sys
import tempfile
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SYS = os.environ.get("BESM6_PATH", "/usr/local/share/besm6")
ORG = 0o2000
CYR = "ЮАБЦДЕФГХИЙКЛМНОПЯРСТУЖВЬЫЗШЭЩЧ"
TWINS = str.maketrans("ABEKMHOPCTYX", "АВЕКМНОРСТУХ")


def dump(vol, zone, n):
    with tempfile.NamedTemporaryFile(dir=ROOT / "build") as f:
        subprocess.run(["besmtool", "dump", str(vol), f"--start=0{zone:o}", f"--length={n}", f"--to-file={f.name}"],
                       env=dict(os.environ, BESM6_PATH=f"{ROOT}/build/disk:{SYS}"), check=True,
                       stdout=subprocess.DEVNULL)
        return words(Path(f.name).read_bytes())


def words(d):
    return [int.from_bytes(d[i:i + 6], "big") for i in range(0, len(d), 6)]


def name(w):
    res = ""
    for b in w.to_bytes(6, "big"):
        b -= 0o40 if 0o100 <= b <= 0o137 else 0o140 if 0o240 <= b <= 0o337 else 0
        res += CYR[b - 96] if 96 <= b < 127 else chr(b)
    return res.translate(TWINS).rstrip(" \0")


class Module:
    """Объектный модуль БЕМШ: записи по 12 слов, 85 записей в зоне."""

    def __init__(self, w):
        recs = [w[z + 12 * i:z + 12 * i + 12] for z in range(0, len(w), 1024) for i in range(85)]
        h = recs.pop(0)
        self.name, self.org, self.len = name(h[1]), h[2] & 0o77777, h[6] & 0o77777
        ncode, nent, next_ = (h[i] & 0o77777 for i in (5, 7, 8))
        self.half = {}
        for r in recs[:ncode]:
            self.code(r)
        recs = recs[ncode:]
        pairs = [(r[i], r[i + 1]) for r in recs for i in range(0, 12, 2)]
        self.entries = {name(a): b & 0o77777 for a, b in pairs[:nent]}
        skip = (nent + 5) // 6 * 6
        self.externs = [None] + [name(b) for _, b in pairs[skip:skip + next_]]

    def code(self, r):
        a, more = 2 * ((r[10] & 0o177) << 8 | r[11] & 0o377), False
        for i in range(20):
            cmd = r[i // 2] >> (0 if i % 2 else 24) & 0xffffff
            cont, absolute, long, ext = (r[k] >> s - i & 1 for k, s in ((10, 47), (10, 27), (11, 47), (11, 27)))
            if not more:
                if a % 2 == 0 and not cmd and not cont and long and ext:
                    break                           # дальше ПАМ
                self.half[a] = cmd, long, []
            else:
                self.half[a][2].append((-1 if chr((cmd >> 16) - 0o40) == "-" else 1, "EAR"[0 if ext else 1 if absolute else 2],
                                        cmd & 0o77777))
            more = cont
            a += not more

    def value(self, a, syms):
        """Полуслово с подставленными адресами."""
        cmd, long, terms = self.half[a]
        add = sum(s * (syms[self.externs[x]] if k == "E" else x) for s, k, x in terms)
        if long:
            return cmd & ~0o77777 | cmd + add & 0o77777
        if not terms:
            return cmd
        adr = (cmd & 0o7777 | (0o70000 if cmd >> 18 & 1 else 0)) + add & 0o77777
        assert adr < 0o10000 or adr >= 0o70000, f"{a >> 1:05o}: адрес {adr:05o}"
        return cmd & ~0o1007777 | (adr >= 0o70000) << 18 | adr & 0o7777


def put(mem, a, half):
    i, sh = a >> 1, 0 if a & 1 else 24
    mem[i] = mem[i] & ~(0xffffff << sh) | half << sh


def link(schet):
    """Зоны 407-414: резидент со ссылками на этот СЧЕТ, НАСТР и СЧЕТ."""
    itog = Module(dump(2113, 0o1272, 2))
    image = dump(2153, 0o407, 3)
    old = Module(dump(2113, 0o1300, 5)).entries
    for a, (_, _, terms) in itog.half.items():
        if any(k == "E" and itog.externs[x] in old for _, k, x in terms):
            put(image, a, itog.value(a, schet.entries))
    mem = [0] * (ORG + 3 * 1024)
    assert schet.org == ORG and schet.len <= 3 * 1024, (schet.org, schet.len)
    for a in schet.half:
        put(mem, a, schet.value(a, itog.entries))
    return image + mem[ORG:]


def main():
    if sys.argv[1:] == ["--check"]:
        new, ready = link(Module(dump(2113, 0o1300, 5))), dump(2153, 0o407, 6)
        code = {a >> 1 for a in Module(dump(2113, 0o1300, 5)).half}
        bad = [i for i, (x, y) in enumerate(zip(new, ready)) if x != y and (i < 3 * 1024 or i - 1024 in code)]
        print("### ITOG LINK", "OK" if not bad else "DIFFERS " + " ".join(f"{i:o}" for i in bad[:20]))
        return bool(bad)
    if len(sys.argv) > 2:
        obj = words(Path(sys.argv[2]).read_bytes())
    else:
        loc = next(x.split() for x in (ROOT / "build/modloc.txt").read_text().splitlines() if x.upper().startswith("СЧЕТ "))
        obj = dump(2222, int(loc[1], 8), int(loc[2], 8))
    Path(sys.argv[1]).write_bytes(b"".join(w.to_bytes(6, "big") for w in link(Module(obj))))


if __name__ == "__main__":
    sys.exit(main())
