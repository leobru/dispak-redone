#!/usr/bin/env python3
"""Сборка программы "ИТОГ" (статистика по задачам) из объектных модулей ИТОГ, НАСТР и СЧЕТ.

    tools/itoglink.py ВЫХОД.bin

Модули берутся с рабочего диска сборки. ВЫХОД - шесть зон, как они идут в области: ИТОГ - лист 0, НАСТР - две зоны
с 2000, СЧЕТ - три зоны на том же месте; сколько зон читать, записано в ИТОГе. Рядом, в ВЫХОД.bin.addr, - где в них
слово ВЛЭВМ (ЭВМ, для которой программа настроена). В сборку ОС (rvs.src) программа не входит.
    tools/itoglink.py --check  - проверка самого сборщика: старые модули (2113:1272, 1274, 1300) должны дать
                                 готовую программу 2153:407-414 слово в слово
    tools/itoglink.py --one МОДУЛЬ ЗОН ВЫХОД.bin - самостоятельная программа из одного модуля с адреса 1 (МЕС86)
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


PLACE = (("ИТОГ", 0, 1, 0o1272, 2), ("НАСТР", 1, 2, 0o1274, 4), ("СЧЕТ", 3, 3, 0o1300, 5))  # зона, зон, старый объект


def link(mods):
    """Шесть зон программы; ссылка ищется в том модуле, где есть такой вход."""
    syms = {k: v for m in mods for k, v in m.entries.items()}
    image = [0] * (6 * 1024)
    for m, (nam, zone, n, _, _) in zip(mods, PLACE):
        org = ORG if zone else 0
        assert m.name == nam and m.org == max(org, 1), (m.name, m.org)
        assert m.org + m.len <= org + n * 1024, f"{nam}: не помещается, {m.len:o}"
        for a in m.half:
            put(image, a + 2 * (zone * 1024 - org), m.value(a, syms))
    return image


def main():
    if sys.argv[1:] == ["--check"]:
        mods = [Module(dump(2113, z, n)) for *_, z, n in PLACE]
        new, ready = link(mods), dump(2153, 0o407, 6)
        code = {(a >> 1) + zone * 1024 - (ORG if zone else 0) for m, (_, zone, *_) in zip(mods, PLACE) for a in m.half}
        bad = [i for i in sorted(code) if new[i] != ready[i]]
        print("### ITOG LINK", "OK" if not bad else "DIFFERS " + " ".join(f"{i:o}" for i in bad[:20]))
        return bool(bad)
    one = sys.argv.pop(1) == "--one" if sys.argv[1] == "--one" else False
    loc = {x[0].upper(): x[1:] for x in map(str.split, (ROOT / "build/modloc.txt").read_text().splitlines()) if len(x) > 2}
    if one:
        nam, zones, out = sys.argv[1:]
        m = Module(dump(2222, int(loc[nam][0], 8), int(loc[nam][1], 8)))
        assert m.org + m.len <= int(zones) * 1024, f"{nam}: не помещается, {m.len:o}"
        image = [0] * (int(zones) * 1024)
        for a in m.half:
            put(image, a, m.value(a, {}))
        Path(out).write_bytes(b"".join(w.to_bytes(6, "big") for w in image))
        return 0
    mods = [Module(dump(2222, int(loc[nam][0], 8), int(loc[nam][1], 8))) for nam, *_ in PLACE]
    Path(sys.argv[1]).write_bytes(b"".join(w.to_bytes(6, "big") for w in link(mods)))
    Path(sys.argv[1] + ".addr").write_text(f"{mods[1].entries['ВЛЭВМ']:o}\n")


if __name__ == "__main__":
    sys.exit(main())
