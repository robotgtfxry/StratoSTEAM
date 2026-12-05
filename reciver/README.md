# StratoSTEAM — odbiornik LoRa (`reciver`)

Zapasowy odbiornik danych z sondy. **Tylko słucha, nic nie nadaje** — nie przeszkadza głównej
stacji i nie wymaga licencji do nadawania. Działa na dowolnej Raspberry Pi z modułem SX1276/77/78
(np. Ra-02 433 MHz), z pulpitem albo bez.

## Co robi
- odbiera beacony sondy: pozycja GPS, czujniki, zasilanie, znak wywoławczy,
- składa zdjęcia z serii zamówionych przez główną stację (także dosyłanych braków),
- sam podąża za trybem radia sondy (SF7–10); gdy ją zgubi — przeszukuje SF 10 → 9 → 8 → 7,
- zapisuje wszystko na kartę: `~/reciver-dane/`
  - `pakiety-RRRRMMDD.jsonl` — każdy pakiet (beacony, zapowiedzi zdjęć, komendy stacji),
  - `telemetria-RRRRMMDD.csv` — telemetria do Excela/LibreOffice,
  - `zdjecia/foto-…webp` — odebrane zdjęcia (`foto-esp-…` z ESP32-CAM),
- przywraca moduł po zakłóceniu, nie zapełnia karty (zdjęcia stają przy 300 MB wolnego).

## Instalacja (bez internetu)
1. Skopiuj `stratosteam-reciver.tar.gz` na Raspberry (pendrive).
2. `tar xzf stratosteam-reciver.tar.gz && cd stratosteam-reciver && sudo bash install.sh`
3. Jeśli instalator każe — `sudo reboot` (włączenie SPI).

Od tej chwili odbiór działa sam od włączenia zasilania (usługa `stratosteam-reciver`).

## Podgląd
- **okno**: ikona „Odbiornik LoRa (okno)” albo `python3 /opt/stratosteam-reciver/reciver.py gui`
  (F11 — pełny ekran),
- **tryb tekstowy** (też przez SSH): `python3 /opt/stratosteam-reciver/reciver.py tui`, `q` — wyjście,
- **test modułu**: `sudo systemctl stop stratosteam-reciver; python3 /opt/stratosteam-reciver/reciver.py test`.

Bez instalacji też działa: `python3 reciver.py gui` (albo `tui`) uruchamia odbiór w tym samym programie.

## Podłączenie modułu (domyślne SPI0)
| Moduł | Raspberry Pi (pin) |
|---|---|
| 3.3V | 1 albo 17 |
| GND | 6 |
| MOSI | 19 (GPIO10) |
| MISO | 21 (GPIO9) |
| SCK | 23 (GPIO11) |
| NSS | 24 (GPIO8, CE0) albo 26 (GPIO7, CE1) — wykrywane samo |
| RESET | 10 kΩ do 3.3V (albo GPIO — wpisz `reset_pin` w config.ini) |
| DIO0 | niepotrzebne |

Ustawienia (częstotliwość, SF startowy, katalog danych): `/opt/stratosteam-reciver/config.ini`.
Muszą zgadzać się z sondą: 433,000 MHz, BW 125 kHz, CR 4/5, sync 0x12.
