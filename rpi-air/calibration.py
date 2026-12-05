"""
Kalibracja barometrów (BME280, BMP180) i akcelerometru (MPU-6050).

Poprawki leżą w pliku CALIB_PATH (JSON) i są wczytywane w locie — po kalibracji nie trzeba
restartować programu. Plik zapisuje skrypt rpi-air/kalibracja.py. Brak pliku = brak poprawek.

  qnh_hpa            ciśnienie zredukowane do poziomu morza (QNH) — z niego liczona wysokość
  bme_pres_offset    poprawka ciśnienia BME280 [hPa]   (wynik = odczyt + poprawka)
  baro2_pres_offset  poprawka ciśnienia BMP180 [hPa]
  accel_offset       przesunięcie osi X, Y, Z [m/s²]   (wynik = (odczyt − przesunięcie) × skala)
  accel_scale        skala osi X, Y, Z
"""
import dataclasses
import json
import logging
import math
import os
import time

log = logging.getLogger(__name__)

G = 9.80665
DEFAULT = {"qnh_hpa": 1013.25, "bme_pres_offset": 0.0, "baro2_pres_offset": 0.0,
           "accel_offset": [0.0, 0.0, 0.0], "accel_scale": [1.0, 1.0, 1.0]}
# Granice rozsądku — plik z bzdurą nie może zepsuć danych w locie
_LIMITS = {"qnh_hpa": (900.0, 1100.0), "bme_pres_offset": (-20.0, 20.0),
           "baro2_pres_offset": (-20.0, 20.0)}
_OFFSET_MAX = 3.0           # m/s²
_SCALE_RANGE = (0.8, 1.2)


def altitude_m(pressure_hpa: float, qnh_hpa: float) -> float:
    """Wysokość barometryczna (atmosfera standardowa) względem QNH."""
    return 44330.0 * (1.0 - (pressure_hpa / qnh_hpa) ** 0.1903)


def validate(d: dict) -> dict:
    """Poprawki z pliku → pełny, sprawdzony zestaw. ValueError, gdy coś poza granicami."""
    out = json.loads(json.dumps(DEFAULT))
    for key, (lo, hi) in _LIMITS.items():
        if key in d:
            v = float(d[key])
            if not lo <= v <= hi:
                raise ValueError(f"{key}={v} poza zakresem {lo}…{hi}")
            out[key] = v
    if "accel_offset" in d:
        off = [float(v) for v in d["accel_offset"]]
        if len(off) != 3 or any(abs(v) > _OFFSET_MAX for v in off):
            raise ValueError(f"accel_offset={off} (najwyżej ±{_OFFSET_MAX} m/s² na oś)")
        out["accel_offset"] = off
    if "accel_scale" in d:
        sc = [float(v) for v in d["accel_scale"]]
        if len(sc) != 3 or any(not _SCALE_RANGE[0] <= v <= _SCALE_RANGE[1] for v in sc):
            raise ValueError(f"accel_scale={sc} (dozwolone {_SCALE_RANGE[0]}…{_SCALE_RANGE[1]})")
        out["accel_scale"] = sc
    return out


