// 3D shots for the census reel: a Telangana house front on a winter morning, census season.
// Lime-washed wall with a red-oxide plinth, a carved teak door with a mango-leaf thoranam (leaves let light
// through: subsurface), a turmeric doorstep with kumkum dots, Tandur-stone arugu (verandah ledges), a tulsi kota,
// a white muggu on the courtyard freshly sprinkled with water (wet, so it mirrors the house: planar reflection),
// Mangalore-tile eaves. Low sun from the right (key light, long shadows), morning haze and sunbeams (volumetric),
// the tablet screen glowing (emission, bloom), focus pulls (depth of field), ACES filmic.
//   shot "door":   push in from the muggu to the doorway (Lead: census from January 10).
//   shot "tablet": a census tablet on the arugu; question 14 fills in: mother tongue తెలుగు, then
//                  the first "other language known" సంస్కృతం, glowing gold (Body 2). params.t1 / t2 time the typing.
import * as THREE from 'three';
import * as L from '/tools/three/lib.js';

function wallMaps() {
  const nz = new L.Noise(401);
  return L.makeMaps(1024, (u, v) => {
    const n = nz.fbm(u * 12, v * 12, 5, 12, 12), d = nz.fbm(u * 3, v * 3 + 5, 4, 3, 3), s = nz.v2(u * 200, v * 200, 200, 200);
    const plinth = v < 0.14;
    let r, g, b, rough = 0.92, hgt = n * 0.3 + s * 0.1;
    if (plinth) { const c = 0.42 + 0.06 * n; [r, g, b] = [c, c * 0.32, c * 0.22]; rough = 0.5; hgt += 0.3; }
    else {
      const c = 0.86 + 0.06 * n - 0.14 * L.smooth(0.6, 0.85, d) - 0.1 * L.smooth(0.25, 0.14, v);
      [r, g, b] = [c, c * 0.95, c * 0.82];                  // lime wash with a faint yellow, stained low down
    }
    const ao = 0.55 + 0.45 * L.smooth(0.0, 0.08, v);
    return [r, g, b, hgt, rough, ao, 0];
  }, { normal: 3.5, repeat: [4, 1] });
}

function groundMaps() {
  const nz = new L.Noise(402);
  return L.makeMaps(1024, (u, v) => {
    const n = nz.fbm(u * 10, v * 10, 5, 10, 10), p = nz.v2(u * 240, v * 240, 240, 240), wet = L.smooth(0.35, 0.6, nz.fbm(u * 3 + 4, v * 3, 4, 3, 3));
    const c = 0.2 + 0.08 * n + 0.05 * p - 0.06 * wet;
    return [c * 1.05, c * 0.85, c * 0.62, n * 0.4 + p * 0.3, 0.9 - 0.75 * wet, 0.8 + 0.2 * n, 0, 1 - 0.4 * wet];
  }, { normal: 3, repeat: [3, 3] });
}

function tandurMaps() {
  const nz = new L.Noise(403);
  return L.makeMaps(512, (u, v) => {
    const n = nz.fbm(u * 6, v * 6, 5, 6, 6), vein = Math.pow(1 - Math.abs(2 * nz.v2(u * 14 + n * 3, v * 3, 14, 3) - 1), 8);
    const c = 0.34 + 0.06 * n + 0.025 * vein;
    const tu = (u * 2) % 1, joint = Math.min(tu, 1 - tu), j = L.smooth(0, 0.01, joint);
    return [c * 0.82 * (0.7 + 0.3 * j), c * 0.9 * (0.7 + 0.3 * j), c * 0.95 * (0.7 + 0.3 * j), j * 0.3 + n * 0.1, 0.22 + 0.15 * n, 0.8 + 0.2 * j, 0];
  }, { normal: 2 });
}

function teakMaps() {
  const nz = new L.Noise(404);
  return L.makeMaps(512, (u, v) => {
    const grain = nz.fbm(u * 2, v * 36, 5, 2, 36);
    const pu = (u * 2) % 1, pv = (v * 3) % 1;                      // six carved panels
    const inset = L.smooth(0.08, 0.12, Math.min(pu, 1 - pu)) * L.smooth(0.06, 0.1, Math.min(pv, 1 - pv));
    const boss = Math.hypot(pu - 0.5, pv - 0.5) < 0.12 ? 0.5 : 0;
    const c = 0.2 + 0.09 * grain - 0.05 * (1 - inset);
    return [c * 1.3, c * 0.75, c * 0.42, inset * 0.5 + boss + grain * 0.15, 0.5 + 0.2 * grain, 0.6 + 0.4 * inset, 0];
  }, { normal: 4 });
}

