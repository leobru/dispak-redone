#!/usr/bin/env python3
"""Какие тесты нужны после правки (для tools/check.sh).

    tools/checkkey.py need ТЕСТ ФАЙЛ|ШАБЛОН...   код 0 - прогонять, 1 - не нужен
    tools/checkkey.py pass ТЕСТ                  записать, что пройден
    tools/checkkey.py list ФАЙЛ|ШАБЛОН...        файлы, от которых зависит тест

Пройденный тест (build/ok/ТЕСТ.json) помнит образ, хеши src/*.be и окружение:
эмулятор, диски, сами ФАЙЛЫ и все файлы sim/ и tools/, чьи имена в них
упомянуты, рекурсивно. Он не нужен, если окружение то же и либо образ тот же,
либо все изменившиеся с тех пор модули есть в MAP и этот тест там не назван.
Модуля нет в MAP (резидент, общие подпрограммы) - нужны все тесты.
Когда тест не нужен, запись переводится на нынешний образ.
need оставляет build/ok/ТЕСТ.now; pass проверяет, что за время прогона ничего
не изменилось. Бракованный прогон с тем же .now печатает в need слово again.
"""
import fnmatch, glob, hashlib, json, os, re, sys

TELE = ["p-tele*"]
MAP = {  # модуль: тесты; job (загрузка и задача) идет при любой правке
    **dict.fromkeys(["prik2", "prik3", "prik4", "prik5", "prik6", "prik7", "prik8",
                     "prikaz", "cirkul", "priskv"], ["p-prik*"]),
    "prik1": ["p-prik*", "p-vm*"],  # ВМГ, ВМД
    "upryach": ["p-upr*", "p-dn*"],
    "consul": ["p-consul*", "cons"],
    "termas": ["as", "tmgu", "p-tele-as*", "p-tele-tmgu*"],
    # разбор директив - тоже БОНБОТ
    **dict.fromkeys(["bonbot", "nerot"],  # НЕРОТ зовет только БОНБОТ
                    TELE + ["p-bon", "p-prik*", "p-consul*", "p-upr*", "as", "tmgu", "cons", "term"]),
    "e71tk": TELE,
    "rezarkh": ["rezarkh", "p-per*"],
    "avml": ["avm", "p-vmg*"], "avmd": ["avm", "p-smena", "p-vmd"], "sme": ["avm", "p-smena"], "slojka": ["avm"],
    **dict.fromkeys(["nombob", "stat1s", "stat2s", "smena1", "smena2", "smena3"], ["stat", "p-smena", "p-es"]),
    "resurs": ["e72", "gdr1", "gdr2", "p-mars*", "p-per*"],  # Э72; Э62 (сдвиг по тому) и архив уходят в РЕСУРС
    "bop": ["bop"], "bop2": ["bop"],
    "e64": ["e64"], "e60": ["e60", "upd"], "e60d": ["upd", "avm"],
    **dict.fromkeys(["ek2", "ek4", "ek5", "ek6", "ekst"], ["ek"]),
    "ek3": ["ek", "p-mars*"],  # Э50 152
    "ekgdr": ["gdr1", "p-pz"],
    "kanal": ["gdr2", "p-pz", "p-mars*"],
    "proces": ["ev", "p-pe", "p-pz"],
    "kz": ["p-kz", "p-pe", "p-pz"], "kz1": ["p-kz", "p-pe", "p-pz", "p-mars*"],
    "perekh": ["p-per*"],
    "ra": ["p-ra", "p-ra2", "p-ner*", "p-obr*", "p-bob*", "p-gid*", "p-trax*", "p-per*", "p-dn*", "p-mars*"],
    "arfa": ["p-ra", "p-ra2", "p-ner*", "p-obr*", "p-bob*", "p-gid*", "p-per*", "p-dn*", "p-mars*", "p-trax*"],
    "obraz": ["p-obr*", "p-ner*", "p-ra", "p-ra2", "p-bob*", "p-gid*", "p-per*", "p-dn*", "p-mars*", "p-trax*"],
    "nereza": ["p-ner*", "p-obr*", "p-ra", "p-ra2", "p-bob*", "p-gid*", "p-per*", "p-dn*", "p-mars*", "p-trax*"],
    "gidra": ["p-gid*", "p-ner*", "p-ra", "p-ra2", "p-bob*", "p-per*", "p-dn*", "p-mars*"],
    "arkhin": ["p-bob*", "p-per*", "p-dn*", "p-mars"],
    # разбор паспорта: стенд и задачи с необычными разделами
    "v3v4": ["pass", "bop", "p-pz", "p-pe", "p-kz", "p-per*", "p-tele", "rezarkh"],
    "v6v7": ["mass", "pass", "p-pz", "p-pe", "p-tele"],
    # база ввода: оба стенда, задачи со стандартным паспортом и от другой задачи
    "v1k": ["mass", "pass", "bop", "p-pz", "p-pe", "p-kz", "p-per*", "p-prik*", "p-upr*", "p-tele", "rezarkh"],
    "avrasp": ["av", "ev", "p-mars*", "p-pz", "p-pe", "p-kz", "p-per*", "p-upr*", "p-tele"],
    "robot": ["p-rob", "p-bens", "p-dn*", "p-kz", "p-pz", "p-per*", "bop", "av"],  # печать с буфера есть везде
    "pechat": ["job", "p-rob", "p-prn*", "p-kz", "e64"],  # печатают все; тут - ее ветви
    "spoe67": ["av"],
    "doprez": ["dop", "ek"],
    "trubka": ["trub"], "dudka": ["trub"], "benson": ["p-bens"], "esml": ["avm", "p-es", "p-smena"],
    "vydins": ["vdi"],
    "sbor80": ["vyd", "nak", "zad"], "vydach1": ["vyd"], "nakopl": ["nak"], "nakzad": ["zad"],  # программа задачи, в образ 2053 не входит
    **dict.fromkeys(["siprog", "io", "gen"], ["gen"]),  # «Сервис архива»: программа задачи, ОС из образа не нужна
    "bac": ["bac"], "serp3": ["serp"], "serp4": ["serp"], "serp2": ["serp"], "serp5": ["serp"], "serp": ["bac", "serp"],  # СЕРП грузит остальные
    "ukachka": [], "rpipl": [],  # не проходит ни один тест (tools/cover.py)
    # запуск задач с терминала и Э50 7710
    **{m: ["p-pusk*", "p-ep", "p-rasp", "p-tele*", "p-teletype", "p-ttesc", "p-pertele", "p-bon"] for m in ("puskach", "skor1", "skor2")},
    "dnepr": ["p-dn*", "p-upr*"], "bop1": ["bop", "p-dn*"],
    "pchkz": ["av", "p-pz", "p-pe", "p-kz", "p-per*", "p-tele"],  # печать конца задачи есть везде
    "vyzovd": ["boot"],
    "svyaz": ["p-svyaz"],  # обмен по каналу 7 проверить нечем: в SIMH его нет
    **dict.fromkeys(["gens", "gens1", "gens2"], []),  # генерация: tools/genscfg.sh
}
OK = "build/ok"
# В этих файлах названы все тесты сразу, дальше по именам не идти.
LEAF = {"tools/check.sh", "tools/checkkey.py", "tools/prikcheck.sh"}


