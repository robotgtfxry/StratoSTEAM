"""
Tryby radia (SF i odstęp beaconów) przełączane z panelu stacji albo z aplikacji.

  zasieg  SF10, co 5 s  — największy zasięg (domyślny, po restarcie sondy zawsze ten)
  sredni  SF8,  co 2 s
  szybki  SF7,  co 1 s  — najszybsze dane, zasięg ok. 2,8× mniejszy niż SF10

Zabezpieczenia, żeby nie zgubić sondy:
  * komendę nadajemy na obecnym SF sondy, potem przechodzimy na nowy; gdy na nowym nie
    przyjdzie beacon z potwierdzeniem (pole "rf"), wracamy na stary i ponawiamy później;
  * bez pakietów przez dłuższą chwilę stacja sama przeszukuje SF10 → 9 → 8 → 7;
  * sonda bez żadnego pakietu z ziemi przez 10 min wraca do trybu „zasieg”, dlatego przy
    innym trybie stacja co minutę nadaje krótki sygnał obecności.
"""
import json
import logging
import threading
import time
import requests
from config import BACKEND_URL, BACKEND_API_KEY, LORA_SF

log = logging.getLogger(__name__)

PROFILES = {"zasieg": (10, 5000), "sredni": (8, 2000), "szybki": (7, 1000)}
NAMES = {"zasieg": "Zasięg (SF10, co 5 s)", "sredni": "Średni (SF8, co 2 s)", "szybki": "Szybki (SF7, co 1 s)"}
DEFAULT = "zasieg"
SCAN_ORDER = (10, 9, 8, 7)
SCAN_DWELL_S = 6.5          # dłużej niż najdłuższy odstęp beaconów (5 s)
RETRY_S = 20
MAX_TRIES = 8
PING_S = 60
_HEADERS = {"X-API-Key": BACKEND_API_KEY}


def profile_of(sf: int | None, iv_ms: int | None) -> str | None:
    for name, (s, iv) in PROFILES.items():
        if s == sf and iv == iv_ms:
            return name
    return None


class RadioMode:
    def __init__(self):
        self._lock = threading.Lock()
        self.desired = DEFAULT
        self._backend_seen: str | None = None
        self.actual: tuple[int, int] = PROFILES[DEFAULT]   # (SF, odstęp ms) wg ostatniego beaconu
        self.last_rx = time.monotonic()
        self._pending: tuple[tuple[int, int], tuple[int, int], float] | None = None  # (stary, nowy, kiedy)
        self._tries = 0
        self._last_try = -1e9
        self._scan_i = 0
        self._scan_at = 0.0
        self.scanning = False

    # ── skąd przychodzi żądany tryb ───────────────────────────────────────────

    def start(self) -> None:
        threading.Thread(target=self._poll, daemon=True).start()

    def _poll(self) -> None:
        while True:
            try:
                r = requests.get(f"{BACKEND_URL}/api/radio", headers=_HEADERS, timeout=5)
                if r.status_code == 200:
                    p = r.json().get("profile")
                    with self._lock:
                        if p in PROFILES and p != self._backend_seen:
                            first = self._backend_seen is None
                            self._backend_seen = p
                            if not first or p != DEFAULT:       # zmiana w aplikacji
                                self._set(p, "aplikacja")
            except (requests.RequestException, ValueError) as e:
                log.debug("Tryb radia: %s", e)
            time.sleep(10)

    def request(self, profile: str, source: str = "panel") -> None:
        with self._lock:
            if profile in PROFILES:
                self._set(profile, source)

    def _set(self, profile: str, source: str) -> None:
        if profile != self.desired:
            log.info("Tryb radia: %s (%s)", NAMES[profile], source)
        self.desired, self._tries, self._last_try = profile, 0, -1e9

    # ── pętla radia ───────────────────────────────────────────────────────────

    def on_packet(self, lora, flat: dict) -> None:
        """Każdy odebrany pakiet z sondy."""
        now = time.monotonic()
        self.last_rx = now
        if self.scanning:
            log.info("Sonda znaleziona na SF%d", lora.home_sf)
            self.scanning = False
        rf = flat.get("rf")
        if isinstance(rf, list) and len(rf) >= 2:
            self.actual = (int(rf[0]), int(rf[1]) * 100)
            if self._pending and self.actual == self._pending[1]:
                log.info("Sonda nadaje w trybie %s", profile_of(*self.actual) or self.actual)
                self._pending, self._tries = None, 0
        if lora.home_sf != self.actual[0] and not self._pending:
            lora.go_home(self.actual[0])        # np. sonda wróciła sama do SF10

    def tick(self, lora) -> None:
        """Wołane w każdym obiegu pętli: brak potwierdzenia → powrót, brak pakietów → szukanie."""
        now = time.monotonic()
        if self._pending:
            old, new, at = self._pending
            if now - at > 3 * new[1] / 1000 + 4:
                log.warning("Sonda nie potwierdziła trybu SF%d — wracam na SF%d", new[0], old[0])
                self._pending = None
                lora.go_home(old[0])
            return
        silent = now - self.last_rx
        if silent > max(20.0, 4 * self.actual[1] / 1000):
            if not self.scanning:
                log.warning("Brak pakietów od %.0f s — szukam sondy na innych SF", silent)
                self.scanning, self._scan_at = True, 0.0
            if now - self._scan_at >= SCAN_DWELL_S:
                sf = SCAN_ORDER[self._scan_i % len(SCAN_ORDER)]
                self._scan_i += 1
                self._scan_at = now
                lora.go_home(sf)

    def pop_command(self, lora) -> bytes | None:
        """Komenda w oknie po beaconie: zmiana trybu albo sygnał obecności."""
        now = time.monotonic()
        want = PROFILES[self.desired]
        if want != self.actual and not self._pending and not self.scanning:
            if self._tries < MAX_TRIES and now - self._last_try >= RETRY_S:
                self._tries += 1
                self._last_try = now
                return json.dumps({"cmd": "radio", "sf": want[0], "iv": want[1]},
                                  separators=(",", ":")).encode()
            return None
        if self.actual != PROFILES[DEFAULT] and now - lora.last_tx >= PING_S:
            return b'{"cmd":"p"}'
        return None

    def sent(self, lora, cmd: bytes) -> None:
        """Po nadaniu komendy zmiany trybu — przejdź na nowy SF i czekaj na potwierdzenie."""
        if b'"radio"' not in cmd:
            return
        c = json.loads(cmd)
        new = (c["sf"], c["iv"])
        self._pending = (self.actual, new, time.monotonic())
        lora.go_home(new[0])

    def state(self, lora) -> dict:
        return {"desired": self.desired, "name": NAMES[self.desired],
                "actual": list(self.actual), "actual_name": profile_of(*self.actual),
                "sf": lora.home_sf, "scanning": self.scanning, "pending": self._pending is not None}
