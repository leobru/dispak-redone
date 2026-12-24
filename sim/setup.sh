# Общая часть sim/run.sh и sim/term.sh: каталог прогона sim/run с дисками.
# На входе $here (каталог sim), $ini; на выходе текущий каталог - sim/run.
# RUNDIR - другой каталог прогона, build/run-* (одновременные прогоны check.sh).
# IMAGE - другой образ вместо build/2053.bin (например, штатный sbor2053.bin).
top=$(dirname "$here")
disks=${DISKS:-$HOME/git/besm6.github.io/download/disks}
besm6=${BESM6:-$HOME/git/besm6/simh/BIN/besm6}

run=${RUNDIR:-$here/run}
# Симуляторы, оставшиеся от прошлых прогонов (их каталог - внутри проекта,
# в том числе уже удалённый sim/run), убиваются безусловно; прогоны в RUNDIR
# (build/run-*) и обычный прогон друг друга не трогают.
for p in $(pgrep -x besm6); do
    cwd=$(readlink "/proc/$p/cwd" 2>/dev/null) || continue # уже кончился
    case $cwd in
    "$run"|"$run"/*|"$run "*) kill -9 "$p" 2>/dev/null || true ;;
    "$top"/build/run-*) ;;
    *) [ -n "$RUNDIR" ] || case $cwd in
    "$top"|"$top"/*) kill -9 "$p" 2>/dev/null || true ;;
        esac ;;
    esac
done
rm -rf "$run"
mkdir -p "$run"
cp "${IMAGE:-$top/build/2053.bin}" "$run/2053.bin"
for d in krab2063 sbor2048 svs2048 alt2048; do
    cp "$disks/$d.bin" "$run/"
done
cp "$here/boot_dispak.b6" "$run/"
# ARCH=каталог (tools/mkarch.py) - 2053 с архивом и том архива на md03; на md04 -
# 2113 с программой ARFA (sim/arch.scr).
if [ -n "$ARCH" ]; then
    cp "$ARCH/2053.bin" "$ARCH/2054.bin" "$disks/svs2113.bin" "$run/"
fi
cp "$ini" "$run/boot.ini"
[ -z "$ARCH" ] || sed -i 's/^attach -e md07 .*/&\nattach -e md03 2054.bin\nattach -e md04 svs2113.bin/' "$run/boot.ini"
cd "$run"

