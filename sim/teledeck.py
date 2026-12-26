#!/usr/bin/env python3
"""Диалоговая задача для проверки выдачи на терминал (ТЕРМ, Э71ТК, БОНБОТ).

    sim/teledeck.py ФАЙЛ.job [--short|--ask|--esc]
        --short - без длинных массивов, для телетайпа (около 8 знаков в секунду)
        --ask - только прием, шифр 419998 (sim/rasp.scr)
        --esc - три приема, принятые коды печатаются восьмерично (sim/ttesc.scr)

В паспорте - раздел ТЕЛЕ: задача стоит на буфере ввода, пока ее не вызовут с
терминала директивой ШИФР 419999. Э71 (обмен с терминалом) со словом ВСЕЕД дает
шкалу терминалов задачи, номер первого вписывается в слова обмена:
    36-25 р. - А начала, 12-1 р. - А конца, 18-13 р. - терминал,
    41-40 р. - 2 выдача, 3 прием (в руководстве программиста наоборот),
    39 р. - свое приглашение, 37 р. - без перекодировки, 19 р. - слово последнее.
После каждого обмена задача ждет его конца (опрос состояния). Принятое с
терминала выдается обратно; сценарий с ответами - sim/tele.scr.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from e64deck import Deck, info, text, words  # noqa: E402

CR = 0o214
TEXTS = [                                       # (название, коды, без перекодировки)
    ("цифры и буквы", [*range(0o20), *range(0o40, 0o100)], 0),
    ("латинские и знаки", [*range(0o20, 0o40), *range(0o100, 0o140)], 0),
    ("старшие коды", [0o1, 0o140, 0o2, 0o141, 0o3, 0o142, 0o4, 0o143, 0o5, 0o144,
                      0o6, 0o145, 0o7, 0o146, 0o10, *range(0o147, 0o162)], 0),
    ("коды 160-177", [c for k in range(0o162, 0o200) if k not in (0o172, 0o175)
                      for c in (k & 7, k)], 0),
    ("переводы строк", [1, CR, 2, CR, CR, 3, 0o173, 4], 0),
    ("ровно 80", [k % 10 for k in range(80)], 0),
    ("81 и еще", [k % 10 for k in range(170)], 0),
    ("смена регистров", [0o40, 1, 0o103, 2, 0o41, 0o105, 3, 0o20, 0o42], 0),
    ("коды 200-213", [c for k in range(0o200, 0o214) for c in (1, k)], 0),
    ("коды 373-376", [1, 0o374, 2, 0o373, 3], 0),
    ("ЕТХ 375", [1, 0o375, 2], 0),
    ("конец 376", [1, 0o376, 2], 0),
    ("конец 172", [1, 2, 0o172, 3], 0),
    ("конец 175", [1, 2, 0o175, 3], 0),
    ("без перекодировки", [0o101, 0o102, 0o61, 0o62, 0o15, 0o12, 0o103, 0], 1),
    ("не входит в один буфер", [0o40 + k % 26 for k in range(360)], 0),
    ("конец", text("КОНЕЦ", CR), 0),
]

# Вид обмена (42-37 р.) - короткими командами с кодами 20, 21, 30, 34.
OUT, OUTRAW, IN, INOWN = "APX", "AUX", "RTE", "E+N"

d = Deck("TELE", "ТЕЛЕ^")
allw, term = d.label([(1 << 48) - 1]), d.label([0])
wait = d.label([5 << 40 | 1 << 18])              # опрос: ждать конца обмена
d.code += [f"         ,XTA , {allw}", f"         ,*71 , {allw}", "         ,ANX ,",
           "         ,ASN , 64-12", f"         ,AOX , {d.label([1 << 18])}",
           f"         ,ATX , {term}"]


def exchange(kind, lab, n):
    """Э71 над массивом lab из n слов и ожидание конца обмена."""
    d.n += 1
    iw = f"D{d.n:03d}"
    d.data += [f" {iw + ':':6}   ,{kind} , {lab}", f"            ,   , {lab}+{n - 1}"]
    d.code += [f"         ,XTA , {iw}", f"         ,AOX , {term}",
               f"         ,ATX , {iw}", f"         ,*71 , {iw}", f"         ,*71 , {wait}"]


def send(codes, kind=OUT):
    ws = words(codes + [0o377], 0o377)
    exchange(kind, d.label(ws), len(ws))


# Приглашения приема: стандартное "-" и свое; принятое выдается обратно.
ASK = [(IN, []), (INOWN, text("СВОЙ", 0o172))]

short = "--short" in sys.argv
esc = "--esc" in sys.argv
ask = esc or "--ask" in sys.argv
for _, codes, raw in TEXTS[:-1]:
    if ask or short and len(codes) > 85:
        continue
    send(codes, OUTRAW if raw else OUT)
for kind, prompt in ASK[:1] * 3 if esc else ASK:
    buf = d.label(words(prompt + [0] * (60 - len(prompt)), 0))
    exchange(kind, buf, 10)
    if esc:
        d.call(buf, f"{buf}+9", [info(2, l=16, d=20, k=5, last=1)])
    exchange(OUT, buf, 10)
send(TEXTS[-1][1])
open(sys.argv[1], "w", encoding="utf-8").write(
    d.job().replace("ШИФР 419999", "ШИФР 419998") if ask else d.job())
