#!/bin/bash
# StratoSTEAM — instalacja odbiornika LoRa na Raspberry Pi (bez internetu).
# Zwykle uruchamiany z jednego pliku: sudo bash stratosteam-reciver.sh
# Sprawdza system, włącza SPI, szuka modułu, instaluje, uruchamia usługę i sprawdza, że działa.
set -u
SRC=$(cd "$(dirname "$0")" && pwd)
DEST=/opt/stratosteam-reciver
OKS=0; ERRS=0; WARNS=0; REBOOT=0
ok()   { echo "  [ OK ] $*"; OKS=$((OKS + 1)); }
warn() { echo "  [ ?? ] $*"; WARNS=$((WARNS + 1)); }
bad()  { echo "  [BŁĄD] $*"; ERRS=$((ERRS + 1)); }
step() { echo; echo "== $*"; }

[ "$(id -u)" = 0 ] || { echo "Uruchom przez sudo:  sudo bash $0"; exit 1; }
USR=${SUDO_USER:-$(logname 2>/dev/null || echo pi)}
HOME_DIR=$(getent passwd "$USR" | cut -d: -f6)
echo "StratoSTEAM — instalacja odbiornika LoRa (tylko nasłuch)"

step "1/6 System"
[ -n "$HOME_DIR" ] && ok "użytkownik: $USR ($HOME_DIR)" || { bad "nie znam użytkownika $USR"; exit 1; }
MODEL=$(tr -d '\0' < /proc/device-tree/model 2>/dev/null)
[ -n "$MODEL" ] && ok "płytka: $MODEL" || warn "to chyba nie Raspberry Pi — próbuję dalej"
if command -v python3 >/dev/null && python3 -c 'import sys; assert sys.version_info >= (3, 9)' 2>/dev/null; then
    ok "Python $(python3 -c 'import sys; print(".".join(map(str, sys.version_info[:3])))')"
else
    bad "potrzebny Python 3.9 lub nowszy (jest w każdym Raspberry Pi OS)"; exit 1
fi
python3 -c 'import tkinter' 2>/dev/null && ok "tryb graficzny dostępny (tkinter)" || warn "brak tkintera — działa usługa i tryb tekstowy (system bez pulpitu)"
python3 -c 'import PIL' 2>/dev/null && ok "podgląd zdjęć w oknie (Pillow)" || warn "brak Pillow — zdjęcia zapisują się, w oknie bez podglądu"
python3 -c 'import curses' 2>/dev/null && ok "tryb tekstowy (curses)" || warn "brak curses — tryb tekstowy niedostępny"

step "2/6 SPI"
if ls /dev/spidev* >/dev/null 2>&1; then
    ok "włączone: $(ls /dev/spidev* | tr '\n' ' ')"
else
    if command -v raspi-config >/dev/null; then
        raspi-config nonint do_spi 0
    else
        CFG=/boot/firmware/config.txt; [ -f "$CFG" ] || CFG=/boot/config.txt
        grep -q '^dtparam=spi=on' "$CFG" || echo 'dtparam=spi=on' >> "$CFG"
    fi
    modprobe spidev 2>/dev/null; modprobe spi_bcm2835 2>/dev/null; sleep 1
    if ls /dev/spidev* >/dev/null 2>&1; then
        ok "włączone teraz: $(ls /dev/spidev* | tr '\n' ' ')"
    else
        warn "włączone w konfiguracji — zadziała po restarcie Raspberry"
        REBOOT=1
    fi
fi
for g in spi gpio; do getent group $g >/dev/null && usermod -aG $g "$USR"; done

