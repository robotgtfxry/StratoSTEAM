#!/bin/bash
# Wgrywanie firmware ESP32-CAM z RPi balonu (nakładka ESP32-CAM-MB resetuje kamerę sama).
#   bash ~/StratoSTEAM/rpi-air/wgraj-espcam.sh
# Program balonu na czas wgrywania zwalnia port kamery (tryb serwisowy) i dalej pracuje.
FLAG=/tmp/stratosteam-serwis
touch "$FLAG"; trap 'rm -f "$FLAG"' EXIT; sleep 7
cd /home/admin/StratoSTEAM/espcam || exit 1
PORT=$(ls /dev/serial/by-id/*1a86*7523* 2>/dev/null | head -1)
PORT=${PORT:-/dev/ttyUSB0}
/home/admin/.platformio-venv/bin/pio run -t upload --upload-port "$PORT" 2>&1 | grep -iv "^warning" | tail -6
