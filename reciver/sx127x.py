"""
Sterownik SX1276/77/78/79 (np. Ra-02) — TYLKO ODBIÓR. W tym pliku nie ma trybu nadawania,
więc odbiornik nigdy nie zakłóci łączności sondy z główną stacją.

SPI bez dodatkowych bibliotek: bezpośrednio przez /dev/spidev* (ioctl). Jeśli jest moduł
`spidev`, używa go (dokładnie to samo, tylko sprawdzone w wielu projektach).
Stan odbioru czytany z rejestrów, więc linia DIO0 nie jest potrzebna.
"""
from __future__ import annotations

import ctypes
import fcntl
import glob
import os
import struct
import subprocess
import time

REG_FIFO, REG_OP_MODE = 0x00, 0x01
REG_FRF = (0x06, 0x07, 0x08)
REG_LNA = 0x0C
REG_FIFO_ADDR_PTR, REG_FIFO_RX_BASE, REG_FIFO_RX_CURRENT = 0x0D, 0x0F, 0x10
REG_IRQ_FLAGS, REG_RX_NB_BYTES = 0x12, 0x13
REG_PKT_SNR, REG_PKT_RSSI, REG_RSSI = 0x19, 0x1A, 0x1B
REG_HOP_CHANNEL = 0x1C
REG_MODEM_CONFIG1, REG_MODEM_CONFIG2, REG_MODEM_CONFIG3 = 0x1D, 0x1E, 0x26
REG_SYNC_WORD, REG_DIO_MAPPING1, REG_VERSION = 0x39, 0x40, 0x42

MODE_SLEEP, MODE_STDBY, MODE_RX_CONT = 0x00, 0x01, 0x05
LONG_RANGE = 0x80
IRQ_RX_DONE, IRQ_CRC_ERROR = 0x40, 0x20
BW_BITS = {7.8: 0, 10.4: 1, 15.6: 2, 20.8: 3, 31.25: 4, 41.7: 5, 62.5: 6, 125: 7, 250: 8, 500: 9}
CHIP_VERSION = 0x12          # SX1276/77/78/79


# ── SPI ──────────────────────────────────────────────────────────────────────

class _Xfer(ctypes.Structure):
    _fields_ = [("tx_buf", ctypes.c_uint64), ("rx_buf", ctypes.c_uint64), ("len", ctypes.c_uint32),
                ("speed_hz", ctypes.c_uint32), ("delay_usecs", ctypes.c_uint16),
                ("bits_per_word", ctypes.c_uint8), ("cs_change", ctypes.c_uint8),
                ("tx_nbits", ctypes.c_uint8), ("rx_nbits", ctypes.c_uint8),
                ("word_delay_usecs", ctypes.c_uint8), ("pad", ctypes.c_uint8)]


_SPI_IOC_MESSAGE_1 = 0x40206B00
_SPI_IOC_WR_MODE = 0x40016B01
_SPI_IOC_WR_MAX_SPEED_HZ = 0x40046B04


class RawSpi:
    """/dev/spidevX.Y przez ioctl — bez modułu spidev."""

    def __init__(self, path: str, hz: int):
        self.path, self.hz = path, hz
        self.fd = os.open(path, os.O_RDWR)
        fcntl.ioctl(self.fd, _SPI_IOC_WR_MODE, struct.pack("B", 0))
        fcntl.ioctl(self.fd, _SPI_IOC_WR_MAX_SPEED_HZ, struct.pack("I", hz))

    def xfer(self, data: list[int]) -> list[int]:
        n = len(data)
        tx, rx = (ctypes.c_uint8 * n)(*data), (ctypes.c_uint8 * n)()
        x = _Xfer(tx_buf=ctypes.addressof(tx), rx_buf=ctypes.addressof(rx), len=n,
                  speed_hz=self.hz, bits_per_word=8)
        fcntl.ioctl(self.fd, _SPI_IOC_MESSAGE_1, x)
        return list(rx)

    def close(self) -> None:
        os.close(self.fd)


class ModSpi:
    """To samo przez moduł spidev (gdy jest zainstalowany)."""

    def __init__(self, path: str, hz: int):
        import spidev
        bus, cs = (int(v) for v in path.rsplit("spidev", 1)[1].split("."))
        self.path, self.dev = path, spidev.SpiDev()
        self.dev.open(bus, cs)
        self.dev.max_speed_hz, self.dev.mode = hz, 0

    def xfer(self, data: list[int]) -> list[int]:
        return self.dev.xfer2(list(data))

    def close(self) -> None:
        self.dev.close()


def open_spi(path: str, hz: int):
    try:
        return ModSpi(path, hz)
    except Exception:
        return RawSpi(path, hz)


def spi_devices() -> list[str]:
    return sorted(glob.glob("/dev/spidev*.*"))


def pulse_reset(pin: int | None) -> None:
    """Krótki reset modułu przez pin BCM (opcjonalnie; potrzebne narzędzie pinctrl)."""
    if pin is None:
        return
    try:
        subprocess.run(["pinctrl", "set", str(pin), "op", "dl"], check=True, timeout=3)
        time.sleep(0.01)
        subprocess.run(["pinctrl", "set", str(pin), "op", "dh"], check=True, timeout=3)
        time.sleep(0.01)
    except (OSError, subprocess.SubprocessError):
        pass


# ── radio ────────────────────────────────────────────────────────────────────

