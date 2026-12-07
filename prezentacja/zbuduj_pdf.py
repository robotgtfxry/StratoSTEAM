# Prezentacja StratoSTEAM dla sponsorów: 5 slajdów 16:9 → PDF + notatki prelegenta → PDF.
# Wymaga: render/sonda_*.png i render/etykiety.json (blender -b -P render/render_sondy.py -- ...),
# zdjecia-z-lotu/, raport/mapa_ladowania.png, szkic.md (sekcje „Mówimy”).
# Użycie (z katalogu prezentacja/):  python zbuduj_pdf.py
import json, os, re, textwrap, numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm
from matplotlib.backends.backend_pdf import PdfPages
from matplotlib.patches import FancyBboxPatch, Ellipse, Rectangle
from PIL import Image

D = os.path.dirname(os.path.abspath(__file__))
P = lambda *a: os.path.join(D, *a)
if os.path.exists('C:/Windows/Fonts/segoeui.ttf'):
    for f in ('segoeui.ttf', 'segoeuib.ttf', 'segoeuil.ttf', 'seguisb.ttf', 'seguibl.ttf', 'segoeuii.ttf'):
        fm.fontManager.addfont('C:/Windows/Fonts/' + f)
    plt.rcParams['font.family'] = 'Segoe UI'
else:                                                # poza Windows: Noto Sans (albo DejaVu)
    for f in ('Regular', 'Bold', 'SemiBold', 'Light', 'Italic'):
        if os.path.exists(f'/usr/share/fonts/noto/NotoSans-{f}.ttf'):
            fm.fontManager.addfont(f'/usr/share/fonts/noto/NotoSans-{f}.ttf')
    plt.rcParams['font.family'] = ['Noto Sans', 'DejaVu Sans']

BG, BLUE, TXT, DIM = '#0d1117', '#58a6ff', '#e6edf3', '#8b949e'
W, H = 13.333, 7.5


def background(fig, stars=True, seed=1):
    ax = fig.add_axes([0, 0, 1, 1]); ax.set_axis_off(); ax.set_xlim(0, W); ax.set_ylim(0, H)
    g = np.linspace(0, 1, 256)[:, None]
    top, bot = np.array([0.02, 0.025, 0.04]), np.array(matplotlib.colors.to_rgb(BG))
    ax.imshow(np.repeat((top + (bot - top) * g)[:, None, :], 2, 1), extent=[0, W, 0, H], aspect='auto', zorder=0)
    if stars:
        rng = np.random.default_rng(seed); n = 260
        ax.scatter(rng.uniform(0, W, n), rng.uniform(0, H, n), s=rng.uniform(0.2, 3, n) ** 1.6,
                   c='white', alpha=rng.uniform(0.15, 0.8, n), linewidths=0, zorder=1)
    return ax


def earth(ax, cx, cy, r, glow=BLUE):
    for w, a in ((40, .04), (24, .07), (12, .12), (5, .3), (1.6, .9)):
        ax.add_patch(Ellipse((cx, cy), 2 * r, 2 * r, fill=False, ec=glow, lw=w, alpha=a, zorder=2))
    ax.add_patch(Ellipse((cx, cy), 2 * r, 2 * r, fc='#0b2545', ec='none', zorder=2))
    ax.add_patch(Ellipse((cx, cy + r * 0.02), 2 * r * 0.995, 2 * r * 0.99, fc='#123a6b', ec='none', alpha=.55, zorder=2))


def two(ax, x, y, a, b, **kw):
    t = ax.text(x, y, a, color=TXT, **kw)
    r = ax.figure.canvas.get_renderer()
    x1 = ax.transData.inverted().transform((t.get_window_extent(r).x1, 0))[0]
    ax.text(x1, y, b, color=BLUE, **kw)
    return x1


def brand(ax):
    two(ax, 0.45, H - 0.55, 'Strato', 'STEAM', fontsize=13, fontweight='bold', va='center', zorder=6)


def placeholder(ax, x, y, w, h, title, fc='#161b22'):
    ax.add_patch(FancyBboxPatch((x, y), w, h, boxstyle='round,pad=0,rounding_size=0.12',
                                fc=fc, ec=DIM, lw=1.2, ls=(0, (5, 4)), zorder=3))
    ax.text(x + w / 2, y + h / 2, title, color=DIM, fontsize=13, ha='center', va='center', zorder=4)


def cropped(path):
    """Obraz RGBA przycięty do nieprzezroczystej części + ramka przycięcia (do przeliczenia etykiet)."""
    im = Image.open(path).convert('RGBA'); box = im.getchannel('A').point(lambda a: 255 if a > 8 else 0).getbbox()
    return im.crop(box), box, im.size


def place(ax, im, cx=None, cy=None, h=None, x0=None, y0=None, z=4):
    w = h * im.width / im.height
    x0 = cx - w / 2 if x0 is None else x0; y0 = cy - h / 2 if y0 is None else y0
    ax.imshow(np.asarray(im), extent=[x0, x0 + w, y0, y0 + h], aspect='auto', zorder=z, interpolation='lanczos')
    return x0, y0, w, h


