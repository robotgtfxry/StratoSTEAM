#!/usr/bin/env python3
"""
from __future__ import annotations

StratoSTEAM — odbiornik LoRa (tylko nasłuch, nic nie nadaje).

  python3 reciver.py run     usługa bez okna: odbiór i zapis na kartę (tak działa po install.sh)
  python3 reciver.py tui     podgląd w trybie tekstowym (terminal, SSH)
  python3 reciver.py gui     okno graficzne
  python3 reciver.py test    sprawdzenie modułu LoRa i 30 s nasłuchu
  python3 reciver.py status  czy wszystko działa (usługa, moduł, odbiór)

Podgląd (tui/gui) pokazuje dane z działającej usługi. Gdy usługa nie działa, sam uruchamia
odbiór — więc wystarczy jedno polecenie na dowolnej Raspberry z modułem SX127x.
Ustawienia: config.ini obok tego pliku.
"""
import configparser
import logging
import math
import os
import subprocess
import sys
import threading
import time

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
from core import Receiver, read_state    # noqa: E402
from sx127x import Radio, spi_devices    # noqa: E402

log = logging.getLogger("reciver")
FRESH_S = 5                 # stan starszy niż tyle = usługa nie działa


def load_config() -> configparser.ConfigParser:
    cfg = configparser.ConfigParser(inline_comment_prefixes=(";", "#"))
    cfg.read_dict({"radio": {"freq_mhz": "433.0", "bw_khz": "125", "cr": "5", "sync_word": "0x12",
                             "start_sf": "10", "spi": "auto", "spi_hz": "1000000", "reset_pin": ""},
                   "dane": {"katalog": "~/reciver-dane", "min_wolne_mb": "300"}})
    cfg.read(os.path.join(HERE, "config.ini"), encoding="utf-8")
    return cfg


def make_receiver(cfg) -> Receiver:
    r = cfg["radio"]
    radio = Radio(spi_path=r.get("spi").strip() or "auto", hz=r.getint("spi_hz"),
                  freq_mhz=r.getfloat("freq_mhz"), bw_khz=r.getfloat("bw_khz"), cr=r.getint("cr"),
                  sync=int(r.get("sync_word"), 0), sf=r.getint("start_sf"),
                  reset_pin=int(r["reset_pin"]) if r.get("reset_pin", "").strip() else None)
    d = cfg["dane"]
    return Receiver(radio, d.get("katalog"), d.getint("min_wolne_mb"))


def service_running() -> bool:
    st = read_state()
    if st and time.time() - st.get("alive", 0) < FRESH_S:
        return True
    try:
        return subprocess.run(["systemctl", "is-active", "--quiet", "stratosteam-reciver"],
                              timeout=3).returncode == 0
    except (OSError, subprocess.SubprocessError):
        return False


def start_inprocess(cfg) -> str | None:
    """Odbiór w tym samym programie (gdy usługa nie działa). Zwraca błąd albo None."""
    if service_running():
        return None
    data_dir = os.path.expanduser(cfg["dane"].get("katalog"))
    os.makedirs(data_dir, exist_ok=True)
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s",
                        handlers=[logging.FileHandler(os.path.join(data_dir, "reciver.log"))])
    try:
        rx = make_receiver(cfg)
    except Exception as e:
        return str(e)
    threading.Thread(target=rx.run, daemon=True, name="odbior").start()
    return None


# ── wspólne formatowanie ──────────────────────────────────────────────────────

def ago(s: float) -> str:
    s = max(0, int(s))
    return f"{s} s" if s < 90 else f"{s // 60} min" if s < 5400 else f"{s / 3600:.1f} h"


def fmt(v, unit: str = "", d: int = 1) -> str:
    if v is None or v == "":
        return "—"
    try:
        return f"{float(v):.{d}f}{(' ' + unit) if unit else ''}"
    except (TypeError, ValueError):
        return str(v)


