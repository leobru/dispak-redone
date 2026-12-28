#!/usr/bin/env python3
"""Сколько чтений каталога дало бы другое замещение буферов архива.

    tools/archio.py ОБРАЗ --at ОБММД,ОБМАН --job arcnew1
    tools/archbuf.py arcnew1 [БУФЕРОВ ...]

Проигрывает снятую archio.py последовательность обращений. Правила:
  нынешнее - меньше всего обращений с тех пор, как зона в буфере (счет до 255;
             при равенстве - старший номер буфера, как в ДАЙЛИС);
  давность - дольше всех без обращений;
  предел   - наилучшее возможное: зона, которая понадобится позже всех.
Зоны, прочитанные под нынешним захватом (до DЕQ), вытесняются, как в ДАЙЛИС, последними.
Паузы и другие потоки не учитываются: одна работа, одна машина.
"""
import re
import sys

job, sizes = sys.argv[1], [int(x) for x in sys.argv[2:]] or [11]
log = open(f"build/run-fill-io-{job}-ОБММД,ОБМАН/sim.out", errors="replace").read()
seq, n, last = [], 0, None
for m in re.finditer(r"\(-> [^\n]*\)\s+(?:(##REQ)|##IO\s+\S+:\s*([0-7 ]+))", log):
    if m[1]:
        n, last = n + 1, None
        seq.append(None)                # DЕQ
        continue
    w = int(m[2].replace(" ", ""), 8) & 0o17777777
    if w != last:                       # останов может повторить команду
        seq.append(w)
    last = w


def play(rule, size):
    buf, misses = {}, 0                 # зона -> [обращений, последнее, номер буфера]
    after, seen = [0] * len(seq), {}
    for i in range(len(seq) - 1, -1, -1):
        after[i] = seen.get(seq[i], len(seq))
        seen[seq[i]] = i
    held = set()                        # ШКЛЕNQ
    for i, z in enumerate(seq):
        if z is None:
            held.clear()
            continue
        if z not in buf:
            misses += 1
            if len(buf) == size:
                old = min([k for k in buf if k not in held] or buf, key={"нынешнее": lambda k: (buf[k][0], -buf[k][2]), "давность": lambda k: buf[k][1],
                                    "предел": lambda k: -buf[k][3]}[rule])
                num = buf.pop(old)[2]
            else:
                num = len(buf)
            buf[z] = [0, i, num, 0]
        held.add(z)
        b = buf[z]
        b[0], b[1], b[3] = min(b[0] + 1, 255), i, after[i]
    return misses


print(f"{job}: запросов {n}, обращений {len(seq) - n}, разных зон {len(set(seq)) - 1}")
for size in sizes:
    print(f"буферов {size:2}: чтений на запрос", ", ".join(f"{r} {play(r, size) / n:.2f}" for r in ("нынешнее", "давность", "предел")))
