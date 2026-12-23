#!/usr/bin/env python3
"""Ключ теста для tools/check.sh: хеш всего, от чего зависит его исход.

    tools/checkkey.py [--list] ФАЙЛ|ШАБЛОН...

В ключ входят образ build/2053.bin, метки build/tab, начала и длины модулей из
build/lst, эмулятор, диски (имя, размер, время), сами ФАЙЛЫ и все файлы sim/ и
tools/, чьи имена в них упомянуты, рекурсивно. ШАБЛОН - для имен, которые
скрипт собирает сам (эталоны sim/$s.ref). --list - показать файлы.
"""
import glob, hashlib, os, re, sys

args = [a for a in sys.argv[1:] if a != "--list"]
home = os.path.expanduser("~")
besm6 = os.environ.get("BESM6") or f"{home}/git/besm6/simh/BIN/besm6"
disks = os.environ.get("DISKS") or f"{home}/git/besm6.github.io/download/disks"
pool = [f for d in ("sim", "tools") for f in glob.glob(f"{d}/**/*", recursive=True)
        if os.path.isfile(f) and not f.startswith("sim/run/") and "__pycache__" not in f]
todo, files = [], set()
for a in args:
    found = [f for f in glob.glob(a) if os.path.isfile(f)]
    if not found:
        sys.exit(f"checkkey: нет файла {a}")
    todo += found
while todo:
    f = todo.pop()
    if f in files:
        continue
    files.add(f)
    if f.endswith((".ref", ".sum", ".b6")):
        continue
    text = open(f, encoding="utf-8", errors="replace").read()
    for g in pool:
        base = os.path.basename(g)
        stem = base[:-3] if g.endswith(".py") else None
        if g not in files and g != "tools/check.sh" and (re.search(rf"(?<![\w.-]){re.escape(base)}(?![\w-])", text)
                               or stem and re.search(rf"^\s*(import|from)\s.*\b{re.escape(stem)}\b", text, re.M)):
            todo.append(g)
if "--list" in sys.argv:
    print(*sorted(files), sep="\n")
    sys.exit()
h = hashlib.sha256()
for f in ["build/2053.bin", besm6, *sorted(files), *sorted(glob.glob("build/tab/*.tab"))]:
    h.update(f.encode() + b"\0" + hashlib.sha256(open(f, "rb").read()).digest())
for f in sorted(glob.glob("build/lst/*.lst")):
    text = open(f, encoding="utf-8", errors="replace").read()
    h.update(repr((f, re.findall(r"(?:НАМ|ДЛИНА ПРОГ)=[0-7]+", text))).encode())
for f in sorted(glob.glob(f"{disks}/*.bin")):
    s = os.stat(f)
    h.update(repr((f, s.st_size, s.st_mtime_ns)).encode())
for v in ("TIMEOUT", "IMAGE", "TABS", "ONLY", "EKONLY"):
    h.update(repr((v, os.environ.get(v))).encode())
print(h.hexdigest())
