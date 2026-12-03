#!/bin/bash
# Wgrywanie firmware S3 z RPi balonu, gdy plytka nie wchodzi sama w tryb wgrywania.
# Kolejnosc (wazne — przyciski w trakcie wgrywania przerywaja zapis):
#   1. kompilacja:   cd ~/StratoSTEAM/esp32 && ~/.platformio-venv/bin/pio run
#   2. na plytce:    przytrzymaj BOOT, nacisnij i pusc RESET, pusc BOOT — i nic wiecej nie dotykaj
#   3. wgranie:      bash ~/StratoSTEAM/rpi-air/wgraj-s3.sh
#   4. po wgraniu:   nacisnij sam RESET — plytka nie resetuje sie sama
# Szuka plytki na kazdym /dev/ttyACM* — gniazdo UART (CH343) albo natywne USB.
B=/home/admin/StratoSTEAM/esp32/.pio/build/esp32-s3-devkitc-1
T=/home/admin/.platformio/packages/tool-esptool/esptool
APP0=/home/admin/.platformio/packages/framework-arduinoespressif32/tools/partitions/boot_app0.bin
# Tryb serwisowy: program balonu sam zwalnia port S3 i dalej pracuje (kamera, dziennik).
# Nie wstrzymujemy go (kill -STOP) — to potrafi zawiesić kamerę RPi.
FLAG=/tmp/stratosteam-serwis
touch "$FLAG"; trap 'rm -f "$FLAG"' EXIT; sleep 7
end=$((SECONDS + 15)); PORT=""
while [ $SECONDS -lt $end ] && [ -z "$PORT" ]; do
    for p in /dev/ttyACM*; do
        [ -e "$p" ] || continue
        if timeout 8 "$T" --chip esp32s3 --port "$p" --before no-reset --after no-reset flash-id > /tmp/flash-id.log 2>&1; then
            PORT=$p; break
        fi
    done
    [ -z "$PORT" ] && sleep 1
done
if [ -n "$PORT" ]; then
    echo "== tryb wgrywania wykryty na $PORT o $(date +%T)"
    grep -i "flash size\|features\|MAC" /tmp/flash-id.log
    "$T" --chip esp32s3 --port "$PORT" --baud 115200 --before no-reset --after hard-reset write-flash -z \
        --flash-mode dio --flash-freq 80m --flash-size 8MB \
        0x0000 "$B/bootloader.bin" 0x8000 "$B/partitions.bin" 0xe000 "$APP0" 0x10000 "$B/firmware.bin" 2>&1 \
        | grep -iv "^warning" | tail -6
else
    echo "== S3 nie jest w trybie wgrywania: nacisnij BOOT+RESET (pusc BOOT) i uruchom skrypt ponownie"
fi
echo "== koniec $(date +%T)"
