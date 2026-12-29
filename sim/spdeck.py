#!/usr/bin/env python3
"""Колоды для стандартных программ, вызываемых по Э66 - tools/deckcheck.sh sp.

    sim/spdeck.py КАТАЛОГ

sp1a ... - СП 001 (прокрутка). Участок исполняется дважды: прокруткой и прямо; после каждого раза печатается
состояние: СМ, М1-М17, РМР, РЖ (18 слов). Две печати состояния должны совпадать, кроме случаев, указанных в
errors.md.
sp25a ... - СП 025 и 033 (виртуальная память): массивы пишутся по виртуальным адресам и читаются обратно. Слово по
адресу В - НОМЕР ЗАПИСИ*2**24 + В; печатается число несовпавших слов каждого чтения, должны быть нули.
sp15a ... - СП 015 и 016 (отладка, СПО): отладочная программа из текста TEXT транслируется и исполняется при
остановах в задаче P. Слова P - с 1001, данные X, Y, Z - см. SPO.
Регистры в мадлене десятичные: 13 - М15 (место для СП), 14 - М16, 15 - М17 (стек).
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


# Символы текста отладочной программы
GOST = {c: i for i, c in enumerate("0123456789+-/,. ⏨")}
GOST |= {c: 0o40 + i for i, c in enumerate("АБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЫЬЭЮЯ")}
GOST |= {"(": 0o22, ")": 0o23, "×": 0o24, "=": 0o25, "*": 0o31, "'": 0o33, "≠": 0o34, "<": 0o35, ">": 0o36, ":": 0o37,
         "\n": 0o115, "≤": 0o116, "≥": 0o117, "◇": 0o132}


class Spo(Ev):
    """Задача с отладочной программой text; директивы начинаются с пробела, метки - с начала строки."""
    BODY = [" P:      ,XTA , X", "         ,ARX , Y",             # 1001
            "         ,ATX , Z", "         ,XTA , P",             # 1002
            "         ,ATX , Z+1", "         ,XTA , Z",           # 1003
            "       2 ,VTM , -2", "         ,UTC ,",              # 1004
            " LP:     ,XTA , Y", "         ,ARX , X",             # 1005
            "         ,ATX , Y", "         ,UTC ,",               # 1006
            "       2 ,VLM , LP", "         ,UTC ,",              # 1007
            "         ,XTA , Y", "         ,*74 ,"]               # 1010

    def __init__(self, name, text):
        super().__init__(name)
        codes = [GOST[c] for c in text + "\n◇"]
        codes += [0o17] * (-len(codes) % 6)
        self.code += ["         ,UJ , START", *self.BODY, " START:  ,BSS , 0"]
        self.code += [f"      {r:2} ,VTM , {r * 0o11:o}B" for r in range(1, 13)]
        self.code += ["      13 ,VTM , AREA", "      15 ,VTM , STK", "         ,XTA , X",
                      "         ,*66 , TEXT", "         ,ATX , 13", "         ,UJ , P"]
        self.data += [" X:      ,LOG , 5", " Y:      ,LOG , 7", " Z:      ,BSS , 2", " AREA:   ,BSS , 512", " STK:    ,BSS , 32"]
        for i in range(0, len(codes), 6):
            word = int.from_bytes(bytes(codes[i:i + 6]), "big")
            self.data.append(f"{' TEXT:' if i == 0 else '':8} ,LOG , {word:016o}")
        self.data.append("         ,BSS , 60")      # список длиннее текста


SPO = {
    # печать во всех видах и записи до пуска задачи
    "sp15a": """\
 ВЫВ Ч X
 ВЫВ Ч1 X
 ВЫВ С X-Z
 ВЫВ С1 X
 ВЫВ К 1001-1003
 ВЫВ Б 1001
 ЗП Г:=1002
 ЗП Д:='0000000000000777'
 ЗП Е:=2.5
 ВЫВ С Г-Е
 ВЫВ С (1)
 ЗК Y:=00 010 2067 00 22 00001
 ЗКЛ Z:=16 010 0001
 ЗКП Z:='05 30 01234'
 ВЫВ К Y-Z
 ВЫВ С Y-Z
 ЗП К-М:=1001
 ВЫВ С К-М
 ЗП О:=1.
 ЗП П:=2.
 ЕСЛ О>1. ТО НА ПЛО
 ЕСЛ О≠1. ТО НА ПЛО
 ЕСЛ П≤1. ТО НА ПЛО
 ЕСЛ О≥2. ТО НА ПЛО
 ЕСЛ П>1. ТО НА ДА1
 НА ПЛО
ДА1 ЕСЛ П≠1. ТО НА ДА2
 НА ПЛО
