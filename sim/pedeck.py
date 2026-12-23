#!/usr/bin/env python3
"""Две задачи для проверки Э53 между главной и подчиненной (ПРОЦЕС).

    sim/pedeck.py КАТАЛОГ     пишет peson.job и pedad.job

Подчиненная (419998, канал 056) гасит свою печать, строит таблицу портов, ставит
дешифратор событий, объявляет главную (Э53 25), отключается (26) и объявляет ее
с остановкой (46); дальше в цикле делает паузы. Ее данные лежат в начале
программы по постоянным адресам (SON_*), главная читает их Э62 52. Главная
(419999, канал 057) по очереди вызывает функции над подчиненной, события, порты
и обмен листами; каждая строка
печати - номер шага, экстракод, функция и ответ, у чтения памяти - слова. Сценарий - sim/pe.scr.
"""
import sys

from evdeck import Ev, mask_field
from gdrdeck import S

SON, DAD = 0x419998000000, 0x419999000000
KSON, KDAD = 0o56, 0o57
LOG, SAVE, DEC = 0o1001, 0o1011, 0o1031        # журнал событий, поле, дешифратор
SRB, SSB, STP = 0o1041, 0o1051, 0o1061         # буфер приема, выдачи, таблица портов
PAGE = 0o14                                    # лист для обмена
PORTS = {1: (("RB", 6), ("SB", 6)), 2: (("RB", 2), ("SB", 6))}


def pause(d, n):
    d.code += [f"         ,XTA , {d.lit(n)}", "         ,*50 , 7700B"]


def message(kan, port, n, off=0, keep=0):
    return n << 36 | off << 24 | keep << 23 | kan << 16 | port


def son():
    d = Ev("PESON")
    d.code += ["         ,UJ  , START", " LOG:    ,BSS , 8", " SAV:    ,BSS , 16",
               " DEC:    ,ATX , LOG+1", "         ,XTA , LOG", f"         ,ARX , {d.lit(1)}", "         ,ATX , LOG",
               "         ,XTA , LOG+1", "         ,AOX , LOG+2", "         ,ATX , LOG+2",
               "         ,XTA ,", "         ,*53 , 15B",
               f"         ,BSS , {SRB - DEC - 5}",
               " RB:     ,BSS , 8", " SB:     ,BSS , 8", " TP:     ,BSS , 8",
               f" START:  ,XTA , {d.lit(1 << 18)}", "         ,*62 , 44B"]
    d.table("TP", PORTS)
    d.ex(53, 0o22, "TP")
    d.ex(53, 0o11, "DEC")
    for i, w in enumerate((0, message(0, 0, 3), 0o111, 0o222, 0o333)):
        d.code += [f"         ,XTA , {d.lit(w)}", f"         ,ATX , SB+{i}"]
    d.code += [f"      14 ,VTM , {PAGE << 10:o}B", f"         ,XTA , {d.lit(0o5151)}", "      14 ,ATX ,"]
    d.code.append(" W:      ,BSS ,")
    pause(d, 2)
    d.ex(53, 0o25, DAD)
    d.code += ["         ,AOX ,", "         ,U1A , W"]
    d.ex(53, 0o26, 0)
    d.ex(53, 0o46, DAD)
    d.code.append(" P:      ,BSS ,")
    pause(d, 3)
    d.code.append("         ,UJ  , P")
    return d.job().replace("ШИФР 419999", "ШИФР 419998")


