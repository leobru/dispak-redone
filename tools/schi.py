#!/usr/bin/env python3
"""Пары «СЧИ Mi / ПО|ПЕ X» в исходниках: нужен ли после них сумматор (или ω).

Обе ветви (провал и X) прослеживаются через ПБ, ПИО, ПИНО, ЦИКЛ и команды,
не трогающие АЛУ, до первой команды с АЛУ: СЧ/СЧИ/СЧМР — не нужен, чтение
сумматора или ω — нужен; ПВ, переход по регистру, чужая метка — неясно.
Где не нужен, пара заменяется на «ПИО|ПИНО X(Mi)» (без УПОТР) или
«МОДА X / ПИО|ПИНО (Mi)» (базированный модуль) — см. STYLE.md, правило 3.

    tools/schi.py              # сводка по всем src/*.be
    tools/schi.py -v [МОДУЛЬ...]   # каждая пара с причиной
"""
import glob
import re
import sys

INSTR = re.compile(r'^(\S*)\s+(\S+)\s*(\S*)')
KILL = {'СЧ', 'СЧИ', 'СЧМР', 'СЧРЖ'}
NEUTRAL = {'УИА', 'СЛИА', 'УИИ', 'СЛИ', 'МОДА', 'МОД', 'НОП'}
LIMIT = 60


def parse(f):
    code, labels = [], {}
    for n, s in enumerate(open(f, encoding='utf-8', errors='replace').read().split('\n'), 1):
        if not s.strip() or s.startswith('*') or s.lstrip().startswith('*'):
            continue
        m = INSTR.match(s)
        if not m:
            continue
        lab, op, arg = m.group(1), m.group(2).upper(), m.group(3)
        if op in ('ВНЕШ', 'ВХОД', 'ЭКВИВ', 'ЭКВ', 'КОНД', 'ПАМ', 'ТЕКСТ', 'КОНК', 'ЛИТЕР', 'СТАРТ',
                  'ФИНИШ', 'УПОТР', 'ДЛИНА', 'НАЗ', 'КОНЕЦ', 'АДРЕС', 'БАЗА'):
            if lab:
                labels[lab.upper()] = None
            continue
        if lab:
            labels[lab.upper()] = len(code)
        code.append((n, op, arg))
    return code, labels


def target(arg, labels):
    """Индекс метки, None - не своя/неизвестная, 'reg' - по регистру."""
    a = arg.split(',')[0]
    m = re.match(r'^([^()+\-]*)(\(.*\))?$', a)
    if not m:
        return None
    name, reg = m.group(1).upper(), m.group(2)
    if not name:
        return 'reg'
    return labels.get(name)


def walk(code, labels, i, seen, depth=0):
    """'kill' / 'use:ОП@строка' / '?:причина' для пути с индекса i."""
    while True:
        if i is None or i >= len(code):
            return '?:нет кода'
        if depth > LIMIT:
            return '?:далеко'
        if i in seen:
            return 'kill'   # цикл без использования
        seen = seen | {i}
        n, op, arg = code[i]
        depth += 1
        if op in KILL:
            return 'kill'
        if op in NEUTRAL:
            i += 1
            continue
        if op == 'ПБ':
            prev = code[i - 1][1] if i else ''
            t = target(arg, labels)
            if prev == 'МОДА' or t in (None, 'reg'):
                return f'?:ПБ {arg}@{n}'
            i = t
            continue
        if op in ('ПИО', 'ПИНО', 'ЦИКЛ'):
            prev = code[i - 1]
            t = target(arg, labels)
            if t == 'reg':
                if prev[1] == 'МОДА':
                    t = target(prev[2], labels)
                else:
                    t = None
            if t is None or t == 'reg':
                return f'?:{op} {arg}@{n}'
            r = walk(code, labels, t, seen, depth)
            if r != 'kill':
                return r
            i += 1
            continue
        if op == 'ПВ':
            return f'?:ПВ {arg}@{n}'
        return f'use:{op}@{n}'


def main():
    verbose = '-v' in sys.argv
    mods = [a for a in sys.argv[1:] if not a.startswith('-')]
    files = [f'src/{m}.be' for m in mods] or sorted(glob.glob('src/*.be'))
    stat = {}
    for f in files:
        txt = open(f, encoding='utf-8', errors='replace').read()
        based = re.search(r'^\S*\s+УПОТР\b', txt, re.M | re.I) is not None
        code, labels = parse(f)
        for k in range(len(code) - 1):
            a, b = code[k], code[k + 1]
            if a[1] != 'СЧИ' or b[1] not in ('ПО', 'ПЕ'):
                continue
            if k + 1 in labels.values():
                continue
            fall = walk(code, labels, k + 2, frozenset())
            t = target(b[2], labels)
            tgt = walk(code, labels, t, frozenset()) if isinstance(t, int) else f'?:метка {b[2]}'
            if fall == 'kill' and tgt == 'kill':
                v = 'можно'
            elif fall.startswith('use') or tgt.startswith('use'):
                v = 'нужен'
            else:
                v = 'неясно'
            key = ('УПОТР' if based else 'абс', v)
            stat[key] = stat.get(key, 0) + 1
            if verbose:
                print(f'{f}:{a[0]} {"УПОТР" if based else "абс"} {v:6} СЧИ {a[2]} / {b[1]} {b[2]}'
                      f'   провал={fall} цель={tgt}')
    for k in sorted(stat):
        print(k, stat[k])


main()
