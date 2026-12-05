#!/usr/bin/env python3
"""
StratoSTEAM — Air node
Reads all sensors, forwards data to ESP32 over UART (ESP32 handles LoRa TX).
Signals ESP32-S3 that RPi is alive; handles graceful shutdown on ESP32 request.
"""
import logging
import time
import sys
import os

from config import (
    BME280_ADDR, MS5611_ADDR, BNO085_ADDR,
    INA219_ADDR, INA219_SHUNT_OHMS,
    SENSOR_SET, MPU6050_ADDR, BMP180_ADDR, INA226_ADDR, INA226_SHUNT_OHMS,
    ESPCAM_PWR_PIN, ESPCAM_UART_PORT, ESPCAM_STATUS_BAUD,
    ESP_UART_PORT, ESP_UART_BAUD, ESP_USB_ENABLED, ESP_SEND_INTERVAL_S,
    CAM_RECORD_DIR, CAM_PHOTO_BY_SF, FLIGHT_FLAG, PREVIEW_PORT,
    CAM_RECORD_W, CAM_RECORD_H, CAM_RECORD_FPS, CAM_RECORD_BITRATE,
    CAM_SEGMENT_S, CAM_MIN_FREE_GB, FLIGHT_LOG_DIR, LOG_INTERVAL_S, REC_PLAN_PATH,
    ESPCAM_LORA_SIZE, ESPCAM_LORA_BYTES, CALIB_PATH,
    SDR_ENABLED, SDR_TARGET_FREQ, SDR_SAMPLE_RATE, SDR_GAIN,
    SDR_FREQ_CORRECTION, SDR_MEASURE_INTERVAL_S, SDR_NUM_SAMPLES, SDR_BIN_WINDOW,
)
from sensors import (
    Bme280Sensor, Ms5611Sensor, Bno085Sensor, Ina219Sensor,
    Mpu6050Sensor, Bmp180Sensor, Ina226Sensor,
    Bme280Data, Ms5611Data, Bno085Data, Ina219Data,
)
from flight_logger import FlightLogger
from calibration import Calibration
import calibration as cal
from collections import deque
import rec_plan
from hardware.camera import jpeg_to_webp
from hardware import PowerSignal, EspUartSender, CameraModule, SdrReceiver, EspCamPower, EspCamMonitor, \
    start_preview_server


def _log_handlers() -> list[logging.Handler]:
    handlers: list[logging.Handler] = [logging.StreamHandler(sys.stdout)]
    for path in ("/var/log/stratosteam-air.log",
                 os.path.join(os.path.dirname(os.path.abspath(__file__)), "stratosteam-air.log")):
        try:
            handlers.append(logging.FileHandler(path))
            break
        except OSError:
            continue
    return handlers


logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    handlers=_log_handlers(),
)
log = logging.getLogger("air")


class Sensor:
    """
    Czujnik odporny na rozłączenie. Moduły połykają błędy I2C i zwracają same zera — to
    traktujemy jako brak odczytu (ok=False, w dzienniku puste pola). Po FAIL_LIMIT złych
    odczytach z rzędu albo gdy czujnik nie wstał przy starcie, co RETRY_S próbuje go wykryć
    i skonfigurować od nowa (np. INA226 po zaniku zasilania traci konfigurację).
    """
    RETRY_S = 30
    FAIL_LIMIT = 5

    def __init__(self, name: str, factory, data_cls):
        self.name, self._factory, self._data_cls = name, factory, data_cls
        self._dev = None
        self._fails = 0
        self._next_try = 0.0
        self.ok = False
        self._connect(first=True)

    def _connect(self, first: bool = False) -> None:
        self._next_try = time.monotonic() + self.RETRY_S
        try:
            self._dev = self._factory()
            self._fails = 0
            log.info("%s: OK", self.name) if first else log.warning("%s: wykryty ponownie", self.name)
        except Exception as exc:
            self._dev = None
            if first:
                log.error("%s: init failed (%s) — ponawiam co %d s", self.name, exc, self.RETRY_S)

    def read(self):
        if self._dev is None and time.monotonic() >= self._next_try:
            self._connect()
        data = None
        if self._dev is not None:
            try:
                data = self._dev.read()
            except Exception as exc:
                log.debug("%s: %s", self.name, exc)
        empty = self._data_cls()
        self.ok = data is not None and data != empty
        if self.ok:
            self._fails = 0
            return data
        if self._dev is not None:
            self._fails += 1
            if self._fails == self.FAIL_LIMIT:
                log.warning("%s: brak odczytu %d razy — wykrywam od nowa", self.name, self._fails)
                self._dev, self._next_try = None, time.monotonic()
        return empty


