#!/usr/bin/env python3
"""Колоды для БОП2 (раздел паспорта ПЕЧ: текст крупными буквами после задачи).

    sim/bopdeck.py КАТАЛОГ     пишет туда bopN.job; эталон - sim/bop-out.ref
                               (tools/deckcheck.sh bop)

В разделе не больше 30 символов (5 слов ПЕЧМ0), строка БОП2 - 18.
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from e64deck import Deck  # noqa: E402

TEXTS = [
    "А",                                  # один символ, строка по центру
    "АБВГДЕЖЗИЙКЛМНОПР",                  # 17
    "СТУФХЦЧШЩЫЬЭЮЯDFGI",                 # ровно 18
    "JLNQRSUVWZ0123456789+-",             # перенос, короткая 2-я строка
    "/,.()*=;:<>",                        # знаки
    "А Б В",                              # пробелы
    "АБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЫЬ",       # 28
    "АБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЫЬЭЮ",     # 30 - все место раздела
    "",                                   # пустой раздел
    "АБ      ",                           # концевые пробелы
    "АБВГДЕЖЗИЙКЛМНОПРСТУФХЦ ",           # пробел в конце 2-й строки
]

for i, t in enumerate(TEXTS, 1):
    d = Deck(f"BOP{i}", f"ПЕЧ {t}^")
    d.title(f"ПЕЧ {i}")
    with open(f"{sys.argv[1]}/bop{i}.job", "w", encoding="utf-8") as f:
        f.write(d.job())
