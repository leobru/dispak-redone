#!/usr/bin/env python3
"""Что В3В4 делает из паспорта задачи: сравнение с эталоном sim/pass.ref.

    tools/passdump.py            прогон паспортов sim/passdeck.py и сравнение
    tools/passdump.py --save     прогон и запись эталона
    IMAGE=образ                  вместо build/2053.bin
    STEP=число                   команд на одну колоду

Копия эмулятора build/simh-pass (исходники - SIMH=~/git/besm6/simh, сам он не
меняется) со вставкой HOOK печатает: E - вход в ВЫДОШ (номер ошибки, символ,
счетчик символов, слово состояния); P - вызов В6В7 (ВЫЗВ6А): вход, слова В1К от
ЯЧВСТ до СТПАСП (+0, +1, ...) и массив 0. Обе точки - в В1К, где бы В3В4 ни переставлял команды.
Время ввода (ЯЧКАТ+7, слово 32 массива 0), занятый под ввод тракт (7 разрядов
ЯЧВСТ) и рабочие R1, R2 не сравниваются; при ошибке в шифре - и фамилия.
"""
import difflib
import hashlib
import os
import re
import shutil
import subprocess
import sys
import time

TOP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
PARTS = 6       # постоянно: от соседей по части зависят номера зон и остатки в листе
JOBS = max(1, min(PARTS, (os.cpu_count() or 2) - 1))
LABELS = ("ВЫЗВ6А", "ВЫДОШ", "ЯЧВСТ", "СТПАСП", "R", "СЧСИМ", "ЯЧКАТ", "R1", "R2", "ЯЧФИО", "НУЖДА", "БУФПР", "ОСВЗН")
HOOK = r"""
    {   /* tools/passdump.py */
        extern t_value pass_peek (int); extern UNIT fs_unit[];
        static FILE *out; static char deck[256]; static int init, tab[14]; int off, i, right;
        if (! init) {
            FILE *f = fopen (getenv ("PASS_TAB"), "r");
            for (i = 0; f && i < 14; i++) if (fscanf (f, "%o", &tab[i]) != 1) tab[i] = -1;
            if (f) fclose (f);
            out = fopen (getenv ("PASS_OUT"), "w"); init = 1;
        }
        /* лента может кончиться раньше разбора */
        if (fs_unit[0].filename) snprintf (deck, sizeof deck, "%s", fs_unit[0].filename);
        off = PC - M[7]; right = (RUU & RUU_RIGHT_INSTR) != 0;
        if (! right && off == tab[0] && reg == 0 && opcode == 042 && addr == 1) {
            fprintf (out, "P %s %o %o", deck, (M[016] - M[1]) & BITS(15), M[013]);
            for (i = tab[2]; i <= tab[3]; i++) fprintf (out, " %llo", (long long) pass_peek (M[7] + i));
            fprintf (out, " :");
            for (i = 01400; i < 02000; i++) {
                t_value v = pass_peek (M[7] + i);
                if (v) fprintf (out, " %o=%llo", i - 01400, (long long) v);
            }
            fprintf (out, "\n"); fflush (out);
        }
        if (! right && off == tab[1] && reg == 7 && opcode == 010 && addr == tab[2]) {
            fprintf (out, "E %s %d %llo %llo %llo\n", deck, M[016],
                (long long) pass_peek (M[7] + tab[4]), (long long) pass_peek (M[7] + tab[5]),
                (long long) pass_peek (M[7] + tab[2])); fflush (out);
        }
        if (getenv ("PASS_MASS")) {                       /* tools/massdump.py */
            if (! right && off == tab[10] && reg == 0 && opcode == 010 && addr == 6) {
                fprintf (out, "N %s", deck);
                for (i = tab[2]; i <= tab[3]; i++) fprintf (out, " %llo", (long long) pass_peek (M[7] + i));
                fprintf (out, "\n"); fflush (out);
            }
            if (! right && off == tab[12] && reg == 0 && opcode == 042 && addr == 1) {
                fprintf (out, "M %s", deck);
                for (i = 0; i < 160; i++) fprintf (out, " %llo", (long long) pass_peek (M[7] + tab[11] + i));
                fprintf (out, "\n"); fflush (out);
            }
            if (! right && PC == tab[13] && ((ACC >> 2) & 077700) == M[7] + 01400 && ! (ACC >> 17 & 1)
                && ((M[016] - M[1]) & BITS(15)) < 02000) {
                fprintf (out, "W %s %llo", deck, (long long) pass_peek (M[7] + tab[2]));
                for (i = 01400; i < 02000; i++) fprintf (out, " %llo", (long long) pass_peek (M[7] + i));
                fprintf (out, "\n"); fflush (out);
            }
        }
    }
"""
PEEK = """
/* Слово по физическому адресу; буферные регистры не меняются (tools/passdump.py) */
t_value pass_peek (int addr)
{
    int i;
    for (i = 0; i < 8; ++i)
        if (BAZ[i] && mmu_physaddr (BAZ[i]) == addr)
            return BRZ[i] & BITS48;
    return memory[addr] & BITS48;
}
"""


