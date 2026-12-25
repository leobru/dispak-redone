#!/usr/bin/env python3
"""Копия 2053.bin с АЦПУ ЕС-7032/7033 (разделы А0ЕС ДА, А1ЕС ДА).

esprn.py ИЗ В [0|1|01]
esprn.py ИЗ В =СЛОВО       вместо АЦПУ - эти разряды слова ТРАКТЫ (восьм.)
esprn.py ИЗ В СЛОВО:РАЗРЯД...   разряды (дес.) любых слов конфигурации (восьм.): 5:41 - ЕСПИ,
                           5:40 - ЕСПЛ, 15:31 - СОЮЗ ДА, 5:24 5:15 - МЛСВЯЗИ 2052

Во всех непустых вариантах конфигурации (логическая зона 0750) зажигается
разряд 25 (АЦПУ 0) и/или 24 (АЦПУ 1) слова ТРАКТЫ; из них ПЕЧАТЬ берёт
режим АЦПУ (МЕТОД). В SIMH - set prn0 es, set prn1 es.
"""
import struct
import sys

ZONE = (8 + 1024) * 8
M48 = (1 << 48) - 1
CONF = (0o750 + 4) * ZONE
TRAKTY = 0o15


def main():
    src, dst = sys.argv[1:3]
    units = sys.argv[3] if len(sys.argv) > 3 else "0"
    pairs = [(int(w, 8), 1 << (int(b) - 1)) for w, b in (a.split(":") for a in sys.argv[3:] if ":" in a)]
    bits = 0 if pairs else int(units[1:], 8) if units[0] == "=" else sum(1 << (24 - int(u)) for u in units)
    data = bytearray(open(src, "rb").read())

    def get(i):
        return struct.unpack_from("<Q", data, CONF + 8 * i)[0]

    def put(i, value):
        struct.pack_into("<Q", data, CONF + 8 * i, (get(i) & ~M48) | (value & M48))

    for v in range(16):
        first = 8 + v * 0o40
        if get(first) & M48:
            for word, bit in pairs or [(TRAKTY, bits)]:
                put(first + word, get(first + word) | bit)
    cs = 0
    for i in range(8, 8 + 1024):
        cs += get(i) & M48
        if cs > M48:
            cs = (cs + 1) & M48
    put(3, cs)
    put(7, cs)
    open(dst, "wb").write(data)


if __name__ == "__main__":
    main()
