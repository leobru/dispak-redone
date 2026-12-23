#!/usr/bin/env python3
"""Метки модуля, на которые никто не ссылается: кандидаты в мёртвый код.

tools/deadlabels.py МОДУЛЬ [...]

Ссылкой считается имя в поле адреса любой строки src/*.be, кроме ВНЕШ, ВХОД и
комментариев; похожие латинские и русские буквы не различаются. В чужом модуле имя
засчитывается, только если он берёт его у этого модуля через ВНЕШ. Метка может быть
нужна и без ссылок: проваливание, соседние ячейки (X+1), отрицательный
индекс от следующей метки (D77117 в МОТТ - через счоптр), обращение по числу.
"""
import glob, os, re, sys
LAT = str.maketrans("ABCEHKMOPTXY", "АВСЕНКМОРТХУ")
def norm(s): return s.upper().translate(LAT)
word = re.compile(r"[0-9A-Za-zА-Яа-яЁё]+")
quoted = re.compile(r"[’'][^’']*[’']")
def parse(f):
    """[(номер, метка, код, адрес, строка)]"""
    out = []
    for n, l in enumerate(open(f, encoding="utf-8"), 1):
        l = l.rstrip("\n")
        if not l.strip() or l[0] == "*": continue
        lab = "" if l[0] in " \t" else l.split()[0]
        rest = l.split()[(1 if lab else 0):]
        op = norm(rest[0]) if rest else ""
        if op == norm("ВНЕШ") or op == norm("ВХОД"): addr = rest[1] if len(rest) > 1 else ""
        else:
            addr = quoted.sub(" ", rest[1]) if len(rest) > 1 else ""
            if op == norm("ЭКВИВ"): addr = " ".join(re.findall(r",([^)]*)\)", addr))
        out.append((n, norm(lab), op, norm(addr), l))
    return out
mods = {os.path.basename(f)[:-3]: parse(f) for f in glob.glob("src/*.be")}
for m in sys.argv[1:]:
    title = next(l[1] for l in mods[m] if l[2] == norm("СТАРТ"))
    used = {}
    for o, lines in mods.items():
        imp = None
        if o != m:
            imp = set()
            for n, lab, op, addr, l in lines:
                if op == norm("ВНЕШ") and lab == title: imp |= set(word.findall(addr))
            if not imp: continue
        for n, lab, op, addr, l in lines:
            if op in (norm("ВНЕШ"), norm("ВХОД")): continue
            for w in word.findall(addr):
                if imp is None or w in imp: used.setdefault(w, set()).add(o)
    for n, lab, op, addr, l in mods[m]:
        if lab and lab != title and op not in (norm("ВНЕШ"), norm("ВХОД"), norm("СТАРТ")) and lab not in used:
            print("%s:%d %s" % (m, n, l[:100]))