function tileMaps() {
  const nz = new L.Noise(405);
  return L.makeMaps(512, (u, v) => {
    const n = nz.fbm(u * 8, v * 8, 4, 8, 8), wave = 0.5 + 0.5 * Math.cos(u * 16 * Math.PI * 2), row = (v * 6) % 1;
    const c = 0.42 + 0.1 * n;
    return [c * 1.1, c * 0.5, c * 0.32, wave * 0.6 + L.smooth(0.85, 1, row) * 0.4, 0.75, 0.5 + 0.5 * wave, 0];
  }, { normal: 4, repeat: [3, 1] });
}

function muggu() {
  // a white rice-flour rangoli of dots and loops (Telangana muggu), drawn on a transparent canvas
  return L.canvasTexture(1024, 1024, (g, w, h) => {
    g.clearRect(0, 0, w, h);
    g.strokeStyle = 'rgba(250,248,240,0.95)'; g.fillStyle = 'rgba(250,248,240,0.95)';
    g.lineWidth = 9; g.lineCap = 'round';
    const c = w / 2, N = 5, sp = 150;
    for (let i = -N; i <= N; i++) for (let j = -N; j <= N; j++) {
      if (Math.abs(i) + Math.abs(j) > N) continue;
      g.beginPath(); g.arc(c + i * sp * 0.5, c + j * sp * 0.5, 8, 0, 6.3); g.fill();
    }
    for (let k = 1; k <= 4; k++) {
      g.beginPath();
      for (let a = 0; a <= 360; a += 2) {
        const t = a * Math.PI / 180, rr = k * 95 + 22 * Math.sin(t * (4 + k * 2));
        const x = c + rr * Math.cos(t), y = c + rr * Math.sin(t);
        a ? g.lineTo(x, y) : g.moveTo(x, y);
      }
      g.stroke();
    }
    for (let p = 0; p < 8; p++) {
      g.save(); g.translate(c, c); g.rotate(p * Math.PI / 4);
      g.beginPath(); g.moveTo(0, -40); g.bezierCurveTo(70, -160, -70, -300, 0, -430); g.bezierCurveTo(70, -300, -70, -160, 0, -40); g.stroke();
      g.restore();
    }
    g.fillStyle = 'rgba(214,40,60,0.9)'; g.beginPath(); g.arc(c, c, 34, 0, 6.3); g.fill();
    g.fillStyle = 'rgba(255,196,40,0.95)'; g.beginPath(); g.arc(c, c, 18, 0, 6.3); g.fill();
  });
}

function doorstepTex() {
  return L.canvasTexture(512, 256, (g, w, h) => {
    g.fillStyle = '#e8b21c'; g.fillRect(0, 0, w, h);                    // turmeric
    for (let i = 0; i < 400; i++) { g.fillStyle = `rgba(150,90,0,${Math.random() * 0.08})`; g.fillRect(Math.random() * w, Math.random() * h, 4, 4); }
    g.fillStyle = '#b3121d';
    for (let i = 0; i < 7; i++) { g.beginPath(); g.arc(40 + i * 72, h * 0.5, 16, 0, 6.3); g.fill(); }   // kumkum dots
  });
}

function leafGeometry() {
  // a mango leaf: long, pointed, gently folded along the midrib
  const g = new THREE.PlaneGeometry(0.05, 0.2, 4, 12);
  const p = g.attributes.position;
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), y = p.getY(i), t = (y + 0.1) / 0.2;
    const width = Math.max(0.04, Math.sin(Math.PI * Math.pow(t, 0.8)) * (1 - 0.15 * t));   // never zero: degenerate tips gave NaN normals
    p.setX(i, x * width); p.setZ(i, Math.abs(x) * 0.25 * width + 0.02 * Math.sin(t * 3));
    p.setY(i, -(1 - t) * 0.2);
  }
  g.computeVertexNormals();
  const nrm = g.attributes.normal;
  for (let i = 0; i < nrm.count; i++) if (!Number.isFinite(nrm.getX(i) + nrm.getY(i) + nrm.getZ(i))) nrm.setXYZ(i, 0, 0, 1);
  return g;
}

