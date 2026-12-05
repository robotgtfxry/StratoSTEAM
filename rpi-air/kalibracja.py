#!/usr/bin/env python3
"""
Kalibracja barometrów i akcelerometru na balonie — z wiersza poleceń (to samo można zrobić
z panelu stacji, okno „Kalibracja”, przez LoRa). Program balonu działa dalej: skrypt liczy
z dziennika lotu (pomiar co 1 s), a wynik zapisuje do pliku, który program wczytuje sam.

  python3 kalibracja.py pokaz                       obecne poprawki i odczyty
  python3 kalibracja.py qnh 1021.3                  QNH (z lotniska / prognozy) → wysokość
  python3 kalibracja.py cisnienie 1019.8            ciśnienie wzorcowe w miejscu balonu [hPa]
  python3 kalibracja.py cisnienie --qnh 1021.3 --wysokosc 115
                                                    wzorzec policzony z QNH i wysokości miejsca
  python3 kalibracja.py akcel z+                    jedna z 6 pozycji: x+ x- y+ y- z+ z-
                                                    (oś skierowana W GÓRĘ; płytka nieruchomo)
  python3 kalibracja.py akcel oblicz                po 6 pozycjach — zapis poprawek
  python3 kalibracja.py akcel poziom                szybko: płytka płasko (Z w górę), tylko przesunięcie
  python3 kalibracja.py reset [cisnienie|akcel]     usuń poprawki
"""
import csv
import glob
import math
import os
import sys
import time

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import calibration as cal                           # noqa: E402
from config import CALIB_PATH, FLIGHT_LOG_DIR, FLIGHT_FLAG   # noqa: E402

SAMPLE_S = 10


def recent(seconds: int, wait: bool = True) -> list[dict]:
    """Wiersze dziennika z ostatnich `seconds` s (najpierw odczekuje, aż się zbiorą)."""
    if wait:
        print(f"Zbieram pomiary przez {seconds} s — nie ruszaj płytki…", flush=True)
        time.sleep(seconds + 1.5)
    files = sorted(glob.glob(os.path.join(FLIGHT_LOG_DIR, "lot_*.csv")), key=os.path.getmtime)
    if not files:
        sys.exit("Brak dziennika lotu — czy program balonu działa?")
    with open(files[-1], encoding="utf-8") as f:
        rows = list(csv.DictReader(f))
    now = time.time()
    rows = [r for r in rows if r.get("ts") and now - float(r["ts"]) <= seconds + 1]
    if len(rows) < seconds // 2:
        sys.exit(f"Za mało świeżych pomiarów ({len(rows)}) — czy program balonu działa?")
    return rows


def column(rows: list[dict], key: str) -> list[float]:
    return [float(r[key]) for r in rows if r.get(key) not in (None, "")]


def raw_pressures(rows: list[dict], c: dict) -> tuple[list[float], list[float]]:
    """Ciśnienia sprzed poprawki (dziennik ma odczyt + poprawka)."""
    return ([v - c["bme_pres_offset"] for v in column(rows, "cisn")],
            [v - c["baro2_pres_offset"] for v in column(rows, "cisn2")])


def raw_accel(rows: list[dict], c: dict) -> list[list[float]]:
    """Przyspieszenia sprzed poprawki (dziennik ma (surowy − przesunięcie) × skala)."""
    off, sc = c["accel_offset"], c["accel_scale"]
    return [[v / sc[i] + off[i] for v in column(rows, k)] for i, k in enumerate(("ax", "ay", "az"))]


def guard(rows: list[dict]) -> None:
    """Ta sama ochrona co przy komendzie z panelu: nie w locie."""
    if os.path.exists(FLIGHT_FLAG):
        sys.exit("ODMOWA: balon jest w trybie lotu (START). Kalibracja tylko w przygotowaniu.")
    p = column(rows, "cisn2") or column(rows, "cisn")
    if p and min(p) < cal.MIN_GROUND_HPA:
        sys.exit(f"ODMOWA: ciśnienie {min(p):.0f} hPa — balon nie stoi na ziemi.")


def run(fn, *args) -> None:
    try:
        print(" ", fn(*args))
    except ValueError as e:
        sys.exit(f"Błąd: {e}")


def main(argv: list[str]) -> None:
    if not argv:
        sys.exit(__doc__)
    cmd, args = argv[0], argv[1:]
    c = cal.load(CALIB_PATH)
    ppath = cal.pos_path(CALIB_PATH)
    if cmd == "pokaz":
        print("Poprawki:", c)
        rows = recent(5, wait=False)
        for name, key in (("BME280", "cisn"), ("BMP180", "cisn2"), ("wysokość baro", "alt_baro")):
            v = column(rows, key)
            print(f"  {name}: {sum(v) / len(v):.2f}" if v else f"  {name}: brak")
        ax, ay, az = (sum(v) / len(v) if v else 0.0 for v in (column(rows, k) for k in ("ax", "ay", "az")))
        print(f"  przyspieszenie: X {ax:+.3f} Y {ay:+.3f} Z {az:+.3f} m/s²  |a| = {math.sqrt(ax*ax+ay*ay+az*az) / cal.G:.3f} g")
        return
    if cmd == "qnh":
        c["qnh_hpa"] = float(args[0].replace(",", "."))
    elif cmd == "cisnienie":
        if args and args[0] == "--qnh":
            ref = cal.ref_from_qnh(float(args[1].replace(",", ".")),
                                   float(args[args.index("--wysokosc") + 1].replace(",", ".")))
            print(f"Ciśnienie wzorcowe z QNH: {ref:.2f} hPa")
        else:
            ref = float(args[0].replace(",", "."))
        rows = recent(SAMPLE_S)
        guard(rows)
        run(cal.pressure_offsets, c, *raw_pressures(rows, c), ref)
    elif cmd == "akcel":
        what = args[0].lower() if args else ""
        if what == "oblicz":
            run(cal.accel_compute, c, ppath)
        else:
            rows = recent(SAMPLE_S)
            guard(rows)
            if what == "poziom":
                run(cal.accel_level, c, *raw_accel(rows, c))
            else:
                run(cal.accel_position, what, *raw_accel(rows, c), ppath)
                return              # sama pozycja nie zmienia poprawek
    elif cmd == "reset":
        what = {"cisnienie": "cisn", "akcel": "akcel"}.get(args[0] if args else "", "all")
        run(cal.reset, c, what, ppath)
    else:
        sys.exit(__doc__)
    cal.save(c, CALIB_PATH)
    print(f"Zapisane: {CALIB_PATH} — program balonu wczyta je w ciągu 5 s.")


if __name__ == "__main__":
    main(sys.argv[1:])
