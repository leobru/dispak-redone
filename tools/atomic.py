#!/usr/bin/env python3
"""Пары «операция X / ЗП X» и «чтение X / УИА 1027» в листингах: в одном
слове они атомарны (внешнее прерывание — только на границе слов), в разных —
нет.

    tools/atomic.py [-d КАТАЛОГ_LST] МОДУЛЬ...   все пары, * — разорванные
    tools/atomic.py --diff СТАРЫЙ_КАТАЛОГ МОДУЛЬ...
        пары, которые в старом листинге были в одном слове, а теперь
        разорваны (по ячейке X)
"""
import re
import sys

CODE = re.compile(r'\d\d (\d\d \d{5}|\d{3} \d{4})')
SRC = re.compile(r'\d{4}  \d{4} (.*)$')
NOTREAD = {'ЗП', 'УИА', 'СЛИА', 'МОДА', 'МОД', 'УИИ', 'СЛИ', 'ПБ', 'ПВ', 'ПО',
           'ПЕ', 'ПИО', 'ПИНО', 'ЦИКЛ', 'УИ', 'СЧИ', 'НОП', 'СДА', 'УВВ'}


def instrs(path):
    """Список (слово, половина, мнемоника, операнд, строка исходника)."""
    out = []
    word = None
    for line in open(path, encoding='utf-8', errors='replace'):
        line = line.rstrip('\n')
        if len(line) < 40 or '‾' in line[:31] or '_' in line[:31]:
            continue
        if not CODE.match(line[31:]):
            continue
        m = SRC.search(line)
        if not m:
            continue
        rest = m.group(1)
        f = rest[7:].split()
        if not f:
            continue
        mn = f[0].upper()
        op = f[1].upper() if len(f) > 1 else ''
        addr = line[25:30]
        if re.fullmatch(r'[0-7]{5}', addr):
            word, half = addr, 0
        elif word is None:
            continue
        else:
            half = 1
        out.append((word, half, mn, op, line[49:59].split()[0]))
    return out


DISABLE = {'1027', "'2003'", '’2003’'}


def pairs(path):
    """Пары «операция X / ЗП X» и «чтение X / УИА 1027»:
    (X, операция, в одном слове, строка)."""
    ins = instrs(path)
    res = []
    for a, b in zip(ins, ins[1:]):
        if not a[3] or a[2] in NOTREAD:
            continue
        if b[2] == 'ЗП' and a[3] == b[3]:
            res.append((a[3], a[2], a[0] == b[0], a[4]))
        elif b[2] == 'УИА' and b[3] in DISABLE:
            res.append((a[3], a[2] + '+ЗАПРЕТ', a[0] == b[0], a[4]))
    return res


def main():
    args = sys.argv[1:]
    old = None
    d = 'build/lst'
    if args and args[0] == '--diff':
        old, args = args[1], args[2:]
    if args and args[0] == '-d':
        d, args = args[1], args[2:]
    for mod in args:
        new = pairs(f'{d}/{mod}.lst')
        if old is None:
            for cell, op, same, ln in new:
                print(f'{mod}:{ln} {"" if same else "*"}{op} {cell}')
            continue
        was = {}
        for c, o, s, _ in pairs(f'{old}/{mod}.lst'):
            was.setdefault((c, o), []).append(s)
        seen = {}
        for cell, op, same, ln in new:
            k = (cell, op)
            i = seen.get(k, 0)
            seen[k] = i + 1
            olds = was.get(k, [])
            if not same and i < len(olds) and olds[i]:
                print(f'{mod}:{ln} РАЗОРВАНО: {op} {cell}')


main()
