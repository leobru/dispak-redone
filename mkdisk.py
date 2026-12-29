#!/usr/bin/env python3
"""
Собирает загружаемый образ системного диска 2053 для SIMH из пустого образа
и зон ОС, записанных РВС на рабочий диск build/disk/2222.

Переносятся зоны, указанные в rvs.src (ЗОНГП 43zzzz n), только < 01000 -
зоны 01000 и выше лежат на 2048, а не на 2053.  Зона в образе физическая =
логическая + 4.  Из 2222 берутся 48 разрядов данных; тег слова остаётся
прежним, если слово не изменилось, иначе ставится командная свёртка (1) -
SIMH выполняет только слова с командной свёрткой, а читает как число
и командную, и числовую.  Служебные слова зоны берутся из образа, кроме
контрольной суммы (СС[3], СС[7]), которая пересчитывается.

Зоны (или секторы зон) удалённых модулей, указанные в --zero ЗОНА[:СЕКТОРЫ],
заполняются нулями с числовой свёрткой, чтобы их нельзя было выполнить.

--trakty-off N гасит разряд EN слова ТРАКТЫ (слово 015) во всех 16 вариантах
конфигурации (зона 0750, по 040 слов на вариант).

--sp N кладет стандартную программу N (Э66) из листинга build/lst/spN.lst на ее
место в библиотеке СП: каталог - зона 0630, слово N-1 (длина - с 22 р., зона от
0630 - 21-13 р., адрес в зоне - 12-1 р.). Собрана программа с '1000': шесть ячеек,
указывающие слова, тело. Длиннее прежней она быть не может, короче - длина в
каталоге уменьшается, а остаток места обнуляется.

    python3 mkdisk.py [--base образ] [--src build/disk/2222] [--out build/2053.bin]
                      [--sp 001] [--zero 0677] [--zero 0567:0] [--trakty-off 28]
"""
import argparse
import re
import struct
import sys

WORD = 8
ZONE_WORDS = 8 + 1024
ZONE = ZONE_WORDS * WORD
M48 = (1 << 48) - 1
PHYS_OFFSET = 4
PARITY_INSN = 1
PARITY_NUM = 2
DEFAULT_BASE = "build/sbor2053.orig"
CONFIG_ZONE = 0o750
CONFIG_VARIANTS = 16
CONFIG_SIZE = 0o40
TRAKTY = 0o15
SP_ZONE = 0o630         # каталог СП - ее слова 0-077
SP_START = 0o1006       # первое указывающее слово в листинге


def cyclic_sum48(words):
    s = 0
    for w in words:
        s += w & M48
        s = (s & M48) + (s >> 48)
    return s


def rvs_zones(path):
    pat = re.compile(r"мдл +(......).*зонгп \d\d(\d\d\d\d) *(\d+)", re.I)
    for line in open(path, encoding="utf-8"):
        if line.startswith("#"):
            continue
        m = pat.search(line)
        if m:
            name, start, n = m.group(1).strip(), int(m.group(2), 8), int(m.group(3))
            for k in range(n):
                yield name, start + k