def dad():
    d = Ev("PEDAD")

    def wait(lab):
        d.code.append(f" {lab}:     ,BSS ,")
        pause(d, 2)
        d.ex(62, 0o101, 0)
        d.code += ["         ,AOX ,", f"         ,UZA , {lab}"]

    step = 0

    def mark(kind, what=0):
        """Номер шага и что делается - первое слово печатаемой строки."""
        nonlocal step
        step += 1
        d.code += [f"         ,XTA , {d.lit(step << 36 | kind << 18 | what)}", "         ,ATX , RES"]

    def call(fn, acc=SON, m15="BUF", words=(), ext=53, show=0):
        mark(int(str(ext), 8), fn)
        for i, w in enumerate(words):
            d.code += [f"         ,XTA , {d.lit(w)}", f"         ,ATX , BUF+{i}"]
        d.code.append(f"      13 ,VTM , {m15 if isinstance(m15, str) else format(m15, 'o') + 'B'}")
        d.ex(ext, fn, acc)
        d.code.append("      12 ,VJM , PRINT")

    def look(lab, n):
        """Напечатать n слов своей памяти (кратно 4) подпрограммой SHOWn."""
        assert n in (4, 12)
        d.code += [f"      11 ,VTM , {lab}", f"      12 ,VJM , SHOW{n}"]

    def peek(addr, n, what):
        """n слов памяти подчиненной - через Э62 52."""
        mark(0o52, addr)
        d.code += [f"         ,XTA , {d.lit(S | 1 << 30 | addr)}", f"       9 ,VTM , {1 - n}", "      12 ,VJM , PEEK"]

    def send(what, who, w, acc=1, fn=0o23):
        mark(0o53, fn)
        d.code += [f"         ,XTA , {d.lit(who)}", "         ,ATX , SB", f"         ,XTA , {d.lit(w)}", "         ,ATX , SB+1"]
        d.ex(53, fn, acc)
        d.code.append("      12 ,VJM , PRINT")
    d.table("TP", PORTS)
    d.ex(53, 0o22, "TP")
    wait("W1")
    call(0o24)
    call(0o24, KSON)
    call(0o24, 0o55)
    # маска и шкала событий подчиненной
    call(0o36), call(0o36)
    call(0o34, words=[0o77777777]), call(0o24)
    call(0o34, m15=0o76000), call(0o32, m15=0o76000)
    call(0o32, words=[6]), call(0o32, words=[S | 2]), call(0o36), call(0o36)
    call(0o32, words=[0o1000000]), call(0o36)
    call(0o42), call(0o24), call(0o40), call(0o24)
    call(0o43, m15=0o1100), call(0o24), call(0o43, m15=0o76000), call(0o43, m15=DEC), call(0o24)
    # событие приходит в дешифратор подчиненной
    call(0o32, words=[0o10])
    call(0o31), pause(d, 6), call(0o31)
    peek(LOG, 3, "ЖУРНАЛ СОБЫТИЙ")
    call(0o32, words=[0o20]), pause(d, 6)
    peek(LOG, 3, "ЖУРНАЛ СОБЫТИЙ")
    call(0o47), call(0o30), call(0o30), call(0o47)
    # сообщения
    send("ПО КАНАЛУ", 0, message(KSON, 1, 4))
    peek(SRB, 6, "ПРИНЯТО"), peek(STP, 3, "ТАБЛИЦА ПОРТОВ")
    send("ПРИЕМ ЗАКРЫТ", 0, message(KSON, 1, 4))
    send("ДЛИННОЕ", 0, message(KSON, 2, 3))
    send("БЕЗ ЗАКРЫТИЯ, СО СДВИГОМ", 0, message(KSON, 2, 1, 1, 1), 1 << 24 | 1)
    peek(SRB, 6, "ПРИНЯТО"), peek(STP, 3, "ТАБЛИЦА ПОРТОВ")
    send("ПО ШИФРУ", SON, message(0, 2, 2, 0, 1), 2)
    peek(SRB, 6, "ПРИНЯТО")
    send("ПО ШИФРУ И КАНАЛУ", SON, message(KSON, 2, 1, 0, 1))
    send("ДРУГОЙ ШИФР", 0x777777000000, message(KSON, 2, 1))
    send("НЕТ ПОРТА", 0, message(KSON, 3, 1))
    send("ПОРТ 0", 0, message(KSON, 0, 1))
    call(0o36), call(0o16, 0)
    for what, w in (("ОТ ПОДЧИНЕННОЙ", KSON << 40 | 1 << 24 | KDAD << 16 | 1), ("ПОВТОР", KSON << 40 | 1 << 24 | KDAD << 16 | 1),
                    ("К ПОДЧИНЕННОЙ", KDAD << 40 | 1 << 24 | KSON << 16 | 2)):
        send(what, 0, message(0, 0, 1), w, 0o45)
    look("RB", 12), look("TP", 12), peek(SRB, 6, "ПРИНЯТО")
    call(0o16, 0), call(0o41, 1), call(0o16, 0)
    # листы: есть у обеих; нет у главной; нет ни у той, ни у другой
    here = f"{PAGE << 10:o}B"
    d.code += [f"      14 ,VTM , {here}", f"         ,XTA , {d.lit(0o4242)}", "      14 ,ATX ,"]
    swap = lambda mine, his: [(0o40 | his) << 6 * (mine & 7) if mine >> 3 == i else 0 for i in range(4)]
    call(0o35, words=swap(PAGE, PAGE))
    look(here, 4), peek(PAGE << 10, 1, "ЛИСТ ПОДЧИНЕННОЙ")
    call(0o35, words=swap(PAGE, 0o33)), peek(0o33 << 10, 1, "ЛИСТ 33 ПОДЧИНЕННОЙ")
    call(0o35, words=swap(PAGE, 0o33))
    look(here, 4)
    call(0o35, words=swap(0o34, 0o35))
    call(0o35, words=swap(PAGE, 0)), call(0o35, words=swap(PAGE, 0)), call(0o35, m15=0o76000)
    call(0o36)
    # логические номера
    for m in (0o20, 0o40020, 0o30, 0o40030, 0, 0o77, 0o10030):
        call(0o37, m15=m)
    # событие подчиненной - главной: поле упрятывания и маска Э62 63, 64
    call(0o63, m15="DFL+9", ext=62)
    call(0o64, words=[0o77777777], ext=62)
    call(0o31), pause(d, 4), call(0o32, words=[4]), pause(d, 6)
    call(0o101, 0, ext=62), call(0o65, ext=62), call(0o16, 0)
    mask_field(d, "DFL+4")
    look("DFL", 12)
    call(0o31), call(0o30), call(0o33), pause(d, 20), call(0o33), call(0o24)
    d.code += ["         ,*74 ,", " PRINT:  ,ATX , RES+1"]
    d.show("RES", 2)
    d.code += ["      12 ,UJ  ,", " PEEK:   ,ATX , WRD+1", "       8 ,VTM , BUF", " PK:     ,ITA , 8",
               "         ,ASN , 64-15", "         ,AOX , WRD+1", "         ,ATX , WRD", "      13 ,VTM , WRD"]
    d.ex(62, 0o52, SON)
    d.code += [f"         ,XTA , WRD+1", f"         ,ARX , {d.lit(1)}", "         ,ATX , WRD+1",
               "       8 ,UTM , 1", "       9 ,VLM , PK", "      11 ,VTM , BUF",
               "         ,XTA , RES", "         ,ATX , RES+1", "         ,UJ  , SHOW12"]
    for n in (12, 4):
        d.code += [f" SHOW{n}:{'' if n > 9 else ' '} ,BSS ,", f"      10 ,VTM , {1 - n}"]
        d.code += [f" SH{n}:   ,BSS ,", "      11 ,XTA ,", f"      10 ,ATX , VIEW+{n - 1}", "      11 ,UTM , 1", f"      10 ,VLM , SH{n}"]
        d.show("VIEW", n)
        d.code.append("      12 ,UJ  ,")
    d.code = [c for c in d.code]
    d.data += [" VIEW:   ,BSS , 12"]
    d.data += [" BUF:    ,BSS , 12", " RES:    ,BSS , 2", " WRD:    ,BSS , 2", " DFL:    ,BSS , 24",
               " RB:     ,BSS , 12", *[f" {'SB:' if i == 0 else '   '}     ,LOG , {0o4000 + i:o}" for i in range(8)], " TP:     ,BSS , 12"]
    return d.job()


if __name__ == "__main__":
    for name, text in (("peson", son()), ("pedad", dad())):
        open(f"{sys.argv[1]}/{name}.job", "w", encoding="utf-8").write(text)