def photo_bg(ax, name, dark=0.45):
    im = np.asarray(Image.open(P('zdjecia-z-lotu', name)).convert('RGB')) / 255
    ax.imshow(im, extent=[0, W, 0, H], aspect='auto', zorder=1, interpolation='lanczos')
    ax.add_patch(Rectangle((0, 0), W, H, fc='black', alpha=dark, zorder=2))


def fade(ax, y0, y1, a0, a1):
    a = np.linspace(a0, a1, 100)
    ax.imshow(np.repeat(np.c_[0 * a, 0 * a, 0 * a, a][:, None, :], 2, 1)[::-1], extent=[0, W, y0, y1], aspect='auto', zorder=3)


def new():
    return plt.figure(figsize=(W, H), dpi=150)


zlozona, _, _ = cropped(P('render', 'sonda_zlozona.png'))
rozs, rbox, rsize = cropped(P('render', 'sonda_rozsunieta.png'))
etykiety = json.load(open(P('render', 'etykiety.json'), encoding='utf-8'))
pages = []

# ── 1. Tytuł ─────────────────────────────────────────────────────────────────
fig = new(); ax = background(fig)
earth(ax, W * 0.62, -15.2, 17.6)
place(ax, zlozona, cx=W * 0.75, cy=4.45, h=3.9)
two(ax, 0.9, 4.25, 'Strato', 'STEAM', fontsize=64, fontweight='bold', va='center', zorder=5)
ax.text(0.95, 3.25, 'sonda stratosferyczna — od projektu do lotu', color=DIM, fontsize=17, va='center', zorder=5)
pages.append(fig)

# ── 2. Sonda rozsunięta w osi Z ──────────────────────────────────────────────
fig = new(); ax = background(fig, seed=2); brand(ax)
ax.text(0.45, H - 1.35, 'Co jest w środku', color=TXT, fontsize=30, fontweight='bold', va='center', zorder=5)
ax.text(0.47, H - 1.95, 'każdą część zaprojektowaliśmy sami', color=DIM, fontsize=14, va='center', zorder=5)
x0, y0, w, h = place(ax, rozs, cx=W * 0.47, cy=H / 2 - 0.15, h=H - 1.0)
lab = []
for e in etykiety:                                   # współrzędne z Blendera → przycięty obraz → slajd
    px = (e['x'] * rsize[0] - rbox[0]) / (rbox[2] - rbox[0]); py = (e['y'] * rsize[1] - rbox[1]) / (rbox[3] - rbox[1])
    lab.append([x0 + px * w + 0.12, y0 + (1 - py) * h, e['podpis']])
lab.sort(key=lambda t: -t[1]); ly = []
for i, t in enumerate(lab):
    ly.append(t[1] if i == 0 else min(t[1], ly[-1] - 0.5))
lx = x0 + w + 1.0
for (px, py, label), y in zip(lab, ly):
    ax.plot([px, lx - 0.45, lx - 0.1], [py, y, y], color=DIM, lw=1.0, alpha=.9, zorder=5)
    ax.scatter([px], [py], s=16, color=BLUE, zorder=6)
    ax.text(lx, y, label, color=TXT, fontsize=19, fontweight='semibold', va='center', zorder=6)
ax.text(W - 0.45, 0.4, 'model: Fusion 360 · render: Blender', color=DIM, fontsize=9, ha='right', zorder=5)
pages.append(fig)

# ── 3. Misja ─────────────────────────────────────────────────────────────────
fig = new(); ax = background(fig, stars=False)
photo_bg(ax, 'lot_20261206_131538.png', 0.35)
fade(ax, H - 3.2, H, 0.0, 0.8)
brand(ax)
r = fig.canvas.get_renderer()
for k, (num, unit, lb) in enumerate((('~26', 'km', 'pęknięcie balonu'), ('5,7', 'm/s', 'wznoszenie'),
                                      ('1 h 50', 'min', 'lotu'))):
    x = 0.9 + 4.0 * k
    t = ax.text(x, 5.25, num, color=TXT, fontsize=62, fontweight='bold', va='baseline', zorder=5)
    x1 = ax.transData.inverted().transform((t.get_window_extent(r).x1, 0))[0]
    ax.text(x1 + 0.1, 5.25, unit, color=BLUE, fontsize=28, fontweight='semibold', va='baseline', zorder=5)
    ax.text(x + 0.05, 4.75, lb, color=TXT, fontsize=15, va='center', zorder=5, alpha=.85)
ch = Image.open(P('zdjecia-z-lotu', 'wykres_wysokosc.png')).convert('RGBA')
place(ax, ch, x0=W - 6.15, y0=0.35, h=6.15 * ch.height / ch.width, z=5)
ax.text(0.9, 0.55, 'Zdjęcie przysłane radiem z 450 m: pole startowe, nasze auto i plandeka.', color=TXT, fontsize=11,
        zorder=5, alpha=.9, bbox=dict(fc='black', alpha=.45, ec='none', pad=4))
