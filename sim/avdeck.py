#!/usr/bin/env python3
"""Колоды для АВРАСП (авосты задачи) - tools/deckcheck.sh av.

    sim/avdeck.py КАТАЛОГ     эталон - sim/av-out.ref

av_ПРИЧИНА - авост без обработки: печать причины, регистров, конец задачи;
sp_...     - авосты с программой реакции (Э50 102 - сколько авостов, Э50 103 -
             адрес). Она печатает слово перед своим входом, сумматор и ИР 1-17,
             потом устраивает следующий авост; последний - сверх заказанного числа;
os_...     - то же с СПО: вход задан Э67 (останов, вход в СПО), в слово перед ним АВРАСП пишет вид авоста;
tm_...     - кончилось время;
vd_...     - раздел паспорта АВОСТ: вход в ячейку 20 (1-й род) и программа с
             барабана (2-й род);
kr_...     - остановы Э67 (адрес команды, считывание, запись).
"""
import sys

from evdeck import Ev, octal

BAD = "76000B"          # чужой лист


CAUSE = {  # причина: команды
    "div": lambda d: [f"         ,XTA , {d.lit(0o4050000000000000)}", "         ,NTR ,", "         ,A/X , ZERO"],
    "ovf": lambda d: [f"         ,XTA , {d.lit(0o7750000000000000)}", "         ,A*X , BIG"],
    "read": lambda d: [f"         ,XTA , {BAD}"],
    "write": lambda d: [f"         ,ATX , {BAD}"],
    "jump": lambda d: [f"         ,UJ  , {BAD}"],
    "priv": lambda d: ["         ,UJ  , PRIV"],         # РЕГ в режиме задачи
    # запись числом, а не командой (без СПЕЦ, см. ниже); слово должно уйти из БРЗ
    "kk": lambda d: ["         ,XTA , ZERO", "         ,ATX , NUM",
                     *[f"         ,ATX , REGS+{i}" for i in range(1, 12)], "         ,UJ  , NUM"],
    # то же дальше 700 слов от СПО: не "ЗАТЕРТО СПО", а авост в СПО
    "kkf": lambda d: ["         ,XTA , ZERO", "         ,ATX , 4000B",
                      *[f"         ,ATX , REGS+{i}" for i in range(1, 12)], "         ,UJ  , 4000B"],
    "ext": lambda d: ["         ,*53 , 53B"],
    # перед авостом - МОДА: АВРАСП запоминает М20
    "utc": lambda d: ["         ,UTC , 5", f"         ,XTA , {BAD}"],
    "wtc": lambda d: [f"         ,WTC , {d.lit(3)}", f"         ,XTA , {BAD}"],
}


def crash(d, cause):
    # в сумматоре и регистрах - известные числа: после Э64 они случайны
    d.code += [f"       {r} ,VTM , {r}{r}B" for r in (1, 5, 7)]
    d.code += [f"         ,XTA , {d.lit(0x123456)}", *CAUSE[cause](d)]


def tail(d):
    d.data += [" ZERO:   ,LOG , 0", " BIG:    ,LOG , 7750000000000000", " PRIV:   ,LOG , 0002000000000000",
               " NUM:    ,BSS , 2", " REGS:   ,BSS , 17", " SUM:    ,BSS , 1", " CNT:    ,LOG , 0"]


def react(d, count):
    """Кто получает авосты: СПО (count = None) или программа реакции."""
    if count is None:
        # Э67 0: сумматор - 16 р. и адрес входа
        d.code += ["      14 ,VTM , SPO", "         ,ITA , 14", f"         ,AOX , {d.lit(1 << 15)}", "         ,*67 , 0"]
    else:
        d.ex(50, 0o102, count)
        d.ex(50, 0o103, "SPO")


def spo(d, causes, count):
    """Печать и следующий авост из causes."""
    react(d, count)
    crash(d, causes[0])
    d.code += [" INF:    ,LOG , 0", " SPO:    ,ATX , SUM"]
    for r in range(1, 16):
        d.code += [f"         ,ITA , {r}", f"         ,ATX , REGS+{r}"]
    d.title("СПО")
    d.show("INF", 1)
    d.show("SUM", 1)
    d.show("REGS", 16)
    d.code += ["         ,NTR , 3", "         ,XTA , CNT", f"         ,ARX , {d.lit(1)}", "         ,ATX , CNT"]
    for i, c in enumerate(causes[1:], 1):
        d.code += [f"         ,AEX , {d.lit(i)}", f"         ,U1A , N{i}"]
        crash(d, c)
        d.code += [f" N{i}:     ,XTA , CNT"]