function tabletScreen(canvas, t, T1, T2) {
  const g = canvas.getContext('2d'), w = canvas.width, h = canvas.height;
  g.fillStyle = '#f6f4ef'; g.fillRect(0, 0, w, h);
  g.fillStyle = '#123a6b'; g.fillRect(0, 0, w, 150);
  g.fillStyle = '#fff'; g.font = '58px TeB'; g.textBaseline = 'middle';
  g.fillText('జనగణన 2027', 44, 60);
  g.font = '34px TeB'; g.fillStyle = '#cfe0ff'; g.fillText('స్వీయ గణన · ఆన్‌లైన్', 44, 118);
  g.fillStyle = '#ffd23f'; g.fillRect(w - 190, 40, 150, 56);
  g.fillStyle = '#123a6b'; g.font = '32px TeB'; g.fillText('నమూనా', w - 172, 70);
  g.fillStyle = '#5a6270'; g.font = '34px TeB'; g.fillText('ప్రశ్న 14 / 40', 44, 215);
  g.fillStyle = '#e3e7ee'; g.fillRect(44, 245, w - 88, 10);
  g.fillStyle = '#123a6b'; g.fillRect(44, 245, (w - 88) * 0.35, 10);
  g.fillStyle = '#1d2330'; g.font = '66px TeB'; g.fillText('14. భాష', 44, 330);
  const field = (y, label, value, start, gold) => {
    g.fillStyle = '#3c4454'; g.font = '40px TeB'; g.fillText(label, 44, y);
    const bx = 44, by = y + 40, bw = w - 88, bh = 120;
    const typed = L.clamp((t - start) / 0.7);
    const done = t > start + 0.75;
    if (gold && done) {
      const glow = 0.5 + 0.5 * Math.sin(t * 5);
      g.shadowColor = `rgba(255,190,40,${0.7 + 0.3 * glow})`; g.shadowBlur = 40;
    }
    g.fillStyle = gold && done ? '#fff4cf' : '#ffffff'; g.fillRect(bx, by, bw, bh);
    g.shadowBlur = 0;
    g.lineWidth = gold && done ? 8 : 4; g.strokeStyle = gold && done ? '#e0a100' : (t > start - 0.2 ? '#123a6b' : '#b9c0cc');
    g.strokeRect(bx, by, bw, bh);
    const chars = [...value], n = Math.round(chars.length * typed);
    const shown = chars.slice(0, n).join('');
    g.fillStyle = gold && done ? '#8a5a00' : '#111827'; g.font = '66px TeB';
    g.fillText(shown, bx + 32, by + bh / 2 + 4);
    if (t > start - 0.3 && !done && Math.floor(t * 4) % 2 === 0) {
      const mw = g.measureText(shown).width;
      g.fillStyle = '#123a6b'; g.fillRect(bx + 36 + mw, by + 26, 5, bh - 52);
    }
    if (done) {
      const k = L.clamp((t - start - 0.75) / 0.25);
      g.fillStyle = '#17a34a'; g.beginPath(); g.arc(bx + bw - 64, by + bh / 2, 36 * k, 0, 6.3); g.fill();
      g.strokeStyle = '#fff'; g.lineWidth = 9; g.beginPath();
      g.moveTo(bx + bw - 82, by + bh / 2); g.lineTo(bx + bw - 68, by + bh / 2 + 14); g.lineTo(bx + bw - 44, by + bh / 2 - 14);
      if (k > 0.6) g.stroke();
    }
  };
  field(430, '(అ) మాతృభాష', 'తెలుగు', T1, false);
  g.fillStyle = '#1d2330'; g.font = '46px TeB'; g.fillText('(ఆ) తెలిసిన ఇతర భాషలు', 44, 700);
  field(790, '1.', 'సంస్కృతం', T2, true);
  g.fillStyle = '#3c4454'; g.font = '40px TeB'; g.fillText('2.', 44, 1010);
  g.lineWidth = 4; g.strokeStyle = '#d5dae2'; g.setLineDash([16, 12]); g.strokeRect(44, 1050, w - 88, 120); g.setLineDash([]);
  g.fillStyle = '#123a6b'; g.fillRect(w - 330, h - 150, 286, 100);
  g.fillStyle = '#fff'; g.font = '44px TeB'; g.fillText('తర్వాత →', w - 300, h - 98);
}