pages.append(fig)

# ── 4. Ktoś oszukał nasz GPS ─────────────────────────────────────────────────
fig = new(); ax = background(fig, stars=False)
photo_bg(ax, 'lot_20261206_131630.png', 0.72)
mp = Image.open(P('raport', 'mapa_ladowania.png')).convert('RGB')
mh = H - 1.35; mw = mh * mp.width / mp.height
ax.imshow(np.asarray(mp), extent=[W - 0.45 - mw, W - 0.45, 0.45, 0.45 + mh], aspect='auto', zorder=5)
ax.text(0.9, 4.6, 'Ktoś oszukał', color='white', fontsize=50, fontweight='bold', va='center', zorder=5)
ax.text(0.9, 3.65, 'nasz GPS.', color=BLUE, fontsize=50, fontweight='bold', va='center', zorder=5)
ax.text(0.95, 2.6, 'Fałszywy sygnał na 8,6 km. Nadajnik działał do końca.', color=TXT, fontsize=15, va='center',
        zorder=5, alpha=.9)
ax.text(0.95, 0.6, 'mapa: raport techniczny GNSS, 6.12.2026 (czas UTC)', color=DIM, fontsize=9, zorder=5)
brand(ax); pages.append(fig)

# ── 5. Podziękowania (szczególne) ────────────────────────────────────────────
RED = '#f85149'
fig = new(); ax = background(fig, seed=5); brand(ax)
earth(ax, W * 0.5, -21.5, 23)
place(ax, zlozona, cx=W * 0.8, cy=4.7, h=3.0)
ax.text(0.9, 5.75, 'Podziękowania', color=TXT, fontsize=54, fontweight='bold', va='center', zorder=5)
ax.text(0.9, 4.85, 'dla szkoły.', color=BLUE, fontsize=54, fontweight='bold', va='center', zorder=5)
for k, (kto, za) in enumerate((('Szkoła', 'za 0 zł, 0 godzin i 0 pomocy'),
                               ('p. Sobczak', 'za to, że niczego nie ułatwiał(a). Ani trochę.'))):
    y = 3.75 - k * 0.62
    ax.text(0.95, y, kto, color=TXT, fontsize=19, fontweight='bold', va='center', zorder=5)
    ax.text(3.05, y, za, color=DIM, fontsize=19, va='center', zorder=5)
ax.text(0.95, 1.95, 'Sondę i tak wysłaliśmy na 26 km.', color=TXT, fontsize=22, fontweight='semibold',
        va='center', zorder=5)
ax.text(W * 0.79, 1.95, '100% BEZ POMOCY\nSZKOŁY', color=RED, fontsize=21, fontweight='bold', ha='center',
        va='center', rotation=12, linespacing=1.1, alpha=.92, zorder=7,
        bbox=dict(boxstyle='round,pad=0.45', fc='none', ec=RED, lw=3.5, alpha=.92))
ax.text(0.97, 0.75, '* wszelkie podobieństwo do wsparcia jest całkowicie przypadkowe', color=DIM,
        fontsize=10, style='italic', va='center', zorder=5)
pages.append(fig)

os.makedirs(P('wynik'), exist_ok=True)
with PdfPages(P('wynik', 'StratoSTEAM_prezentacja.pdf')) as pdf:
    for i, f in enumerate(pages, 1):
        pdf.savefig(f, dpi=150)
        f.savefig(P('wynik', f'slajd{i}.png'), dpi=60)

# ── notatki prelegenta: miniatura slajdu + „Mówimy” ze szkic.md ──────────────
md = open(P('szkic.md'), encoding='utf-8').read()
sekcje = re.split(r'^## Slajd (\d) — ', md, flags=re.M)[1:]
notes = {}
for n, body in zip(sekcje[::2], sekcje[1::2]):
    tytul = body.splitlines()[0]
    m = re.search(r'\*\*Mówimy[^*]*\*\*\s*(.*?)(?=\n---|\Z)', body, flags=re.S)
    txt = re.sub(r'\*\*|`', '', m.group(1).strip()) if m else ''
    notes[int(n)] = (tytul, txt)
with PdfPages(P('wynik', 'StratoSTEAM_notatki.pdf')) as pdf:
    for i in range(1, 6):
        f = plt.figure(figsize=(8.27, 11.69), dpi=100)
        a = f.add_axes([0.08, 0.6, 0.84, 0.84 * 8.27 / 11.69 * 9 / 16]); a.set_axis_off()
        a.imshow(Image.open(P('wynik', f'slajd{i}.png')))
        tytul, txt = notes.get(i, ('', ''))
        f.text(0.08, 0.95, f'Slajd {i} — {tytul}', fontsize=15, fontweight='bold')
        lines = []
        for par in txt.split('\n'):
            lines += textwrap.wrap(par.strip(), 92) or ['']
        f.text(0.08, 0.56, '\n'.join(lines), fontsize=10.5, va='top', linespacing=1.45)
        pdf.savefig(f); plt.close(f)
print('gotowe:', P('wynik'))