def osret(d):
    """СПО печатает и возвращается в задачу."""
    react(d, None)
    crash(d, "ext")
    d.code.append(" GO:     ,XTA , CNT")
    d.title("ВОЗВРАТ ИЗ СПО")
    d.code += ["         ,*74 ,", " INF:    ,LOG , 0", " SPO:    ,ATX , SUM"]
    d.title("СПО")
    d.show("INF", 1)
    # Э67 из СПО - возврат: 46-32 - адрес, 31-17 - М20, 15-1 - ИР 16
    d.code += ["         ,NTR , 3", "      14 ,VTM , GO", "         ,ITA , 14", "         ,ASN , 64-31",
               f"         ,AOX , {d.lit(1 << 16)}", "         ,*67 , 0"]


def dump(d, cell, drum=0):
    """АВОСТ в паспорте: в ячейке cell - переход на VYD; drum - слово Э70, абзац с
    ней пишется на барабан, а в памяти ячейка портится."""
    d.code += ["         ,XTA , IVYD", f"         ,ATX , {cell:o}B"]
    if drum:
        d.code += [f"         ,*70 , {d.lit(drum)}", "         ,XTA , ZERO", f"         ,ATX , {cell:o}B"]
    d.data += [" IVYD:   ,UJ  , VYD", "         ,UJ  , VYD"]
    crash(d, "read")
    d.code += [" VYD:    ,ATX , SUM"]
    d.title("АВОСТНАЯ ВЫДАЧА")
    d.show("SUM", 1)


def loop(d):
    d.code += [" LOOP:   ,XTA , ZERO", "         ,UJ  , LOOP"]


def spotime(d, count):
    react(d, count)
    loop(d)
    d.code += [" INF:    ,LOG , 0", " SPO:    ,ATX , SUM"]
    d.title("СПО")
    d.show("INF", 1)


def stop(kind, spo_too):
    def body(d):
        if spo_too:
            d.ex(50, 0o102, 3)
            d.ex(50, 0o103, "SPO")
        d.code += [f"         ,*67 , I{kind}", " GO:     ,XTA , CNT", "         ,ATX , CNT", " HERE:   ,XTA , CNT"]
        d.title("ВОЗВРАТ ПОД Э67")
        d.code += ["         ,*74 ,"]
        d.code += [" INF:    ,LOG , 0", " SPO:    ,ATX , SUM"]
        d.title("ОСТАНОВ ПЕРЕХВАЧЕН")
        d.show("INF", 1)
        what, cell = {0: (0, "HERE"), 1: (1, "CNT"), 2: (2, "CNT")}[kind]
        # 39-25 - адрес перехода, 24 - печатать, 22-21 - вид, 15-1 - адрес останова
        d.data += [f" I{kind}:     ,UJ  , GO", f"       {8 | what} ,    , {cell}"]
    return body


JOBS = {f"av_{c}": ("", (lambda c: lambda d: crash(d, c))(c)) for c in CAUSE}
# В ЗС5 есть СПЕЦ (записи задачи - командой), и КК невозможен; второй СПЕЦ его гасит
del JOBS["av_kkf"]
JOBS["av_kk"] = ("СПЕ^", JOBS["av_kk"][1])
JOBS |= {
    "sp_one": ("", lambda d: spo(d, ["read"], 0)),
    "sp_many": ("", lambda d: spo(d, ["div", "ovf", "write", "ext"], 3)),
    "sp_kk": ("СПЕ^", lambda d: spo(d, ["kk", "utc", "wtc", "jump"], 2)),
    "vd_20": ("АВО^", lambda d: dump(d, 0o20)),
    # абзац 1 листа 0 - на барабан 21, тракт 15, сектор 2
    "vd_mb": ("АВО Б21Т15С2А410^",
              lambda d: dump(d, 0o410, 1 << 47 | 1 << 24 | 0o21 << 12 | 2 << 6 | 0o15)),
    "tm_av": ("ВРЕ 1^", loop),
    "tm_sp": ("ВРЕ 1^", lambda d: spotime(d, 2)),
    "tm_os": ("ВРЕ 1^", lambda d: spotime(d, None)),
    "os_err": ("", lambda d: spo(d, ["read", "div", "ovf", "ext"], None)),
    "os_kk": ("СПЕ^", lambda d: spo(d, ["kk", "utc", "wtc", "jump"], None)),
    "os_kkf": ("СПЕ^", lambda d: spo(d, ["kkf"], None)),
    "os_mod": ("", lambda d: spo(d, ["utc", "wtc", "write", "jump"], None)),
    "os_ret": ("", osret),
    "kr_kra": ("", stop(0, False)),
    # вид 1 - считывание, 2 - запись (в руководстве наоборот)
    "kr_sch": ("", stop(1, False)),
    "kr_zap": ("", stop(2, False)),
    "kr_spo": ("", stop(1, True)),
}

if __name__ == "__main__":
    for name, (passport, body) in JOBS.items():
        d = Ev(name.upper().replace("_", ""))
        d.passport = passport
        d.title("НАЧАЛО")
        body(d)
        tail(d)
        open(f"{sys.argv[1]}/{name}.job", "w", encoding="utf-8").write(d.job())