class Calibration:
    RELOAD_S = 5

    def __init__(self, path: str):
        self._path = path
        self.c = json.loads(json.dumps(DEFAULT))
        self._mtime: float | None = None
        self._next = 0.0
        self.maybe_reload(force=True)

    def maybe_reload(self, force: bool = False) -> None:
        """Wczytaj plik, jeśli się zmienił (sprawdzane co RELOAD_S)."""
        now = time.monotonic()
        if not force and now < self._next:
            return
        self._next = now + self.RELOAD_S
        try:
            mtime = os.path.getmtime(self._path)
        except OSError:
            if self._mtime is not None:
                log.info("Kalibracja: plik usunięty — bez poprawek")
                self.c, self._mtime = json.loads(json.dumps(DEFAULT)), None
            return
        if mtime == self._mtime and not force:      # po kalibracji wczytaj zawsze
            return
        self._mtime = mtime
        try:
            with open(self._path, encoding="utf-8") as f:
                self.c = validate(json.load(f))
            log.info("Kalibracja: QNH %.2f hPa, BME280 %+.2f hPa, BMP180 %+.2f hPa, "
                     "akcelerometr przesunięcie %s skala %s", self.c["qnh_hpa"],
                     self.c["bme_pres_offset"], self.c["baro2_pres_offset"],
                     self.c["accel_offset"], self.c["accel_scale"])
        except (OSError, ValueError, TypeError) as e:
            log.error("Kalibracja: zły plik %s (%s) — zostają poprzednie poprawki", self._path, e)

    # ── poprawianie odczytów ──────────────────────────────────────────────────

    def fix_bme(self, d):
        if d.pressure_hpa <= 0:
            return d
        return dataclasses.replace(d, pressure_hpa=round(d.pressure_hpa + self.c["bme_pres_offset"], 2))

    def fix_baro(self, d):
        """BMP180 (albo MS5611): ciśnienie + poprawka, wysokość od QNH."""
        if d.pressure_hpa <= 0:
            return d
        p = d.pressure_hpa + self.c["baro2_pres_offset"]
        return dataclasses.replace(d, pressure_hpa=round(p, 2),
                                   altitude_m=round(altitude_m(p, self.c["qnh_hpa"]), 1))

    def fix_accel(self, d):
        """Akcelerometr: (odczyt − przesunięcie) × skala; roll i pitch liczone od nowa."""
        off, sc = self.c["accel_offset"], self.c["accel_scale"]
        ax, ay, az = ((v - o) * s for v, o, s in zip((d.accel_x, d.accel_y, d.accel_z), off, sc))
        return dataclasses.replace(
            d, accel_x=round(ax, 3), accel_y=round(ay, 3), accel_z=round(az, 3),
            roll_deg=round(math.degrees(math.atan2(ay, az)), 2),
            pitch_deg=round(math.degrees(math.atan2(-ax, math.hypot(ay, az))), 2))


# ── obliczenia kalibracji (używa ich skrypt kalibracja.py i komenda z panelu stacji) ──

POSITIONS = ("x+", "x-", "y+", "y-", "z+", "z-")
_AXES = {"x": 0, "y": 1, "z": 2}
MIN_GROUND_HPA = 850.0      # powyżej ok. 1,5 km — kalibracja odmawia (to nie jest ziemia)


def load(path: str) -> dict:
    try:
        with open(path, encoding="utf-8") as f:
            return validate(json.load(f))
    except (OSError, ValueError, TypeError):
        return json.loads(json.dumps(DEFAULT))


def save(c: dict, path: str) -> None:
    validate(c)
    with open(path + ".tmp", "w", encoding="utf-8") as f:
        json.dump(c, f, indent=2)
    os.replace(path + ".tmp", path)


def pos_path(path: str) -> str:
    return path.replace(".json", "-akcel.json")


def ref_from_qnh(qnh_hpa: float, elevation_m: float) -> float:
    """Ciśnienie na wysokości miejsca z QNH (atmosfera standardowa)."""
    return qnh_hpa * (1 - 0.0065 * elevation_m / 288.15) ** 5.255


def _mean(v: list[float]) -> float:
    return sum(v) / len(v)


def _spread(v: list[float]) -> float:
    m = _mean(v)
    return math.sqrt(sum((x - m) ** 2 for x in v) / len(v))


