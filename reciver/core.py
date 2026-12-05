"""
Rdzeń odbiornika: radio → dekodowanie → zapis na kartę → plik stanu dla podglądu (TUI/GUI).

Pasywny: nic nie nadaje. Słyszy beacony sondy, serie zdjęć zamówione przez główną stację
(także ich dosyłanie) i komendy stacji — z komendy zmiany trybu radia wie zawczasu, na jaki
SF przejść. Gdy sonda zamilknie, sam przeszukuje SF 10 → 9 → 8 → 7.
"""
from __future__ import annotations

import collections
import csv
import json
import logging
import os
import shutil
import time
import zlib

log = logging.getLogger("reciver")

PKT_MAGIC, HEADER, DATA = 0xA5, 4, 240
GROUPS = {
    "p": ("lat", "lon", "alt", "sat", "fix"),
    "e": ("temp", "hum", "pres", "p2", "alt2"),
    "i": ("roll", "pit", "yaw", "ax", "ay", "az"),
    "b": ("vbat", "imA", "tcpu"),
    "d": ("dsku", "dskf"),
    "g": ("gview", "gsnr", "gok", "gbad"),
}
CSV_FIELDS = ["czas", "seq", "znak", "lat", "lon", "alt", "sat", "fix", "temp", "hum", "pres", "p2",
              "alt2", "vbat", "vbe", "tcpu", "rssi", "snr", "sf"]
STATE_PATH = "/dev/shm/stratosteam-reciver.json" if os.path.isdir("/dev/shm") else "/tmp/stratosteam-reciver.json"


def expand_beacon(p: dict) -> dict:
    """Krótkie klucze beaconu sondy → pełne nazwy (jak rpi-ground/beacon.py)."""
    flat = dict(p)
    for key, names in GROUPS.items():
        v = flat.pop(key, None)
        if isinstance(v, list):
            flat.update(zip(names, v))
    for short, full in (("h", "hfdb"), ("c", "ec"), ("m", "msg")):
        if short in flat:
            flat[full] = flat.pop(short)
    if isinstance(flat.get("r"), list) and len(flat["r"]) >= 2:
        flat["rp_id"], flat["rp_rec"] = flat.pop("r")[:2]
    return flat


