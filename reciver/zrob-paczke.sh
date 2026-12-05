#!/bin/bash
# Buduje instalator odbiornika w JEDNYM pliku (program spakowany w środku, bez internetu):
#   bash reciver/zrob-paczke.sh  →  stratosteam-reciver.sh  (obok katalogu repo)
# Na Raspberry:  sudo bash stratosteam-reciver.sh
set -e
SRC=$(cd "$(dirname "$0")" && pwd)
OUT=${1:-$SRC/../../stratosteam-reciver.sh}
TMP=$(mktemp -d)
mkdir "$TMP/stratosteam-reciver"
cp "$SRC"/*.py "$SRC"/config.ini "$SRC"/install.sh "$SRC"/README.md "$TMP/stratosteam-reciver/"
sed -i 's/\r$//' "$TMP/stratosteam-reciver/"*
tar czf "$TMP/p.tgz" -C "$TMP" stratosteam-reciver
{
cat <<'EOF'
#!/bin/bash
# StratoSTEAM — odbiornik LoRa: instalator w jednym pliku (działa bez internetu).
#   sudo bash stratosteam-reciver.sh
# Sprawdza system, włącza SPI, szuka modułu LoRa, instaluje program i usługę, uruchamia ją
# i sprawdza, że odbiór działa. Ponowne uruchomienie = aktualizacja (ustawienia zostają).
[ "$(id -u)" = 0 ] || { echo "Uruchom przez sudo:  sudo bash $0"; exit 1; }
T=$(mktemp -d)
trap 'rm -rf "$T"' EXIT
sed -n '/^__PACZKA__$/,$p' "$0" | tail -n +2 | base64 -d | tar xz -C "$T" || { echo "Plik instalatora uszkodzony — skopiuj go jeszcze raz."; exit 1; }
bash "$T/stratosteam-reciver/install.sh"
exit $?
__PACZKA__
EOF
base64 -w 76 "$TMP/p.tgz"
} > "$OUT"
sed -i 's/\r$//' "$OUT"
rm -rf "$TMP"
echo "Instalator: $(cd "$(dirname "$OUT")" && pwd)/$(basename "$OUT") ($(du -h "$OUT" | cut -f1))"