class _NullEsp:
    """Zastępuje UART do ESP32, gdy port nie jest dostępny."""

    def send(self, *args, **kwargs) -> None:
        pass

    def send_photo(self, *args, **kwargs) -> None:
        pass

    def read_cmd(self) -> None:
        return None

    def close(self) -> None:
        pass


def _init(name: str, factory, fallback):
    try:
        obj = factory()
        log.info("%s: OK", name)
        return obj
    except Exception as exc:
        log.error("%s: init failed (%s) — continuing without it", name, exc)
        return fallback


def cpu_temp() -> float | None:
    """Temperatura procesora RPi (°C)."""
    try:
        with open("/sys/class/thermal/thermal_zone0/temp") as f:
            return round(int(f.read()) / 1000, 1)
    except (OSError, ValueError):
        return None


def run_calibration(cmd: dict, hist, calib: Calibration) -> str:
    """
    Kalibracja na komendę z ziemi (okno „Kalibracja” w panelu stacji). Odmawia w locie:
    gdy jest tryb lotu (START) albo ciśnienie wskazuje, że balon nie stoi na ziemi.
    Zwraca krótki wynik (ASCII) — idzie do ziemi w beaconie.
    """
    op = str(cmd.get("op", ""))
    if os.path.exists(FLIGHT_FLAG):
        return "KAL odmowa: tryb lotu"
    recent = [h for h in hist if time.time() - h[0] <= 11]
    pres = [p for h in recent for p in (h[2], h[1]) if p]
    if pres and min(pres) < cal.MIN_GROUND_HPA:
        return "KAL odmowa: balon nie na ziemi"
    c = cal.load(CALIB_PATH)
    ppath = cal.pos_path(CALIB_PATH)
    bme = [h[1] for h in recent if h[1]]
    bmp = [h[2] for h in recent if h[2]]
    acc = [h[3] for h in recent if h[3]]
    xs, ys, zs = (list(v) for v in zip(*acc)) if acc else ([], [], [])
    try:
        if op == "qnh":
            c["qnh_hpa"] = float(cmd["v"])
            text = f"qnh {c['qnh_hpa']:.1f} OK"
        elif op == "cisn":
            ref = float(cmd["v"]) if "v" in cmd else cal.ref_from_qnh(float(cmd["qnh"]), float(cmd["h"]))
            if "qnh" in cmd:
                c["qnh_hpa"] = float(cmd["qnh"])
            text = cal.pressure_offsets(c, bme, bmp, ref)
        elif op == "akcel":
            pos = str(cmd.get("p", ""))
            if pos == "oblicz":
                text = cal.accel_compute(c, ppath)
            elif pos == "poziom":
                text = cal.accel_level(c, xs, ys, zs)
            else:
                return "KAL " + cal.accel_position(pos, xs, ys, zs, ppath)   # bez zmiany poprawek
        elif op == "reset":
            text = cal.reset(c, str(cmd.get("p", "all")), ppath)
        else:
            return "KAL blad: nieznana operacja"
        cal.save(c, CALIB_PATH)
        calib.maybe_reload(force=True)
        return "KAL " + text
    except (ValueError, KeyError, TypeError, OSError) as e:
        return f"KAL blad: {e}"[:44]


def log_row(bme, ms, imu, pwr, gps: dict, gps_age, esp_vbe, lora, esp_age, tcpu, disk_free,
            video_file, ec, flight: bool) -> dict:
    """Jeden wiersz dziennika lotu (nazwy kolumn: flight_logger.FIELDS)."""
    def r(v, d=2):
        return None if v is None else round(v, d)
    fresh = gps_age is not None and gps_age < 5
    g = gps if fresh else {}
    return {
        "lot": int(flight),
        "gps_fix": int(bool(g.get("fix"))) if fresh else None,
        "lat": g.get("lat"), "lon": g.get("lon"), "alt_gps": g.get("alt"),
        "pred_kmh": g.get("spd"), "kurs": g.get("hdg"), "sat": g.get("sat"), "hdop": g.get("hdop"),
        "sat_widoczne": g.get("view"), "gps_snr": g.get("snr"), "gps_czas": g.get("t"),
        "gps_wiek_s": r(gps_age, 1),
        "temp": r(bme.temperature_c), "wilg": r(bme.humidity_pct), "cisn": r(bme.pressure_hpa),
        "cisn2": r(ms.pressure_hpa), "alt_baro": r(ms.altitude_m, 1),
        "roll": r(imu.roll_deg, 1), "pitch": r(imu.pitch_deg, 1), "yaw": r(imu.yaw_deg, 1),
        "ax": r(imu.accel_x), "ay": r(imu.accel_y), "az": r(imu.accel_z),
        "v_bat": r(pwr.voltage_v), "prad_ma": r(pwr.current_ma, 0), "v_esp": esp_vbe,
        "temp_cpu": tcpu, "dysk_wolne_gb": r(disk_free),
        "film": int(video_file is not None),
        "plik_filmu": os.path.basename(video_file) if video_file else None,
        "lora": None if lora is None else int(lora), "esp_wiek_s": r(esp_age, 1),
        "espcam_ok": ec[0] if ec else None, "espcam_rec": ec[1] if ec else None,
        "espcam_klatki": ec[2] if ec else None, "espcam_sd_mb": ec[3] if ec else None,
    }