def airtime(sf: int, size: int, bw: float = 125e3) -> float:
    ts = 2 ** sf / bw
    ldro = 2 if ts > 0.016 else 0
    n = 8 * size - 4 * sf + 44
    return (20.25 + max(-(-n // (4 * (sf - ldro))) * 5, 0)) * ts


class Photos:
    """Składanie zdjęć z serii pakietów (kilka naraz, części zostają do dosłania)."""

    def __init__(self):
        self.items: dict[tuple, dict] = {}      # (id, n, len, crc) → {"parts", "t"}
        self.done: collections.deque = collections.deque(maxlen=20)

    def begin(self, img_id: int, n: int, length: int, crc: int) -> tuple | None:
        if not (0 < n <= 128 and 0 < length <= n * DATA):
            return None
        key = (img_id, n, length, crc)
        if key in self.done:
            return None
        self.items.setdefault(key, {"parts": {}, "t": time.time()})
        for k in [k for k, v in self.items.items() if time.time() - v["t"] > 1800]:
            del self.items[k]                   # niedokończone sprzed 30 min
        return key

    def data(self, raw: bytes) -> tuple[bytes, tuple] | None:
        """Pakiet serii → (całe zdjęcie, klucz), gdy właśnie się skompletowało."""
        if len(raw) <= HEADER or raw[0] != PKT_MAGIC:
            return None
        img_id, seq, n = raw[1], raw[2], raw[3]
        for key, it in self.items.items():
            if key[0] == img_id and key[1] == n and seq < n:
                body = raw[HEADER:]
                if len(body) != min(DATA, key[2] - seq * DATA):
                    return None
                it["parts"][seq] = body
                it["t"] = time.time()
                if len(it["parts"]) == n:
                    blob = b"".join(it["parts"][i] for i in range(n))
                    del self.items[key]
                    if zlib.crc32(blob) == key[3]:
                        self.done.append(key)
                        return blob, key
                    log.warning("Zdjęcie id=%d: zły CRC — odrzucone", img_id)
                return None
        return None

    def progress(self) -> list[tuple[int, int, int]]:
        return [(k[0], len(v["parts"]), k[1]) for k, v in self.items.items()]


class Receiver:
    SCAN_SFS = (10, 9, 8, 7)
    SCAN_DWELL_S = 6.5

    def __init__(self, radio, data_dir: str, min_free_mb: int = 300):
        self.radio = radio
        self.dir = os.path.expanduser(data_dir)
        self.photo_dir = os.path.join(self.dir, "zdjecia")
        os.makedirs(self.photo_dir, exist_ok=True)
        self.min_free_mb = min_free_mb
        self.photos = Photos()
        self.iv_ms = 5000                       # odstęp beaconów sondy (z pola rf)
        self.last_rx = time.monotonic()
        self.scanning, self._scan_i, self._scan_at = False, 0, 0.0
        self.events: collections.deque = collections.deque(maxlen=30)
        self.st = {"started": time.time(), "packets": 0, "lost": 0, "bad": 0, "crc": 0, "photos": 0,
                   "last": None, "last_rx": None, "rssi": None, "snr": None, "last_photo": None,
                   "photo_progress": [], "station_cmds": 0, "msg": None}
        self._prev_seq = None
        self._last_state = 0.0

    # ── zapis ─────────────────────────────────────────────────────────────────

    def _free_mb(self) -> float:
        try:
            return shutil.disk_usage(self.dir).free / 1e6
        except OSError:
            return 0.0

    def _event(self, text: str) -> None:
        log.info(text)
        self.events.append([time.time(), text])

    def _append(self, name: str, line: str) -> None:
        if self._free_mb() < self.min_free_mb / 3:     # nawet mały dziennik — tylko gdy jest miejsce
            return
        try:
            with open(os.path.join(self.dir, name), "a", encoding="utf-8") as f:
                f.write(line)
        except OSError as e:
            log.warning("Zapis %s: %s", name, e)

    def _save_packet(self, kind: str, pkt, rssi: int, snr: float) -> None:
        day = time.strftime("%Y%m%d")
        rec = {"rx": round(time.time(), 2), "typ": kind, "rssi": rssi, "snr": snr, "sf": self.radio.sf, "pkt": pkt}
        self._append(f"pakiety-{day}.jsonl", json.dumps(rec, ensure_ascii=False) + "\n")

    def _save_csv(self, flat: dict, rssi: int, snr: float) -> None:
        path = os.path.join(self.dir, f"telemetria-{time.strftime('%Y%m%d')}.csv")
        new = not os.path.exists(path)
        row = {"czas": time.strftime("%Y-%m-%d %H:%M:%S"), "znak": flat.get("cs"), "rssi": rssi, "snr": snr,
               "sf": self.radio.sf, **{k: flat.get(k) for k in CSV_FIELDS if k in flat}}
        try:
            with open(path, "a", newline="", encoding="utf-8") as f:
                w = csv.DictWriter(f, fieldnames=CSV_FIELDS, extrasaction="ignore")
                if new:
                    w.writeheader()
                w.writerow(row)
        except OSError as e:
            log.warning("CSV: %s", e)

    def _save_photo(self, blob: bytes, key: tuple) -> None:
        if self._free_mb() < self.min_free_mb:
            self._event(f"Zdjęcie id={key[0]} odebrane, ale za mało miejsca na karcie — nie zapisane")
            return
        cam = "esp-" if key[0] >= 126 else ""
        path = os.path.join(self.photo_dir, time.strftime(f"foto-{cam}%Y%m%d-%H%M%S-") + f"{key[0]}.webp")
        try:
            with open(path, "wb") as f:
                f.write(blob)
        except OSError as e:
            log.warning("Zdjęcie: %s", e)
            return
        self.st["photos"] += 1
        self.st["last_photo"] = {"path": path, "ts": time.time(), "bytes": len(blob),
                                 "cam": "ESP-CAM" if cam else "RPi"}
        self._event(f"Zdjęcie {'ESP-CAM' if cam else 'RPi'} id={key[0]}: {len(blob)} B → {os.path.basename(path)}")

    # ── odbiór ────────────────────────────────────────────────────────────────

    def _burst(self, sf: int, count: int) -> None:
        """Seria pakietów zdjęcia na innym SF — potem zawsze powrót."""
        deadline = time.monotonic() + 1.5 + count * (airtime(sf, 244) + 0.08)
        got = 0
        self.radio.set_sf(sf)
        try:
            while time.monotonic() < deadline and got < count:
                r = self.radio.receive(0.5)
                if r and r[0][:1] == bytes([PKT_MAGIC]):
                    got += 1
                    if (done := self.photos.data(r[0])) is not None:
                        self._save_photo(*done)
        finally:
            self.radio.set_sf(self.radio.home_sf)
        self.st["photo_progress"] = self.photos.progress()

    def handle(self, raw: bytes, rssi: int, snr: float) -> None:
        self.last_rx = time.monotonic()
        if self.scanning:
            self.scanning = False
            self._event(f"Sonda znaleziona na SF{self.radio.sf}")
        if raw[:1] == bytes([PKT_MAGIC]):                       # spóźniony pakiet serii
            if (done := self.photos.data(raw)) is not None:
                self._save_photo(*done)
            return
        try:
            pkt = json.loads(raw.decode("utf-8"))
            if not isinstance(pkt, dict):
                raise ValueError
        except (UnicodeDecodeError, ValueError):
            self.st["bad"] += 1
            self._save_packet("nieznany", raw.hex(), rssi, snr)
            return

        if pkt.get("t") == "ph":                                # zapowiedź serii zdjęcia
            self._save_packet("zdjecie", pkt, rssi, snr)
            try:
                key = self.photos.begin(int(pkt["id"]), int(pkt["n"]), int(pkt["len"]), int(pkt["crc"]))
                sf, m = int(pkt["sf"]), int(pkt["m"])
            except (KeyError, TypeError, ValueError):
                return
            if key and 7 <= sf <= 12 and 0 < m <= 128:
                self._burst(sf, m)
            return

        if "cmd" in pkt:                                        # komenda głównej stacji do sondy
            self.st["station_cmds"] += 1
            self._save_packet("stacja", pkt, rssi, snr)
            if pkt.get("cmd") == "radio":
                try:
                    sf, iv = int(pkt["sf"]), int(pkt["iv"])
                except (KeyError, TypeError, ValueError):
                    return
                if 7 <= sf <= 12:
                    self._event(f"Stacja zmienia tryb sondy: SF{sf}, co {iv / 1000:g} s — przechodzę za nią")
                    self.iv_ms = iv
                    self.radio.go_home(sf)
            return

        if "seq" not in pkt and pkt.get("src") != "esp32":     # nie beacon sondy — tylko do dziennika
            self.st["bad"] += 1
            self._save_packet("nieznany", pkt, rssi, snr)
            return
        flat = expand_beacon(pkt)                               # beacon sondy
        self.st["packets"] += 1
        seq = flat.get("seq")
        if isinstance(seq, int) and isinstance(self._prev_seq, int) and 1 < seq - self._prev_seq < 10000:
            self.st["lost"] += seq - self._prev_seq - 1
        self._prev_seq = seq
        rf = flat.get("rf")
        if isinstance(rf, list) and len(rf) >= 2:
            sf, self.iv_ms = int(rf[0]), int(rf[1]) * 100
            if sf != self.radio.home_sf:
                self.radio.go_home(sf)
        q = flat.get("q")
        if isinstance(q, list) and len(q) >= 4:                 # zdjęcie czeka w sondzie
            try:
                self.photos.begin(*(int(v) for v in q[:4]))
            except (TypeError, ValueError):
                pass
        if flat.get("msg") and flat["msg"] != self.st["msg"]:
            self._event(f"Balon: {flat['msg']}")
        self.st["msg"] = flat.get("msg")
        self.st.update(last=flat, last_rx=time.time(), rssi=rssi, snr=snr)
        self._save_packet("beacon", pkt, rssi, snr)
        self._save_csv(flat, rssi, snr)

    def tick(self) -> None:
        """Wołane w każdym obiegu: moduł żyje? sonda słyszalna? stan dla podglądu."""
        if self.radio.ensure_alive():
            self._event(f"Moduł LoRa zresetował się ({self.radio.resets}. raz) — ustawiony od nowa")
        silent = time.monotonic() - self.last_rx
        if silent > max(20.0, 4 * self.iv_ms / 1000):
            if not self.scanning:
                self.scanning, self._scan_at = True, 0.0
                self._event(f"Brak pakietów od {silent:.0f} s — szukam sondy na SF 10/9/8/7")
            if time.monotonic() - self._scan_at >= self.SCAN_DWELL_S:
                self.radio.go_home(self.SCAN_SFS[self._scan_i % len(self.SCAN_SFS)])
                self._scan_i += 1
                self._scan_at = time.monotonic()
        if time.monotonic() - self._last_state >= 1:
            self._last_state = time.monotonic()
            self.write_state()

    def write_state(self) -> None:
        st = dict(self.st, alive=time.time(), sf=self.radio.sf, home_sf=self.radio.home_sf,
                  iv_ms=self.iv_ms, scanning=self.scanning, module_resets=self.radio.resets,
                  crc=self.radio.crc_errors, spi=self.radio.spi.path, dir=self.dir,
                  free_mb=round(self._free_mb()), events=list(self.events),
                  photo_progress=self.photos.progress())
        try:
            with open(STATE_PATH + ".tmp", "w", encoding="utf-8") as f:
                json.dump(st, f, ensure_ascii=False)
            os.replace(STATE_PATH + ".tmp", STATE_PATH)
        except OSError:
            pass

    def run(self, stop=None) -> None:
        self._event(f"Odbiornik działa: {self.radio.freq_mhz} MHz, SF{self.radio.sf}, "
                    f"moduł na {self.radio.spi.path}, dane w {self.dir}")
        while stop is None or not stop.is_set():
            try:
                self.tick()
                r = self.radio.receive(0.5)
                if r:
                    self.handle(*r)
            except OSError as e:                     # chwilowy błąd SPI — nie kończ pracy
                log.error("Radio: %s", e)
                time.sleep(1)


def read_state() -> dict | None:
    try:
        with open(STATE_PATH, encoding="utf-8") as f:
            return json.load(f)
    except (OSError, ValueError):
        return None