def lst_words(path):
    """{адрес: слово} из листинга БЕМШ."""
    words, addr, half = {}, None, None
    full = re.compile(r'^[0-7]{16}$')
    insn = re.compile(r'^([0-7]{2}) (?:([0-7]{3}) ([0-7]{4})|([0-7]{2})(?: ([0-7]{5}))?)$')

    def enc(m):
        r = int(m.group(1), 8)
        if m.group(2):
            return r << 20 | int(m.group(2), 8) << 12 | int(m.group(3), 8)
        return r << 20 | int(m.group(4), 8) << 15 | int(m.group(5) or '0', 8)

    for line in open(path, encoding='utf-8', errors='replace'):
        if line[24:25] in ('_', '‾'):
            continue        # строка метки или комментария: только адрес
        a = line[25:30].strip()
        c = line[31:48].strip()
        # при УПОТР после кода стоит еще исполнительный адрес
        m = re.match(r'^([0-7]{2} (?:[0-7]{3} [0-7]{4}|[0-7]{2} [0-7]{5}))'
                     r' +[0-7]{5}$', c)
        if m:
            c = m.group(1)
        if re.match(r'^[0-7]{5}$', a):
            addr, half = int(a, 8), None
            if full.match(c):
                words[addr] = int(c, 8)
                continue
            m = insn.match(c)
            if m:
                half = enc(m)
                words[addr] = half << 24
        elif addr is not None and half is not None and not a:
            m = insn.match(c)
            if m:
                words[addr] = half << 24 | enc(m)
                half = None
    return words


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--base", default=DEFAULT_BASE)
    ap.add_argument("--src", default="build/disk/2222")
    ap.add_argument("--rvs", default="rvs.src")
    ap.add_argument("--out", default="build/2053.bin")
    ap.add_argument("--zero", action="append", default=[], metavar="ZONE[:SECTORS]")
    ap.add_argument("--sp", action="append", default=[], metavar="N")
    ap.add_argument("--trakty-off", action="append", default=[], type=int, metavar="N")
    args = ap.parse_args()

    img = bytearray(open(args.base, "rb").read())
    src = open(args.src, "rb").read()

    def get(buf, zone, i):
        off = (zone + PHYS_OFFSET) * ZONE + i * WORD
        return struct.unpack("<Q", buf[off:off + WORD])[0]

    def put(zone, i, raw):
        off = (zone + PHYS_OFFSET) * ZONE + i * WORD
        img[off:off + WORD] = struct.pack("<Q", raw)

    def checksum(zone):
        cs = cyclic_sum48(get(img, zone, i) for i in range(8, ZONE_WORDS))
        for i in (3, 7):
            put(zone, i, (get(img, zone, i) & ~M48) | cs)

    changed = []
    for name, zone in rvs_zones(args.rvs):
        if zone >= 0o1000:
            continue
        if (zone + PHYS_OFFSET + 1) * ZONE > len(src):
            sys.exit("mkdisk: зоны %04o нет в %s" % (zone, args.src))
        nwords = 0
        for i in range(8, ZONE_WORDS):
            new = get(src, zone, i) & M48
            old = get(img, zone, i)
            if new != old & M48:
                put(zone, i, (PARITY_INSN << 48) | new)
                nwords += 1
        if nwords:
            checksum(zone)
            changed.append("%s %04o: %d" % (name, zone, nwords))

    for n in args.sp:
        words = lst_words("build/lst/sp%s.lst" % n)
        cat = 8 + int(n, 8) - 1
        ref = get(img, SP_ZONE, cat)
        room = ref >> 21 & 0o7777
        length = words[SP_START] & 0o77777
        if not length or length > room or max(words) >= SP_START + length:
            sys.exit("mkdisk: СП %s: длина %o, место %o, последнее слово %o"
                     % (n, length, room, max(words) - SP_START + 1))
        first = (SP_ZONE + (ref >> 12 & 0o777)) * 0o2000 + (ref & 0o7777)
        nwords = 0
        for k in range(room):
            zone, i = divmod(first + k, 0o2000)
            new = words.get(SP_START + k, 0)
            if new != get(img, zone, 8 + i) & M48:
                put(zone, 8 + i, (PARITY_INSN << 48) | new)
                nwords += 1
        if length != room:
            put(SP_ZONE, cat, ref & ~(0o7777 << 21) | length << 21)
            nwords += 1
        if nwords:
            for zone in {SP_ZONE, first // 0o2000, (first + room - 1) // 0o2000}:
                checksum(zone)
            changed.append("СП %s: %d" % (n, nwords))

    for spec in args.zero:
        zone, _, sectors = spec.partition(":")
        zone = int(zone, 8)
        for s in map(int, sectors or "0123"):
            for i in range(8 + 256 * s, 8 + 256 * (s + 1)):
                put(zone, i, PARITY_NUM << 48)
        checksum(zone)
        changed.append("обнулено %s" % spec)

    for bit in args.trakty_off:
        for v in range(CONFIG_VARIANTS):
            i = 8 + v * CONFIG_SIZE + TRAKTY
            put(CONFIG_ZONE, i, get(img, CONFIG_ZONE, i) & ~(1 << (bit - 1)))
        checksum(CONFIG_ZONE)
        changed.append("ТРАКТЫ: погашен Е%d" % bit)

    open(args.out, "wb").write(img)
    print("mkdisk: %s -> %s, изменённых зон %d" % (args.base, args.out, len(changed)))
    for c in changed:
        print("    " + c)


if __name__ == "__main__":
    main()
