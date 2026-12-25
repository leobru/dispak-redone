#!/usr/bin/env python3
"""Сравнить два прогона колод по вызовам, а не по колодам: после перегруппировки
колод ответ каждого вызова должен остаться прежним.

    tools/refcmp.py СТАРЫЙ НОВЫЙ     файлы вида sim/ИМЯ-out.ref или build/ИМЯ/all.norm

Вызов - от строки "ТNN заголовок" до следующей такой или конца задачи. У вызовов
с одинаковым заголовком порядок безразличен. Числа 1000-37777 (адреса в самой колоде)
считаются равными. Код 1, если есть расхождения."""
import re
import sys


def calls(path):
    out = {}
    text = open(path, encoding="utf-8", errors="replace").read()
    for block in re.split(r"(?m)^#### ", text)[1:]:
        deck = block.split()[0]
        body = re.split(r"(?m)^(?=Т\d+ )", block)[1:]
        for b in body:
            head, *rest = b.split("\n")
            res = []
            for line in rest:
                if re.match(r" \S.*", line):    # диагностика; дальше паспорт задачи
                    res.append(re.split(r"  +", line.strip())[0])
                    break
                res.append(line)
            else:
                res.append("")
            res = [x for x in res if x.strip() and not x.startswith("КОНЕЦ ЗАД")]
            out.setdefault(head.split(" ", 1)[1], []).append((deck, res))
    return out


def norm(line):
    return re.sub(r"\b0{11}(0[1-7]|[12]\d|3\d)\d{3}\b", "<адрес>", line)


old, new = map(calls, sys.argv[1:3])
bad = n = 0
for head, cases in old.items():
    got = new.get(head, [])
    if len(got) != len(cases):
        print(f"{head}: было вызовов {len(cases)}, стало {len(got)}")
        bad += 1
    left = list(got)
    lost = []
    for d1, a in cases:
        n += 1
        same = next((g for g in left if [norm(x) for x in g[1]] == [norm(x) for x in a]), None)
        if same:
            left.remove(same)
        else:
            lost.append((d1, a))
    bad += len(lost) if len(got) == len(cases) else 0
    for mark, rest in (("<", lost), (">", left)):
        for d, a in rest:
            print(f"{head}  ({d})")
            for x in a:
                print(f"  {mark}", x)
for head in new.keys() - old.keys():
    print("новый:", head)
print(f"### вызовов {n}, расхождений {bad}")
sys.exit(bool(bad))