def summary(st: dict | None) -> dict:
    """Stan → teksty do wyświetlenia (wspólne dla TUI i GUI)."""
    now = time.time()
    if not st or now - st.get("alive", 0) > FRESH_S:
        return {"status": ("ODBIORNIK NIE DZIAŁA", "bad"), "rows": [], "events": [], "photo": None, "foot": ""}
    p = st.get("last") or {}
    age = now - st["last_rx"] if st.get("last_rx") else None
    if st.get("scanning"):
        status = (f"SZUKAM SONDY (SF{st.get('sf')})", "bad")
    elif age is None:
        status = ("NASŁUCH — jeszcze nic nie odebrano", "warn")
    elif age <= 3 * st.get("iv_ms", 5000) / 1000 + 2:
        status = ("● ODBIÓR", "ok")
    else:
        status = ("SŁABY ODBIÓR", "warn")
    fix = bool(p.get("fix"))
    acc = [p.get(k) for k in ("ax", "ay", "az")]
    has_acc = all(isinstance(v, (int, float)) for v in acc)
    rows = [
        ("Radio", [("ostatni pakiet", f"{ago(age)} temu" if age is not None else "—"),
                   ("tryb", f"SF{st.get('home_sf')} co {st.get('iv_ms', 0) / 1000:g} s"),
                   ("RSSI", fmt(st.get("rssi"), "dBm", 0)), ("SNR", fmt(st.get("snr"), "dB")),
                   ("pakiety / straty", f"{st.get('packets', 0)} / {st.get('lost', 0)}"),
                   ("złe CRC", str(st.get("crc", 0))), ("znak", p.get("cs") or "—")]),
        ("Pozycja", [("szerokość", f"{p['lat']:.6f}" if fix else "—"),
                     ("długość", f"{p['lon']:.6f}" if fix else "—"),
                     ("wysokość GPS", fmt(p.get("alt") if fix else None, "m", 0)),
                     ("satelity", fmt(p.get("sat"), "", 0)), ("fix", "TAK" if fix else "NIE")]),
        ("Atmosfera", [("temperatura", fmt(p.get("temp"), "°C")), ("wilgotność", fmt(p.get("hum"), "%")),
                       ("ciśnienie", fmt(p.get("pres"), "hPa")), ("ciśnienie 2", fmt(p.get("p2"), "hPa")),
                       ("wys. z ciśnienia", fmt(p.get("alt2"), "m", 0))]),
        ("Zasilanie", [("bateria", fmt(p.get("vbat"), "V", 2)), ("zasilanie S3", fmt(p.get("vbe"), "V", 2)),
                       ("temperatura RPi", fmt(p.get("tcpu"), "°C", 0)),
                       ("film", ("nagrywa" if p.get("rp_rec") else "stoi") if "rp_rec" in p else "—")]),
        ("Orientacja", [("przechył (roll)", fmt(p.get("roll"), "°")), ("pochylenie (pitch)", fmt(p.get("pit"), "°")),
                        ("kurs (yaw)", fmt(p.get("yaw"), "°")),
                        ("przyspieszenie X/Y/Z", " / ".join(fmt(v) for v in acc) + " m/s²" if has_acc else "—"),
                        ("przeciążenie", fmt(math.sqrt(sum(v * v for v in acc)) / 9.80665, "g", 2) if has_acc else "—")]),
    ]
    ph = st.get("last_photo")
    prog = "; ".join(f"id {i}: {g}/{n}" for i, g, n in st.get("photo_progress") or [])
    photo = {**ph, "text": f"{ph['cam']}, {ph['bytes'] / 1024:.1f} kB, {ago(now - ph['ts'])} temu"} if ph else None
    foot = (f"zdjęć: {st.get('photos', 0)}" + (f"   w toku: {prog}" if prog else "")
            + f"   moduł {st.get('spi')}, resety {st.get('module_resets', 0)}"
            + f"   dane: {st.get('dir')} (wolne {st.get('free_mb', 0) / 1000:.1f} GB)")
    events = [(time.strftime("%H:%M:%S", time.localtime(t)), e) for t, e in reversed(st.get("events") or [])]
    return {"status": status, "rows": rows, "events": events, "photo": photo, "foot": foot}


