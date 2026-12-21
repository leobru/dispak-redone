#!/bin/sh
# Проверка экстракода печати Э64: колоды sim/e64deck.py решаются на собранном
# 2053.bin, печать сравнивается с эталоном sim/e64-out.ref.
#   tools/e64check.sh         - прогон и сравнение
#   tools/e64check.sh --save  - прогон и запись эталона
exec "$(dirname "$0")/deckcheck.sh" e64 "$@"
