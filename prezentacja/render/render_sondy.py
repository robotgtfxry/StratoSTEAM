# Render sondy StratoSTEAM z modelu Fusion (OBJ) w Blenderze: ujęcie złożone i rozsunięte w osi Z.
# Uruchomienie:
#   blender -b -P prezentacja/render/render_sondy.py -- <model.obj> <katalog_wyjściowy> [próbki]
# Wynik: sonda_zlozona.png, sonda_rozsunieta.png (przezroczyste tło) i etykiety.json
# (położenie części na obrazie rozsuniętym — do podpisów na slajdzie).
import bpy, json, math, os, sys
from mathutils import Matrix, Vector
from bpy_extras.object_utils import world_to_camera_view

argv = sys.argv[sys.argv.index('--') + 1:]
OBJ, OUT = os.path.abspath(argv[0]), os.path.abspath(argv[1])
SAMPLES = int(argv[2]) if len(argv) > 2 else 96
os.makedirs(OUT, exist_ok=True)

CAM_PARTS = ['Bryła5', 'Bryła4', 'Bryła1 (4)', 'Bryła2', 'Bryła3:1']
# (części, materiał, przesunięcie Z w rozsunięciu [jedn. modelu = cm], podpis)
GROUPS = [
    (['Bryła1:1'], 'koszyk', 44, 'komora spadochronu'),
    (['Bryła3'], 'kopula', 30, 'kopuła'),
    (['akumulator'], 'bateria', 20, 'zasilanie'),
    (['Bryła1:2'], 'styro', 8, 'izolacja'),
    (['Bryła1'], 'kopula', 0, 'obudowa'),
    (CAM_PARTS, 'pcb', -8, 'kamera'),
    (['Bryła1 (5)', 'Bryła1 (3)'], 'pleksi', -15, 'okno'),
    (['Bryła1 (2)'], 'stojak', -31, 'stojak'),
]
SKIP = {'Bryła1 (1)'}                          # górny styrodur — nie leci
HIDDEN_ASSEMBLED = {'Bryła1:2', 'akumulator', 'Bryła1 (2)', *CAM_PARTS}
SUBMAT = {'Bryła4': 'czarny', 'Bryła1 (4)': 'czarny', 'Bryła1 (3)': 'metal'}

# ── scena ────────────────────────────────────────────────────────────────────
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = bpy.context.scene
bpy.ops.wm.obj_import(filepath=OBJ, use_split_groups=True, use_split_objects=True,
                      forward_axis='Y', up_axis='Z')
objs = {}
for o in list(sc.objects):
    if o.type != 'MESH':
        continue
    name = o.name.split('.')[0] if o.name not in {g for gr in GROUPS for g in gr[0]} else o.name
    if name in SKIP:
        bpy.data.objects.remove(o, do_unlink=True)
        continue
    objs.setdefault(name, []).append(o)
print('części:', sorted(objs))


