#!/bin/bash
# StratoSTEAM — instalacja odbiornika LoRa na Raspberry Pi (bez internetu).
#   tar xzf stratosteam-reciver.tar.gz && cd stratosteam-reciver && sudo bash install.sh
# Co robi: włącza SPI, kopiuje program do /opt/stratosteam-reciver, zakłada usługę
# (odbiór i zapis na kartę od włączenia zasilania), skróty na pulpicie i autostart okna.
# Nie potrzebuje internetu ani dodatkowych pakietów: tylko Python 3 z Raspberry Pi OS.
set -e
[ "$(id -u)" = 0 ] || { echo "Uruchom przez sudo: sudo bash install.sh"; exit 1; }
SRC=$(cd "$(dirname "$0")" && pwd)
DEST=/opt/stratosteam-reciver
USR=${SUDO_USER:-$(logname 2>/dev/null || echo pi)}
HOME_DIR=$(getent passwd "$USR" | cut -d: -f6)
REBOOT=0

echo "== Użytkownik: $USR ($HOME_DIR)"
command -v python3 >/dev/null || { echo "Brak python3 — to nie jest Raspberry Pi OS?"; exit 1; }
python3 -c 'import sys; assert sys.version_info >= (3, 9)' || { echo "Potrzebny Python 3.9 lub nowszy"; exit 1; }

echo "== SPI"
if ls /dev/spidev* >/dev/null 2>&1; then
    echo "   włączone"
else
    if command -v raspi-config >/dev/null; then
        raspi-config nonint do_spi 0
    else
        CFG=/boot/firmware/config.txt; [ -f "$CFG" ] || CFG=/boot/config.txt
        grep -q '^dtparam=spi=on' "$CFG" || echo 'dtparam=spi=on' >> "$CFG"
    fi
    echo "   włączone — potrzebny restart Raspberry"
    REBOOT=1
fi
for g in spi gpio; do getent group $g >/dev/null && usermod -aG $g "$USR"; done

echo "== Program → $DEST"
mkdir -p "$DEST"
KEEP=""
[ -f "$DEST/config.ini" ] && KEEP=$(mktemp) && cp "$DEST/config.ini" "$KEEP"
cp "$SRC"/*.py "$SRC"/config.ini "$SRC"/README.md "$DEST"/ 2>/dev/null || cp "$SRC"/*.py "$SRC"/config.ini "$DEST"/
[ -n "$KEEP" ] && mv "$KEEP" "$DEST/config.ini" && echo "   zachowane dotychczasowe ustawienia config.ini"
chmod 755 "$DEST"/reciver.py
chown -R "$USR": "$DEST"

echo "== Usługa stratosteam-reciver (odbiór bez okna, od startu systemu)"
cat > /etc/systemd/system/stratosteam-reciver.service <<EOF
[Unit]
Description=StratoSTEAM odbiornik LoRa (tylko nasłuch)
After=local-fs.target

[Service]
User=$USR
ExecStart=/usr/bin/python3 $DEST/reciver.py run
Restart=always
RestartSec=5

[Install]
WantedBy=multi-user.target
EOF
systemctl daemon-reload
systemctl enable stratosteam-reciver >/dev/null
[ $REBOOT = 0 ] && systemctl restart stratosteam-reciver

echo "== Skróty"
mk() {      # plik, nazwa, polecenie, terminal
    cat > "$1" <<EOF
[Desktop Entry]
Type=Application
Name=$2
Comment=Dane z sondy StratoSTEAM przez LoRa
Exec=$3
Icon=network-wireless
Terminal=$4
Categories=Utility;
EOF
    chown "$USR": "$1"; chmod 755 "$1"
}
APPS="$HOME_DIR/.local/share/applications"
mkdir -p "$APPS"; chown "$USR": "$HOME_DIR/.local" "$HOME_DIR/.local/share" "$APPS" 2>/dev/null || true
mk "$APPS/stratosteam-reciver.desktop" "Odbiornik LoRa (okno)" "python3 $DEST/reciver.py gui" false
mk "$APPS/stratosteam-reciver-tui.desktop" "Odbiornik LoRa (tekst)" "python3 $DEST/reciver.py tui" true
if [ -d "$HOME_DIR/Desktop" ] || [ -d "$HOME_DIR/Pulpit" ]; then
    D="$HOME_DIR/Desktop"; [ -d "$D" ] || D="$HOME_DIR/Pulpit"
    cp "$APPS/stratosteam-reciver.desktop" "$APPS/stratosteam-reciver-tui.desktop" "$D"/
    chown "$USR": "$D"/stratosteam-reciver*.desktop
fi
if [ -d /etc/xdg/autostart ] || command -v startx >/dev/null || [ -d /usr/share/xsessions ] || [ -d /usr/share/wayland-sessions ]; then
    mkdir -p "$HOME_DIR/.config/autostart"
    cp "$APPS/stratosteam-reciver.desktop" "$HOME_DIR/.config/autostart/"
    chown -R "$USR": "$HOME_DIR/.config/autostart"
    echo "   okno otworzy się samo po starcie pulpitu"
fi

echo
echo "GOTOWE."
echo "  okno:          python3 $DEST/reciver.py gui    (albo ikona na pulpicie)"
echo "  tryb tekstowy: python3 $DEST/reciver.py tui    (także przez SSH)"
echo "  test modułu:   sudo systemctl stop stratosteam-reciver; python3 $DEST/reciver.py test"
echo "  dane:          $HOME_DIR/reciver-dane"
[ $REBOOT = 1 ] && echo && echo ">>> Uruchom ponownie Raspberry (sudo reboot) — SPI zadziała po restarcie."
exit 0
