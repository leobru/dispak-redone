#!/usr/bin/env python3
"""Колоды для стандартных программ, вызываемых по Э66 - tools/deckcheck.sh sp.

    sim/spdeck.py КАТАЛОГ

sp1a ... - СП 001 (прокрутка). Участок исполняется дважды: прокруткой и прямо; после каждого раза печатается
состояние: СМ, М1-М17, РМР, РЖ (18 слов). Две печати состояния должны совпадать, кроме случаев, указанных в
errors.md. Регистры в мадлене десятичные: 13 - М15 (место для СП), 14 - М16, 15 - М17 (стек).
"""
import sys

from evdeck import Ev


class D(Ev):
    def __init__(self, name):
        super().__init__(name)
        self.tail = []
        self.data += [" AREA:   ,BSS , 512", " STK:    ,BSS , 32", " ST:     ,BSS , 18", " W:      ,BSS , 8"]
        self.k = 0

    def init(self, acc):
        for r in (*range(1, 13), 14):
            self.code.append(f"      {r:2} ,VTM , {r * 0o11:o}B")
        self.code += ["      15 ,VTM , STK", "      13 ,VTM , AREA", f"         ,XTA , {self.lit(0)}", "         ,ATX , W",
                      f"         ,XTA , {self.lit(acc)}"]

    def state(self):
        self.code += ["         ,ATX , ST", "         ,YTA ,", "         ,ATX , ST+16", "         ,RTE , 77B", "         ,ATX , ST+17"]
        for r in range(1, 16):
            self.code += [f"         ,ITA , {r}", f"         ,ATX , ST+{r}"]
        self.show("ST", 18)

    def trace(self, what, body, acc=5, quiet=0, right=0, endright=0, direct=1):
        """Участок body - от метки S до метки F; right, endright - начать и кончить правой командой."""
        self.k += 1
        s, f, c = (f"{x}{self.k:02d}" for x in "SFC")
        self.title(what)
        self.init(acc)
        self.code += [f" {c}:    ,*66 ,", "         ,ATX , 1", f"      {8 * right + 4 * quiet:2} ,   , {s}",
                      f"      {8 * endright:2} ,   , {f}"]
        self.state()
        r = f"R{self.k:02d}"
        if direct:
            self.init(acc)
            self.code.append(f"         ,UJ , {s}")
            self.code.append(f" {r}:    ,BSS , 0")
            self.state()
        # РМР после Э66 не определен: участок начинается с двух НТЖ с нулевым адресом (СМ -> РМР)
        self.tail += [f" {s}:    ,BSS , 0", *["         ,AEX ,"] * 2, *(x.replace("@", f"{self.k:02d}") for x in body), f" {f}:    ,BSS , 0"]
        self.tail += [f"         ,UJ , {r}"] if direct else ["         ,XTA ,", "         ,XTA ,"]

    def job(self):
        self.code += ["         ,*74 ,", *self.tail]
        self.tail = []
        return super().job()


def plain():
    d = D("SP1A")
    one = d.lit(1)
    d.trace("КОРОТКИЕ", [f"         ,ARX , {one}", "         ,ATX , W", f"         ,AOX , {d.lit(0o700)}", "         ,ASN , 64-3",
                         "         ,ATI , 3", "       3 ,ITS , 2", "         ,XTS , W", "      15 ,ATX ,", "         ,XTA , W"])
    d.trace("СЛОЖЕНИЕ И РМР", ["         ,NTR , 3", f"         ,A*X , {d.lit(0o4050 << 36)}", "         ,YTA ,", "         ,NTR , 0",
                              f"         ,XTA , {one}", "         ,ASN , 64+2"], acc=0o4050 << 36)
    d.trace("БЕЗ ПЕЧАТИ", [f"         ,ARX , {one}", "         ,UJ , A@", "         ,XTA ,", f" A@:    ,ARX , {one}"], quiet=1)
    d.trace("С ПРАВОЙ ДО ПРАВОЙ", [f"         ,ARX , {one}"] * 4, right=1, endright=0, direct=0)
    d.trace("ДО ПРАВОЙ", [f"         ,ARX , {one}"] * 2, endright=1, direct=0)
    return d


