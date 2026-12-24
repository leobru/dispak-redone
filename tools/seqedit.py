"""Точечные правки исходника БЕМШ по последовательности команд.

    from seqedit import Src
    s = Src("src/bonbot.be")
    s.rep(" СЧ Е1~ ЗП ТР4~МЕТКА УИА 3", " СЧ Е2~=~=")   # строки через ~
    s.save()

Образец сравнивается с началом строк без различия регистра, пробелов и
табуляций; место должно быть единственным. Строка без метки начинается с
пробела. В замене "=" - оставить очередную строку образца как была (с
комментарием), "-" - выбросить ее, "+строка" - вставить, не трогая очередную,
прочее - новая строка вместо нее; лишние строки замены вставляются после.
"""
import re


def norm(ln):
    return re.sub(r"[ \t]+", " ", ln.replace("’", "'")).upper()


class Src:
    def __init__(self, path):
        self.path = path
        self.lines = open(path, encoding="utf-8").read().split("\n")

    def find(self, pat):
        items = [norm(p) for p in pat.split("~")]
        low = [norm(ln) for ln in self.lines]

        def ok(a, b):
            return a == b or a.startswith(b) and (len(a) == len(b) or a[len(b)] == " " or b.endswith(" "))
        hits = [i for i in range(len(low) - len(items) + 1)
                if all(ok(low[i + k], p) for k, p in enumerate(items))]
        if len(hits) != 1:
            raise SystemExit(f"{pat!r}: мест {len(hits)}")
        return hits[0], len(items)

    def rep(self, pat, new):
        i, n = self.find(pat)
        out, k = [], 0
        for w in new.split("~"):
            if w.startswith("+"):
                out.append(w[1:])
                continue
            if w in ("=", "-") and k >= n:
                raise SystemExit(f"{pat!r}: в замене лишнее {w}")
            if w != "-":
                out.append(self.lines[i + k] if w == "=" else w)
            k += 1
        if k < n:
            raise SystemExit(f"{pat!r}: в замене не хватает строк, {k} из {n}")
        self.lines[i:i + n] = out

    def cut(self, pat):
        i, n = self.find(pat)
        got = self.lines[i:i + n]
        del self.lines[i:i + n]
        return got

    def save(self):
        open(self.path, "w", encoding="utf-8").write("\n".join(self.lines))