ДА2 ЕСЛ О≤1. ТО НА ДА3
 НА ПЛО
ДА3 ЕСЛ О≥1. ТО НА ДА4
ПЛО ВЫВ С1 1
 НА ВСЕ
ДА4 ВЫВ С1 1001
ВСЕ КОН""",
    # узлы, условие, переходы, счет, снятие
    "sp15b": """\
 УСТ УЗЛ 1003
 УСТ УЗЛ 1006
 ПО УЗЛ 1003
 ВЫВ С 1001-1003
 ПО УЗЛ 1006
 ВЫП А:=А+1.
 ВЫП Б:=А*2.5
 ВЫП В:=Б-А
 ВЫП Г:=Б/А
 ВЫВ Ч А-Г
 ЕСЛ А<2. ТО НА ДАЛ
 ЕСЛ А=2. ТО НА ДВА
 СНЯ УЗЛ 1006
 ВЫВ С Y
ДАЛ НА КНЦ
ДВА ВЫВ К 1006
КНЦ КОН""",
    # останов по команде, запись в память и регистр, СТО
    "sp15c": """\
 УСТ КРА 1003
 ПО КРА 1003
 ВЫВ С X-Z
 ЗП X:='0000000000000100'
 СНЯ КРА 1003
 УСТ КРА 1010
 ПО КРА 1010
 ВЫВ С X-Z
 СТО
 КОН""",
    "sp15d": """\
 УСТ СЧ X
 ПО СЧ X
 ВЫВ С X
 СНЯ СЧ X
 УСТ ЗП Z
 ПО ЗП Z
 ВЫВ С Z
 КОН""",
    # все сообщения транслятора и конец задачи
    "sp15e": """\
 ЧУШЬ
 ВЫВ Ф 1
