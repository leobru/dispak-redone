#!/usr/bin/env python3
"""
Конфигурация архива (АРФА) на пробном 2053 и том архива.

    tools/mkarch.py [--image build/2053.bin] [--out build/arch] 

В каталоге --out получаются:
  2053.bin   копия образа: в словах ТРАКТЫ всех вариантов конфигурации (зона
             0750) зажжён Е16 - "АРХИВ ДА", в зоне 0751 - параметры архива;
  2054.bin   чистый том с расписанными каталогами (и дубли на нём же);
  gen.log    протокол генератора, arch.txt - сеанса ARFA.
Затем в SIMH (sim/arch.scr) программа ARFA заводит администратора, бюджеты и
области; прогон с этими дисками - ARCH=build/arch sim/prik.sh СЦЕНАРИЙ.
Параметры и каталоги пишет сам генератор архива (СЕРВИС, ГЕН): задача архива
(текст - АРХ в stat2s.be) пускается под dispak --bootstrap, ответы - DIALOG.
Постановка архива - Dispak-sysprog-guide.md, разд. 8.2. Исходный образ и диски
не меняются. Номер терминала генератора даёт ячейка 1 (E65_1), ключ росписи -
тумблерный регистр.
"""
import argparse
import os
import shutil
import struct
import subprocess
import sys

ZONE = 1032                     # слов в зоне: 8 служебных и 1024
M48 = (1 << 48) - 1
CONFIG = 0o754                  # физические зоны = логические + 4
PARAMS = 0o755
VOLUME = 2054                   # его же ставит на md03 sim/setup.sh
TRAKTY = 0o15
DISKS = os.path.expanduser("~/git/besm6.github.io/download/disks")

DECK = """ШИФР 419919810621^
ОЗУ 18‾
ВРЕ 95959‾
ВХО 76000‾
Е
В 76000
К 00 22 00000 00 050 0136
К 00 22 00000 00 062 0131
К 07 120 6011 00 036 0130
К 07 115 6012 07 100 6012
К 15 24 40000 00 050 0131
К 07 26 76006 00 074 0000
К 07 110 6012 00 050 0121
К 00 22 00000 07 170 6013
К 00 30 70003 00 22 00000
К 00 360 7417 00 360 7417
К 10 177 0000 00 020 0000
К 00 010 3400 00 041 0721
ЕКОНЕЦ
"""

# Ответы генератору по порядку вопросов (ЭВМ, шифры, длина, группы, ...).
DIALOG = """СЕРВИС
ГЕН
{v}
{v}
ДА
ДА
3
3

999999
0099
..
2000


00
НЕТ
0
НЕТ
ДА
ДА
ЗАП
КНЦ
"""


