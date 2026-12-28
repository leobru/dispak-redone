#!/usr/bin/env python3
"""Директивы СЕРПа под dispak: диалог, сформированные задачи и тома против эталона.

    tools/serpcheck.py [--save] [--image build/2053.bin] [СЕАНС ...]

СЕРП грузится колодой, как его грузит ОС по ключу СП (см. tools/baccheck.py). Сеанс - строки терминала на своей копии томов
(build/serp/СЕАНС). Сверяются протокол терминала, параметры сформированных задач и измененные зоны томов. Задачи переписи (ПЕР) сеанс затем пускает сам из очереди ввода dispak (HOME у каждого сеанса свой). Эталон - sim/serp-out.ref.
Непройденные команды: tools/gencov.py serp5.
"""
import os
import re
import shutil
import subprocess
import sys
from concurrent.futures import ThreadPoolExecutor

import baccheck
import mkarch
from mkarch import M48, ZONE, checksum, load, save

TOP = baccheck.TOP
RUN = os.path.join(TOP, "build/serp")
REF = os.path.join(TOP, "sim/serp-out.ref")
VOLS = (2054, 2055, 2056)
PHYS = 4                                # логическая зона 0 тома - четвертая

# Сеанс: (строки терминала, номер зоны, на которой обрывается том 2054, или 0).
SESSIONS = {
    # несколько частей; вторая пересекает границу восьмерки
    "pera": ("ПЕР/2054/2055/0/20/10/30/40/5/200/1/2//КОН", 0),
    # одна зона, ответы одной строкой, та же зона того же тома, ошибки в ответах
    "perb": ("ПЕР/2054/2055/5/5/1//ПЕР/2054/2054/1/2/3//ПЕР/ЫЫ/2054/2055/9/8/7/1/1//ПЕР/2054/2055//ПЕР//КОН", 0),
    # запись с пересечением; много частей
    "perc": ("ПЕР/2054/2055/" + "/".join(f"{i * 2:o}/{i * 3 + 7:o}/{i % 5 + 1:o}" for i in range(12)) + "//КОН", 0),
    # варианты директивы
    "perp": ("ПЕРП/2054/2055/0/20/10//КОН", 0),
    "pert": ("ПЕРТ/2054/2055/0/20/10//КОН", 0),
    "peru": ("ПЕРТ/2054/2055/0/20/3/100/110/41//ДА/ПЕРТ/2054/2056/3/4/1//КОН", 0),
    "perq": ("ПЕРБ/27/2055/5/5/5//КОН", 0),
    "perr": ("ПЕРБ/7/30/10/2055/0/20/10/3/40/1//КОН", 0),
    # не читаются зоны с 7; с 0; последняя; обе из пары
    "perx": ("ПЕР/2054/2055/0/20/14/3/100/2//КОН", 7),
    "pery": ("ПЕР/2054/2055/0/20/21//ПЕР/2054/2055/5/100/2//КОН", 1),
    "perz": ("ПЕРТ/2054/2055/0/20/10//КОН", 3),
    "perv": ("ПЕР/2054/2055/6/20/1/5/100/2/4/110/3//ПЕРП/2054/2055/0/20/10//КОН", 6),
    "perk": ("ПЕР/2054/2055/0/20/10//ПЕРП/2054/2055/0/20/10/5/50/3//КОН", 5),
    # вид прежней переписи остается: ПЕР после ПЕРБ и после ПЕРП
    "pers": ("ПЕРБ/10/2055/0/20/10//ПЕР/2054/2055/0/20/10//ПЕРП/2054/2055/1/2/1//ПЕР/2054/2055/3/4/1//КОН", 0),
    # нет тома; системный том
    "perw": ("ПЕР/2099/2098/0/20/1//ПЕР/2054/2053/0/20/1//КОН", 0),
}


def marked(vol):
    """Том, у которого каждая зона своя: в слове - том, зона, номер слова."""
    w = mkarch.blank(vol)
    for z in range(PHYS, 0o304):
        for i in range(1024):
            w[z * ZONE + 8 + i] = w[z * ZONE + 8 + i] & ~M48 | (vol << 24 | z << 12 | i)
        checksum(w, z)
    return w


def dispak(d, deck, inp, options, limit=6):
    env = dict(os.environ, HOME=d, BESM6_PATH=os.path.join(d, "disks") + ":/usr/local/share/besm6",
               E65_0="2000000000062121", E65_1="20000001")
    p = subprocess.run(["timeout", str(limit), "dispak", "--bootstrap", *options, "--input-encoding=utf8", deck], cwd=d, env=env,
                       input=inp.encode(), stdout=subprocess.PIPE, stderr=subprocess.STDOUT)
    text = p.stdout.decode(errors="replace").replace("\0", "")
    return text[:3000] + f"\n### не кончилось за {limit} с\n" if p.returncode == 124 else text


