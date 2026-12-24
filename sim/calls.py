"""Вызов экстракода с печатью ответа, М15, М16 и буфера - общее для gdrdeck, evdeck,
pedeck, pzdeck (таблица функций Э62 - в gdrdeck, ее правка других колод не касается)."""
from e64deck import info
from ekdeck import NBUF

B = "BUF"
S = 1 << 47


class C:
    """Вызов: сумматор, М15, буфер, предшествующие вызовы (экстракод, функция,
    сумматор, М15), mask - что оставить от ответа (время зависит от прогона),
    bmask - то же для слов буфера."""
    def __init__(self, acc=0, m15=B, buf=(), pre=(), mask=None, bmask=None,
                 passport="", solo=False):
        self.__dict__.update(locals())
        self.solo = solo or bool(pre) or bool(passport)


def add(d, ext, fn, c):
    d.title(f"Э{ext} {fn:o} {c.acc:o} М15 {c.m15 if isinstance(c.m15, str) else format(c.m15, 'o')}"
            .replace("BUF", "БУФ"))
    buf = d.label((list(c.buf) + [0] * NBUF)[:NBUF])
    res = d.label([0] * 4)

    def call(e, f, acc, m15):
        d.code.append(f"      13 ,VTM , {buf if m15 == B else m15}")
        d.code.append(f"         ,XTA , {d.label([acc])}")
        d.code.append(f"         ,*{e} , {f:o}B")
    for p in c.pre:
        call(*p)
    call(ext, fn, c.acc, c.m15)
    if c.mask is not None:
        d.code.append(f"         ,AAX , {d.label([c.mask])}")
    d.code.append(f"         ,ATX , {res}")
    for i, r in enumerate((13, 14), 1):
        d.code += [f"         ,ITA , {r}", f"         ,ATX , {res}+{i}"]
    if c.bmask is not None:
        m = d.label([c.bmask])
        for i in range(NBUF):
            d.code += [f"         ,XTA , {buf}+{i}", f"         ,AAX , {m}", f"         ,ATX , {buf}+{i}"]
    d.call(res, f"{res}+2", [info(2, l=16, d=20, k=4, last=1)])
    d.call(buf, f"{buf}+{NBUF - 1}", [info(2, l=16, d=20, k=4, last=1)])
