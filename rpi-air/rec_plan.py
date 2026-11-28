"""
Harmonogram nagrywania filmu — ustawiany w aplikacji, wykonywany na balonie bez łączności.

Plan (plik REC_PLAN_PATH, przychodzi komendą "rec_plan" przez LoRa):
    {"id": 3, "pre": true, "w": [[0, 30], [60, null]]}
    pre — nagrywać przed startem (na ziemi)
    w   — okna w minutach od startu (T+): [od, do], do = null → do końca lotu
Bez planu: nagrywa zawsze (jak dawniej).

Start misji zapisuje się w pliku FLIGHT_FLAG razem z czasem GPS. Czas od startu liczymy
z GPS, gdy jest (restart RPi bez internetu może cofnąć zegar systemowy), a bez GPS z zegara.
"""
import json
import logging
import os
import time
from datetime import datetime

log = logging.getLogger(__name__)

DEFAULT = {"id": 0, "pre": True, "w": [[0, None]]}
MAX_WINDOWS = 10
MAX_MIN = 24 * 60


def _gps_epoch(t: str | None) -> float | None:
    try:
        return datetime.fromisoformat(t.replace("Z", "+00:00")).timestamp() if t else None
    except (ValueError, AttributeError):
        return None


def validate(cmd: dict) -> dict | None:
    """Plan z komendy albo None, gdy zły."""
    try:
        pid = int(cmd["id"])
        windows = []
        for w in cmd.get("w", [])[:MAX_WINDOWS]:
            a = float(w[0])
            b = None if w[1] is None else float(w[1])
            if not 0 <= a <= MAX_MIN or (b is not None and not a < b <= MAX_MIN):
                return None
            windows.append([a, b])
        return {"id": pid, "pre": bool(cmd.get("pre", True)), "w": windows}
    except (KeyError, TypeError, ValueError, IndexError):
        return None


class RecPlan:
    def __init__(self, plan_path: str, flag_path: str):
        self._plan_path = plan_path
        self._flag_path = flag_path
        self.plan = dict(DEFAULT)
        try:
            with open(plan_path, encoding="utf-8") as f:
                self.plan = validate(json.load(f)) or self.plan
        except (OSError, ValueError):
            pass
        log.info("Harmonogram filmu #%d: przed startem=%s, okna T+ %s",
                 self.plan["id"], self.plan["pre"], self.plan["w"])

    def set(self, plan: dict) -> None:
        self.plan = plan
        try:
            with open(self._plan_path + ".tmp", "w", encoding="utf-8") as f:
                json.dump(plan, f)
            os.replace(self._plan_path + ".tmp", self._plan_path)
        except OSError as e:
            log.warning("Harmonogram nie zapisany na karcie: %s", e)
        log.info("Nowy harmonogram filmu #%d: przed startem=%s, okna T+ %s", plan["id"], plan["pre"], plan["w"])

    # ── start misji ───────────────────────────────────────────────────────────

    def flight_start(self, gps_time: str | None) -> None:
        """Komenda „lot” (przychodzi 3 razy) — zapisz czas startu tylko za pierwszym."""
        if os.path.exists(self._flag_path) and os.path.getsize(self._flag_path) > 0:
            return
        try:
            with open(self._flag_path, "w", encoding="utf-8") as f:
                json.dump({"t": time.time(), "gps": gps_time}, f)
        except OSError as e:
            log.warning("flaga lotu: %s", e)

    def flight_end(self) -> None:
        try:
            os.remove(self._flag_path)
        except FileNotFoundError:
            pass
        except OSError as e:
            log.warning("flaga lotu: %s", e)

    def elapsed(self, gps_time: str | None) -> float | None:
        """Sekundy od startu albo None (przed startem)."""
        try:
            with open(self._flag_path, encoding="utf-8") as f:
                raw = f.read()
            mtime = os.path.getmtime(self._flag_path)
        except OSError:
            return None
        try:
            d = json.loads(raw) if raw.strip() else {}
        except ValueError:
            d = {}
        g0, g1 = _gps_epoch(d.get("gps")), _gps_epoch(gps_time)
        if g0 is not None and g1 is not None:
            return max(0.0, g1 - g0)
        return max(0.0, time.time() - float(d.get("t", mtime)))

    def should_record(self, elapsed: float | None) -> bool:
        if elapsed is None:
            return self.plan["pre"]
        m = elapsed / 60
        return any(a <= m and (b is None or m < b) for a, b in self.plan["w"])
