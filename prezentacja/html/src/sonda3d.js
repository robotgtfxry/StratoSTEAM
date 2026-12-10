// Slajd 2: sonda 3D (model z Fusiona, js/model.js) rozsuwana w osi Z, z podpisami.
// Układ części, materiały i przesunięcia Z jak w render/render_sondy.py (Blender: Z w górę → three.js: Y w górę).
// Budowanie (z katalogu z node_modules/three i esbuild):
//   npx esbuild src/sonda3d.js --bundle --minify --format=iife --outfile=js/sonda3d.js
import * as THREE from 'three';
import { toCreasedNormals } from 'three/examples/jsm/utils/BufferGeometryUtils.js';
import { RoomEnvironment } from 'three/examples/jsm/environments/RoomEnvironment.js';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';

const CAM_PARTS = ['Bryła5', 'Bryła4', 'Bryła1 (4)', 'Bryła2', 'Bryła3:1'];
const GROUPS = [      // części, materiał, przesunięcie Z [cm] w rozsunięciu, podpis
  { parts: ['Bryła1:1'], mat: 'koszyk', dz: 44, label: 'komora spadochronu' },
  { parts: ['Bryła3'], mat: 'kopula', dz: 30, label: 'kopuła' },
  { parts: ['elektronika'], dz: 23, label: 'elektronika', top: true },
  { parts: ['rpi5'], dz: 23, label: 'Raspberry Pi 5' },
  { parts: ['akumulator'], mat: 'bateria', dz: 20, label: 'zasilanie' },
  { parts: ['Bryła1:2'], mat: 'styro', dz: 8, label: 'izolacja' },
  { parts: ['Bryła1'], mat: 'kopula', dz: 0, label: 'obudowa' },
  { parts: ['antena'], dz: 0, label: 'antena 433 MHz', tip: true },
  { parts: CAM_PARTS, mat: 'pcb', dz: -8, label: 'kamera' },
  { parts: ['Bryła1 (5)', 'Bryła1 (3)'], mat: 'pleksi', dz: -15, label: 'okno' },
  { parts: ['Bryła1 (2)'], mat: 'stojak', dz: -31, label: 'stojak', fadeIn: true },
];
const SUBMAT = { 'Bryła4': 'czarny', 'Bryła1 (4)': 'czarny', 'Bryła1 (3)': 'metal' };
const AZIM = -32, TILT = 20, D2R = Math.PI / 180;

const M = (color, roughness, o = {}) => new THREE.MeshPhysicalMaterial({ color, roughness, ...o });
const MATS = {
  kopula: M('#eef2f6', 0.32, { clearcoat: 0.4, clearcoatRoughness: 0.2 }),
  styro: M('#f29bbf', 0.85),
  koszyk: M('#f0883e', 0.45),
  bateria: M('#3fb950', 0.35),
  pcb: M('#1a7f37', 0.4),
  czarny: M('#161b22', 0.3),
  pleksi: M('#dff1ff', 0.05, { transparent: true, opacity: 0.35, depthWrite: false, clearcoat: 1 }),
  metal: M('#aab4be', 0.3, { metalness: 1 }),
  stojak: M('#4b535d', 0.55, { transparent: true }),
  pcb_rpi: M('#2d8a4e', 0.45),
  plytka: M('#1f4e79', 0.5),
  srebro: M('#c9d1d9', 0.25, { metalness: 1 }),
  chip: M('#21262d', 0.35),
  zloto: M('#d4a72c', 0.3, { metalness: 1 }),
  patch: M('#c9a27e', 0.6),
  drut: M('#d8dee4', 0.35),
};

function b64(s, T) {
  const bin = atob(s), u = new Uint8Array(bin.length);
  for (let i = 0; i < bin.length; i++) u[i] = bin.charCodeAt(i);
  return new T(u.buffer);
}

// Prostopadłościan jak box() w render_sondy.py: wymiary sx×sy×sz [cm], (x, y) środek, z spód — współrzędne Blendera.
function box(list, sx, sy, sz, x, y, z, m) {
  const g = new RoundedBoxGeometry(sx, sz, sy, 2, Math.min(sx, sy, sz) * 0.08);
  g.translate(x, z + sz / 2, -y);
  list.push(new THREE.Mesh(g, MATS[m]));
}