def words(path):
    """Слова задачи из очереди ввода dispak: адрес - слово. Запись: вид (1 - адрес), байт, слово; первая - адрес 4000."""
    data = open(path, "rb").read()
    out, addr = {}, 0
    for i in range(data.index(b"\1\0" + 0o4000.to_bytes(6, "big")), len(data), 8):
        w = int.from_bytes(data[i + 2:i + 8], "big")
        if data[i] == 1:
            addr = w
        else:
            out[addr] = w
            addr += 1
    return out


def run(name, image):
    lines, short = SESSIONS[name]
    d = os.path.join(RUN, name)
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(os.path.join(d, "disks"))
    save(os.path.join(d, "2053.bin"), image)
    for v in VOLS:
        shutil.copy(os.path.join(RUN, str(v)), os.path.join(d, f"{v}.bin"))
    if short:
        os.truncate(os.path.join(d, "2054.bin"), (short + PHYS) * ZONE * 8 + 800)
    for v in (2053, *VOLS):
        os.symlink(f"../{v}.bin", os.path.join(d, "disks", str(v)))
    before = {v: load(os.path.join(d, f"{v}.bin")) for v in VOLS}
    open(os.path.join(d, "s.b6"), "w").write(baccheck.DECK)
    talk = dispak(d, "s.b6", lines.replace("/", "\n") + "\n" + "КОН\n" * 3, ["--coverage=cov"])
    out = [f"#### {name}"]
    for ln in talk.splitlines():
        ln = re.sub(r"^ +[0-7]{3}:ПРОГР", "ПРОГР", ln)      # номер в очереди
        ln = re.sub(r"(‾Е0{4}).*", r"\1*", ln)              # код задачи текстом
        if ln.strip() and not re.match(r"disk_|\s+[0-7]{5}[ :]|\s+acc =", ln):
            out.append(ln.rstrip())
    # копия очереди: dispak удаляет задачу; повтор - HOME=КАТАЛОГ dispak --bootstrap --no-insn-check -t НОМЕР
    shutil.copytree(os.path.join(d, ".besm6/input_queue"), os.path.join(d, "tasks"))
    for n in sorted(os.listdir(os.path.join(d, "tasks"))):
        mem = words(os.path.join(d, ".besm6/input_queue", n))
        out.append("-- перепись, параметры: " + " ".join(f"{mem[a]:o}" for a in sorted(mem) if a >= 0o10000))
        if mem[0o10006] == 3:
            continue                    # ПЕРБ читает барабан чужим трактом (Э72 с кодом 71): в dispak этого нет
        for ln in dispak(d, n, "", ["--no-insn-check", f"--coverage=cov-{n}"]).splitlines():
            if ln.strip() and not re.match(r"disk_|\s+[0-7]{5}[ :]|\s+acc =", ln):     # адреса и регистры
                out.append(re.sub("ОШ ВВД .*", "ОШ ВВД", ln.rstrip()))
    for v in VOLS:
        after = load(os.path.join(d, f"{v}.bin"))
        for z in range(len(after) // ZONE):
            page = after[z * ZONE:(z + 1) * ZONE]
            if page != before[v][z * ZONE:(z + 1) * ZONE]:
                total = 0
                for x in page[8:]:
                    total = (total * 3 + (x & M48)) % ((1 << 48) - 59)
                out.append(f"том {v} зона {z - PHYS:04o}: {page[8] & M48:o} сумма {total:o}")
    return "\n".join(out)


def main():
    args = sys.argv[1:]
    keep = "--save" in args
    image = os.path.join(TOP, "build/2053.bin")
    if "--image" in args:
        i = args.index("--image")
        image = args[i + 1]
        del args[i:i + 2]
    names = [a for a in args if a != "--save"] or list(SESSIONS)
    os.makedirs(RUN, exist_ok=True)
    for v in VOLS:
        save(os.path.join(RUN, str(v)), marked(v))
    image = load(image)
    with ThreadPoolExecutor((os.cpu_count() + 1) // 2) as pool:
        got = dict(zip(names, pool.map(lambda n: run(n, image), names)))
    text = "\n".join(got.values()) + "\n"
    open(os.path.join(RUN, "all.norm"), "w").write(text)
    if keep:
        open(REF, "w").write(text)
        print("### SERP REFERENCE SAVED")
        return 0
    ref = dict(re.findall(r"^#### (\S+)$(.*?)(?=^#### |\Z)", open(REF).read(), flags=re.M | re.S))
    bad = [n for n in names if ref.get(n, "").strip() != got[n].split("\n", 1)[1].strip()]
    if not bad:
        print("### SERP OK")
        return 0
    for n in bad:
        a, b = ref.get(n, "").strip().splitlines(), got[n].splitlines()[1:]
        for x, y in zip(a + [""] * len(b), b + [""] * len(a)):
            if x != y:
                print(f"{n}\n< {x[:300]}\n> {y[:300]}")
                break
    print("### SERP DIFFERS (build/serp/all.norm, sim/serp-out.ref)")
    return 1


if __name__ == "__main__":
    sys.exit(main())