step "3/6 Program → $DEST"
systemctl stop stratosteam-reciver 2>/dev/null
mkdir -p "$DEST"
KEEP=""
[ -f "$DEST/config.ini" ] && KEEP=$(mktemp) && cp "$DEST/config.ini" "$KEEP"
cp "$SRC"/*.py "$SRC"/config.ini "$DEST"/ && cp "$SRC"/README.md "$DEST"/ 2>/dev/null
if [ -n "$KEEP" ]; then mv "$KEEP" "$DEST/config.ini"; ok "skopiowany (zachowane Twoje ustawienia config.ini)"; else ok "skopiowany"; fi
chmod 755 "$DEST"/reciver.py; chown -R "$USR": "$DEST"
python3 -m py_compile "$DEST"/*.py && ok "program sprawdzony (składnia)" || bad "program uszkodzony"

step "4/6 Moduł LoRa"
if [ $REBOOT = 1 ]; then
    warn "sprawdzę po restarcie (SPI jeszcze nieaktywne)"
else
    PROBE=$(cd "$DEST" && timeout 20 python3 -c '
import configparser, sys
sys.path.insert(0, ".")
from reciver import load_config, make_receiver
rx = make_receiver(load_config())
print(rx.radio.spi.path, rx.radio.noise_dbm())
rx.radio.close()' 2>&1 | tail -1)
    case "$PROBE" in
        /dev/spidev*) set -- $PROBE; ok "moduł SX127x na $1 (szum $2 dBm)";;
        *) bad "moduł nie odpowiada: $PROBE"
           echo "         sprawdź przewody (README.md): 3.3V, GND, MOSI 19, MISO 21, SCK 23, NSS 24/26, RST przez 10 kΩ do 3.3V"
           echo "         usługa i tak zostanie uruchomiona — sama ruszy, gdy moduł odpowie";;
    esac
fi

step "5/6 Usługa i skróty"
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
systemctl enable stratosteam-reciver >/dev/null 2>&1 && ok "usługa włączona przy starcie systemu"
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
sudo -u "$USR" mkdir -p "$APPS"
mk "$APPS/stratosteam-reciver.desktop" "Odbiornik LoRa (okno)" "python3 $DEST/reciver.py gui" false
mk "$APPS/stratosteam-reciver-tui.desktop" "Odbiornik LoRa (tekst)" "python3 $DEST/reciver.py tui" true
for D in "$HOME_DIR/Desktop" "$HOME_DIR/Pulpit"; do
    [ -d "$D" ] && cp "$APPS"/stratosteam-reciver*.desktop "$D"/ && chown "$USR": "$D"/stratosteam-reciver*.desktop && ok "ikony na pulpicie ($D)"
done
if python3 -c 'import tkinter' 2>/dev/null && { [ -d /etc/xdg/autostart ] || [ -d /usr/share/xsessions ] || [ -d /usr/share/wayland-sessions ]; }; then
    sudo -u "$USR" mkdir -p "$HOME_DIR/.config/autostart"
    cp "$APPS/stratosteam-reciver.desktop" "$HOME_DIR/.config/autostart/" && chown "$USR": "$HOME_DIR/.config/autostart/stratosteam-reciver.desktop"
    ok "okno otworzy się samo po starcie pulpitu"
fi

step "6/6 Uruchomienie i sprawdzenie"
if [ $REBOOT = 1 ]; then
    warn "usługa wystartuje sama po restarcie"
else
    systemctl restart stratosteam-reciver
    for i in $(seq 1 15); do
        sudo -u "$USR" python3 "$DEST/reciver.py" status >/dev/null 2>&1 && break
        sleep 1
    done
    if systemctl is-active --quiet stratosteam-reciver; then ok "usługa działa"; else bad "usługa nie działa (journalctl -u stratosteam-reciver)"; fi
    echo
    sudo -u "$USR" python3 "$DEST/reciver.py" status
fi

echo
echo "────────────────────────────────────────────────────────────"
echo "Wynik: $OKS OK, $WARNS uwag, $ERRS błędów"
echo "  okno:          ikona „Odbiornik LoRa (okno)” albo: python3 $DEST/reciver.py gui"
echo "  tryb tekstowy: python3 $DEST/reciver.py tui     (też przez SSH)"
echo "  stan:          python3 $DEST/reciver.py status"
echo "  dane:          $HOME_DIR/reciver-dane"
if [ $REBOOT = 1 ]; then
    echo
    if [ -t 0 ]; then
        read -r -p "Trzeba uruchomić ponownie Raspberry (SPI). Restart teraz? [T/n] " a
        case "$a" in n|N) echo "Uruchom później: sudo reboot";; *) reboot;; esac
    else
        echo ">>> Uruchom ponownie Raspberry: sudo reboot — potem sprawdź: python3 $DEST/reciver.py status"
    fi
fi
[ $ERRS = 0 ]
