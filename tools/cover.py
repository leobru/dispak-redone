#!/usr/bin/env python3
"""Какие команды модуля проходит сценарий директив (sim/prik.sh).

    tools/cover.py МОДУЛЬ [--load АДРЕС] [СЦЕНАРИЙ...]
        прогон (несколько сценариев - одновременно, пройденное объединяется;
        СЦЕНАРИЙ - файл, sim/bon.scr или sim/tele.scr:TTY[:TYPE] - вид
        терминала, как у sim/prik.sh), затем список непройденных команд
        листинга build/lst/МОДУЛЬ.lst
    tools/cover.py МОДУЛЬ [--load АДРЕС] --list
        только список по прошлому прогону

АДРЕС (восьм.) - где модуль работает; по умолчанию - адрес сборки (НАМ).
Модули директив ПРИКАЗа работают в окне П+01400: --load 11400.
Эмулятор со счётчиком и правило засчёта - как в tools/e64cover.py: команда
засчитывается, если подряд не меньше 6 команд совпали с листингом по смещению
в листе, регистру и коду операции. В окне по очереди работают все ПРИК*,
поэтому одинаковые куски разных модулей тоже засчитываются.
"""
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from e64cover import HEAD, TOP, simulator  # noqa: E402


def listing(mod):
    """НАМ и {(адрес, половина): (регистр и код операции, строка исходника)}"""
    res, addr, half, base = {}, None, 0, None
    for ln in open(f"{TOP}/build/lst/{mod}.lst", encoding="utf-8"):
        ln = ln.rstrip("\n")
        m = re.search(r"НАМ=([0-7]+)", ln)
        if m:
            base = int(m.group(1), 8)
        if "‾" in ln[:31] or "_" in ln[:31]:
            continue
        a = ln[25:30]
        if re.fullmatch(r"[0-7]{5}", a):
            addr, half = int(a, 8), 0
        elif addr is None:
            continue
        else:
            half = 1
        m = HEAD.match(ln[31:])
        if not m or re.search(r"\s(КОНК|КОНД|ТЕКСТ)\s", ln[49:], re.I):
            continue
        f = ln[31:].split()
        op = int(f[1], 8) << 3 if len(f[1]) == 2 else int(f[1], 8) & 0o77
        res[addr, half] = (int(f[0], 8) << 8 | op, ln[49:].strip())
    return base, res


def main():
    args = sys.argv[1:]
    mod = args.pop(0)
    load = None
    if "--load" in args:
        i = args.index("--load")
        load = int(args[i + 1], 8)
        del args[i:i + 2]
    only_list = "--list" in args
    args = [a for a in args if a != "--list"]
    scens = args or [f"{TOP}/sim/prik.scr"]
    for spec in scens:
        if not os.path.isfile(spec.split(":")[0]):
            sys.exit(f"cover: нет сценария {spec}")
    base, code = listing(mod)
    shift = (load if load is not None else base) - base
    long = max(a for a, _ in code) - min(a for a, _ in code) >= 0o2000
    mask = 0o77777 if long else 0o1777      # длиннее листа - только на своем адресе
    work = f"{TOP}/build/cover-{mod}"
    save = f"{work}/hit.txt"
    if not only_list:
        os.makedirs(work, exist_ok=True)
        with open(f"{work}/table", "w") as f:
            for (a, h), c in code.items():
                f.write(f"{((a + shift) & mask) << 1 | h} {c[0]}\n")
        runs = []
        for i, spec in enumerate(scens):
            scen, tty, kind = (spec.split(":") + ["", ""])[:3]
            out = f"{work}/hit{i}.raw"
            env = dict(os.environ, **({"COVER_FULL": "1"} if long else {}), BESM6=simulator(), COVER_TAB=f"{work}/table", COVER_OUT=out,
                       TTY=tty, TYPE=kind)
            if os.path.basename(scen) == "bob3.scr" and env.get("ARCH"):
                env["ARCH"] += "-srok"      # как в tools/prikcheck.sh
            vt = {"gid2.scr": "-vt", "gid3.scr": "-vt1", "gid4.scr": "-vt2",
                  "trax.scr": "-trax", "trax2.scr": "-trax",
                  "trax3.scr": "-trax", "trax4.scr": "-trax-vt"}.get(os.path.basename(scen))
            if vt and env.get("ARCH"):
                env["ARCH"] += vt
            if len(scens) > 1:
                env["RUNDIR"] = f"{TOP}/build/run-cover-{mod}-{i}"
            runs.append((spec, out, subprocess.Popen([f"{TOP}/sim/prik.sh", os.path.abspath(scen)],
                                                     env=env, stdout=subprocess.DEVNULL)))
        hit = set()
        for spec, out, run in runs:
            if run.wait():
                sys.exit(f"cover: {spec}: код {run.returncode}")
            for a, h in map(str.split, open(out)):
                off = (int(a, 8) - base - shift) & mask
                hit.add((base + off, int(h)))
        open(save, "w").write("".join(f"{a:05o} {h}\n" for a, h in sorted(hit)))
    hit = {(int(a, 8), int(h)) for a, h in (ln.split() for ln in open(save))}
    code = {k: c for k, c in code.items() if c[1]}
    print(f"### {mod}: пройдено {len(hit & code.keys())} из {len(code)}")
    for k in sorted(code):
        if k not in hit:
            print(f"{k[0]:05o}{'ЛП'[k[1]]} {code[k][1]}")


if __name__ == "__main__":
    main()
