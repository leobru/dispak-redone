#!/usr/bin/env python3
"""Операнды, которые сломает сдвиг резидентов.

tools/movescan.py НАЧАЛО КОНЕЦ [TAB]   (адреса восьмеричные; TAB - каталог, по умолчанию build/tab)

Печатает в src/*.be числа и метка±N, чьё значение попадает в НАЧАЛО..КОНЕЦ:
  ЧИСЛО - литерал (десятичный или '...') в адресной части;
  КОНД  - адрес в восьмеричной константе (младшие 15 разрядов слова или его левой половины);
  СМЕЩ  - метка±N, попавшая в слово другого модуля, чем сама метка.
Смотреть глазами: буфера, маски и счётчики тоже попадают сюда.
Адреса листов (..000 и ..777) помечены знаком =.
"""
import re, sys, glob, os, bisect
lo, hi = int(sys.argv[1], 8), int(sys.argv[2], 8)
tabd = sys.argv[3] if len(sys.argv) > 3 else 'build/tab'
LAT = str.maketrans('ABCEHKMOPTXY', 'АВСЕНКМОРТХУ')
norm = lambda s: s.upper().translate(LAT)
tab, ent = {}, {}
for f in glob.glob(tabd + '/*.tab'):
    m = os.path.basename(f)[:-4]; tab[m] = {}
    for l in open(f):
        p = l.split()
        if len(p) < 3 or not re.fullmatch('[0-7]+', p[0]): continue
        if p[1] != '0': continue          # ЭКВ и внешние
        tab[m][norm(p[2])] = int(p[0], 8)
        if 'entry' in p: ent.setdefault(norm(p[2]), []).append((m, int(p[0], 8)))
# чей адрес: по меткам резидентов в области
BASE = {}
for m in tab:                                # начало модуля - его СТАРТ
    g = re.search(r"^\S+\s+СТАРТ\s+['’]([0-7]+)['’]", open(f'src/{m}.be', errors='replace').read(), re.M | re.I) if os.path.exists(f'src/{m}.be') else None
    if g: BASE[m] = int(g[1], 8)
# в области: модули, начатые в ней, кроме задач и оверлеев (см. глазами)
RES = {m for m in BASE if lo <= BASE[m] <= hi}
own = sorted((a, m) for m in RES for a in tab[m].values() if BASE[m] <= a <= hi)
print('в области начинаются:', ' '.join(f'{m}:{BASE[m]:05o}' for m in sorted(RES, key=BASE.get)))
Q = "['’]"
for f in sorted(glob.glob('src/*.be')):
    m = os.path.basename(f)[:-3]
    ext = {}
    txt = open(f, errors='replace').read().split('\n')
    for l in txt:
        g = re.match(r'\s*\S+\s+ВНЕШ\s+(\S+)', l, re.I)
        if g:
            t = norm(g[1])
            for a, b in re.findall(r'\(([^,()]+),([^,()]+)\)', t): ext[a] = b
            for x in re.sub(r'\([^)]*\)', '', t).split(','):
                if x: ext[x] = x
    for i, l in enumerate(txt, 1):
        if l.startswith('*'): continue
        g = re.match(r'(\S*)\s+(\S+)\s+(\S+)', l)
        if g and norm(g[2]) == 'КОНД':       # адрес в константе: слово, левая или правая половина
            k = re.match(rf"[ВB]{Q}([0-7]+){Q}", g[3], re.I)
            if k:
                w = int(k[1], 8)
                for v in sorted({x & 0o77777 for x in (w, w >> 24)}):
                    if lo <= v <= hi:
                        print(f"КОНД  {'=' if v & 0o777 in (0, 0o777) else ' '} {v:05o} {m}:{i}: {l.strip()[:70]}")
            continue
        if not g or norm(g[2]) in ('КОНД', 'ТЕКСТ', 'ВНЕШ', 'ВХОД', 'СТАРТ', 'ПАМ', 'СДА', 'РЕГ', 'УВВ', 'РЖА', 'СЧРЖ', 'СЧМР'): continue
        op = re.sub(r'\([^()]*\)$', '', g[3])
        n = re.fullmatch(rf"(-?)(?:{Q}([0-7]+){Q}|(\d+))", op)
        if n:
            v = int(n[2], 8) if n[2] else int(n[3])
            v = (-v if n[1] else v) & 0o77777
            kind = 'ЧИСЛО'
        else:
            n = re.fullmatch(rf"([A-Za-zА-Яа-яЁё][\w]*)([+-])(?:{Q}([0-7]+){Q}|(\d+))", op)
            if not n: continue
            s = norm(n[1])
            b = tab.get(m, {}).get(s)
            src = m
            if s in ext and ent.get(ext[s]): src, b = ent[ext[s]][0]
            if b is None: continue
            k = int(n[3], 8) if n[3] else int(n[4])
            v = (b + (k if n[2] == '+' else -k)) & 0o77777
            if src not in RES or not lo <= b <= hi:
                if not lo <= v <= hi: continue
            else:
                j = bisect.bisect_right(own, (v, '\uffff')) - 1
                if lo <= v <= hi and j >= 0 and own[j][1] == src and v & 0o777 not in (0, 0o777) : continue
            kind = 'СМЕЩ '
        if lo <= v <= hi:
            print(f"{kind} {'=' if v & 0o777 in (0, 0o777) else ' '} {v:05o} {m}:{i}: {l.strip()[:70]}")