def simulator():
    d = f"{TOP}/build/simh-pass"
    exe = f"{d}/BIN/besm6"
    src = os.environ.get("SIMH", os.path.expanduser("~/git/besm6/simh"))
    # пересобрать, если изменились вставка или эмулятор
    now = hashlib.md5((HOOK + PEEK).encode() + subprocess.run(
        f"git -C {src} rev-parse HEAD; git -C {src} diff HEAD -- BESM6/*.c BESM6/*.h", shell=True,
        capture_output=True).stdout).hexdigest()
    stamp = f"{d}.md5"
    if os.path.exists(exe) and os.path.exists(stamp) and open(stamp).read() == now:
        return exe
    shutil.rmtree(d, ignore_errors=True)
    os.makedirs(d)
    subprocess.run(f"git -C {src} ls-files -z | tar -C {src} --null -T - -cf - | tar xf - -C {d}",
                   shell=True, check=True)
    cpu, mmu = f"{d}/BESM6/besm6_cpu.c", f"{d}/BESM6/besm6_mmu.c"
    text = open(cpu, encoding="utf-8").read()
    mark = "    if (trace_counter && PC != 04440) {"
    assert text.count(mark) == 1
    open(cpu, "w", encoding="utf-8").write(text.replace(mark, HOOK + mark))
    open(mmu, "a", encoding="utf-8").write(PEEK)
    with open(f"{TOP}/build/simh-pass.log", "w") as log:
        subprocess.run(["make", "-C", d, "besm6"], check=True, stdout=log, stderr=log)
    open(stamp, "w").write(now)
    return exe


def labels(mod="v1k", names=LABELS):
    """Смещения меток модуля от начала листа - из листинга."""
    res = {}
    for ln in open(f"{TOP}/build/lst/{mod}.lst", encoding="utf-8"):
        m = re.match(r"^.{25,27}([0-7]{5}) .*\d{4}  \d{4} (\S+)", ln)
        if m and m.group(2) in names:
            res.setdefault(m.group(2), int(m.group(1), 8) - 0o10000)
    return [res[x] for x in names]


def places(mod="v6v7"):
    """{смещение: метка} модуля - чтобы эталон не зависел от раскладки."""
    res, wait = {}, None      # wait - метка пустой команды: она у следующего слова
    for ln in open(f"{TOP}/build/lst/{mod}.lst", encoding="utf-8"):
        m = re.search(r"\d{4}  \d{4} (\S+)\s+НОП\b", ln, re.I)
        if m:
            wait = wait or m.group(1)
            continue
        m = re.match(r"^.{25,27}([0-7]{5}) .*\d{4}  \d{4} (\S*)", ln)
        if m and (wait or m.group(2)):
            res.setdefault(int(m.group(1), 8) - 0o10000, wait or m.group(2))
            wait = None
    res.pop(0, None)        # 0 - пустое слово, а не адрес
    return res


def unjam(words, names):
    """Остаток замятия в массиве 0 (ЗАМ: регистры и рабочие слова В1К): индекс-
    регистры и номер буфера слойки закрыть, адрес в В6В7 (СОХИ13) - именем."""
    if 0 < words[5] < 1 << 15 and words[0o12] >> 15:    # слово 5 - М7
        for n in (*range(words[0] >> 15 != 0, 0o12), 0o24):     # слово 0 могли занять
            words[n] = 0
        words[0o55] = names.get(words[0o55], words[0o55])
    return words


def octal(w):
    return w if isinstance(w, str) else f"{w:o}"


def resident(name):
    """Адрес имени резидента - из таблиц сборки."""
    for ln in open(f"{TOP}/build/tab/vzu.tab", encoding="utf-8"):
        m = re.match(rf"([0-7]+) \d+ {name} entry", ln)
        if m:
            return int(m.group(1), 8)