def load(name):
    d = open(name, "rb").read()
    return list(struct.unpack(f"<{len(d) // 8}Q", d[:len(d) // 8 * 8]))


def save(name, w):
    with open(name, "wb") as f:
        f.write(struct.pack(f"<{len(w)}Q", *w))


def checksum(w, z):
    cs = 0
    for x in w[z * ZONE + 8:(z + 1) * ZONE]:
        cs += x & M48
        cs = (cs & M48) + (cs >> 48)
    for i in (3, 7):
        w[z * ZONE + i] = w[z * ZONE + i] & ~M48 | cs


def blank(vol):
    """Разметка - от тома 2048, данные нулевые с числовой свёрткой."""
    w = load(os.path.join(DISKS, "sbor2048.bin"))
    for z in range(len(w) // ZONE):
        for i in (1, 5):
            w[z * ZONE + i] = w[z * ZONE + i] & ~(0o7777 << 12) | vol << 12
        w[z * ZONE + 8:(z + 1) * ZONE] = [2 << 48] * 1024
        checksum(w, z)
    return w


def aging(src, out, days=3):
    """Копия готовых дисков, где работает выталкивание по сроку хранения (проверяет РСМДАТ в АРХИНе,
    sim/bob3.scr): срок - слово 5 зоны 0, у областей - вторичный том (Е19 в ХОЗ) и разные даты."""
    os.makedirs(out, exist_ok=True)
    shutil.copy(os.path.join(src, "2053.bin"), out)
    w = load(os.path.join(src, "2054.bin"))
    for dub in (0, 0o10):
        z = (4 + dub) * ZONE + 8
        w[z + 5] = w[z + 5] & ~0o77777777 | days
        checksum(w, 4 + dub)
        z = (5 + dub) * ZONE + 8                            # первая зона ГК
        recs = [r for q in range(0o30, 1000, 0o50) for r in (z + q, z + q + 0o15, z + q + 0o32)
                if r + 0o13 < z + 1024 and w[r + 3] & 0xFFFF]
        dates = [(0o31451, 0), (0o31451, 0), (0o02070, 0), (0o14110, 0o31441), (0o61421, 0), (0o31351, 0o44410)]
        for n, r in enumerate(recs):                        # последнее обращение и запись: ДД.ММ.Г
            a, b = dates[n % len(dates)]
            w[r + 2] |= 1 << 18
            if n > 0:
                w[r + 0o12] = w[r + 0o12] & 0xFFFF | a << 33 | b << 18 | (n == 4) << 15
        checksum(w, 5 + dub)
    save(os.path.join(out, "2054.bin"), w)


TRACE = 0x2056                  # том трассы, сценарий делает его сам (attach -n)


def trace(src, out):
    """Копия готовых дисков с включенной трассой архива (ТРАХ, sim/trax.scr): в зоне 0 - признак у ЭВМ-3 (ЯЭВМ),
    место записи (АДТРАХ: том, первая и последняя зоны) и условия (ИНТРАХ: все задачи, функции и тома)."""
    os.makedirs(out, exist_ok=True)
    shutil.copy(os.path.join(src, "2053.bin"), out)
    w = load(os.path.join(src, "2054.bin"))
    for dub in (0, 0o10):
        z = (4 + dub) * ZONE + 8
        w[z + 0o23] |= 1 << 40
        w[z + 0o33] = 2 << 48 | TRACE << 32 | 1 << 16 | 0o30
        for i in range(0o20):
            w[z + 0o50 + i] = 2 << 48 | (0 if i == 1 else M48)    # слово 1 - задачи, у которых пишется все
        checksum(w, 4 + dub)
    save(os.path.join(out, "2054.bin"), w)


def generate(out, dialog, log, options=(), timeout=30):
    """Сеанс «Сервиса архива» с дисками из out/disks; ложь - не уложился во время."""
    open(os.path.join(out, "archive.b6"), "w").write(DECK)
    # Ячейки ОС 0 и 1 для Э65: в 1 - бит 23 и логический номер терминала.
    env = dict(os.environ, BESM6_PATH=os.path.abspath(os.path.join(out, "disks")) + ":/usr/local/share/besm6",
               E65_0="2000000000062121", E65_1="20000001")
    with open(log, "w") as f:
        try:
            subprocess.run([shutil.which("dispak"), "--bootstrap", *options, "--input-encoding=utf8",
                            "archive.b6"], cwd=out, env=env, input=dialog.encode(), stdout=f,
                           stderr=subprocess.STDOUT, timeout=timeout)
        except subprocess.TimeoutExpired:
            print("dispak: предел времени", file=sys.stderr)
            return False
    return True


def main():
    ap = argparse.ArgumentParser(description=__doc__,
                                 formatter_class=argparse.RawDescriptionHelpFormatter)
    ap.add_argument("--image", default="build/2053.bin")
    ap.add_argument("--out", default="build/arch")
    ap.add_argument("--aging", metavar="КАТАЛОГ",
                    help="только сделать в нем копию --out с работающим сроком хранения")
    ap.add_argument("--trace", metavar="КАТАЛОГ",
                    help="только сделать в нем копию --out с включенной трассой архива")
    a = ap.parse_args()
    if a.trace:
        trace(a.out, a.trace)
        return 0
    if a.aging:
        aging(a.out, a.aging)
        return 0
    vol = str(VOLUME)
    disks = os.path.join(a.out, "disks")
    os.makedirs(disks, exist_ok=True)

    w = load(a.image)
    for v in range(16):
        w[CONFIG * ZONE + 8 + v * 0o40 + TRAKTY] |= 1 << 15
    checksum(w, CONFIG)
    image = os.path.join(a.out, "2053.bin")
    save(image, w)

    save(os.path.join(a.out, vol + ".bin"), blank(VOLUME))

    for name, link in (("2053.bin", "2053"), (vol + ".bin", vol)):
        link = os.path.join(disks, link)
        if os.path.lexists(link):
            os.remove(link)
        os.symlink(os.path.join("..", name), link)
    log = os.path.join(a.out, "gen.log")
    generate(a.out, DIALOG.format(v=vol), log)
    w = load(image)
    p = w[PARAMS * ZONE + 8 + 0o210] & M48
    print(f"параметры: {p:016o}; протокол - {log}")
    if p >> 32 != int(vol, 16):
        return 1

    top = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
    run = os.path.join(top, "build/run-" + os.path.basename(os.path.abspath(a.out)))
    env = dict(os.environ, ARCH=os.path.abspath(a.out), RUNDIR=run, TIMEOUT="100")
    env.pop("IMAGE", None)
    subprocess.run([os.path.join(top, "sim/prik.sh"), os.path.join(top, "sim/arch.scr")],
                   env=env, stdout=subprocess.DEVNULL, check=True)
    shutil.copy(os.path.join(run, "prik.norm"), os.path.join(a.out, "arch.txt"))
    shutil.copy(os.path.join(run, vol + ".bin"), a.out)
    text = open(os.path.join(run, "prik.norm"), encoding="utf-8", errors="replace").read()
    want = sum(l.split(" ")[0] in ("СМАДМ", "БЮДЖЕТ", "РЕСУРС", "ГРУППЫ", "НОВ", "ПРАВА", "СМЕНА")
               for l in open(os.path.join(top, "sim/arch.scr"), encoding="utf-8"))
    done = text.count("BЫПОЛHEHО")
    out = open(os.path.join(run, "output.txt"), encoding="utf-8", errors="replace").read()
    stat = "ФАЙЛЫ РАЗМЕЧЕНЫ" in out and "КОНЕЦ ЗАДАЧИ" in out
    print(f"сеанс ARFA: выполнено {done} из {want}; файлы",
          "размечены" if stat else "НЕ размечены")
    return 0 if done == want and stat else 1


if __name__ == "__main__":
    sys.exit(main())
