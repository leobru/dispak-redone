#!/usr/bin/env python3
"""
Загрузочный файл SIMH (.b6) с нашим ВЫЗОВДом: зона 0526 образа 2053 на 02000.

Сценарии грузят ОС файлом sim/boot_dispak.b6 - это другой вариант ВЫЗОВДа,
src/vyzovd.be он не проверяет.  Отсюда берутся начало (ТР2 и ТР3, пуск с 02000)
и тройки томов 1-3 (02544-02554): в модуле место под них, ИНФО, пустое.
Адрес ИНФО - из листинга.

    python3 tools/mkboot.py [ОБРАЗ [ВЫХОД [ЛИСТИНГ]]]
    --nml - тройка 3 вместо ИНФО в памяти с 72000 (NМЛ), как у работавшей ОС
    (по умолчанию build/2053.bin build/boot_vyzovd.b6 build/lst/vyzovd.lst)
"""
import os
import re
import struct
import sys

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
nml = "--nml" in sys.argv
args = [a for a in sys.argv[1:] if a != "--nml"] + [None] * 3
image = args[0] or TOP + "/build/2053.bin"
out = args[1] or TOP + "/build/boot_vyzovd.b6"
lst = args[2] or TOP + "/build/lst/vyzovd.lst"
ZONE, BASE, TRIPLES = 0o526, 0o2000, range(0o2544, 0o2555)


def half(h):
    if h >> 19 & 1:
        return "%02o %02o %05o" % (h >> 20, h >> 15 & 0o37, h & 0o77777)
    return "%02o %03o %04o" % (h >> 20, h >> 12 & 0o177, h & 0o7777)


old = open(TOP + "/sim/boot_dispak.b6", encoding="utf-8").read()
head = old[:re.search(r"^в 02000", old, re.M).start()]
words = {int(a, 8): int(re.sub(" ", "", w), 8) for w, a in
         re.findall(r"^с ([0-7 ]+?) *; (0[0-7]{4})\b", old, re.M)}
listing = open(lst, encoding="utf-8", errors="replace").read()
info = int(re.search(r" (0[0-7]{4}) .* ИНФО +(?:ПАМ|КОНД)", listing)[1], 8) - BASE

with open(image, "rb") as f:
    f.seek(((ZONE + 4) * 1032 + 8) * 8)
    code = [w & (1 << 48) - 1 for w in struct.unpack("<1024Q", f.read(8192))]
if any(code[info:info + len(TRIPLES)]):
    sys.exit("mkboot: место троек (ИНФО) не пустое")
triples = [words[a] for a in TRIPLES]
if not nml:
    code[info:info + len(triples)] = triples
while not code[-1]:
    code.pop()
with open(out, "w", encoding="utf-8") as f:
    f.write(head + "в 02000\n")
    for w in code:
        f.write("к %s, %s\n" % (half(w >> 24), half(w & 0xFFFFFF)))
    if nml:
        f.write("в 72000\n" + "".join("с %016o\n" % w for w in triples[6:]))
print("mkboot: %s, %d слов, ИНФО %05o" % (out, len(code), BASE + info))