def show(raw, tab):
    """Запись эмулятора -> читаемые строки, время закрыто."""
    first, r1, r2, cat = tab[2], tab[7], tab[8], tab[6]
    names, sohi = places(), labels(names=["СОХИ13"])[0]
    out, bad = [], set()
    for ln in raw:
        kind, name, *rest = ln.split()
        name = os.path.basename(name)[:-4]
        if kind == "E":
            if rest[0] in ("1", "9"):
                bad.add(name)
            # номер не задан - в М16 адрес возврата (errors.md, В3В4)
            num = rest[0] if int(rest[0]) < 32 else "без номера"
            out.append((name, f"  ошибка {num} символ {rest[1]} счет {rest[2]} ЯЧВСТ {int(rest[3], 8) & ~0o177:o}"))
            continue
        i = rest.index(":")
        words = [int(w, 8) for w in rest[2:i]]
        words[0] &= ~0o177
        if name in bad:     # фамилию не искали, задача отвергнута
            words[tab[9] - first] = words[tab[9] + 1 - first] = 0
        words[r1 - first] = words[r2 - first] = 0
        words[cat + 7 - first] &= ~(((1 << 25) - 1) << 23)
        words[sohi - first] = names.get(words[sohi - first], words[sohi - first])
        text = " ".join(f"+{n:o}={octal(w)}" for n, w in enumerate(words) if w)
        mass = [0] * 256
        for w in rest[i + 1:]:
            n, w = (int(x, 8) for x in w.split("="))
            mass[n] = w
        mass[0o40] = 0
        mass = " ".join(f"{n:o}={octal(w)}" for n, w in enumerate(unjam(mass, names)) if w)
        # М13 что-то значит только для НАЧАЛО (возврат из ЗАСИМВ), иначе - остаток
        entry = int(rest[0], 8)
        # вне листа В6В7 - возврат в В1К
        entry = names.get(entry) or places("v1k").get(entry & 0o1777, "+" + rest[0])
        if entry == "НАЧАЛО":
            entry += f", М13 {names.get(int(rest[1], 8), rest[1])}"
        out.append((name, f"  В6В7 {entry}: {text}\n  массив 0: {mass}"))
    return out


def run(kind, decks, show, mass=""):
    """Прогон колод: sim/{decks}.py раскладывает их по частям; {имя: [строки]}."""
    exe, tab, procs = simulator(), labels() + [resident("ФИЗОБМ")], []
    for k in range(PARTS):
        d = f"{TOP}/build/{kind}/{k}"
        shutil.rmtree(d, ignore_errors=True)
        os.makedirs(d)
        subprocess.run([f"{TOP}/sim/{decks}.py", d, str(k), str(PARTS)], check=True)
        open(f"{d}/tab", "w").write(" ".join(f"{x:o}" for x in tab))
        env = dict(os.environ, BESM6=exe, RUNDIR=f"{TOP}/build/run-{kind}{k}", PASS_TAB=f"{d}/tab", PASS_OUT=f"{d}/out")
        env.update({"PASS_MASS": "1"} if mass else {})
        while sum(p.poll() is None for _, p in procs) >= JOBS:
            time.sleep(0.2)
        procs.append((d, subprocess.Popen([f"{TOP}/sim/prik.sh", f"{d}/pass.scr"], env=env, stdout=subprocess.DEVNULL)))
    found = {}
    for d, p in procs:
        if p.wait():
            sys.exit(f"### {kind.upper()} FAILED")
        for name, text in show(open(f"{d}/out"), tab):
            found.setdefault(name, []).append(text)
    return found


def compare(kind, lines, count):
    """Сравнить строки с эталоном sim/{kind}.ref или записать его (--save)."""
    text = "\n".join(lines) + "\n"
    open(f"{TOP}/build/{kind}/{kind}.txt", "w").write(text)
    ref, name = f"{TOP}/sim/{kind}.ref", kind.upper()
    if "--save" in sys.argv:
        open(ref, "w").write(text)
        return print(f"### {name} REFERENCE SAVED ({count})")
    diff = list(difflib.unified_diff(open(ref).read().split("\n"), text.split("\n"), "эталон", "сейчас", "", "", 2))
    print("\n".join(diff[:60]))
    print(f"### {name} DIFFERS" if diff else f"### {name} OK ({count})")
    sys.exit(bool(diff))


def main():
    sys.path.insert(0, f"{TOP}/sim")
    from passdeck import CASES, deck
    found = run("pass", "passdeck", show)
    lost = [i for i in range(len(CASES)) if f"p{i:03d}" not in found]
    if lost:
        sys.exit(f"### PASS FAILED: не введены {lost[:20]}, всего {len(lost)}")
    lines = []
    for i, c in enumerate(CASES):
        lines += [f"p{i:03d} " + deck(c).split("В1А3")[0].replace("\n", " ")] + "\n".join(found[f"p{i:03d}"]).split("\n")
    compare("pass", lines, len(CASES))


if __name__ == "__main__":
    main()