ДЛИННАЯ ВЫВ
 ВЫВ С 1(20)
 НА АБВ
 КОН""",
    # узлы без ПО, ВХО (не действует), авост: команды слова 1010 заменяются обращением к чужому листу
    "sp15f": """\
 УСТ УЗЛ 1002
 УСТ УЗЛ 1006
 ЗКЛ 1010:=00 22 76000
 ЗКП 1010:=00 010 0000
 ВХО 1002
 ВЫВ С X
 ПО АВОСТ
 ВЫВ К 1010
 СТО
 КОН""",
}


def spo(name, text):
    # адреса в тексте восьмеричные; данные - сразу за командами
    x = 0o1023
    for lab, n in (("X", 0), ("Y", 1), ("Z", 2)):
        text = text.replace(lab, f"{x + n:o}")
    return Spo(name.upper(), text)


class Vm(Ev):
    """Виртуальная память: лист-буфер 20, массивы в листах 21-23, том 2063 на НУ 30
    (вместо тома монитора), секторы - на МБ 10 и 20."""
    BUF, ARR = 0o20, 0o42000
    NEW, READ = 1 << 46, 1 << 47        # разряды 47 (не читать заранее) и 48 (чтение) слова ИНФ

    def __init__(self, name):
        super().__init__(name)
        self.passport = "ЛИС 0-26^ТРА 64^"
        self.area, self.log = "AR1", []
        self.data += [" AR1:    ,BSS , 256", " AR2:    ,BSS , 256", " AR3:    ,BSS , 47", " INF:    ,BSS , 2", " EXP:    ,BSS , 1", " BAD:    ,BSS , 64", " ORD:    ,BSS , 1"]
        self.one = self.lit(1)
        self.code += ["      14 ,VTM , 30777B", "      14 ,*62 ,", f"         ,XTA , {self.lit(0o3077 << 36 | 0x2063)}", "         ,*50 , 131B",
                      "         ,ATX , ORD"]
        self.title("ДОЗАКАЗ")
        self.show("ORD", 1)

    def sp(self, number, words, keep=8):
        for i, w in enumerate(words):
            self.code += [f"         ,XTA , {self.lit(w)}", f"         ,ATX , INF+{i}"]
        if number == 0o33:
            self.code += [f"      14 ,VTM , {self.area}", "         ,ITA , 14", "         ,AOX , INF", "         ,ATX , INF"]
        c = f"V{len(self.code)}"
        place = "AR3" if number == 0o33 else self.area
        self.code += [f"      13 ,VTM , {place}", f" {c}:   ,*66 , INF", f"       {keep} ,ATX , {number:o}B"]

    def put(self, ver, v, n, arr=ARR, bits=0):
        self.code += [f"       2 ,VTM , {arr:o}B", f"       3 ,VTM , {1 - n}", f"         ,XTA , {self.lit(ver << 24 | v)}", "      12 ,VJM , FILL"]
        self.sp(0o25, (bits | self.BUF << 30 | n << 15 | arr, v))

    def get(self, ver, v, n, arr=ARR):
        self.code += [f"       2 ,VTM , {arr:o}B", f"       3 ,VTM , {1 - n}", f"         ,XTA , {self.lit(0o7070 << 36)}", "      12 ,VJM , FILL"]
        self.sp(0o25, (self.READ | self.BUF << 30 | n << 15 | arr, v))
        self.code += [f"       2 ,VTM , {arr:o}B", f"       3 ,VTM , {1 - n}", "       4 ,VTM ,", f"         ,XTA , {self.lit(ver << 24 | v)}",
                      "         ,ATX , EXP", "      12 ,VJM , CHK", f"         ,ATX , BAD+{len(self.log)}"]
        self.log.append((ver, v, n))

    def card(self, zone, read):
        """СП 033: прочесть (read) или записать карту в зону zone."""
        self.sp(0o33, (read << 47 | self.BUF << 30 | zone << 15,), keep=0)

    def job(self):
        self.title("НЕ СОВПАЛО СЛОВ")
        self.show("BAD", len(self.log))
        self.code += ["         ,*74 ,",
                      " FILL: 2 ,ATX ,", f"         ,ARX , {self.one}", "       2 ,UTM , 1", "       3 ,VLM , FILL", "      12 ,UJ ,",
                      " CHK:    ,XTA , EXP", "       2 ,AEX ,", "         ,UZA , CHK1", "       4 ,UTM , 1", " CHK1:   ,XTA , EXP",
                      f"         ,ARX , {self.one}", "         ,ATX , EXP", "       2 ,UTM , 1", "       3 ,VLM , CHK", "         ,ITA , 4", "      12 ,UJ ,"]
        return super().job()


def sectors():
    d = Vm("SP25A")
    d.put(1, 5, 0o12)
    d.put(1, 0o370, 0o20)                       # через границу сектора
    d.put(2, 0o1000, 0o2000)                    # прямой обмен
    d.put(3, 0o4001, 0o1500, 0o42003)
    d.put(4, 0o77700, 0o1001, 0o42001)          # через границу барабанов 10 и 20
    for v, n, ver in ((5, 0o12, 1), (0o370, 0o20, 1), (0o1000, 0o2000, 2), (0o4001, 0o1500, 3), (0o77700, 0o1001, 4)):
        d.get(ver, v, n)
        d.get(ver, v, n, 0o42017)
    d.put(5, 0o1410, 0o20)                      # внутри прежде записанного напрямую
    d.get(2, 0o1000, 0o410)
    d.get(5, 0o1410, 0o20)
    d.get(2, 0o1430, 0o1350)
    d.put(6, 0o2000, 0o100, bits=d.NEW)         # остаток сектора не сохраняется
    d.get(6, 0o2000, 0o100)
    return d


def zones():
    d = Vm("SP25B")
    d.put(1, 0o200000, 0o3000)
    d.put(1, 0o203000, 0o3000)
    d.put(2, 0o206123, 0o1000)
    d.put(3, 0o177301, 0o1000, 0o42001)         # из секторной области в зонную
    d.put(4, 0o210000, 0o30, bits=d.NEW)
    d.put(7, 0o234400, 0o100)                   # в зону, где потом карта
    data = ((1, 0o200301, 0o5476), (2, 0o206123, 0o1000), (3, 0o200000, 0o301), (4, 0o210000, 0o30))
    d.get(3, 0o177301, 0o1000)
    for x in data:
        d.get(*x)
    d.card(0o107, 0)                            # закрыть
    d.area = "AR2"                              # второй экземпляр СП 025: карта - с диска
    d.card(0o107, 1)
    for x in data:
        d.get(*x)
    d.put(5, 0o200100, 0o30)
    d.get(5, 0o200100, 0o30)
    d.get(7, 0o234400, 0o100)
    return d


def ghost():
    """Номер зоны остается в СЕКН: сектор с тем же номером "найден" в буфере (errors.md)."""
    d = Vm("SP25C")
    d.put(1, 0o40000, 0o100)
    d.put(2, 0o200000, 0o2000)
    d.get(1, 0o40000, 0o100)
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
    for name, d in {"sp1a": plain(), "sp1b": jumps(), "sp1c": mods(), "sp1d": extra(),
                    "sp25a": sectors(), "sp25b": zones(), "sp25c": ghost(),
                    **{n: spo(n, t) for n, t in SPO.items()}}.items():
        open(f"{sys.argv[1]}/{name}.job", "w", encoding="utf-8").write(d.job())