# ── tryb tekstowy ─────────────────────────────────────────────────────────────

def tui(cfg) -> None:
    import curses
    err = start_inprocess(cfg)

    def draw(scr):
        curses.curs_set(0)
        scr.timeout(1000)
        try:
            curses.start_color()
            curses.use_default_colors()
            for i, c in ((1, curses.COLOR_GREEN), (2, curses.COLOR_YELLOW), (3, curses.COLOR_RED), (4, curses.COLOR_CYAN)):
                curses.init_pair(i, c, -1)
            col = {"ok": curses.color_pair(1) | curses.A_BOLD, "warn": curses.color_pair(2) | curses.A_BOLD,
                   "bad": curses.color_pair(3) | curses.A_BOLD, "head": curses.color_pair(4) | curses.A_BOLD}
        except curses.error:
            col = {k: curses.A_BOLD for k in ("ok", "warn", "bad", "head")}

        def put(y, x, text, attr=0):
            h, w = scr.getmaxyx()
            if 0 <= y < h - 1 and x < w:
                try:
                    scr.addstr(y, x, text[: max(0, w - x - 1)], attr)
                except curses.error:
                    pass

        while True:
            s = summary(read_state())
            scr.erase()
            put(0, 0, "StratoSTEAM — odbiornik LoRa (tylko nasłuch)", col["head"])
            put(0, 50, time.strftime("%H:%M:%S"))
            put(1, 0, s["status"][0], col[s["status"][1]])
            if err:
                put(2, 0, "Błąd modułu: " + err, col["bad"])
            y = 3
            for title, items in s["rows"]:
                put(y, 0, title.upper(), col["head"])
                line = "   ".join(f"{k}: {v}" for k, v in items)
                put(y, 12, line)
                y += 1
            if s["photo"]:
                put(y, 0, "ZDJĘCIE", col["head"])
                put(y, 12, f"{os.path.basename(s['photo']['path'])} ({s['photo']['text']})")
                y += 1
            put(y, 0, s["foot"])
            y += 2
            put(y, 0, "ZDARZENIA", col["head"])
            for t, e in s["events"]:
                y += 1
                put(y, 0, f"{t}  {e}")
            h, _ = scr.getmaxyx()
            put(h - 1, 0, "q — wyjście (odbiór w usłudze działa dalej)")
            scr.refresh()
            if scr.getch() in (ord("q"), ord("Q"), 27):
                return

    curses.wrapper(draw)


# ── okno graficzne ────────────────────────────────────────────────────────────

