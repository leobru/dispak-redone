#!/usr/bin/env python3
"""Обращения «чужая метка ± N»: то ли слово стоит по этому адресу, что раньше.

    tools/extoffs.py СТАРЫЙ_КАТАЛОГ [МОДУЛЬ...]     в каталоге - src/ и build/tab/ исходной сборки

offrefs.py смотрит внутри модуля, а СМЕНА1 печатала текст НОМБОБа по адресу ВЫХНБ+8: слова
между ними убрали, и обращение ушло мимо. Для каждой пары метка±N нового текста берется
ближайшая метка, стоявшая по адресу или перед ним в старом модуле, и печатается, если
в новом она на другом расстоянии (или сдвинулась следующая метка: сняли слово без имени). Таблицы с индексом смотреть глазами.
"""
import glob
import os
import re
import sys

LAT = str.maketrans("ABCEHKMOPTXY", "АВСЕНКМОРТХУ")
REF = re.compile(r"([^\W\d]\w*)((?:-[^\W\d]\w*)?)((?:[+-](?:'[0-7]+'|’[0-7]+’|\d+)(?!\w))+)")


def norm(s):
    return s.upper().translate(LAT).replace("’", "'")


def load(d):
    """Метки по модулям и внешние имена: имя -> (модуль, адрес)."""
    mods, ext = {}, {}
    for f in glob.glob(d + "/*.tab"):
        t = mods.setdefault(os.path.basename(f)[:-4], {})
        for line in open(f, encoding="utf-8", errors="replace"):
            p = line.split()
            t[norm(p[2])] = int(p[0], 8)
            if len(p) > 3 and p[3] == "entry":
                ext.setdefault(norm(p[2]), []).append((os.path.basename(f)[:-4], int(p[0], 8)))
    return mods, ext


def externals(path):
    """Имена во ВНЕШ: местное имя -> (модуль, имя там)."""
    res = {}
    for line in open(path, encoding="utf-8"):
        m = re.match(r"(\S+)\s+ВНЕШ\s+(\S+)", norm(line))
        if m:
            for a, b, c in re.findall(r"\(([^,()]+),([^,()]+)\)|([^,()]+)", m[2]):
                res[a or c] = (m[1], b or c)
    return res


old_mods, old_ext = load(sys.argv[1] + "/build/tab")
new_mods, new_ext = load("build/tab")
title = {}
for f in glob.glob("src/*.be"):
    m = re.search(r"^(\S+)\s+СТАРТ", norm(open(f, encoding="utf-8").read()), re.M)
    if m:
        title[m[1]] = os.path.basename(f)[:-3]
found, skipped = 0, []
for f in sorted(glob.glob("src/*.be")):
    me = os.path.basename(f)[:-3]
    if sys.argv[2:] and me not in sys.argv[2:]:
        continue
    ext = externals(f)
    for i, line in enumerate(open(f, encoding="utf-8"), 1):
        if line[0] == "*" or "ВНЕШ" in norm(line):
            continue
        for m in REF.finditer(line.split("!")[0]):
            name = norm(m[1])
            if name not in ext or name in new_mods.get(me, {}) and ext[name][1] != name:
                continue
            mod = title.get(ext[name][0])
            real = ext[name][1]
            if mod not in old_mods or real not in old_mods[mod] or real not in new_mods[mod]:
                skipped.append(f"{me}:{i} {name}")
                continue
            off = 0
            for sign, num in re.findall(r"([+-])('[0-7]+'|’[0-7]+’|\d+)", m[3]):
                val = int(num.strip("'’"), 8 if num[0] in "'’" else 10)
                off += 0 if val == 1024 else (-val if sign == "-" else val)
            if off < -512:              # ВЛИ-ЭКСТ-1023: сдвиг на лист и +1
                off += 1024
            if not off:
                continue
            at = old_mods[mod][real] + off
            near = max((a for a in old_mods[mod].values() if a <= at), default=None)
            if near is None:
                continue
            for lab in (n for n, a in old_mods[mod].items() if a == near):
                if lab not in new_mods[mod]:
                    word = "метки больше нет"
                elif new_mods[mod][lab] + at - near != new_mods[mod][real] + off:
                    word = f"теперь на {new_mods[mod][lab] + at - near - new_mods[mod][real]:+d}"
                else:
                    break
            else:
                near = None
            if near is not None:        # до следующей метки слова без имени: не сняли ли какое-то
                old, new = old_mods[mod], new_mods[mod]
                hi = max(at, old[real])
                nxt = min((a for a in old.values() if a > hi), default=None)
                names = [n for n, a in old.items() if a == nxt and n in new]
                if nxt is None or any(new[n] - new[real] == nxt - old[real] for n in names):
                    continue
                word = "следующая метка сдвинулась" if names else "следующей метки нет"
                print(f"{f}:{i}: {line.split('!')[0].strip()[:44]:44} {mod}: {real}{off:+d}, {word}")
                found += 1
            else:
                near = max(a for a in old_mods[mod].values() if a <= at)
                print(f"{f}:{i}: {line.split('!')[0].strip()[:44]:44} {mod}: было {lab}+{at - near}, {word}")
                found += 1
print("подозрительных", found, "- модуль или метка не найдены", len(skipped), *skipped)