def md5(f):
    return hashlib.md5(open(f, "rb").read()).hexdigest()


def closure(args):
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
        if f in LEAF or f.endswith((".ref", ".sum", ".b6")):
            continue
        text = open(f, encoding="utf-8", errors="replace").read()
        names = {w.strip(".") for w in re.findall(r"[\w.-]+", text)}
        names |= {w for line in re.findall(r"^\s*(?:import|from)\s.*", text, re.M)
                  for w in (m + ".py" for m in re.findall(r"\w+", line))}
        for g in pool:
            if g not in files and g not in LEAF and os.path.basename(g) in names:
                todo.append(g)
    return sorted(files)


def snapshot(deps, image="build/2053.bin", src="src"):
    home = os.path.expanduser("~")
    besm6 = os.environ.get("BESM6") or f"{home}/git/besm6/simh/BIN/besm6"
    disks = os.environ.get("DISKS") or f"{home}/git/besm6.github.io/download/disks"
    env = [(f, md5(f)) for f in [besm6, "Makefile", *closure(deps)]]
    for f in sorted(glob.glob(f"{disks}/*.bin")):
        s = os.stat(f)
        env.append((f, s.st_size, s.st_mtime_ns))
    env += [(v, os.environ.get(v)) for v in ("TIMEOUT", "IMAGE", "TABS", "EKONLY", "GDRONLY")]
    return {"deps": deps, "env": hashlib.md5(repr(env).encode()).hexdigest(), "image": md5(image),
            "src": {os.path.basename(f)[:-3]: md5(f) for f in sorted(glob.glob(f"{src}/*.be"))}}


def load(f):
    try:
        return json.load(open(f))
    except (OSError, ValueError):
        return None


def needed(test, now, old):
    if not old or old["env"] != now["env"]:
        return True
    if old["image"] == now["image"]:
        return False
    a, b = old["src"], now["src"]
    changed = [m for m in {*a, *b} if a.get(m) != b.get(m)]
    # Образ другой, а исходники те же - изменилась сборка.
    return not changed or test == "job" or any(
        m not in MAP or any(fnmatch.fnmatch(test, p) for p in MAP[m]) for m in changed)


if __name__ == "__main__":
    cmd, *args = sys.argv[1:]
    if cmd == "list":
        print(*closure(args), sep="\n")
        sys.exit()
    test, *deps = args
    done, tmp = f"{OK}/{test}.json", f"{OK}/{test}.now"
    if cmd == "need":
        now = snapshot(deps)
        old = load(done)
        if not needed(test, now, old):
            if old != now:
                # Правка теста не касается: дальше сравнивать с нынешним образом.
                json.dump(now, open(done, "w"))
            sys.exit(1)
        if load(tmp) == now:
            print("again")
        json.dump(now, open(tmp, "w"))
    elif cmd == "pass":
        now = load(tmp)
        if snapshot(now["deps"]) != now:
            sys.exit(f"### {test} FAILED (образ или тест изменились во время прогона)")
        os.replace(tmp, done)