export async function setup({ renderer, w, h, params = {} }) {
  const shot = params.shot || 'door';
  await L.loadFont('TeB', '/fonts/NotoSansTelugu-Bold.ttf');
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x8a6e52);
  scene.fog = new THREE.FogExp2(0xe8c49a, shot === 'door' ? 0.045 : 0.02);
  scene.environment = L.envFrom(renderer, { color: 0x3a2e26, panels: [
    { pos: [6, 5, 8], size: [4, 4], color: [6, 4.6, 3.2] }, { pos: [0, 8, 0], size: [10, 4], color: [1.6, 1.7, 1.9] },
    { pos: [-6, 2, 6], size: [3, 3], color: [0.8, 0.7, 0.6] }] });
  scene.environmentIntensity = 0.7;
  const camera = new THREE.PerspectiveCamera(shot === 'tablet' ? 34 : 40, w / h, 0.02, 60);
  scene.add(new THREE.HemisphereLight(0xcfd8ff, 0x6a4a30, 0.55));

  // courtyard: wet ground over a mirror
  const GW = 12, GD = 12;
  const mirror = new L.Reflector(new THREE.PlaneGeometry(GW, GD), { textureWidth: w / 2, textureHeight: h / 2, color: 0x6a655e });
  mirror.rotation.x = -Math.PI / 2; mirror.position.set(0, -0.003, GD / 2); mirror.userData.noDepth = true;
  mirror.visible = shot === 'door' && !params.nomirror;
  scene.add(mirror);
  const ground = new THREE.Mesh(new THREE.PlaneGeometry(GW, GD), L.pbr(groundMaps(), { transparent: true }));
  ground.rotation.x = -Math.PI / 2; ground.position.set(0, 0, GD / 2); ground.receiveShadow = true;
  scene.add(ground);
  const mg = new THREE.Mesh(new THREE.PlaneGeometry(2.3, 2.3), new THREE.MeshStandardMaterial({ map: muggu(), transparent: true,
    roughness: 0.95, depthWrite: false }));
  mg.rotation.x = -Math.PI / 2; mg.position.set(0.45, 0.004, 3.4); mg.receiveShadow = true; scene.add(mg);

  // house front
  const wm = L.pbr(wallMaps());
  const WALL_H = 3.0, DX0 = -0.55, DX1 = 0.55, DY0 = 0.28, DY1 = 2.3;
  const wall = (x0, x1, y0, y1) => { const m = new THREE.Mesh(new THREE.PlaneGeometry(x1 - x0, y1 - y0), wm);
    m.position.set((x0 + x1) / 2, (y0 + y1) / 2, 0); m.receiveShadow = true; scene.add(m); };
  wall(-5, DX0, 0, WALL_H); wall(DX1, 5, 0, WALL_H); wall(DX0, DX1, DY1, WALL_H);
  const teak = L.pbr(teakMaps());
  const door = new THREE.Mesh(new THREE.BoxGeometry(DX1 - DX0, DY1 - DY0, 0.06), teak);
  door.position.set(0, (DY0 + DY1) / 2, -0.12); door.receiveShadow = true; scene.add(door);
  for (const [sx, sy, x, y] of [[0.14, DY1 - DY0 + 0.14, DX0 - 0.07, (DY0 + DY1) / 2], [0.14, DY1 - DY0 + 0.14, DX1 + 0.07, (DY0 + DY1) / 2],
                                [DX1 - DX0 + 0.28, 0.16, 0, DY1 + 0.08]]) {
    const f = new THREE.Mesh(new THREE.BoxGeometry(sx, sy, 0.16), teak);
    f.position.set(x, y, 0.0); f.castShadow = true; f.receiveShadow = true; scene.add(f);
  }
  const brass = new THREE.MeshPhysicalMaterial({ color: 0xc8962e, metalness: 1, roughness: 0.3 });
  for (const x of [-0.08, 0.08]) { const ring = new THREE.Mesh(new THREE.TorusGeometry(0.045, 0.008, 8, 24), brass);
    ring.position.set(x, 1.25, -0.08); scene.add(ring); }
  const step = new THREE.Mesh(new THREE.BoxGeometry(1.3, DY0, 0.42), [
    new THREE.MeshStandardMaterial({ color: 0xd9a31a, roughness: 0.8 }), new THREE.MeshStandardMaterial({ color: 0xd9a31a, roughness: 0.8 }),
    new THREE.MeshStandardMaterial({ color: 0xe0b030, roughness: 0.75 }), new THREE.MeshStandardMaterial({ color: 0xd9a31a }),
    new THREE.MeshStandardMaterial({ map: doorstepTex(), roughness: 0.75 }), new THREE.MeshStandardMaterial({ color: 0xd9a31a })]);
  step.position.set(0, DY0 / 2, 0.18); step.castShadow = true; step.receiveShadow = true; scene.add(step);

  // thoranam: mango leaves on a string across the door top
  const leafMat = new THREE.MeshPhysicalMaterial({ color: 0x4f9a26, roughness: 0.5, side: THREE.DoubleSide,
    transmission: 0.2, thickness: 0.01, attenuationColor: new THREE.Color(0xb8f040), attenuationDistance: 0.5,
    sheen: 0.5, sheenColor: new THREE.Color(0xc8ff70), emissive: new THREE.Color(0x2c5a0c), emissiveIntensity: 0.6 });
  if (params.notrans) leafMat.transmission = 0;
  const lg = leafGeometry(), r = L.rng(41);
  for (let i = 0; i < 17; i++) {
    const x = -0.78 + i * 0.0975, y = DY1 + 0.24 - 0.05 * Math.sin(Math.PI * i / 16);
    const lf = new THREE.Mesh(lg, leafMat);
    lf.position.set(x, y, 0.12); lf.rotation.set(0.15 + r() * 0.1, (r() - 0.5) * 0.5, (r() - 0.5) * 0.25);
    lf.castShadow = true; scene.add(lf);
  }
  const str = new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3([new THREE.Vector3(-0.85, DY1 + 0.25, 0.12),
    new THREE.Vector3(0, DY1 + 0.19, 0.12), new THREE.Vector3(0.85, DY1 + 0.25, 0.12)]), 20, 0.005, 6), new THREE.MeshStandardMaterial({ color: 0x8a6a30 }));
  scene.add(str);

  // arugu ledges of Tandur stone, either side of the door
  const stone = L.pbr(tandurMaps(), { clearcoat: 0.6, clearcoatRoughness: 0.25 });
  const plinthM = new THREE.MeshStandardMaterial({ color: 0x7a2a1a, roughness: 0.6 });
  for (const [x0, x1] of [[-3.6, -0.85], [0.85, 3.6]]) {
    const body = new THREE.Mesh(new THREE.BoxGeometry(x1 - x0, 0.5, 0.9), plinthM);
    body.position.set((x0 + x1) / 2, 0.25, 0.45); body.castShadow = true; body.receiveShadow = true; scene.add(body);
    const top = new THREE.Mesh(new THREE.BoxGeometry(x1 - x0 + 0.06, 0.06, 0.96), stone);
    top.position.set((x0 + x1) / 2, 0.53, 0.46); top.castShadow = true; top.receiveShadow = true; scene.add(top);
  }

  // eaves: Mangalore tiles on rafters
  const tiles = new THREE.Mesh(new THREE.BoxGeometry(10, 0.05, 1.3), L.pbr(tileMaps()));
  tiles.position.set(0, WALL_H + 0.25, 0.45); tiles.rotation.x = 0.32; tiles.castShadow = true; tiles.receiveShadow = true; scene.add(tiles);
  for (let i = 0; i < 18; i++) { const rf = new THREE.Mesh(new THREE.BoxGeometry(0.06, 0.08, 1.3), teak);
    rf.position.set(-4.4 + i * 0.52, WALL_H + 0.18, 0.45); rf.rotation.x = 0.32; rf.castShadow = true; scene.add(rf); }

  // tulsi kota
  const kota = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.85, 0.5), L.pbr(wallMaps()));
  kota.position.set(1.7, 0.425, 1.7); kota.castShadow = true; kota.receiveShadow = true; scene.add(kota);
  const tulsiMat = new THREE.MeshPhysicalMaterial({ color: 0x2f6b22, roughness: 0.6, side: THREE.DoubleSide, transmission: 0.3,
    thickness: 0.03, attenuationColor: new THREE.Color(0x9ae04a), attenuationDistance: 0.05 });
  if (params.notrans) tulsiMat.transmission = 0;
  const tl = new THREE.PlaneGeometry(0.035, 0.05);
  const tulsi = new THREE.InstancedMesh(tl, tulsiMat, 260), m4 = new THREE.Matrix4(), q = new THREE.Quaternion();
  for (let i = 0; i < 260; i++) {
    const a = r() * 6.28, rad = 0.2 * Math.sqrt(r()), y = 0.9 + r() * 0.45 * (1 - rad * 2);
    q.setFromEuler(new THREE.Euler(r() * 3, a, r() * 3));
    m4.compose(new THREE.Vector3(1.7 + Math.cos(a) * rad, y, 1.7 + Math.sin(a) * rad), q, new THREE.Vector3(1, 1, 1));
    tulsi.setMatrixAt(i, m4);
  }
  tulsi.castShadow = true; scene.add(tulsi);

  // the census tablet on the left arugu, and a steel tumbler
  const TP = new THREE.Vector3(-1.55, 0.565, 0.48);
  const tab = new THREE.Group();
  const body = new THREE.Mesh(new THREE.BoxGeometry(0.17, 0.008, 0.25), new THREE.MeshPhysicalMaterial({ color: 0x1a1c20,
    metalness: 0.6, roughness: 0.35 }));
  body.castShadow = true; tab.add(body);
  const scrCanvas = document.createElement('canvas'); scrCanvas.width = 900; scrCanvas.height = 1320;
  const scrTex = new THREE.CanvasTexture(scrCanvas); scrTex.colorSpace = THREE.SRGBColorSpace; scrTex.anisotropy = 8;
  const screen = new THREE.Mesh(new THREE.PlaneGeometry(0.152, 0.226), new THREE.MeshPhysicalMaterial({ color: 0x000000,
    emissive: 0xffffff, emissiveMap: scrTex, emissiveIntensity: 1.05, roughness: 0.05, clearcoat: 1, clearcoatRoughness: 0.03 }));
  screen.rotation.x = -Math.PI / 2; screen.position.y = 0.0045; tab.add(screen);
  tab.position.copy(TP); tab.rotation.y = 0.12; scene.add(tab);
  const steel = new THREE.MeshPhysicalMaterial({ color: 0xd8dde2, metalness: 1, roughness: 0.18 });
  const tum = new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.03, 0.1, 32, 1, true), steel);
  tum.position.set(-1.33, 0.61, 0.33); tum.castShadow = true; scene.add(tum);
  const chai = new THREE.Mesh(new THREE.CircleGeometry(0.033, 24).rotateX(-Math.PI / 2), new THREE.MeshPhysicalMaterial({ color: 0x8a5a2c, roughness: 0.2 }));
  chai.position.set(-1.33, 0.645, 0.33); scene.add(chai);
  const T1 = params.t1 ?? 1.2, T2 = params.t2 ?? 3.6;
  if (shot === 'tablet') {
    const sm = new L.Reflector(new THREE.PlaneGeometry(1.2, 0.8), { textureWidth: w / 2, textureHeight: h / 2, color: 0x6a6f76 });
    sm.rotation.x = -Math.PI / 2; sm.position.set(-1.5, 0.5605, 0.46); sm.userData.noDepth = true; scene.add(sm);
    const over = new THREE.Mesh(new THREE.PlaneGeometry(1.2, 0.8), L.pbr(tandurMaps(), { transparent: true, opacity: 0.88 }));
    over.rotation.x = -Math.PI / 2; over.position.set(-1.5, 0.5612, 0.46); over.receiveShadow = true; scene.add(over);
  }

  // sun, haze, beams
  const SUN = new THREE.Vector3(7, 4.6, 9);
  const sun = new THREE.DirectionalLight(0xffc88a, 3.6);
  sun.position.copy(SUN); sun.target.position.set(-0.5, 0.5, 0.5);
  sun.castShadow = true; sun.shadow.mapSize.set(2048, 2048);
  Object.assign(sun.shadow.camera, { left: -5, right: 5, top: 5, bottom: -5, near: 1, far: 30 });
  sun.shadow.bias = -0.0006; sun.shadow.radius = 3;
  scene.add(sun, sun.target);
  const disc = new THREE.Mesh(new THREE.CircleGeometry(0.9, 32), new THREE.MeshBasicMaterial({ color: new THREE.Color(9, 7, 4.5), fog: false }));
  disc.position.set(6, 5.4, -6); disc.lookAt(0, 1, 6);   // not added: its reflection in the wet ground blew the bloom
  const skyM = new THREE.Mesh(new THREE.PlaneGeometry(40, 12), new THREE.MeshBasicMaterial({ color: new THREE.Color(1.1, 0.9, 0.65), fog: false }));
  skyM.position.set(0, 7, -8); scene.add(skyM);
  for (let k = 0; k < 3; k++) {
    const bm = L.beam({ length: 9, radius: 1.1, color: 0xffd8a0, intensity: 0.05, noiseScale: 0.9 });
    bm.position.set(5.5 - k * 0.6, 5.5, 5 - k * 1.2);
    bm.lookAt(-1 + k * 0.8, 0, 0.5 + k * 0.6); bm.rotateX(-Math.PI / 2);
    if (!params.nobeam) scene.add(bm);
  }
  for (let k = 0; k < 4; k++) {
    const m = L.mistLayer({ w: 12, h: 1.6, color: 0xf0d6b8, opacity: 0.12, scale: 0.5, seed: 30 + k });
    m.position.set(0, 0.5, 0.9 + k * 0.5); if (!params.nomist) scene.add(m);
  }
  if (!params.nodust) scene.add(L.dust(700, [[-3, 0.2, 0.2], [3, 3, 6]], { size: 0.02, color: 0xfff0d8, opacity: 0.55 }));

  const P = L.pipeline(renderer, scene, camera, w, h, {
    exposure: 1.0, focus: 4, aperture: shot === 'tablet' ? 0.012 : 0.004, maxblur: 0.014,
    bloom: { strength: 0.35, radius: 0.5, threshold: 1.15 },
    god: { exposure: 0.0, density: 0.8, decay: 0.955, weight: 0.35, threshold: 1.3,
           tint: new THREE.Color(1, 0.86, 0.66) },
  });
  if (params.nopost) { P.god.enabled = false; P.bokeh.enabled = false; P.bloom.enabled = false; }
  if (params.nobokeh) P.bokeh.enabled = false;
  if (params.nobloom) P.bloom.enabled = false;

  const dur = params.dur || 6;
  const doorPt = new THREE.Vector3(0, 1.25, 0), mgPt = new THREE.Vector3(0.45, 0, 3.4);
  return {
    async render(t) {
      const k = L.ease(t / dur);
      if (shot === 'door') {
        camera.position.set(L.lerp(1.0, 0.3, k), L.lerp(2.5, 1.45, k), L.lerp(6.6, 3.9, k));
        camera.lookAt(L.lerp(0.15, 0, k), L.lerp(0.55, 1.15, k), L.lerp(1.2, 0, k));
        camera.updateMatrixWorld();
        P.setFocus(L.lerp(camera.position.distanceTo(mgPt), camera.position.distanceTo(doorPt), L.smooth(0.15, 0.7, t / dur)));
        P.setLight(disc.position);
      } else {
        camera.position.set(TP.x + L.lerp(0.16, 0.03, k), TP.y + L.lerp(0.86, 0.6, k), TP.z + L.lerp(0.46, 0.24, k));
        camera.lookAt(TP.x + 0.005, TP.y, TP.z + 0.05);
        camera.updateMatrixWorld();
        P.setFocus(camera.position.distanceTo(TP));
      }
      tabletScreen(scrCanvas, t, T1, T2); scrTex.needsUpdate = true;
      L.tick(scene, t);
      P.render();
    },
  };
}