class Radio:
    """Odbiornik LoRa. Ustawienia muszą zgadzać się z sondą (częstotliwość, BW, CR, sync)."""

    def __init__(self, spi_path: str = "auto", hz: int = 1_000_000, freq_mhz: float = 433.0,
                 bw_khz: float = 125, cr: int = 5, sync: int = 0x12, sf: int = 10,
                 reset_pin: int | None = None):
        self.freq_mhz, self.bw_khz, self.cr, self.sync = freq_mhz, bw_khz, cr, sync
        self.home_sf = self.sf = sf
        self.resets = 0
        self.crc_errors = 0
        pulse_reset(reset_pin)
        self._reset_pin = reset_pin
        self.spi = self._find(spi_path, hz)
        self.configure()

    def _find(self, path: str, hz: int):
        paths = spi_devices() if path == "auto" else [path if path.startswith("/") else f"/dev/spidev{path}"]
        if not paths:
            raise RuntimeError("brak /dev/spidev* — SPI wyłączone? (install.sh je włącza, potem restart)")
        seen = []
        for p in paths:
            try:
                spi = open_spi(p, hz)
            except OSError as e:
                seen.append(f"{p}: {e}")
                continue
            versions = {spi.xfer([REG_VERSION, 0])[1] for _ in range(3)}
            if versions == {CHIP_VERSION}:
                return spi
            seen.append(f"{p}: wersja {', '.join(hex(v) for v in versions)}")
            spi.close()
        raise RuntimeError("nie znaleziono modułu SX127x (" + "; ".join(seen) + ")")

    # rejestry
    def read(self, reg: int) -> int:
        return self.spi.xfer([reg & 0x7F, 0])[1]

    def write(self, reg: int, val: int) -> None:
        self.spi.xfer([reg | 0x80, val & 0xFF])

    def _frf(self) -> int:
        return int(round(self.freq_mhz * 1e6 / (32e6 / 2 ** 19)))

    def configure(self) -> None:
        self.write(REG_OP_MODE, MODE_SLEEP)
        time.sleep(0.01)
        self.write(REG_OP_MODE, LONG_RANGE | MODE_SLEEP)
        time.sleep(0.01)
        frf = self._frf()
        for reg, shift in zip(REG_FRF, (16, 8, 0)):
            self.write(reg, (frf >> shift) & 0xFF)
        bw = BW_BITS.get(self.bw_khz, 7)
        self.write(REG_MODEM_CONFIG1, (bw << 4) | ((self.cr - 4) << 1))     # jawny nagłówek
        self._write_sf()
        self.write(REG_SYNC_WORD, self.sync)
        self.write(REG_LNA, 0x23)                                            # największe wzmocnienie
        self.write(REG_FIFO_RX_BASE, 0x00)
        self.write(REG_DIO_MAPPING1, 0x00)
        self.write(REG_IRQ_FLAGS, 0xFF)
        self.write(REG_OP_MODE, LONG_RANGE | MODE_STDBY)
        time.sleep(0.005)
        self.write(REG_OP_MODE, LONG_RANGE | MODE_RX_CONT)

    def _write_sf(self) -> None:
        sym_ms = 2 ** self.sf / self.bw_khz
        ldro = 0x08 if sym_ms > 16 else 0x00
        self.write(REG_MODEM_CONFIG2, (self.sf << 4) | 0x04)                 # CRC włączone
        self.write(REG_MODEM_CONFIG3, 0x04 | ldro)                           # AGC automatyczne

    def set_sf(self, sf: int) -> None:
        self.sf = sf
        self.write(REG_OP_MODE, LONG_RANGE | MODE_STDBY)
        self._write_sf()
        self.write(REG_IRQ_FLAGS, 0xFF)
        self.write(REG_OP_MODE, LONG_RANGE | MODE_RX_CONT)

    def go_home(self, sf: int) -> None:
        """Nowy „zwykły” SF (tryb radia sondy, szukanie)."""
        self.home_sf = sf
        self.set_sf(sf)

    def alive(self) -> bool:
        frf = (self.read(REG_FRF[0]) << 16) | (self.read(REG_FRF[1]) << 8) | self.read(REG_FRF[2])
        return self.read(REG_OP_MODE) == (LONG_RANGE | MODE_RX_CONT) and frf == self._frf()

    def ensure_alive(self) -> bool:
        """Po zaniku zasilania / zakłóceniu moduł wraca do ustawień fabrycznych — ustaw od nowa.
        Zwraca True, gdy trzeba było go przywracać."""
        if self.alive():
            return False
        self.resets += 1
        if self.read(REG_VERSION) != CHIP_VERSION:
            pulse_reset(self._reset_pin)
        sf = self.sf
        self.configure()
        if sf != self.sf:
            self.set_sf(sf)
        return True

    def noise_dbm(self) -> int:
        return self.read(REG_RSSI) - 164

    def receive(self, timeout_s: float) -> tuple[bytes, int, float] | None:
        """Pakiet z poprawnym CRC → (dane, RSSI dBm, SNR dB); None po czasie albo przy złym CRC."""
        end = time.monotonic() + timeout_s
        while time.monotonic() < end:
            irq = self.read(REG_IRQ_FLAGS)
            if irq & IRQ_RX_DONE:
                self.write(REG_IRQ_FLAGS, 0xFF)
                if irq & IRQ_CRC_ERROR:
                    self.crc_errors += 1
                    return None
                n = self.read(REG_RX_NB_BYTES)
                self.write(REG_FIFO_ADDR_PTR, self.read(REG_FIFO_RX_CURRENT))
                data = bytes(self.spi.xfer([REG_FIFO] + [0] * n)[1:])
                snr = struct.unpack("b", bytes([self.read(REG_PKT_SNR)]))[0] / 4
                rssi = self.read(REG_PKT_RSSI) - 164
                if snr < 0:                       # pod szumem: poprawka z noty SX1278
                    rssi = round(rssi + snr)
                return data, rssi, snr
            time.sleep(0.004)
        return None

    def close(self) -> None:
        try:
            self.write(REG_OP_MODE, LONG_RANGE | MODE_SLEEP)
            self.spi.close()
        except OSError:
            pass
