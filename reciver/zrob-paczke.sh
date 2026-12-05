#!/bin/bash
# Buduje paczkę offline odbiornika: stratosteam-reciver.tar.gz (w katalogu nadrzędnym repo).
#   bash reciver/zrob-paczke.sh
set -e
SRC=$(cd "$(dirname "$0")" && pwd)
OUT=${1:-$SRC/../stratosteam-reciver.tar.gz}
TMP=$(mktemp -d)
mkdir "$TMP/stratosteam-reciver"
cp "$SRC"/*.py "$SRC"/config.ini "$SRC"/install.sh "$SRC"/README.md "$TMP/stratosteam-reciver/"
sed -i 's/\r$//' "$TMP/stratosteam-reciver/"*.sh "$TMP/stratosteam-reciver/"*.py "$TMP/stratosteam-reciver/config.ini"
tar czf "$OUT" -C "$TMP" stratosteam-reciver
rm -rf "$TMP"
echo "Paczka: $(cd "$(dirname "$OUT")" && pwd)/$(basename "$OUT") ($(du -h "$OUT" | cut -f1))"