def gui(cfg) -> None:
    try:
        import tkinter as tk
    except ImportError:
        sys.exit("Brak tkintera (system bez pulpitu?) — użyj: python3 reciver.py tui")
    try:
        from PIL import Image, ImageTk
    except ImportError:
        Image = ImageTk = None
    err = start_inprocess(cfg)
    BG, CARD, FG, DIM = "#0d1117", "#161b22", "#e6edf3", "#8b949e"
    COL = {"ok": "#3fb950", "warn": "#d29922", "bad": "#f85149"}
    FONT = "DejaVu Sans"

    root = tk.Tk()
    root.title("StratoSTEAM — odbiornik LoRa")
    root.configure(bg=BG)
    root.geometry(f"{min(1200, root.winfo_screenwidth() - 20)}x{min(800, root.winfo_screenheight() - 60)}")
    root.bind("<F11>", lambda _e: root.attributes("-fullscreen", not root.attributes("-fullscreen")))
    root.bind("<Escape>", lambda _e: root.attributes("-fullscreen", False))
    top = tk.Frame(root, bg=BG)
    top.pack(fill="x", padx=12, pady=(10, 4))
    status = tk.Label(top, text="…", bg=BG, fg=DIM, font=(FONT, 18, "bold"))
    status.pack(side="left")
    clock = tk.Label(top, text="", bg=BG, fg=DIM, font=(FONT, 12))
    clock.pack(side="right")
    if err:
        tk.Label(root, text="Błąd modułu LoRa: " + err, bg=BG, fg=COL["bad"], font=(FONT, 11),
                 wraplength=1100, justify="left").pack(fill="x", padx=12)
    body = tk.Frame(root, bg=BG)
    body.pack(fill="both", expand=True, padx=8)
    left = tk.Frame(body, bg=BG)
    left.pack(side="left", fill="both", expand=True)
    right = tk.Frame(body, bg=CARD, highlightbackground="#30363d", highlightthickness=1)
    right.pack(side="right", fill="both", expand=True, padx=4, pady=4)
    cards: dict[str, dict[str, tk.Label]] = {}
    for i, title in enumerate(("Radio", "Pozycja", "Atmosfera", "Zasilanie", "Orientacja")):
        f = tk.Frame(left, bg=CARD, highlightbackground="#30363d", highlightthickness=1)
        f.grid(row=i // 2, column=i % 2, sticky="nsew", padx=4, pady=4)
        left.columnconfigure(i % 2, weight=1)
        tk.Label(f, text=title, bg=CARD, fg="#58a6ff", font=(FONT, 12, "bold"), anchor="w").pack(fill="x", padx=10, pady=(6, 2))
        cards[title] = {"frame": f}
    tk.Label(right, text="Ostatnie zdjęcie", bg=CARD, fg="#58a6ff", font=(FONT, 12, "bold"), anchor="w").pack(fill="x", padx=10, pady=(6, 2))
    canvas = tk.Canvas(right, bg=BG, highlightthickness=0, width=400, height=260)
    canvas.pack(fill="both", expand=True, padx=8, pady=4)
    photo_txt = tk.Label(right, text="—", bg=CARD, fg=DIM, font=(FONT, 10), anchor="w")
    photo_txt.pack(fill="x", padx=10, pady=(0, 6))
    foot = tk.Label(root, text="", bg=BG, fg=DIM, font=(FONT, 9), anchor="w", wraplength=1150, justify="left")
    foot.pack(fill="x", padx=12)
    ev = tk.Text(root, height=7, bg=CARD, fg=FG, relief="flat", font=(FONT, 10))
    ev.pack(fill="x", padx=12, pady=(4, 10))
    shown = {"key": None, "img": None}

    def refresh():
        try:
            s = summary(read_state())
            clock.config(text=time.strftime("%H:%M:%S"))
            status.config(text=s["status"][0], fg=COL[s["status"][1]])
            for title, items in s["rows"]:
                c = cards[title]
                for k, v in items:
                    if k not in c:
                        row = tk.Frame(c["frame"], bg=CARD)
                        row.pack(fill="x", padx=10, pady=1)
                        tk.Label(row, text=k, bg=CARD, fg=DIM, font=(FONT, 11), anchor="w").pack(side="left")
                        c[k] = tk.Label(row, text="", bg=CARD, fg=FG, font=(FONT, 12, "bold"), anchor="e")
                        c[k].pack(side="right")
                    c[k].config(text=v)
            foot.config(text=s["foot"])
            ev.config(state="normal")
            ev.delete("1.0", "end")
            ev.insert("end", "\n".join(f"{t}  {e}" for t, e in s["events"]))
            ev.config(state="disabled")
            ph = s["photo"]
            if ph:
                photo_txt.config(text=f"{os.path.basename(ph['path'])} — {ph['text']}")
                key = (ph["path"], canvas.winfo_width(), canvas.winfo_height())
                if key != shown["key"] and Image is not None and os.path.exists(ph["path"]):
                    img = Image.open(ph["path"]).convert("RGB")
                    w, h = max(canvas.winfo_width(), 50), max(canvas.winfo_height(), 50)
                    k = min(w / img.width, h / img.height)
                    shown["img"] = ImageTk.PhotoImage(img.resize((max(1, int(img.width * k)), max(1, int(img.height * k)))))
                    canvas.delete("all")
                    canvas.create_image(w // 2, h // 2, image=shown["img"])
                    shown["key"] = key
                elif Image is None:
                    canvas.delete("all")
                    canvas.create_text(10, 10, anchor="nw", fill=DIM, text="Brak Pillow — zdjęcie zapisane na karcie")
        except Exception as e:          # podgląd nie może się wywrócić
            status.config(text=f"Błąd podglądu: {e}", fg=COL["bad"])
        root.after(1000, refresh)

    refresh()
    root.mainloop()


# ── test modułu ───────────────────────────────────────────────────────────────

def test(cfg) -> None:
    logging.basicConfig(level=logging.INFO, format="%(asctime)s %(message)s")
    print("Urządzenia SPI:", ", ".join(spi_devices()) or "BRAK (SPI wyłączone?)")
    if service_running():
        sys.exit("Usługa stratosteam-reciver działa i używa modułu — zatrzymaj ją: sudo systemctl stop stratosteam-reciver")
    rx = make_receiver(cfg)
    print(f"Moduł SX127x na {rx.radio.spi.path}, szum {rx.radio.noise_dbm()} dBm. Nasłuch 30 s…")
    end = time.time() + 30
    while time.time() < end:
        rx.tick()
        r = rx.radio.receive(0.5)
        if r:
            print(f"  SF{rx.radio.sf} RSSI {r[1]} dBm SNR {r[2]:+.1f} dB: {r[0][:90]!r}")
            rx.handle(*r)
    print(f"Pakiety: {rx.st['packets']}, złe CRC: {rx.radio.crc_errors}")
    rx.radio.close()


def status() -> int:
    """Krótkie podsumowanie: usługa, moduł, odbiór. Kod wyjścia 0 = wszystko działa."""
    st = read_state()
    try:
        active = subprocess.run(["systemctl", "is-active", "stratosteam-reciver"], capture_output=True,
                                text=True, timeout=3).stdout.strip()
    except (OSError, subprocess.SubprocessError):
        active = "?"
    ok = True

    def line(good: bool | None, text: str) -> None:
        nonlocal ok
        mark = "OK " if good else "?  " if good is None else "BŁĄD"
        ok = ok and good is not False
        print(f"  [{mark:4}] {text}")

    print("StratoSTEAM — odbiornik LoRa")
    line(bool(spi_devices()), "SPI: " + (", ".join(spi_devices()) or "wyłączone — sudo raspi-config → Interface → SPI, potem restart"))
    line(active == "active", f"usługa stratosteam-reciver: {active}")
    fresh = bool(st and time.time() - st.get("alive", 0) < FRESH_S)
    line(fresh, "odbiór działa" + (f", moduł na {st.get('spi')}" if fresh else " — brak modułu albo usługa stoi (journalctl -u stratosteam-reciver)"))
    if fresh:
        age = time.time() - st["last_rx"] if st.get("last_rx") else None
        line(None if age is None else age < 60,
             "pakiety z sondy: " + (f"{st['packets']}, ostatni {ago(age)} temu, SF{st.get('home_sf')}" if age is not None
                                    else "jeszcze żadnego (sonda wyłączona albo poza zasięgiem — to nie błąd instalacji)"))
        line(st.get("free_mb", 0) > 300, f"miejsce na dane: {st.get('free_mb', 0) / 1000:.1f} GB wolnego w {st.get('dir')}")
    return 0 if ok else 1


def main() -> None:
    cmd = sys.argv[1] if len(sys.argv) > 1 else "gui" if os.environ.get("DISPLAY") or os.environ.get("WAYLAND_DISPLAY") else "tui"
    cfg = load_config()
    if cmd == "run":
        logging.basicConfig(level=logging.INFO, format="%(levelname)s %(message)s")
        while True:                     # moduł chwilowo niedostępny → próbuj dalej, nie kończ
            try:
                make_receiver(cfg).run()
            except Exception as e:
                log.error("Odbiornik: %s — ponawiam za 10 s", e)
                time.sleep(10)
    elif cmd == "tui":
        tui(cfg)
    elif cmd == "gui":
        gui(cfg)
    elif cmd == "status":
        sys.exit(status())
    elif cmd == "test":
        test(cfg)
    else:
        sys.exit(__doc__)


if __name__ == "__main__":
    main()