def main():
    log.info("Initialising sensors…")
    power = PowerSignal()
    power.set_alive(True)

    bme    = Sensor("BME280", lambda: Bme280Sensor(BME280_ADDR), Bme280Data)
    if SENSOR_SET == "gy87":
        ms  = Sensor("BMP180", lambda: Bmp180Sensor(BMP180_ADDR), Ms5611Data)
        imu = Sensor("MPU-6050", lambda: Mpu6050Sensor(MPU6050_ADDR), Bno085Data)
        pwr = Sensor("INA226", lambda: Ina226Sensor(INA226_SHUNT_OHMS, INA226_ADDR), Ina219Data)
    else:
        ms  = Sensor("MS5611", lambda: Ms5611Sensor(MS5611_ADDR), Ms5611Data)
        imu = Sensor("BNO085", Bno085Sensor, Bno085Data)
        pwr = Sensor("INA219", lambda: Ina219Sensor(INA219_SHUNT_OHMS, INA219_ADDR), Ina219Data)
    espcam     = EspCamPower(ESPCAM_PWR_PIN)
    espcam_mon = EspCamMonitor(ESPCAM_UART_PORT, ESPCAM_STATUS_BAUD)
    esp        = _init("ESP32 UART", lambda: EspUartSender(ESP_UART_PORT, ESP_UART_BAUD, ESP_USB_ENABLED),
                       _NullEsp())
    cam  = CameraModule(CAM_RECORD_DIR, CAM_RECORD_W, CAM_RECORD_H, CAM_RECORD_FPS, CAM_RECORD_BITRATE,
                        CAM_SEGMENT_S, CAM_MIN_FREE_GB)
    flog = FlightLogger(FLIGHT_LOG_DIR)
    calib = Calibration(CALIB_PATH)
    raw_hist: deque = deque(maxlen=12)  # odczyty sprzed poprawki z ostatnich ~12 s — do kalibracji z ziemi
    rpi_msg, rpi_msg_at = "", 0.0       # krótka wiadomość dla ziemi (w beaconie), np. wynik kalibracji
    plan = rec_plan.RecPlan(REC_PLAN_PATH, FLIGHT_FLAG)
    rec_override: bool | None = None    # ręczne Zatrzymaj/Wznów z aplikacji — do nowego planu
    sdr  = SdrReceiver(
        target_freq_hz  = SDR_TARGET_FREQ,
        sample_rate     = SDR_SAMPLE_RATE,
        gain            = SDR_GAIN,
        freq_correction = SDR_FREQ_CORRECTION,
        num_samples     = SDR_NUM_SAMPLES,
        bin_window      = SDR_BIN_WINDOW,
    ) if SDR_ENABLED else None

    if cam.available and PREVIEW_PORT:
        start_preview_server(cam, PREVIEW_PORT)

    # Film rusza (albo nie) według harmonogramu w pętli poniżej

    last_send       = 0.0
    last_log        = 0.0
    gps: dict       = {}        # ostatnia pozycja z ESP32-S3 (linia "gps" co 1 s)
    esp_snap_for: int | None = None   # zdjęcie z ESP32-CAM czeka: SF do wysłania przez LoRa
    esp_snap_at     = 0.0
    gps_rx          = 0.0
    esp_vbe         = None
    photo_id    = int(time.time()) % 250      # po restarcie inny numer niż poprzednio
    photo_data: bytes | None = None           # zdjęcie czekające na potwierdzenie S3
    photo_tries = 0
    photo_sent  = 0.0
    cam.set_flight(os.path.exists(FLIGHT_FLAG))
    esp_lora_ok = None          # ostatni stan LoRa zgłoszony przez ESP32
    esp_last_status = time.time()
    esp_link_warned = False
    last_sdr        = 0.0
    last_hf_dbfs: float | None = None

    log.info("Starting main loop")
    try:
        while True:
            now = time.time()

            # ── Sprawdź czy ESP32 prosi o shutdown ───────────────────────────
            if power.shutdown_requested:
                # ALIVE zostaje HIGH do zamknięcia usługi — ESP32 odcina prąd dopiero
                # RPI_HALT_DELAY_MS po jego opadnięciu.
                log.info("Shutdown requested by ESP32 — shutting down OS")
                if os.system("sudo -n /usr/sbin/shutdown -h now") != 0:
                    log.error("shutdown nieudany — brak uprawnień? uruchom: sudo bash setup.sh")
                break

            # ── Komendy z ESP32 (photo / cam_rec) ────────────────────────────
            cmd = esp.read_cmd()
            if cmd:
                c = cmd.get("cmd", "")
                if cmd.get("type") == "esp_status":
                    lora = bool(cmd.get("lora", False))
                    if lora != esp_lora_ok:
                        if lora:
                            log.info("ESP32: LoRa OK (ESP odebrało %s linii z RPi)", cmd.get("rx"))
                        else:
                            log.warning("ESP32: BRAK LoRa — telemetria NIE jest nadawana radiowo "
                                        "(UART działa, ESP odebrało %s linii z RPi)", cmd.get("rx"))
                        esp_lora_ok = lora
                    esp_last_status = now
                    esp_vbe = cmd.get("vbe")

                elif cmd.get("type") == "gps":
                    gps, gps_rx = cmd, now

                elif cmd.get("type") == "imgst":
                    if photo_data is not None and cmd.get("id") == photo_id:
                        if cmd.get("ok"):
                            log.info("ESP32: zdjęcie id=%d przyjęte", photo_id)
                            photo_data = None
                        else:
                            photo_sent = 0.0        # ponów od razu

                elif c == "photo" and int(cmd.get("cam", 0) or 0) == 1:
                    # zdjęcie z ESP32-CAM: przyjdzie kablem za kilka sekund (pętla poniżej)
                    sf = min(max(int(cmd.get("sf", 10)), 7), 10)
                    if espcam_mon.request_snapshot() or esp_snap_for is not None:
                        esp_snap_for, esp_snap_at = sf, now
                        log.info("Zdjęcie z ESP32-CAM na prośbę z ziemi (SF%d)", sf)
                    else:
                        log.warning("ESP32-CAM niedostępna — nie ma zdjęcia")

                elif c == "photo" and cam.available:
                    sf = min(max(int(cmd.get("sf", 10)), 7), 10)
                    photo_data = cam.capture_photo(*CAM_PHOTO_BY_SF[sf])
                    photo_id = photo_id % 125 + 1         # 1–125 kamera RPi, 126–250 ESP32-CAM
                    photo_tries, photo_sent = 0, 0.0

                elif c == "flight":
                    on = bool(cmd.get("on", False))
                    if on:
                        plan.flight_start(gps.get("t") if now - gps_rx < 5 else None)
                    else:
                        plan.flight_end()
                    cam.set_flight(on)

                elif c == "cam_rec":
                    rec_override = bool(cmd.get("on", False))
                    log.info("Film ręcznie: %s (do następnego harmonogramu)", "włącz" if rec_override else "wyłącz")

                elif c == "cal":
                    rpi_msg, rpi_msg_at = run_calibration(cmd, raw_hist, calib), now
                    log.info("Kalibracja z ziemi %s → %s", cmd, rpi_msg)

                elif c == "rec_plan":
                    if (new := rec_plan.validate(cmd)) is not None:
                        plan.set(new)
                        rec_override = None
                    else:
                        log.warning("Zły harmonogram filmu: %s", cmd)

                elif c == "espcam_pwr":
                    espcam.set(bool(cmd.get("on", False)))

            # ── Brak statusu z ESP32 (co 5 s) → link UART ESP→RPi nie działa ──
            if now - esp_last_status > 15 and not esp_link_warned:
                log.warning("ESP32: brak statusu przez UART od 15 s — sprawdź ESP (zasilanie/GND/GPIO14→GPIO15)")
                esp_link_warned = True
            elif now - esp_last_status <= 15 and esp_link_warned:
                log.info("ESP32: link UART przywrócony")
                esp_link_warned = False

            # ── Zdjęcie z ESP32-CAM na prośbę z ziemi — tylko przez LoRa, bez zapisu na karcie ──
            if esp_snap_for is not None:
                jpeg = espcam_mon.pop_snapshot()
                if jpeg is not None:
                    budget = min(ESPCAM_LORA_BYTES, CAM_PHOTO_BY_SF[esp_snap_for][2])
                    photo_data = jpeg_to_webp(jpeg, *ESPCAM_LORA_SIZE, budget, "ESP32-CAM LoRa")
                    if photo_data is not None:
                        photo_id = 126 + photo_id % 125
                        photo_tries, photo_sent = 0, 0.0
                    esp_snap_for = None
                elif now - esp_snap_at > 15:
                    log.warning("ESP32-CAM nie przysłała zdjęcia")
                    esp_snap_for = None

            # ── Zdjęcie do S3 — ponawiaj, aż potwierdzi (max 3 razy) ──────────
            if photo_data is not None and now - photo_sent > 8:
                if photo_tries >= 3:
                    log.error("ESP32 nie przyjął zdjęcia id=%d", photo_id)
                    photo_data = None
                else:
                    photo_tries += 1
                    esp.send_photo(photo_id, photo_data)
                    photo_sent = time.time()
                    log.info("→ESP32 zdjęcie id=%d %d B (próba %d)", photo_id, len(photo_data), photo_tries)

            # ── Pomiar SDR (nie blokuje — sprawdź timer) ─────────────────────
            if sdr and sdr.available and (now - last_sdr >= SDR_MEASURE_INTERVAL_S):
                dbfs = sdr.measure()
                if dbfs != -999.0:
                    last_hf_dbfs = dbfs
                    log.info("SDR: %.1f dBFS @ %.3f MHz", dbfs, SDR_TARGET_FREQ / 1e6)
                last_sdr = now

            # ── Czujniki co sekundę: dziennik lotu, co 5 s także do ESP32 ─────
            if now - last_log >= LOG_INTERVAL_S:
                last_log = now
                # harmonogram filmu (albo ręczne Zatrzymaj/Wznów z aplikacji)
                gps_t = gps.get("t") if now - gps_rx < 5 else None
                want = rec_override if rec_override is not None else plan.should_record(plan.elapsed(gps_t))
                if cam.available and want != cam.is_recording:
                    cam.start_recording() if want else cam.stop_recording()
                bme_d    = bme.read()
                ms_d     = ms.read()
                imu_d    = imu.read()
                pwr_d    = pwr.read()
                raw_hist.append((now, bme_d.pressure_hpa if bme.ok else None,
                                 ms_d.pressure_hpa if ms.ok else None,
                                 (imu_d.accel_x, imu_d.accel_y, imu_d.accel_z) if imu.ok else None))
                calib.maybe_reload()            # poprawki z kalibracja.py — bez restartu
                if bme.ok:
                    bme_d = calib.fix_bme(bme_d)
                if ms.ok:
                    ms_d = calib.fix_baro(ms_d)
                if imu.ok:
                    imu_d = calib.fix_accel(imu_d)
                tcpu     = cpu_temp()
                ec       = espcam_mon.compact()
                disk_used, disk_free = cam.disk_usage(CAM_RECORD_DIR)
                row = log_row(bme_d, ms_d, imu_d, pwr_d, gps, now - gps_rx if gps_rx else None,
                              esp_vbe, esp_lora_ok, now - esp_last_status, tcpu, disk_free,
                              cam.video_file, ec, os.path.exists(FLIGHT_FLAG))
                for sensor, keys in ((bme, ("temp", "wilg", "cisn")), (ms, ("cisn2", "alt_baro")),
                                     (imu, ("roll", "pitch", "yaw", "ax", "ay", "az")),
                                     (pwr, ("v_bat", "prad_ma"))):
                    if not sensor.ok:           # brak odczytu ≠ zero
                        row.update(dict.fromkeys(keys))
                flog.log(row)

                if now - last_send >= ESP_SEND_INTERVAL_S:
                    esp.send(bme_d, ms_d, imu_d, pwr_d,
                             disk_used_gb=disk_used, disk_free_gb=disk_free,
                             hf_dbfs=last_hf_dbfs, espcam_status=ec, cpu_temp_c=tcpu,
                             rec_plan=[plan.plan["id"], int(cam.video_file is not None)],
                             msg=rpi_msg if now - rpi_msg_at < 20 else None)
                    log.info(
                        "→ESP32 temp=%.1f°C alt2=%.0fm vbat=%.2fV",
                        bme_d.temperature_c, ms_d.altitude_m, pwr_d.voltage_v,
                    )
                    last_send = now

            time.sleep(0.05)

    except KeyboardInterrupt:
        log.info("Shutdown by keyboard")
    finally:
        power.set_alive(False)
        flog.close()
        cam.close()
        if sdr:
            sdr.close()
        esp.close()
        espcam_mon.stop()
        espcam.close()
        power.close()


if __name__ == "__main__":
    main()