def jumps():
    d = D("SP1B")
    one, zero = d.lit(1), d.lit(0)
    d.trace("ПО И ПЕ", [f"         ,AAX , {zero}", "         ,U1A , B@", "         ,UZA , A@", "         ,XTA ,", " A@:    ,XTA , " + one,
                       "         ,UZA , B@", "         ,U1A , B@", "         ,XTA ,", f" B@:    ,ARX , {one}"])
    d.trace("ЦИКЛ", ["       2 ,VTM , -2", f" A@:    ,ARX , {one}", "       2 ,VLM , A@", "       2 ,UTM , 5"])
    d.trace("ПИО И ПИНО", ["       2 ,VTM , 0", "       2 ,V1M , A@", "       2 ,VZM , B@", f" A@:    ,XTA , {zero}",
                          "       2 ,UTM , 1", f" B@:    ,ARX , {one}", "       2 ,UTM , 1", "       2 ,V1M , E@", "         ,XTA ,",
                          f" E@:    ,ARX , {one}"])
    d.trace("ПВ И ВОЗВРАТ", ["       6 ,VJM , A@", f"         ,ARX , {one}", "         ,UJ , B@", f" A@:    ,ARX , {one}",
                            "       6 ,UJ ,", f" B@:    ,ARX , {one}"])
    d.trace("ПВ ИЗ ПРАВОЙ", [f"         ,ARX , {one}", "       6 ,VJM , A@", f"         ,ARX , {one}", "         ,UJ , B@",
                            f" A@:    ,ARX , {one}", "       6 ,UJ ,", f" B@:    ,ARX , {one}"])
    d.trace("ВЫПР И УИИ", ["       3 ,MTJ , 4", "       3 ,J+M , 4", "       5 ,UTM , 7"])
    return d


def mods():
    d = D("SP1C")
    one = d.lit(1)
    tab = d.label([0o11, 0o22, 0o33, 0o44])
    d.trace("МОДА", ["         ,UTC , 2", f"         ,XTA , {tab}", "       1 ,VTM , 1", "       1 ,UTC , 1", f"         ,XTA , {tab}",
                    "         ,UTC , 3", f"       1 ,XTA , {tab}-1"])
    d.trace("МОД", ["         ,WTC , " + one, f"         ,XTA , {tab}", "       1 ,VTM , 1", f"       1 ,WTC , {one}-1", f"         ,XTA , {tab}"])
    d.trace("МОДА ПЕРЕД ПЕРЕХОДОМ", ["         ,UTC , 1", "         ,UJ , A@", "         ,XTA ,", " A@:    ,XTA ,", f"         ,XTA , {one}",
                                    f"         ,ARX , {one}", f"         ,ARX , {one}"])
    d.trace("МОДА ПЕРЕД ПВ", ["         ,UTC , 1", "       6 ,VJM , A@", "         ,UJ , B@", " A@:    ,XTA ,", "         ,XTA ,",
                             f"         ,ARX , {one}", "       6 ,UJ ,", f" B@:    ,ARX , {one}"])
    d.trace("М15 И М16", ["      13 ,VTM , " + tab, "      13 ,XTA , 1", "      14 ,VTM , " + tab, "      14 ,ARX , 2", "      13 ,UTM , 1",
                         "      14 ,UTM , -1", "      13 ,WTC , 1", f"         ,XTA , {tab}-16", "      14 ,VJM , A@", " A@:    ,XTA , " + one])
    return d


def extra():
    d = D("SP1D")
    one = d.lit(1)
    four = d.lit(0o4150 << 36)
    d.trace("Э50 В ЛЕВОЙ", [f"         ,XTA , {four}", "         ,ATX , W", " A@:    ,*50 , 0", f"         ,XTA , {one}", f" B@:    ,ARX , {one}"])
    d.trace("Э50 В ПРАВОЙ", [f"         ,XTA , {four}", "         ,*50 , 0", f"         ,ARX , {one}"])
    d.trace("Э64", ["         ,ATX , W", " A@:    ,*64 , T", f"         ,XTA , {one}", "         ,AEX ,"])     # РМР после Э64 разный
    d.data += [" T:      ,   , W", "         ,   , W", f"         ,LOG , {2 << 44 | 16 << 24 | 1 << 23:016o}"]
    return d


def minus():
    """МОДА с отрицательным адресом: цель перехода больше 77777 до отбрасывания лишнего разряда."""
    def make(what, body):
        d = D("SP1N")
        d.trace(what, [x.replace("ONE", d.lit(1)) for x in body])
        return d
    return {"sp1e": make("МОДА -1 ПЕРЕД ПБ", ["         ,UTC , -1", "         ,UJ , A@+1", "         ,XTA ,", " A@:    ,ARX , ONE"]),
            "sp1f": make("МОДА -1 ПЕРЕД ПВ", ["         ,UTC , -1", "       6 ,VJM , A@+1", "         ,XTA ,", " A@:    ,ARX , ONE"])}


if __name__ == "__main__":
    # sp1e, sp1f - minus(): прокрутка проходит мимо конечной команды (errors.md), в эталон не входят
    for name, d in {"sp1a": plain(), "sp1b": jumps(), "sp1c": mods(), "sp1d": extra()}.items():
        open(f"{sys.argv[1]}/{name}.job", "w", encoding="utf-8").write(d.job())
