# Wykres wysokości z prawdziwego lotu 2026-12-06 (pakiety odebrane przez stację i zapisane na serwerze).
# Użycie: python wykres_lotu.py <tel.json> <wyjście.png>
import json, sys, numpy as np, matplotlib
matplotlib.use('Agg')
import matplotlib.pyplot as plt
from matplotlib import font_manager as fm

for f in ('segoeui.ttf', 'segoeuib.ttf', 'seguisb.ttf'):
    fm.fontManager.addfont('C:/Windows/Fonts/' + f)
plt.rcParams['font.family'] = 'Segoe UI'
SURF, LINE, TXT, DIM, GRID = '#0d1117', '#58a6ff', '#e6edf3', '#8b949e', '#30363d'

t = json.load(open(sys.argv[1]))
t = sorted((r for r in t if '2026-12-06T12:14:10' <= r['received_at'] <= '2026-12-06T12:40'), key=lambda r: r['id'])
T0 = 1796559250.0                                   # start (ts sondy, ~13:14:10)
m = np.array([(r['ts'] - T0) / 60 for r in t]); h = np.array([r['ms_alt'] / 1000 for r in t])

fig, ax = plt.subplots(figsize=(6.4, 3.4), dpi=200)
fig.patch.set_facecolor(SURF); ax.set_facecolor(SURF)
gap = np.r_[False, np.diff(m) > 0.5]                 # dziura > 30 s = brak pakietów
seg = np.split(np.arange(len(m)), np.where(gap)[0])
for i, s in enumerate(seg):
    ax.plot(m[s], h[s], color=LINE, lw=2, solid_capstyle='round', zorder=3)
    if i:
        a, b = seg[i - 1][-1], s[0]
        ax.plot([m[a], m[b]], [h[a], h[b]], color=LINE, lw=1.4, ls=(0, (1.5, 3)), alpha=.7, zorder=2)
def note(x, y, s, dx, dy, ha='left'):
    ax.annotate(s, (x, y), (x + dx, y + dy), color=TXT, fontsize=9, ha=ha, va='center',
                arrowprops=dict(arrowstyle='-', color=DIM, lw=0.8))


# dalszy lot wg raportu (HF8HAY): utrata GPS 12:38:49 na 8,6 km, pęknięcie ~13:31 na 26,5 km, lądowanie ~14:03 UTC
t_fix, t_burst = (12*3600+38*60+49 - (12*3600+14*60+10)) / 60, (13*3600+31*60 - (12*3600+14*60+10)) / 60
up_m = np.linspace(m[-1], t_burst, 50); up_h = h[-1] + (26.5 - h[-1]) * (up_m - m[-1]) / (t_burst - m[-1])
dh = np.linspace(26.5, 0, 200)                       # opadanie: v = 6,9 m/s * exp(h / 14,4 km)
dt = np.r_[0, np.cumsum(np.diff(-dh) * 1000 / (6.9 * np.exp(dh[1:] / 14.4)))] / 60
ax.plot(up_m, up_h, color=LINE, lw=1.6, ls=(0, (4, 3)), alpha=.85, zorder=2)
ax.plot(t_burst + dt, dh, color=LINE, lw=1.6, ls=(0, (4, 3)), alpha=.85, zorder=2)
hf = h[-1] + (26.5 - h[-1]) * (t_fix - m[-1]) / (t_burst - m[-1])
ax.scatter([t_fix], [8.6], s=60, color='#f85149', edgecolor=SURF, linewidth=2, zorder=5)
note(t_fix, 8.6, 'utrata GPS: 8,6 km' + chr(10) + '(fałszywy sygnał)', 6, -1.5)
ax.scatter([t_burst], [26.5], s=110, marker='*', color=TXT, edgecolor=SURF, linewidth=1, zorder=5)
note(t_burst, 26.5, 'pęknięcie balonu ~26 km', -4, -0.9, ha='right')
note(t_burst + dt[-1], 0, 'lądowanie' + chr(10) + '~15:03', 3, 4, ha='left')
k = np.argmin(abs(h - 0.456)); note(m[k], h[k], 'zdjęcie z 450 m', 7, 1.6)
ax.text(2, 22.5, '— pomiar: nasze radio     - - -  tracker HAY + model z raportu', color=DIM, fontsize=8)
ax.set_xlabel('minuty od startu (13:14)', color=DIM, fontsize=9)
ax.set_ylabel('wysokość [km]', color=DIM, fontsize=9)
ax.tick_params(colors=DIM, labelsize=8, length=0)
ax.grid(axis='y', color=GRID, lw=0.6); ax.set_axisbelow(True)
for s in ax.spines.values(): s.set_visible(False)
ax.set_title('Lot 6.12.2026 — wysokość sondy', color=TXT, fontsize=11, loc='left', fontweight='semibold')
fig.tight_layout(); fig.savefig(sys.argv[2], transparent=True)
print(len(t), 'pakietów, ostatni', h[-1], 'km po', round(m[-1], 1), 'min')
