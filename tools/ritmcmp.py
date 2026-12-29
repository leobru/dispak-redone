#!/usr/bin/env python3
"""Покомандное сравнение РИТМа с другой его версией, лежащей в зонах тома.

    tools/ritmcmp.py ТОМ ЗОНА... [--all]     например: tools/ritmcmp.py /usr/local/share/besm6/2153 516 517

Зоны грузятся подряд с адреса 0. Команды сличаются по коду операции и регистру; адреса до
70000 (свои метки) при сдвиге кода разные и на сличение не влияют. Имена - из build/lst/ritm.lst.
Печатаются различающиеся куски: слева адреса и команды той версии (-), справа нынешней (+);
с --all - и совпавшие.
"""
import difflib
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from kondops import half, labels
from mkarch import M48, ZONE, load

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def halves(path, zones):
    d = load(path)
    return [(a := i * 1024 + n, k, w >> (0 if k else 24) & 0xFFFFFF) for i, z in enumerate(zones)
            for n, w in enumerate(x & M48 for x in d[(z + 4) * ZONE + 8:(z + 5) * ZONE]) for k in (0, 1)]


def key(h):
    long = h >> 19 & 1
    adr = h & (0o77777 if long else 0o7777)
    return h >> (15 if long else 12), adr if not long and (h >> 18 & 1 or adr < 0o100) or long and adr >= 0o70000 else -1


def main():
    args = [a for a in sys.argv[1:] if a != "--all"]
    os.chdir(TOP)
    lab, _ = labels("ritm")
    old, new = halves(args[0], [int(z, 8) for z in args[1:]]), halves("build/2053.bin", (0o402, 0o403, 0o404))
    m = difflib.SequenceMatcher(None, [key(h) for *_, h in old], [key(h) for *_, h in new], autojunk=False)
    print(f"полуслов: {len(old)} и {len(new)}, совпало {sum(b.size for b in m.get_matching_blocks())}")
    for op, i, j, k, l in m.get_opcodes():
        if op == "equal":
            if "--all" in sys.argv:
                for (a, _, h), (b, s, g) in zip(old[i:j], new[k:l]):
                    print(f"  {a:05o} {b:05o} {'' if s else lab.get(b, ''):8} {half(h, {}):22} {half(g, lab)}")
            continue
        print(f"@@ {old[min(i, len(old) - 1)][0]:05o} {new[min(k, len(new) - 1)][0]:05o}")
        for a, s, h in old[i:j]:
            print(f"- {a:05o} {half(h, {})}")
        for b, s, g in new[k:l]:
            print(f"+ {b:05o} {'' if s else lab.get(b, ''):8} {half(g, lab)}")


if __name__ == "__main__":
    main()
