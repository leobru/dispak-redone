#!/usr/bin/env python3
"""Снятые слова данных, до которых могли доставать от соседней метки.

    tools/lostwords.py [БАЗА] [МОДУЛЬ...]   БАЗА - коммит (по умолчанию первый)

Слово без обращений может читаться как -1(М16) после УИА СОСЕД(М16) или быть
строкой таблицы, которую берут с регистром (в ЕСМЛ так сняли нужный шаблон).
Для каждого слова КОНД/КОНК/ПАМ/ТЕКСТ, которого в src/МОДУЛЬ.be больше нет,
печатаются обращения старого текста к соседним меткам: адрес метки в регистре
или метка с регистром не базы. Дальше - смотреть глазами.
"""
import glob
import os
import re
import subprocess
import sys

LAT = str.maketrans("ABCEHKMOPTXY", "АВСЕНКМОРТХУ")
DATA = {"КОНД", "КОНК", "ПАМ", "ТЕКСТ"}


def norm(s):
    return s.upper().translate(LAT)


def parse(text):
    """[(метка, операция, операнд, строка)] без комментариев"""
    res = []
    for n, l in enumerate(text.split("\n"), 1):
        if l.startswith("*") or not l.strip():
            continue
        m = re.match(r"(\S*)\s+(\S+)\s*(\S*)", l)
        if m:
            res.append((norm(m[1]), norm(m[2]), norm(m[3]), n, l))
    return res


def main():
    args = sys.argv[1:]
    git = lambda *a: subprocess.run(["git", *a], capture_output=True, text=True, errors="replace").stdout
    base = args.pop(0) if args else git("rev-list", "--max-parents=0", "HEAD").split()[-1]
    for f in [f"src/{m}.be" for m in args] or sorted(glob.glob("src/*.be")):
        old = parse(git("show", f"{base}:{f}"))
        new = parse(open(f, encoding="utf-8", errors="replace").read())
        labels = {x[0] for x in new}
        ops = {(x[1], x[2]) for x in new}
        bases = {norm(b) for b in re.findall(r"УПОТР\s+\S*?\((М\d+)\)", "\n".join(norm(x[4]) for x in old))}
        for i, (lab, op, arg, n, l) in enumerate(old):
            if op not in DATA or (lab and lab in labels) or (not lab and (op, arg) in ops):
                continue
            near = []
            for step in (-1, 1):
                j = i + step
                while 0 <= j < len(old) and abs(j - i) < 6 and not old[j][0]:
                    j += step
                if 0 <= j < len(old) and old[j][0] and old[j][1] in DATA:
                    near.append(old[j][0])
            for lb in near:
                w = re.compile(r"(?<![\w])" + re.escape(lb) + r"(?![\w])")
                hits = []
                for k, (a, o, b, nn, ll) in enumerate(old):
                    if not w.search(b) or o in ("ВНЕШ", "ВХОД"):
                        continue
                    r = re.search(r"\((М\d+)\)", b)
                    nxt = old[k + 1] if k + 1 < len(old) else ("",) * 5
                    if o in ("УИА", "СЛИА") or (r and r[1] not in bases and o != "МОДА") or (
                            o == "МОДА" and re.search(r"\(М\d+\)", nxt[2]) and nxt[1] not in ("ПВ", "ПИО", "ПИНО", "ЦИКЛ")):
                        hits.append(f"{nn}: {o} {b}" + (f" / {nxt[1]} {nxt[2]}" if o == "МОДА" else ""))
                if hits:
                    print(f"{os.path.basename(f)[:-3]}:{n} {lab or '-'} {op} {arg}   рядом {lb}: " + "; ".join(hits[:3]))


if __name__ == "__main__":
    main()