def mat(name, rgb, rough=0.5, metal=0.0, coat=0.0, transm=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = m.node_tree.nodes['Principled BSDF']
    b.inputs['Base Color'].default_value = (*rgb, 1)
    b.inputs['Roughness'].default_value = rough
    b.inputs['Metallic'].default_value = metal
    for k, v in (('Coat Weight', coat), ('Transmission Weight', transm), ('Alpha', alpha)):
        if k in b.inputs:
            b.inputs[k].default_value = v
    if 'IOR' in b.inputs:
        b.inputs['IOR'].default_value = 1.49
    return m


def srgb(h):
    c = [int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c)


MATS = {
    'kopula': mat('kopula', srgb('#eef2f6'), 0.32, coat=0.4),
    'styro': mat('styro', srgb('#f29bbf'), 0.85),
    'koszyk': mat('koszyk', srgb('#f0883e'), 0.45),
    'bateria': mat('bateria', srgb('#3fb950'), 0.35),
    'pcb': mat('pcb', srgb('#1a7f37'), 0.4),
    'czarny': mat('czarny', srgb('#161b22'), 0.3),
    'pleksi': mat('pleksi', srgb('#dff1ff'), 0.04, transm=1.0),
    'metal': mat('metal', srgb('#aab4be'), 0.3, metal=1.0),
    'stojak': mat('stojak', srgb('#4b535d'), 0.55),
}
base_loc = {}
for parts, mname, dz, _ in GROUPS:
    for p in parts:
        for o in objs.get(p, []):
            o.data.materials.clear()
            o.data.materials.append(MATS[SUBMAT.get(p, mname)])
            base_loc[o.name] = o.location.copy()
            bpy.context.view_layer.objects.active = o
            o.select_set(True)
for fn in ('shade_smooth_by_angle', 'shade_auto_smooth'):
    try:
        getattr(bpy.ops.object, fn)()
        break
    except Exception as e:
        print('wygładzanie', fn, e)
bpy.ops.object.select_all(action='DESELECT')

# ── elektronika, której nie ma w modelu z Fusiona (uproszczone bryły, wymiary w cm) ─
# Płytka z elektroniką i Raspberry Pi 5 leżą obok siebie, nad akumulatorem, pod górną kopułą.
MATS.update({
    'pcb_rpi': mat('pcb_rpi', srgb('#2d8a4e'), 0.45),
    'plytka': mat('plytka', srgb('#1f4e79'), 0.5),
    'srebro': mat('srebro', srgb('#c9d1d9'), 0.25, metal=1.0),
    'chip': mat('chip', srgb('#21262d'), 0.35),
    'zloto': mat('zloto', srgb('#d4a72c'), 0.3, metal=1.0),
    'patch': mat('patch', srgb('#c9a27e'), 0.6),
})


def box(group, sx, sy, sz, x, y, z, m):
    """Prostopadłościan sx×sy×sz [cm], (x, y) — środek, z — spód; dopisany do grupy części."""
    bpy.ops.mesh.primitive_cube_add(size=1, location=(x, y, z + sz / 2))
    o = bpy.context.active_object; o.scale = (sx, sy, sz); o.name = f'{group}_{len(objs.get(group, []))}'
    bpy.ops.object.transform_apply(scale=True)
    bev = o.modifiers.new('faza', 'BEVEL'); bev.width = min(sx, sy, sz) * 0.08; bev.segments = 2
    o.data.materials.append(MATS[m])
    objs.setdefault(group, []).append(o); base_loc[o.name] = o.location.copy()
    return o


EZ = 0.5                                                    # spód płytek w złożonej sondzie
ex, rx = -6.0, 6.0                                          # środki płytek (oś X)
# płytka z elektroniką ~10×7 cm: ESP32-S3, moduł LoRa, GPS z anteną ceramiczną, czujniki
box('elektronika', 10.0, 7.0, 0.16, ex, 0, EZ, 'plytka')
box('elektronika', 5.2, 2.8, 0.9, ex - 1.6, -1.6, EZ + 0.16, 'chip')
box('elektronika', 1.7, 1.6, 0.3, ex + 2.6, -1.8, EZ + 0.16, 'srebro')
box('elektronika', 2.5, 2.5, 0.5, ex + 2.4, 1.6, EZ + 0.16, 'chip')
box('elektronika', 1.8, 1.8, 0.45, ex + 2.4, 1.6, EZ + 0.66, 'patch')
box('elektronika', 1.5, 1.2, 0.3, ex - 2.6, 1.9, EZ + 0.16, 'chip')
box('elektronika', 1.5, 1.2, 0.3, ex - 0.6, 1.9, EZ + 0.16, 'chip')
# Raspberry Pi 5: 8,5×5,6 cm
box('rpi5', 8.5, 5.6, 0.14, rx, 0, EZ, 'pcb_rpi')
box('rpi5', 1.75, 1.3, 1.6, rx + 3.4, -1.75, EZ + 0.14, 'srebro')     # USB
box('rpi5', 1.75, 1.3, 1.6, rx + 3.4, 0.15, EZ + 0.14, 'srebro')      # USB
box('rpi5', 2.1, 1.6, 1.35, rx + 3.2, 1.9, EZ + 0.14, 'srebro')       # Ethernet
box('rpi5', 1.7, 1.7, 0.2, rx - 1.2, -0.5, EZ + 0.14, 'srebro')       # procesor
box('rpi5', 1.0, 1.0, 0.15, rx + 1.0, -0.3, EZ + 0.14, 'chip')        # RP1
box('rpi5', 1.2, 1.0, 0.15, rx - 1.2, 1.3, EZ + 0.14, 'chip')         # RAM
box('rpi5', 5.1, 0.5, 0.85, rx - 1.1, 2.45, EZ + 0.14, 'chip')        # GPIO
box('rpi5', 4.8, 0.06, 0.06, rx - 1.1, 2.45, EZ + 0.99, 'zloto')      # piny GPIO
bpy.ops.object.select_all(action='DESELECT')
GROUPS.insert(2, (['elektronika'], None, 23, 'elektronika'))
GROUPS.insert(3, (['rpi5'], None, 23, 'Raspberry Pi 5'))
HIDDEN_ASSEMBLED |= {'elektronika', 'rpi5'}
# w rozsunięciu płytki są lekko pochylone do kamery, żeby było widać, co na nich jest
TILT = {'elektronika': Vector((ex, 0, EZ)), 'rpi5': Vector((rx, 0, EZ))}
TILT_DEG = 20
AZIM = -32                                                  # azymut kamery (aim)
# obrót wokół osi Z do kamery + odsunięcie w głąb, żeby linie podpisów się nie krzyżowały
SHIFT = {'elektronika': Vector((0, 5.0, 0)), 'rpi5': Vector((0, -4.0, 0))}
TOP_ANCHOR = {'elektronika'}                    # podpis przy górnej krawędzi, nie w środku

# ── antena ćwierćfalowa 433 MHz (λ/4 ≈ 17,3 cm, u nas skrócona do ~7 cm) do odbioru LoRa ─────────────────
# Wystaje z dna kuli obok okna, w dół i odchylona o 40° od pionu (w prawo w kadrze kamery).
def rod(group, p0, d, length, r, m):
    """Walec o promieniu r od punktu p0 wzdłuż kierunku d."""
    bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=r, depth=length, location=p0 + d * (length / 2))
    o = bpy.context.active_object; o.name = f'{group}_{len(objs.get(group, []))}'
    o.rotation_euler = d.to_track_quat('Z', 'Y').to_euler()
    bpy.ops.object.transform_apply(rotation=True)
    bpy.ops.object.shade_smooth()
    o.data.materials.append(MATS[m])
    objs.setdefault(group, []).append(o); base_loc[o.name] = o.location.copy()
    return o


