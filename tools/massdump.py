#!/usr/bin/env python3
"""Что В6В7 делает из массивов задачи: сравнение с эталоном sim/mass.ref.

    tools/massdump.py            прогон колод sim/massdeck.py и сравнение
    tools/massdump.py --save     прогон и запись эталона
    IMAGE=образ, STEP=число      как у tools/passdump.py

Тот же эмулятор со вставкой, что у tools/passdump.py. Сравниваются: абзацы,
которые В6В7 пишет на барабан; ошибки (вход в ВЫДОШ); каталог задачи и текст
сообщения на входах в НУЖДА и ОСВЗН (В1К). Время ввода и тракт под ввод закрыты.
"""
import os
import sys

from passdump import compare, labels, octal, places, run, unjam


def glyph(w):
    """Слово сообщения - шесть символов ГОСТ, прочие - точкой."""
    abc = "0123456789+-/,. ⏨^()×=;[]*'’≠<>:АБВГДЕЖЗИЙКЛМНОПРСТУФХЦЧШЩЫЬЭЮЯDFGIJLNQRSUVWZ"
    return "".join(abc[c] if c < len(abc) else "." for c in (w >> k & 0o377 for k in range(40, -1, -8)))


BLANK = ("7760000000000000", "0")      # пустое слово сообщения


def show(raw, tab):
    first, cat, out = tab[2], tab[6], []
    names, sohi = places(), labels(names=["СОХИ13"])[0] - first
    for ln in raw:
        kind, name, *rest = ln.split()
        name = os.path.basename(name)[:-4]
        if kind == "E":
            num = rest[0] if int(rest[0]) < 32 else "без номера"
            out.append((name, f"  ошибка {num} символ {rest[1]} ЯЧВСТ {int(rest[3], 8) & ~0o177:o}"))
        elif kind == "W":
            words = [int(w, 8) for w in rest[1:]]
            if words[0] >> 32 & 0o177 == 0 and words[0o41] == (1 << 48) - 1:
                words[0o40] = 0     # массив 0: время ввода
            unjam(words, names)
            text, i = [], 0
            while i < 256:      # подряд равные слова - одной записью
                j = i
                while j < 256 and words[j] == words[i]:
                    j += 1
                if words[i]:
                    text.append(f"{i:o}" + (f"-{j - 1:o}" if j - i > 1 else "") + f"={octal(words[i])}")
                i = j
            out.append((name, f"  абзац ЯЧВСТ {int(rest[0], 8) & ~0o177:o}: " + " ".join(text)))
        elif kind == "N":
            words = [int(w, 8) for w in rest]
            words[0] &= ~0o177
            words[cat + 7 - first] &= ~(((1 << 25) - 1) << 23)
            words[sohi] = names.get(words[sohi], words[sohi])
            text = " ".join(f"{first + n:o}={octal(w)}" for n, w in enumerate(words) if w)
            out.append((name, f"  каталог: {text}"))
        elif kind == "M":
            out.append((name, "  сообщение: " + " ".join(
                f"{n}:{glyph(int(w, 8))}" for n, w in enumerate(rest) if w not in BLANK)))
    return out


def main():
    sys.path.insert(0, os.path.join(os.path.dirname(os.path.abspath(__file__)), "../sim"))
    from massdeck import CASES, PASS, deck
    found = run("mass", "massdeck", show, "1")
    lines, lost = [], []
    for i, c in enumerate(CASES):
        name = f"m{i:03d}"
        lost += [] if name in found else [i]
        lines += [f"{name} " + deck(c).replace("\n", " ").replace(PASS.replace("^", "^ "), "")[:150]]
        lines += "\n".join(found.get(name, ["  НЕ ВВЕДЕНА"])).split("\n")
    if lost:
        print("не введены:", lost)
    compare("mass", lines, len(CASES))


if __name__ == "__main__":
    main()