def pressure_offsets(c: dict, bme_raw: list[float], bmp_raw: list[float], ref_hpa: float) -> str:
    """Poprawki obu barometrów do ciśnienia wzorcowego (odczyty sprzed poprawki). Zmienia c."""
    if not 800 <= ref_hpa <= 1100:
        raise ValueError(f"ciśnienie wzorcowe {ref_hpa} hPa poza zakresem")
    parts = []
    for name, raw, key in (("BME", bme_raw, "bme_pres_offset"), ("BMP", bmp_raw, "baro2_pres_offset")):
        if len(raw) >= 3:
            c[key] = round(ref_hpa - _mean(raw), 2)
            parts.append(f"{name}{c[key]:+.1f}")
    if not parts:
        raise ValueError("brak odczytów barometrów")
    validate(c)
    return "cisn OK " + " ".join(parts)


def accel_position(pos: str, xs: list[float], ys: list[float], zs: list[float], ppath: str) -> str:
    """Jedna z 6 pozycji (odczyty sprzed poprawki). Zapisuje do pliku pozycji."""
    if pos not in POSITIONS:
        raise ValueError(f"nieznana pozycja {pos}")
    if min(len(xs), len(ys), len(zs)) < 5:
        raise ValueError("za mało pomiarów")
    if max(_spread(xs), _spread(ys), _spread(zs)) > 0.15:
        raise ValueError("plytka sie ruszala")
    means = [_mean(xs), _mean(ys), _mean(zs)]
    i, sign = _AXES[pos[0]], 1 if pos[1] == "+" else -1
    if means[i] * sign < 0.7 * G or abs(means[i]) < max(abs(v) for j, v in enumerate(means) if j != i):
        raise ValueError(f"os {pos[0].upper()} nie w gore")
    try:
        with open(ppath, encoding="utf-8") as f:
            got = json.load(f)
    except (OSError, ValueError):
        got = {}
    got[pos] = means
    with open(ppath, "w", encoding="utf-8") as f:
        json.dump(got, f)
    return f"akcel {pos} OK {len(got)}/6"


def accel_compute(c: dict, ppath: str) -> str:
    try:
        with open(ppath, encoding="utf-8") as f:
            got = json.load(f)
    except (OSError, ValueError):
        got = {}
    missing = [p for p in POSITIONS if p not in got]
    if missing:
        raise ValueError("brak " + " ".join(missing))
    off, sc = [], []
    for ax, i in _AXES.items():
        hi, lo = got[ax + "+"][i], got[ax + "-"][i]
        off.append(round((hi + lo) / 2, 4))
        sc.append(round(2 * G / (hi - lo), 4))
    c["accel_offset"], c["accel_scale"] = off, sc
    validate(c)
    os.remove(ppath)
    return "akcel OK off " + " ".join(f"{v:+.2f}" for v in off)


def accel_level(c: dict, xs: list[float], ys: list[float], zs: list[float]) -> str:
    """Szybko: płytka płasko, oś Z w górę — tylko przesunięcie."""
    if min(len(xs), len(ys), len(zs)) < 5:
        raise ValueError("za mało pomiarów")
    if max(_spread(xs), _spread(ys), _spread(zs)) > 0.15:
        raise ValueError("plytka sie ruszala")
    mx, my, mz = _mean(xs), _mean(ys), _mean(zs)
    if mz < 0.7 * G:
        raise ValueError("Z nie w gore")
    c["accel_offset"], c["accel_scale"] = [round(mx, 4), round(my, 4), round(mz - G, 4)], [1.0, 1.0, 1.0]
    validate(c)
    return f"akcel poziom OK {mx:+.2f} {my:+.2f} {mz - G:+.2f}"


def reset(c: dict, what: str, ppath: str) -> str:
    if what in ("cisn", "all"):
        c["bme_pres_offset"] = c["baro2_pres_offset"] = 0.0
        c["qnh_hpa"] = DEFAULT["qnh_hpa"]
    if what in ("akcel", "all"):
        c["accel_offset"], c["accel_scale"] = [0.0, 0.0, 0.0], [1.0, 1.0, 1.0]
        if os.path.exists(ppath):
            os.remove(ppath)
    return f"reset {what} OK"