export function create(canvas, svg, region) {
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: true, alpha: true });
  renderer.setClearColor(0x000000, 0);
  renderer.toneMapping = THREE.AgXToneMapping;
  renderer.toneMappingExposure = 1.25;
  const scene = new THREE.Scene();
  const pmrem = new THREE.PMREMGenerator(renderer);
  scene.environment = pmrem.fromScene(new RoomEnvironment(), 0.04).texture;
  scene.environmentIntensity = 0.35;
  const light = (c, i, p) => { const l = new THREE.DirectionalLight(c, i); l.position.set(...p); scene.add(l); };
  light('#fff7ec', 3.2, [-40, 60, 70]);       // klucz
  light('#8cb3ff', 0.9, [70, 20, 10]);        // wypełnienie
  light('#8cbfff', 2.4, [30, 50, -80]);       // kontra

  const camera = new THREE.PerspectiveCamera(20, region.w / region.h, 1, 2000);

  // ── geometria ──
  const data = window.SONDA_MODEL, meshes = {};
  for (const [name, d] of Object.entries(data)) {
    let g = new THREE.BufferGeometry();
    g.setAttribute('position', new THREE.BufferAttribute(b64(d.p, Float32Array), 3));
    g.setIndex(new THREE.BufferAttribute(b64(d.i, Uint32Array), 1));
    g = toCreasedNormals(g, 30 * D2R);
    meshes[name] = [new THREE.Mesh(g, MATS[SUBMAT[name]] || null)];
  }
  // elektronika spoza modelu: płytka ~10×7 cm (ESP32-S3, LoRa, GPS, czujniki) i Raspberry Pi 5 (8,5×5,6 cm)
  const EZ = 0.5, ex = -6, rx = 6, el = [], rp = [];
  box(el, 10, 7, 0.16, ex, 0, EZ, 'plytka');
  box(el, 5.2, 2.8, 0.9, ex - 1.6, -1.6, EZ + 0.16, 'chip');
  box(el, 1.7, 1.6, 0.3, ex + 2.6, -1.8, EZ + 0.16, 'srebro');
  box(el, 2.5, 2.5, 0.5, ex + 2.4, 1.6, EZ + 0.16, 'chip');
  box(el, 1.8, 1.8, 0.45, ex + 2.4, 1.6, EZ + 0.66, 'patch');
  box(el, 1.5, 1.2, 0.3, ex - 2.6, 1.9, EZ + 0.16, 'chip');
  box(el, 1.5, 1.2, 0.3, ex - 0.6, 1.9, EZ + 0.16, 'chip');
  box(rp, 8.5, 5.6, 0.14, rx, 0, EZ, 'pcb_rpi');
  box(rp, 1.75, 1.3, 1.6, rx + 3.4, -1.75, EZ + 0.14, 'srebro');
  box(rp, 1.75, 1.3, 1.6, rx + 3.4, 0.15, EZ + 0.14, 'srebro');
  box(rp, 2.1, 1.6, 1.35, rx + 3.2, 1.9, EZ + 0.14, 'srebro');
  box(rp, 1.7, 1.7, 0.2, rx - 1.2, -0.5, EZ + 0.14, 'srebro');
  box(rp, 1.0, 1.0, 0.15, rx + 1.0, -0.3, EZ + 0.14, 'chip');
  box(rp, 1.2, 1.0, 0.15, rx - 1.2, 1.3, EZ + 0.14, 'chip');
  box(rp, 5.1, 0.5, 0.85, rx - 1.1, 2.45, EZ + 0.14, 'chip');
  box(rp, 4.8, 0.06, 0.06, rx - 1.1, 2.45, EZ + 0.99, 'zloto');
  meshes.elektronika = el; meshes.rpi5 = rp;
  // antena ćwierćfalowa 433 MHz (λ/4 ≈ 17,3 cm, u nas skrócona do ~7 cm): z dna obudowy obok okna, w dół, 40° od pionu (w prawo w kadrze)
  const B = (x, y, z) => new THREE.Vector3(x, z, -y);                 // Blender → three.js
  const side = B(Math.cos(AZIM * D2R), Math.sin(AZIM * D2R), 0);
  const base = side.clone().multiplyScalar(9.5).add(B(0, 0, -13));
  const dir = side.clone().multiplyScalar(Math.sin(40 * D2R)).add(B(0, 0, -Math.cos(40 * D2R))).normalize();
  const ant = [];
  const rod = (p0, d, len, r, m) => {
    const g = new THREE.CylinderGeometry(r, r, len, 24);
    g.applyQuaternion(new THREE.Quaternion().setFromUnitVectors(new THREE.Vector3(0, 1, 0), d));
    g.translate(...p0.clone().addScaledVector(d, len / 2).toArray());
    ant.push(new THREE.Mesh(g, MATS[m]));
  };
  const down = new THREE.Vector3(0, -1, 0), p1 = base.clone().add(B(0, 0, -1));
  rod(base.clone().add(B(0, 0, 0.3)), down, 1.3, 0.45, 'zloto');     // gniazdo SMA
  rod(p1, dir, 7.0, 0.22, 'drut');                                 // promiennik
  const tip = new THREE.SphereGeometry(0.32, 16, 12); tip.translate(...p1.clone().addScaledVector(dir, 7.0).toArray());
  ant.push(new THREE.Mesh(tip, MATS.drut));
  meshes.antena = ant;
  // w rozsunięciu płytki obracają się do kamery i pochylają, żeby było widać, co na nich jest
  const PIV = { elektronika: new THREE.Vector3(ex, EZ, 0), rpi5: new THREE.Vector3(rx, EZ, 0) };
  const SHIFT = { elektronika: new THREE.Vector3(0, 0, -5), rpi5: new THREE.Vector3(0, 0, 4) };

  const groups = GROUPS.map((G, gi) => {
    const obj = new THREE.Group(); obj.matrixAutoUpdate = false;
    const samples = [];
    for (const p of G.parts) for (const m of meshes[p] || []) {
      if (!m.material) m.material = MATS[G.mat];
      obj.add(m);
      const pos = m.geometry.attributes.position, step = Math.max(1, Math.floor(pos.count / 150));
      for (let i = 0; i < pos.count; i += step) samples.push(new THREE.Vector3().fromBufferAttribute(pos, i));
    }
    scene.add(obj);
    const box3 = new THREE.Box3().setFromObject(obj);
    return { ...G, obj, samples, ymin: box3.min.y, ymax: box3.max.y, p: 0, key: G.parts[0] };
  });

  // ── podpisy (SVG w układzie sceny 1600×900) ──
  const NS = 'http://www.w3.org/2000/svg';
  svg.innerHTML = '';
  const lab = groups.map(g => {
    const line = document.createElementNS(NS, 'polyline'), dot = document.createElementNS(NS, 'circle'),
      text = document.createElementNS(NS, 'text');
    line.setAttribute('pathLength', '1'); line.style.strokeDasharray = '1'; dot.setAttribute('r', '5');
    text.textContent = g.label; svg.append(line, dot, text);
    return { g, line, dot, text, a: 0 };
  });

  const ease = t => t < 0.5 ? 4 * t * t * t : 1 - (-2 * t + 2) ** 3 / 2;
  const mtx = new THREE.Matrix4(), tmp = new THREE.Matrix4(), v = new THREE.Vector3();
  let target = 0, T = 0, last = 0, active = false, raf = 0, labelsAt = Infinity, scale = 1;
  const DUR = 2.0;

  function layout(time) {
    for (const [gi, g] of groups.entries()) {
      // każda część rusza z lekkim opóźnieniem: najpierw skrajne (góra i dół), na końcu środek
      const delay = (1 - Math.abs(g.dz) / 44) * 0.35;
      const p = ease(Math.min(1, Math.max(0, (T * (DUR + 0.35) - delay) / DUR)));
      g.p = p;
      mtx.makeTranslation(0, g.dz * p, 0);
      if (PIV[g.key]) {
        const pv = PIV[g.key];
        mtx.multiply(tmp.makeRotationY(AZIM * D2R * p))
          .multiply(tmp.makeTranslation(pv.x + SHIFT[g.key].x * p, pv.y, pv.z + SHIFT[g.key].z * p))
          .multiply(tmp.makeRotationX(TILT * D2R * p))
          .multiply(tmp.makeTranslation(-pv.x, -pv.y, -pv.z));
      }
      g.obj.matrix.copy(mtx); g.obj.matrixWorldNeedsUpdate = true;
      if (g.fadeIn) { MATS.stojak.opacity = Math.min(1, p * 2.5); g.obj.visible = p > 0.01; }
    }
    // kamera: kadr rośnie razem z sondą, lekkie kołysanie w spoczynku
    const e = ease(T);
    const height = 70 + (130 - 70) * e, cy = -1 + 2.5 * e;
    const az = (AZIM + 5 * Math.sin(time * 0.00035)) * D2R, el = (12 + 2 * e) * D2R;
    const dist = height / 2 / Math.tan(camera.fov / 2 * D2R);
    camera.position.set(Math.cos(el) * Math.sin(az) * dist, cy + Math.sin(el) * dist, Math.cos(el) * Math.cos(az) * dist);
    camera.lookAt(0, cy + Math.sin(time * 0.0008) * 0.4 * (1 - e), 0);
    camera.updateMatrixWorld();
  }

  const LX = region.x + region.w - 50, GAP = 54;
  function drawLabels(now) {
    const shown = T >= 1 && now >= labelsAt;
    const pts = lab.map(L => {
      const g = L.g; g.obj.updateMatrixWorld();
      let xr = -1e9, ysum = 0, ytop = 1e9, n = 0, yr = 0;
      for (const s of g.samples) {
        v.copy(s).applyMatrix4(g.obj.matrixWorld).project(camera);
        const x = region.x + (v.x + 1) / 2 * region.w, y = region.y + (1 - v.y) / 2 * region.h;
        if (x > xr) { xr = x; yr = y; }
        ysum += y; n++;
      }
      if (g.top) for (const s of g.samples) {         // podpis przy górnej krawędzi prawego brzegu
        v.copy(s).applyMatrix4(g.obj.matrixWorld).project(camera);
        const x = region.x + (v.x + 1) / 2 * region.w, y = region.y + (1 - v.y) / 2 * region.h;
        if (x > xr - 12 && y < ytop) ytop = y;
      }
      return { L, x: xr + 8, y: g.top ? ytop : g.tip ? yr : ysum / n };   // tip: przy samym końcu (antena)
    });
    pts.sort((a, b) => a.y - b.y);
    let prev = -1e9;
    pts.forEach((q, i) => {
      const ly = Math.max(q.y, prev + GAP); prev = ly;
      const L = q.L, k = Math.min(1, Math.max(0, (now - labelsAt - i * 140) / 500));
      L.a = shown ? k : Math.max(0, L.a - 0.12);
      L.line.setAttribute('points', `${q.x},${q.y} ${LX - 50},${ly} ${LX - 12},${ly}`);
      L.line.style.strokeDashoffset = 1 - L.a;
      L.dot.setAttribute('cx', q.x); L.dot.setAttribute('cy', q.y);
      L.dot.style.opacity = Math.min(1, L.a * 3);
      L.text.setAttribute('x', LX); L.text.setAttribute('y', ly);
      L.text.style.opacity = Math.max(0, L.a * 2 - 1);
      L.text.style.transform = `translateX(${(1 - L.a) * 16}px)`;
    });
  }

  function frame(now) {
    const dt = Math.min(0.12, (now - (last || now)) / 1000); last = now;
    const prevT = T;
    T = target > T ? Math.min(target, T + dt / (DUR + 0.35)) : Math.max(target, T - dt / 1.4);
    if (prevT < 1 && T >= 1) labelsAt = now + 100;
    if (T < 1) labelsAt = Infinity;
    layout(now); drawLabels(now);
    renderer.render(scene, camera);
    raf = active ? requestAnimationFrame(frame) : 0;
  }

  return {
    explode(on, instant) {
      target = on ? 1 : 0;
      if (instant) { T = target; labelsAt = on ? performance.now() - 5000 : Infinity; }
    },
    setActive(a) {
      active = a;
      if (a && !raf) { last = 0; raf = requestAnimationFrame(frame); }
    },
    resize(k) {
      scale = k;
      renderer.setPixelRatio(Math.min(2.5, k * (window.devicePixelRatio || 1)));
      renderer.setSize(region.w, region.h, false);
      if (!active) { layout(performance.now()); renderer.render(scene, camera); }
    },
  };
}
window.Sonda3D = { create };
