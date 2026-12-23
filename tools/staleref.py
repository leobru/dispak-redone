#!/usr/bin/env python3
"""Непереехавшие ссылки: слова образа, одинаковые в старом и новом образе, где
полуслово или константа содержит адрес из сдвинутой области.

    tools/staleref.py СТАРЫЙ.bin НОВЫЙ.bin НАЧАЛО КОНЕЦ [ЗОНА-ЗОНА]

Адреса и зоны восьмеричные; без зон - 0400-0777. Печатает зону, смещение,
слово. Совпадения с текстом и масками возможны: смотреть глазами.
"""
import struct, sys
Z, PHYS = 1032, 4
def zone(d, z):
    o = (z + PHYS) * Z * 8
    return [w & (1 << 48) - 1 for w in struct.unpack('<%dQ' % Z, d[o:o + Z * 8])[8:]]
a, b = (open(p, 'rb').read() for p in sys.argv[1:3])
lo, hi = int(sys.argv[3], 8), int(sys.argv[4], 8)
z1, z2 = (int(x, 8) for x in (sys.argv[5] if len(sys.argv) > 5 else '400-777').split('-'))
def hits(w):
    r = []
    if w >> 15 == 0 and lo <= w <= hi: r.append('слово')
    for n, h in (('Л', w >> 24), ('П', w & 0o77777777)):
        if h & 0o2000000 and lo <= h & 0o77777 <= hi: r.append(n)
    return r
for z in range(z1, z2 + 1):
    x, y = zone(a, z), zone(b, z)
    for i, w in enumerate(x):
        h = hits(w)
        if h and w == y[i]:
            print('зона %04o +%04o %016o %s' % (z, i, w, ' '.join(h)))
