#!/usr/bin/env python3
"""Пустые полуслова (00 22, вставленные ассемблером) в листинге модуля.

    tools/pads.py prik2        # каждое место: номер строки исходника и команда рядом
    tools/pads.py -c prik1 ... # только число
"""
import re
import sys

PAD = re.compile(r'^\s+(?:\d{5}\s+)?00 22\s*$')
SRC = re.compile(r'\s(\d{4})\s+(\d{4})\s(.*)$')


def pads(name):
    lines = open(f"build/lst/{name}.lst", encoding="utf-8").read().splitlines()
    out = []
    for i, ln in enumerate(lines):
        if not PAD.match(ln):
            continue
        nxt = next((m for m in (SRC.search(l) for l in lines[i + 1:i + 12]) if m), None)
        prv = next((m for m in (SRC.search(l) for l in reversed(lines[max(0, i - 12):i])) if m), None)
        out.append((prv, nxt))
    return out


def main():
    args = sys.argv[1:]
    count = args and args[0] == "-c"
    if count:
        args = args[1:]
    for name in args or [f"prik{i}" for i in range(1, 9)]:
        p = pads(name)
        if count:
            print(f"{name:8} {len(p)}")
            continue
        for prv, nxt in p:
            a = f"{prv.group(2)} {prv.group(3).strip()}" if prv else "-"
            b = f"{nxt.group(2)} {nxt.group(3).strip()}" if nxt else "-"
            print(f"{name}: после [{a}]  перед [{b}]")


main()