ANT_LEN, ANT_DEG = 7.0, 40
MATS['drut'] = mat('drut', srgb('#d8dee4'), 0.35)                       # jasny drut — widoczny na czarnym tle
a = math.radians(AZIM); side = Vector((math.cos(a), math.sin(a), 0))     # „w prawo” w kadrze
ant_base = side * 9.5 + Vector((0, 0, -13.0))                            # płaskie dno obudowy, obok okna
ant_dir = (side * math.sin(math.radians(ANT_DEG)) + Vector((0, 0, -math.cos(math.radians(ANT_DEG))))).normalized()
rod('antena', ant_base + Vector((0, 0, 0.3)), Vector((0, 0, -1)), 1.3, 0.45, 'zloto')      # gniazdo SMA
rod('antena', ant_base + Vector((0, 0, -1.0)), ant_dir, ANT_LEN, 0.22, 'drut')          # promiennik
bpy.ops.mesh.primitive_uv_sphere_add(radius=0.32, location=ant_base + Vector((0, 0, -1.0)) + ant_dir * ANT_LEN)
o = bpy.context.active_object; o.name = 'antena_kulka'; o.data.materials.append(MATS['drut'])
bpy.ops.object.shade_smooth(); objs['antena'].append(o); base_loc[o.name] = o.location.copy()
bpy.ops.object.select_all(action='DESELECT')
GROUPS.insert(7, (['antena'], None, 0, 'antena 433 MHz'))
TIP_ANCHOR = {'antena'}

# ── światło i świat ──────────────────────────────────────────────────────────
w = bpy.data.worlds.new('swiat'); sc.world = w; w.use_nodes = True
w.node_tree.nodes['Background'].inputs['Color'].default_value = (0.012, 0.016, 0.03, 1)
w.node_tree.nodes['Background'].inputs['Strength'].default_value = 1.0


def sun(name, rot, strength, rgb=(1, 1, 1), angle=8):
    d = bpy.data.lights.new(name, 'SUN'); d.energy = strength; d.color = rgb; d.angle = math.radians(angle)
    o = bpy.data.objects.new(name, d); sc.collection.objects.link(o)
    o.rotation_euler = [math.radians(a) for a in rot]


sun('klucz', (50, 0, -35), 3.2, (1.0, 0.97, 0.92), 12)
sun('wypelnienie', (65, 0, 140), 0.9, (0.55, 0.7, 1.0), 30)
sun('kontra', (-60, 0, 20), 2.4, (0.55, 0.75, 1.0), 4)

sc.render.engine = 'CYCLES'
sc.cycles.samples = SAMPLES
sc.cycles.use_denoising = True
sc.render.film_transparent = True
sc.view_settings.view_transform = 'AgX'
sc.view_settings.look = 'AgX - Medium High Contrast' if 'AgX - Medium High Contrast' in \
    [i.identifier for i in sc.view_settings.bl_rna.properties['look'].enum_items] else 'None'
