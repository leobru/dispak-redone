#!/usr/bin/env python3
"""Две задачи для проверки экстракодов задачи-МАРС (MARS.md): сценарий sim/mars.scr.

    sim/marsdeck.py КАТАЛОГ [ЭТАП...]     пишет marssrv.job и marscli.job (с этапами - в имени)

Этапы: copy swap md 152 (без аргументов - эти), 152a - Э50 152 с кодом авоста, orphan -
МАРС кончается раньше клиента (sim/mars2.scr).

Сервер (шифр 419998) объявляет себя МАРСом (Э50 217), ждет в шкале Ш1М (Э65 77777,
функция 0, слово 48 буфера) клиента и вызывает для него функции по списку SERVE.
Клиент (419999) обращается к нему Э62 127; печатает ответ, М15 и лист 20.
"""
import sys

from calls import S
from e64deck import Deck, info

FUN = 0o77777
PG = 0o20                       # лист клиента и сервера для пересылок
A = PG * 1024
VOL = 0o40
TRIES = 300                     # проб сервера


class D(Deck):
    def __init__(self, name):
        super().__init__(name)
        self.data += [" BUF:    ,BSS , 64", " RES:    ,BSS , 4"]
        self.lits = {}

    def title(self, what):
        super().title(what.upper())

    def lit(self, w):
        if w not in self.lits:
            self.lits[w] = self.label([w])
        return self.lits[w]

    def show(self, a="RES", b="RES+2"):
        self.call(a, b, [info(2, l=16, d=20, k=4, last=1)])

    def regs(self):
        self.code += ["         ,ATX , RES", "         ,ITA , 13", "         ,ATX , RES+1",
                      "         ,ITA , 14", "         ,ATX , RES+2"]
        self.show()

    def pause(self):
        self.code += [f"         ,XTA , {self.lit(2)}", "         ,*50 , 7700B"]

    def fill(self, mark):
        for i in range(4):
            self.code += [f"         ,XTA , {self.lit(mark + i)}", f"      14 ,VTM , {A}", f"      14 ,ATX , {i}"]

    def page(self):
        for i in range(4):
            self.code += [f"      14 ,VTM , {A}", f"      14 ,XTA , {i}", f"         ,ATX , BUF+{i}"]
        self.show("BUF", "BUF+3")


def server(stages):
    d = D("MARSSRV")
    d.title("Э50 217")
    d.code += [f"         ,XTA , {d.lit(0o6666666666666666)}", "         ,*50 , 217B"]
    d.regs()
    waits = [0]

    def wait():
        """Ждать задачу в Ш1М; ее номер - в М10."""
        waits[0] += 1
        w = f"W{waits[0]}"
        d.code += [f"       9 ,VTM , {-TRIES}", f" {w}:     ,XTA ,"]
        d.pause()
        d.code += ["       7 ,VTM , BUF", "         ,XTA ,", f"         ,*65 , {FUN:o}B",
                   "         ,XTA , BUF+48", "         ,AOX , BUF+50", f"         ,U1A , G{waits[0]}",
                   f"       9 ,VLM , {w}", "         ,UJ  , BAD", f" G{waits[0]}:     ,ANX ,", "         ,ATI , 8"]
        d.title(f"клиент пришел, ждет {waits[0]}")
        d.code += ["         ,ITA , 8", "         ,ATX , RES", "         ,XTA , BUF+48", "         ,ATX , RES+1",
                   "         ,XTA , BUF+50", "         ,ATX , RES+2"]
        d.show()                # номер, Ш1М, ШАРКЗМ
        d.code += ["         ,XTA ,", "         ,*53 , 17B"]
        d.regs()

    def e65(fn, rmr, m15):
        d.title(f"Э65 {FUN:o} {fn} РМР {rmr:o} М15 {m15:o}")
        d.code += ["         ,ITA , 8", "         ,ATI , 7", f"      13 ,VTM , {m15:o}B",
                   f"         ,XTA , {d.lit(rmr)}", "         ,ASN , 64+48", f"         ,XTA , {d.lit(fn)}",
                   f"         ,*65 , {FUN:o}B"]
        d.regs()

    def e62(fn, acc):
        d.title(f"Э62 {fn:o} {acc:o}")
        d.code += ["         ,ITA , 8", "         ,ATI , 7", "         ,ITA , 8", "         ,ATI , 13",
                   f"         ,XTA , {d.lit(acc)}", f"         ,*62 , {fn:o}B"]
        d.regs()
    if "copy" in stages:        # слова клиента и обратно
        wait()
        copy = 4 << 30 | A << 15 | A
        d.fill(0o7000)
        e62(0o104, S | copy)
        d.page()
        d.fill(0o7000)
        e62(0o104, copy)
        e65(1, 0o1111, 0o2222)
    if "swap" in stages:        # обмен листами
        wait()
        d.fill(0o6000)
        e62(0o107, PG << 6 | PG)
        d.page()
        e65(1, 0o3333, 0o4444)
    if "md" in stages:          # клиент читает зону 1 с МД в свой лист
        wait()
        e65(4, 1 << 39 | PG << 30 | VOL << 12 | 1, 0)
        wait()                  # после обмена он снова в Ш1М
        e65(1, 0o5555, 0o6666)
    for st, m15 in (("152", 0), ("152a", 0o57)):    # М15 - код авоста
        if st in stages:
            wait()
            d.title(f"Э50 152 М15 {m15:o}")
            d.code += ["         ,ITA , 8", "         ,ATI , 7", f"      13 ,VTM , {m15:o}B",
                       f"         ,XTA , {d.lit(0o7777)}", "         ,*50 , 152B"]
            d.regs()
    if "orphan" in stages:      # МАРС кончается раньше клиента
        wait()
        e65(1, 0o1234, 0)
    else:
        wait()                  # клиент кончился и ждет в ШАРКЗМ
        e65(1, 0, 0)
    d.code += ["         ,*74 ,", " BAD:    ,XTA ,"]
    d.title("клиента нет")
    d.show("BUF", "BUF+63")
    return d.job().replace("ШИФР 419999", "ШИФР 419998")


def client(stages):
    d = D("MARSCLI")
    d.passport = f"ЛЕНТ {VOL:o}(2048)^"
    d.fill(0o1000)
    for i in range(1, len(stages) + 1):
        d.title(f"Э62 127, раз {i}")
        lab = f"R{i}"
        d.code.append(f" {lab}:     ,XTA ,")
        d.pause()
        d.code += ["      13 ,VTM , 1", "         ,XTA ,", "         ,*62 , 127B"]
        if i == 1:              # 3 - МАРСа еще нет
            d.code += ["         ,ATX , RES", f"         ,AEX , {d.lit(3)}", "         ,AOX ,",
                       f"         ,UZA , {lab}", "         ,XTA , RES"]
        d.regs()
        d.page()
    return d.job()


if __name__ == "__main__":
    stages, suf = sys.argv[2:] or ["copy", "swap", "md", "152"], "".join(sys.argv[2:])
    for name, text in (("marssrv", server(stages)), ("marscli", client(stages))):
        open(f"{sys.argv[1]}/{name}{suf}.job", "w", encoding="utf-8").write(text)
