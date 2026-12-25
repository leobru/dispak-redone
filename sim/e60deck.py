#!/usr/bin/env python3
"""Колоды для проверки экстракода Э60 (запрос образа перфокарты, введенной по
А3): tools/deckcheck.sh e60.

    sim/e60deck.py КАТАЛОГ     пишет туда e60.job (чтение массива А3 - это сам
                               текст колоды с картами CARDS за *END FILE) и по
                               колоде на каждый авост
"""
import sys

from e64deck import Deck, info

A = "АБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЫЬЭЮЯ0123456789+-/,.()=*"
CARDS = (["", "", "", "А", "АА", "ААА", " " * 70 + "А", "Ж" * 72, "Ж" * 71 + "Б", "Ж" * 60, "Ж" * 72, "АБВГД" * 14]
         # без повторов: 5 символов в слове, 15 слов на карту, больше зоны
         + ["".join(A[(i * 7 + j) % len(A)] for j in range(72)) for i in range(90)]
         # повторы, начинающиеся не с начала слова
         + ["АБВ"[:i % 3 + 1] + "Э" * (40 + i) + "Ю" for i in range(12)])


class D(Deck):
    def op(self, *ops):
        for o in ops:
            self.code.append(o if o.startswith(" ") or ":" in o[:8] else f"         ,{o}")

    def read(self, what, addr="BUF", full=True):
        """Одно чтение; печать М16 и образа."""
        self.title(what)
        self.op(f"*60 , {addr}", "ITA , 14", "ATX , REG")
        self.call("REG", "REG", [info(2, l=16, d=20, k=1, last=1)])
        if full:
            self.call("BUF", "BUF+23", [info(2, l=16, d=20, k=6, last=1)])

    def rest(self, what):
        """Чтение до концевой карты; печать циклической суммы каждой карты."""
        n = self.n
        self.title(what)
        self.op("      11 ,VTM , 0", f" R{n:03d}:   ,*60 , BUF", "ITA , 14", "ATX , REG",
                "      12 ,VTM , -23", "XTA ,", f" S{n:03d}: 12 ,ARX , BUF+23", f"      12 ,VLM , S{n:03d}",
                "      11 ,ATX , SUM", "      11 ,UTM , 1", "XTA , REG", f"U1A , R{n:03d}",
                "ITA , 11", "ATX , REG")
        self.call("REG", "REG", [info(2, l=16, d=20, k=1, last=1)])
        self.call("SUM", "SUM+419", [info(2, l=16, d=20, k=6, last=1)])

    def text(self, cards=()):
        self.data += [" REG:    ,LOG ,", " BUF:    ,BSS , 24", " SUM:    ,BSS , 420", " BIG:    ,BSS , 2100"]
        for i, o in enumerate(self.code[:-1]):      # возврат из Э60 - к следующему слову
            if "*60" in o and ":" not in self.code[i + 1][:8]:
                self.code[i + 1] = f" A{i:03d}:" + self.code[i + 1][6:]
        j = self.job()
        return j.replace("*END FILE\n", "*END FILE\n" + "".join(c + "\n" for c in cards))


def main_deck():
    d = D("E60")
    d.op("*60 , 77777B")
    for i in range(3):
        d.read(f"КАРТА {i + 1}")
    d.read("АДРЕС 0", "0")
    d.read("СЛЕДУЮЩАЯ")
    d.read("С НАЧАЛА", "77777B", False)
    d.title("БУФЕР В ДВУХ ЛИСТАХ")
    d.op("      10 ,VTM , BIG", "ITA , 10", "AAX , =76000", "ATI , 10","      10 ,UTM , 2036",
         "      10 ,*60 , 0", "      12 ,VTM , -23", " MOV:  10 ,XTA , 0", "      12 ,ATX , BUF+23",
         "      10 ,UTM , 1", "      12 ,VLM , MOV")
    d.call("BUF", "BUF+23", [info(2, l=16, d=20, k=6, last=1)])
    d.rest("ДО КОНЦА")
    d.read("С НАЧАЛА", "77777B", False)
    d.read("КАРТА 1")
    return d


def end_deck():
    d = D("E60END")
    d.op("*60 , 77777B")
    d.rest("ДО КОНЦА")
    d.read("ПОСЛЕ КОНЦА")
    d.read("ЕЩЕ")
    return d


# Э60 по адресу из М1 (в правой половине слова), М2:= М16, конец задачи
CODE = "ШИФР 419999 ЗС5^\nЛИС {}^\nВХО 2000^\nВРЕ 10^\nЕВ2000К01 24 {} 01 060 0000{}К16 044 0002 00 074 0000{}ЕКОНЕЦ\n"

A3 = "ЕВ1А3\n\x1dТЕСТ\n\x1d"
INFO = "\nВ2100С0000576400006013С1000002040240005"    # Э64: образ карты


def alien(addr):
    d = D("E60AL")
    d.passport = "ЛИС 0-26^"
    d.op("*60 , 77777B", f"      10 ,VTM , {addr}", "      10 ,*60 , 0")
    return d


def main():
    jobs = {
        "e60": main_deck().text(CARDS), "e60end": end_deck().text(),
        # листов буфера у задачи нет: ОЗУ хватает; исчерпано; хватает на один из двух
        "e60part": CODE.format("1", "05764", "К00 22 00000 00 064 2100", INFO + A3),
        "e60oz": CODE.format("1^\nОЗУ 2", "76000", "", A3), "e60al2": alien("55764B").text(),
        # нет второго массива; второй массив не А3
        "e60no": CODE.format("0-2", "02100", "", ""), "e60k": CODE.format("0-2", "02100", "", "ЕВ4000Ч5\n")}
    for name, text in jobs.items():
        with open(f"{sys.argv[1]}/{name}.job", "w", encoding="utf-8") as f:
            f.write(text)


if __name__ == "__main__":
    main()