try:
    prefs = bpy.context.preferences.addons['cycles'].preferences
    for t in ('OPTIX', 'CUDA', 'HIP', 'ONEAPI', 'METAL'):
        try:
            prefs.compute_device_type = t; prefs.get_devices()
            if any(d.type == t for d in prefs.devices):
                for d in prefs.devices: d.use = True
                sc.cycles.device = 'GPU'; print('GPU:', t); break
        except Exception:
            pass
except Exception as e:
    print('GPU niedostępne:', e)

cam_data = bpy.data.cameras.new('kamera'); cam_data.lens = 100
cam = bpy.data.objects.new('kamera', cam_data); sc.collection.objects.link(cam); sc.camera = cam


def layout(exploded):
    for parts, _, dz, _ in GROUPS:
        for p in parts:
            for o in objs.get(p, []):
                o.rotation_euler = (0, 0, 0)
                o.location = base_loc[o.name] + Vector((0, 0, dz if exploded else 0))
                if exploded and p in TILT:
                    piv = TILT[p]
                    o.matrix_world = (Matrix.Translation(Vector((0, 0, dz))) @ Matrix.Rotation(math.radians(AZIM), 4, 'Z')
                                      @ Matrix.Translation(piv + SHIFT[p]) @ Matrix.Rotation(math.radians(TILT_DEG), 4, 'X')
                                      @ Matrix.Translation(base_loc[o.name] - piv))
                o.hide_render = (not exploded) and p in HIDDEN_ASSEMBLED


def bbox(names=None):
    pts = []
    for p, lst in objs.items():
        if names is not None and p not in names:
            continue
        for o in lst:
            if o.hide_render:
                continue
            pts += [o.matrix_world @ Vector(c) for c in o.bound_box]
    lo = Vector([min(v[i] for v in pts) for i in range(3)]); hi = Vector([max(v[i] for v in pts) for i in range(3)])
    return lo, hi


def aim(elev, azim, pad, res):
    bpy.context.view_layer.update()
    lo, hi = bbox(); c = (lo + hi) / 2; size = (hi - lo)
    sc.render.resolution_x, sc.render.resolution_y = res
    asp = res[0] / res[1]
    fov = 2 * math.atan(cam_data.sensor_width / 2 / cam_data.lens)       # poziomy (sensor fit auto)
    if asp < 1:
        fov_v, fov_h = fov, 2 * math.atan(math.tan(fov / 2) * asp)
    else:
        fov_h, fov_v = fov, 2 * math.atan(math.tan(fov / 2) / asp)
    r_h = math.hypot(size.x, size.y) / 2; r_v = size.z / 2 * math.cos(math.radians(elev)) + r_h * math.sin(math.radians(elev))
    dist = max(r_h / math.tan(fov_h / 2), r_v / math.tan(fov_v / 2)) * pad + r_h
    e, a = math.radians(elev), math.radians(azim)
    cam.location = c + Vector((math.cos(e) * math.sin(a), -math.cos(e) * math.cos(a), math.sin(e))) * dist
    cam.rotation_euler = (c - cam.location).to_track_quat('-Z', 'Y').to_euler()
    bpy.context.view_layer.update()


# ── 1. złożona ───────────────────────────────────────────────────────────────
layout(False); aim(12, AZIM, 1.08, (1600, 1600))
sc.render.filepath = os.path.join(OUT, 'sonda_zlozona.png'); bpy.ops.render.render(write_still=True)

# ── 2. rozsunięta ────────────────────────────────────────────────────────────
layout(True); aim(14, AZIM, 1.04, (1100, 2200))
sc.render.filepath = os.path.join(OUT, 'sonda_rozsunieta.png'); bpy.ops.render.render(write_still=True)
labels = []
for parts, _, dz, label in GROUPS:
    pts = []
    for p in parts:
        for o in objs.get(p, []):
            pts += [world_to_camera_view(sc, cam, o.matrix_world @ v.co) for v in list(o.data.vertices)[::max(1, len(o.data.vertices) // 300)]]
    xr = max(p.x for p in pts)
    if set(parts) & TIP_ANCHOR:          # koniec anteny — najbardziej wysunięty w prawo punkt
        y = 1 - max(pts, key=lambda p: p.x).y
    elif set(parts) & TOP_ANCHOR:          # górny prawy róg — linia idzie nad sąsiednią płytką
        right = [p for p in pts if p.x > xr - 0.02]
        y = 1 - max(p.y for p in right)
    else:
        y = 1 - sum(p.y for p in pts) / len(pts)
    labels.append({'podpis': label, 'x': xr, 'y': y})
json.dump(labels, open(os.path.join(OUT, 'etykiety.json'), 'w', encoding='utf-8'), ensure_ascii=False, indent=1)
print('gotowe:', OUT)
