#!/bin/bash
# Проверка ВЫДИНСа по колодам sim/vdideck.py против sim/vdi-out.ref. Около минуты.
#   tools/vdicheck.sh          - прогон и сравнение
#   tools/vdicheck.sh --save   - прогон и запись эталона
# IMAGE=образ, ONLY, JOBS, TIMEOUT - как в tools/deckcheck.sh.
# Сам 2053 задаче не дают, поэтому зоны ВЫДИНСа (0752, 0753) и вариантов конфигурации
# (0750) копируются на пользовательский диск 2063 в build/vdi-disks.
cd "$(dirname "$0")/.." || exit 1
image=$(realpath "${IMAGE:-build/2053.bin}")
disks=$(realpath "${DISKS:-$HOME/git/besm6.github.io/download/disks}")
export DISKS=$PWD/build/vdi-disks
rm -rf "$DISKS"
mkdir -p "$DISKS"
ln -s "$disks"/*.bin "$DISKS/"
rm "$DISKS/krab2063.bin"
cp "$disks/krab2063.bin" "$DISKS/"
# Зона - 8 служебных слов и 1024, перед нулевой еще 4; из служебных нужны только
# контрольные суммы (3 и 7), в прочих - номер тома.
for z in 0750 0752 0753; do
    for part in "3 1" "7 1" "8 1024"; do
        read -r w n <<< "$part"
        at=$(((z + 4) * 1032 + w))
        dd if="$image" of="$DISKS/krab2063.bin" bs=8 conv=notrunc status=none skip=$at seek=$at count=$n
    done
done
out=build/vdi.last
TIMEOUT=${TIMEOUT:-30} tools/deckcheck.sh vdi > $out 2>&1
grep '^### VDI .* FAILED' $out && exit 1
# Регистры в конце задачи - адреса ВЫДИНСа: от раскладки они меняются.
sed -E 's/^ ?([0-7]{5} ){10}.*/*/' build/vdi/all.norm > build/vdi/vdi.norm
if [ "$1" = --save ]; then
    [ -z "$ONLY" ] || { echo "### VDI: --save только без ONLY"; exit 1; }
    cp build/vdi/vdi.norm sim/vdi-out.ref; echo "### VDI REFERENCE SAVED"; exit
fi
awk -v only="$ONLY" '/^#### /{p = only == "" || $2 ~ "^(" only ")$"} p' sim/vdi-out.ref > build/vdi/ref.norm
diff build/vdi/ref.norm build/vdi/vdi.norm && echo "### VDI OK" || { echo "### VDI DIFFERS"; exit 1; }
