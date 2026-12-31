// 3D shot: a Telangana colony lane on 31 December night. Left, the party house: a terrace with string lights,
// DJ beams sweeping through firework smoke, dancing silhouettes and a lit "HAPPY NEW YEAR 2027" sign. Right, the
// quiet house next door: dark windows, a black water tank, one window flickering blue with the TV, a scooter at
// the gate. Wet asphalt mirrors everything (planar reflection); the street lamp is the key light (shadows);
// fireworks flash colour over the walls (emission + bloom); beams and smoke (volumetric); focus pulls; ACES.
// params.shot: "wide" (both houses), "party" (up at the terrace), "quiet" (pan from the party to the TV window).
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import * as L from '/tools/three/lib.js';

const FZ = -6;            // facade plane
const HOUSE_H = 6.4;      // two floors

function plasterMaps(seed, tint) {
  // painted plaster: colour drift, hairline cracks (normal), chipped patches showing brick, damp and AO at the
  // bottom, matte overall with smoother paint where it is newer
  const nz = new L.Noise(seed), nc = new L.Noise(seed + 7);
  return L.makeMaps(1024, (u, v) => {
    const n = nz.fbm(u * 8, v * 8, 5, 8, 8), fine = nz.fbm(u * 60, v * 60, 3, 60, 60);
    const crack = L.smooth(0.965, 0.99, nc.ridged(u * 6, v * 6, 4, 6, 6));
    const chip = L.smooth(0.76, 0.79, nc.fbm(u * 5 + 9, v * 5, 4, 5, 5));
    const by = v * 40, bx = u * 20 + (Math.floor(by) % 2) * 0.5;
    const mortar = Math.min(L.smooth(0, 0.08, by % 1), L.smooth(0, 0.06, bx % 1));
    const damp = 1 - 0.35 * (1 - L.smooth(0.0, 0.18, 1 - v)) * (0.6 + 0.4 * n);
    let c = tint.map((x) => x * (0.86 + 0.18 * n) * (0.96 + 0.06 * fine) * damp * (1 - 0.5 * crack));
    if (chip > 0.5) c = tint.map((x) => x * 0.62 * (0.7 + 0.3 * mortar));
    const h = fine * 0.35 - crack * 0.6 - chip * 0.4 + mortar * chip * 0.2;
    return [...c, h, L.lerp(0.62, 0.92, n) + chip * 0.05, damp * (1 - 0.4 * crack), 0];
  }, { normal: 4, repeat: [2, 2] });
}

function asphaltMaps() {
  // wet asphalt: aggregate, a faded white centre line, puddles (glossy and see-through to the mirror below)
  const nz = new L.Noise(91), nw = new L.Noise(92);
  return L.makeMaps(1536, (u, v) => {
    const g = nz.ridged(u * 220, v * 220, 2, 220, 220), n = nz.fbm(u * 10, v * 10, 4, 10, 10);
    const wet = L.smooth(0.55, 0.62, nw.fbm(u * 5, v * 5, 5, 5, 5));
    let c = 0.13 + 0.06 * g + 0.05 * n;
    const line = Math.abs(v - 0.42) < 0.006 && (u * 18) % 1 < 0.55;
    const col = line ? [0.62, 0.6, 0.55] : [c, c * 0.98, c * 0.96];
    const rough = L.lerp(0.78 + 0.15 * g, 0.03, wet);
    return [...col.map((x) => x * (1 - 0.35 * wet)), g * 0.5 + n * 0.2, rough, 0.8 + 0.2 * g, 0, 1 - 0.55 * wet];
  }, { normal: 6, repeat: [3, 1.2] });
}

function signTexture() {
  return L.canvasTexture(700, 300, (g, w, h) => {
    g.fillStyle = '#000'; g.fillRect(0, 0, w, h);
    g.textAlign = 'center'; g.textBaseline = 'middle';
    g.font = '900 230px InterBlack';
    const grd = g.createLinearGradient(0, 0, w, 0);
    grd.addColorStop(0, '#ff4fb8'); grd.addColorStop(0.5, '#ffd34d'); grd.addColorStop(1, '#4fd8ff');
    g.fillStyle = grd; g.fillText('2027', w / 2, h / 2 + 6);
  });
}

function tvTexture() {
  // the quiet room seen through the window: dark, lit only by a small TV playing an old film; a sofa with a
  // blanket-wrapped sleeper in front of it. Drawn per frame so the TV flickers.
  const c = document.createElement('canvas'); c.width = 256; c.height = 236;
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace;
  t.draw = (time) => {
    const g = c.getContext('2d'), k = 0.6 + 0.22 * Math.sin(time * 3.1) + 0.14 * Math.sin(time * 11.7);
    g.fillStyle = '#05070d'; g.fillRect(0, 0, 256, 236);
    const rg = g.createRadialGradient(150, 120, 4, 150, 120, 150);
    rg.addColorStop(0, `rgba(110,140,210,${0.55 * k})`); rg.addColorStop(1, 'rgba(10,14,30,0)');
    g.fillStyle = rg; g.fillRect(0, 0, 256, 236);
    g.fillStyle = '#0c0d10'; g.fillRect(112, 96, 84, 62);                      // TV body
    g.fillStyle = `rgb(${150 * k + 40},${165 * k + 45},${195 * k + 50})`; g.fillRect(118, 101, 72, 50);
    g.fillStyle = 'rgba(25,28,40,0.55)'; g.fillRect(130 + 14 * Math.sin(time * 0.7), 112, 16, 39);
    g.fillStyle = '#0b0a0c'; g.fillRect(104, 158, 100, 8);                    // TV stand
    g.fillStyle = '#120f14';                                                   // sofa back and seat
    g.beginPath(); g.roundRect(20, 150, 150, 86, 18); g.fill();
    g.fillStyle = '#2a2238';                                                   // blanket mound, breathing
    const br = 1 + 0.03 * Math.sin(time * 1.6);
    g.beginPath(); g.ellipse(92, 178, 62 * br, 26 * br, -0.08, 0, Math.PI * 2); g.fill();
    g.fillStyle = '#18131a'; g.beginPath(); g.arc(36, 168, 15, 0, Math.PI * 2); g.fill();    // head on the arm rest
    t.needsUpdate = true;
  };
  return t;
}

function fireworks(scene, bursts) {
  // each burst: origin, start time, colour; particles fly out on a sphere with drag and gravity, sparkle, fade
  const per = 260, n = bursts.length * per, r = L.rng(5);
  const pos = new Float32Array(n * 3), col = new Float32Array(n * 3), vel = new Float32Array(n * 3), sp = new Float32Array(n);
  for (let i = 0; i < n; i++) {
    const th = r() * Math.PI * 2, ph = Math.acos(2 * r() - 1), s = 5.5 + 1.5 * r();
    vel[i * 3] = Math.sin(ph) * Math.cos(th) * s; vel[i * 3 + 1] = Math.cos(ph) * s; vel[i * 3 + 2] = Math.sin(ph) * Math.sin(th) * s;
    sp[i] = r();
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  g.setAttribute('color', new THREE.BufferAttribute(col, 3));
  const m = new THREE.PointsMaterial({ size: 0.16, vertexColors: true, transparent: true, blending: THREE.AdditiveBlending,
                                       depthWrite: false, sizeAttenuation: true, fog: false });
  const pts = new THREE.Points(g, m);
  pts.userData.noDepth = true;
  pts.frustumCulled = false;
  scene.add(pts);
  const flashes = bursts.map((b) => { const l = new THREE.PointLight(b.c, 0, 0, 1.6); l.position.copy(b.o); scene.add(l); return l; });
  return (t) => {
    bursts.forEach((b, k) => {
      const age = t - b.t, alive = age > 0 && age < 2.6;
      flashes[k].intensity = alive ? 420 * Math.exp(-age * 5) : 0;
      for (let j = 0; j < per; j++) {
        const i = k * per + j;
        if (!alive) { col[i * 3] = col[i * 3 + 1] = col[i * 3 + 2] = 0; pos[i * 3 + 1] = -100; continue; }
        const d = (1 - Math.exp(-1.6 * age)) / 1.6;                 // drag
        pos[i * 3] = b.o.x + vel[i * 3] * d * b.s;
        pos[i * 3 + 1] = b.o.y + vel[i * 3 + 1] * d * b.s - 1.4 * age * age;
        pos[i * 3 + 2] = b.o.z + vel[i * 3 + 2] * d * b.s;
        const fade = Math.pow(1 - age / 2.6, 1.6) * (0.75 + 0.5 * Math.sin(age * 30 + sp[i] * 40) ** 2);
        const hot = 4.5 * fade * (age < 0.15 ? 2 : 1);
        const c = new THREE.Color(b.c);
        col[i * 3] = c.r * hot; col[i * 3 + 1] = c.g * hot; col[i * 3 + 2] = c.b * hot;
      }
    });
    g.attributes.position.needsUpdate = true;
    g.attributes.color.needsUpdate = true;
  };
}

export async function setup({ renderer, w, h, params = {} }) {
  await L.loadFont('InterBlack', '/fonts/InterDisplay-Black.otf');
  const shot = params.shot || 'wide';
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x060812);
  scene.fog = new THREE.FogExp2(0x0d1120, 0.018);
  const camera = new THREE.PerspectiveCamera(46, w / h, 0.1, 300);
  scene.environment = L.envFrom(renderer, { color: 0x05060a, panels: [
    { pos: [0, 6, -8], size: [6, 2], color: [1.4, 0.8, 0.5] }, { pos: [-6, 8, 4], size: [3, 3], color: [0.6, 0.3, 0.8] }] });

  // ------------------------------------------------------------------------------------------- lights
  scene.add(new THREE.HemisphereLight(0x2a3656, 0x0a0806, 0.45));
  const moon = new THREE.DirectionalLight(0x8094c8, 0.35); moon.position.set(10, 25, 12); scene.add(moon);
  const lamp = new THREE.SpotLight(0xffb066, 260, 0, 0.95, 0.55, 2);     // sodium street lamp: the key light
  lamp.position.set(0.2, 6.2, -2.2);
  lamp.target.position.set(0.2, 0, 1.5);
  lamp.castShadow = true; lamp.shadow.mapSize.set(2048, 2048); lamp.shadow.bias = -0.0005;
  scene.add(lamp, lamp.target);
  const lampFill = new THREE.PointLight(0xffa255, 18, 0, 2); lampFill.position.set(0.2, 6.0, -2.4); scene.add(lampFill);

  // ---------------------------------------------------------------------------------- road and mirror
  const mirror = new L.Reflector(new THREE.PlaneGeometry(40, 14), { textureWidth: w / 2, textureHeight: h / 2,
                                                                     color: 0x707070, clipBias: 0.003 });
  mirror.rotation.x = -Math.PI / 2; mirror.position.set(0, -0.002, 3.5); mirror.userData.noDepth = true;
  scene.add(mirror);
  const road = new THREE.Mesh(new THREE.PlaneGeometry(40, 14), L.pbr(asphaltMaps(), { transparent: true, envMapIntensity: 0.4 }));
  road.rotation.x = -Math.PI / 2; road.position.set(0, 0, 3.5); road.receiveShadow = true; scene.add(road);
  const yardMaps = (() => { const nz = new L.Noise(93); return L.makeMaps(512, (u, v) => {
    const n = nz.fbm(u * 12, v * 12, 5, 12, 12); const c = 0.2 + 0.12 * n;
    return [c * 1.05, c * 0.95, c * 0.8, n, 0.95, 0.7 + 0.3 * n, 0]; }, { normal: 5, repeat: [6, 1] }); })();
  const yard = new THREE.Mesh(new THREE.PlaneGeometry(40, 3.6), L.pbr(yardMaps));
  yard.rotation.x = -Math.PI / 2; yard.position.set(0, 0.01, -4.3); yard.receiveShadow = true; scene.add(yard);

  // ------------------------------------------------------------------------------------------ houses
  const winMat = (c, k) => new THREE.MeshBasicMaterial({ color: new THREE.Color(...c).multiplyScalar(k) });
  const frameMat = new THREE.MeshPhysicalMaterial({ color: 0x2c241c, roughness: 0.6 });
  function house(x0, x1, tint, seed) {
    const g = new THREE.Group(), wd = x1 - x0, cx = (x0 + x1) / 2;
    const body = new THREE.Mesh(new THREE.BoxGeometry(wd, HOUSE_H, 8), L.pbr(plasterMaps(seed, tint)));
    body.position.set(cx, HOUSE_H / 2, FZ - 4); body.castShadow = body.receiveShadow = true; g.add(body);
    const slab = new THREE.Mesh(new THREE.BoxGeometry(wd + 0.3, 0.22, 8.3), L.pbr(plasterMaps(seed + 3, [0.8, 0.78, 0.74])));
    slab.position.set(cx, 3.2, FZ - 4); slab.castShadow = true; g.add(slab);
    const para = new THREE.Mesh(new THREE.BoxGeometry(wd + 0.3, 1.0, 0.18), L.pbr(plasterMaps(seed + 5, tint)));
    para.position.set(cx, HOUSE_H + 0.5, FZ + 0.06); para.castShadow = true; g.add(para);
    const tank = new THREE.Mesh(new THREE.CylinderGeometry(0.62, 0.62, 1.3, 32),
                                new THREE.MeshPhysicalMaterial({ color: 0x0b0b0c, roughness: 0.35, clearcoat: 0.5 }));
    tank.position.set(x1 - 1.0, HOUSE_H + 0.65, FZ - 2.5); tank.castShadow = true; g.add(tank);
    scene.add(g);
    return { g, cx, wd };
  }
  const party = house(-6.2, -0.6, [0.93, 0.83, 0.55], 11);       // pale yellow
  const quiet = house(0.6, 6.2, [0.62, 0.8, 0.68], 21);          // mint green
  const windows = (hs, lit) => {
    const out = [];
    [[1.6, 1.25], [4.8, 1.25]].forEach(([y], fl) => {
      [-1.4, 1.4].forEach((dx, k) => {
        const fr = new THREE.Mesh(new THREE.BoxGeometry(1.5, 1.4, 0.12), frameMat);
        fr.position.set(hs.cx + dx, y, FZ + 0.03); scene.add(fr);
        const pane = new THREE.Mesh(new THREE.PlaneGeometry(1.3, 1.2), lit(fl, k));
        pane.position.set(hs.cx + dx, y, FZ + 0.1); scene.add(pane);
        for (let b = -2; b <= 2; b++) {   // window grill bars
          const bar = new THREE.Mesh(new THREE.BoxGeometry(0.03, 1.2, 0.03), frameMat);
          bar.position.set(hs.cx + dx + b * 0.26, y, FZ + 0.13); scene.add(bar);
        }
        out.push(pane);
      });
    });
    return out;
  };
  const partyPanes = windows(party, (fl, k) => winMat(fl ? [1.0, 0.45, 0.9] : [1.0, 0.7, 0.42], fl ? 1.8 : 1.3));
  const tvTex = tvTexture();
  const quietPanes = windows(quiet, (fl, k) => (fl === 0 && k === 0)
    ? new THREE.MeshBasicMaterial({ map: tvTex, color: new THREE.Color(1.3, 1.35, 1.6) })
    : new THREE.MeshPhysicalMaterial({ color: 0x0a0d14, roughness: 0.08, metalness: 0.1, clearcoat: 1 }));
  const tvGlow = new THREE.PointLight(0x7aa6ff, 6, 6, 2); tvGlow.position.set(quiet.cx - 1.4, 1.6, FZ + 0.6); scene.add(tvGlow);
  // doors
  const doorMaps = (() => { const nz = new L.Noise(94); return L.makeMaps(256, (u, v) => {
    const gr = 0.5 + 0.5 * Math.sin(v * 70 + 5 * nz.fbm(u * 3, v * 3, 4, 3, 3)); const c = 0.22 + 0.1 * gr;
    const panel = (Math.abs(u - 0.5) > 0.42 || Math.abs((v * 3) % 1 - 0.5) > 0.44) ? 0.6 : 1;
    return [c * panel, c * 0.62 * panel, c * 0.36 * panel, gr * 0.3 + (panel < 1 ? -0.4 : 0), 0.55, 0.8 * panel + 0.2, 0];
  }, { normal: 3 }); })();
  [party, quiet].forEach((hs) => {
    const d = new THREE.Mesh(new THREE.BoxGeometry(1.1, 2.2, 0.1), L.pbr(doorMaps));
    d.position.set(hs.cx, 1.1, FZ + 0.06); d.castShadow = true; scene.add(d);
  });
  // compound walls and gates
  const wallMat = L.pbr(plasterMaps(31, [0.8, 0.78, 0.74]));
  const gateMat = new THREE.MeshPhysicalMaterial({ color: 0x1d2a3a, metalness: 0.85, roughness: 0.38 });
  [[-6.2, -0.6], [0.6, 6.2]].forEach(([a, b]) => {
    [[a, (a + b) / 2 - 0.9], [(a + b) / 2 + 0.9, b]].forEach(([p, q]) => {
      const wl = new THREE.Mesh(new THREE.BoxGeometry(q - p, 1.1, 0.22), wallMat);
      wl.position.set((p + q) / 2, 0.55, -2.6); wl.castShadow = wl.receiveShadow = true; scene.add(wl);
    });
    for (let k = 0; k < 13; k++) {
      const bar = new THREE.Mesh(new THREE.BoxGeometry(0.04, 1.3, 0.04), gateMat);
      bar.position.set((a + b) / 2 - 0.85 + k * 0.142, 0.65, -2.6); bar.castShadow = true; scene.add(bar);
    }
    const rail = new THREE.Mesh(new THREE.BoxGeometry(1.8, 0.06, 0.06), gateMat); rail.position.set((a + b) / 2, 1.28, -2.6); scene.add(rail);
  });
  // street lamp pole
  const pole = new THREE.Mesh(new THREE.CylinderGeometry(0.07, 0.1, 6.3, 16), new THREE.MeshPhysicalMaterial({ color: 0x3a3d42, metalness: 0.8, roughness: 0.5 }));
  pole.position.set(0.0, 3.15, -2.3); pole.castShadow = true; scene.add(pole);
  const arm = new THREE.Mesh(new THREE.BoxGeometry(0.08, 0.08, 0.9), pole.material); arm.position.set(0.0, 6.25, -1.9); scene.add(arm);
  const bulb = new THREE.Mesh(new THREE.BoxGeometry(0.34, 0.08, 0.5), winMat([1.0, 0.62, 0.3], 6)); bulb.position.set(0.1, 6.16, -1.55); scene.add(bulb);
  const lampBeam = L.beam({ length: 6.3, radius: 2.4, color: 0xffb066, intensity: 0.09, noiseScale: 0.9 });
  lampBeam.position.set(0.1, 6.12, -1.55); scene.add(lampBeam);

  // scooter at the quiet gate (a simple form: body, seat, wheels, mirror chrome)
  const sc = new THREE.Group();
  const paint = new THREE.MeshPhysicalMaterial({ color: 0x8a1420, roughness: 0.3, clearcoat: 1, clearcoatRoughness: 0.15 });
  const body = new THREE.Mesh(new RoundedBoxGeometry(1.5, 0.55, 0.5, 4, 0.18), paint); body.position.y = 0.55; sc.add(body);
  const seat = new THREE.Mesh(new RoundedBoxGeometry(0.75, 0.12, 0.38, 3, 0.05), new THREE.MeshPhysicalMaterial({ color: 0x101010, roughness: 0.55, sheen: 0.4 }));
  seat.position.set(-0.2, 0.9, 0); sc.add(seat);
  const front = new THREE.Mesh(new RoundedBoxGeometry(0.3, 0.9, 0.42, 3, 0.1), paint); front.position.set(0.68, 0.85, 0); sc.add(front);
  const tyre = new THREE.MeshPhysicalMaterial({ color: 0x0c0c0c, roughness: 0.9 });
  [-0.5, 0.62].forEach((x) => { const wh = new THREE.Mesh(new THREE.TorusGeometry(0.2, 0.08, 12, 24), tyre); wh.position.set(x, 0.24, 0); sc.add(wh); });
  const chrome = new THREE.MeshPhysicalMaterial({ color: 0xdddddd, metalness: 1, roughness: 0.12 });
  const bar = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.025, 0.7, 10), chrome); bar.rotation.x = Math.PI / 2; bar.position.set(0.72, 1.33, 0); sc.add(bar);
  sc.traverse((o) => { o.castShadow = true; });
  sc.position.set(quiet.cx + 1.2, 0, -1.6); sc.rotation.y = 0.35; scene.add(sc);
  // tulsi pot by the quiet door (leaves glow when lit through: transmission)
  const pot = new THREE.Mesh(new THREE.CylinderGeometry(0.28, 0.22, 0.5, 20), L.pbr(plasterMaps(41, [0.72, 0.36, 0.2])));
  pot.position.set(quiet.cx - 1.3, 0.25, FZ + 0.9); scene.add(pot);
  const leafMat = new THREE.MeshPhysicalMaterial({ color: 0x2f7a2a, roughness: 0.5, transmission: 0.35, thickness: 0.08, side: THREE.DoubleSide, sheen: 0.5, sheenColor: 0xa8e080 });
  const lr = L.rng(9);
  for (let k = 0; k < 40; k++) {
    const lf = new THREE.Mesh(new THREE.PlaneGeometry(0.09, 0.14), leafMat);
    lf.position.set(quiet.cx - 1.3 + (lr() - 0.5) * 0.5, 0.55 + lr() * 0.5, FZ + 0.9 + (lr() - 0.5) * 0.5);
    lf.rotation.set(lr() * 3, lr() * 3, lr() * 3); scene.add(lf);
  }

  // ------------------------------------------------------------------------------------- the party terrace
  const TY = HOUSE_H;      // terrace floor
  const bulbsGeo = new THREE.SphereGeometry(0.045, 10, 8);
  const bulbCols = [[1, 0.25, 0.55], [1, 0.75, 0.2], [0.3, 0.8, 1], [0.5, 1, 0.4]];
  const strings = [];
  const addString = (a, b, sag, n) => {
    const mesh = new THREE.InstancedMesh(bulbsGeo, new THREE.MeshBasicMaterial({ color: 0xffffff }), n);
    const m4 = new THREE.Matrix4(), cc = new THREE.Color();
    for (let i = 0; i < n; i++) {
      const u = i / (n - 1), p = new THREE.Vector3().lerpVectors(a, b, u); p.y -= sag * 4 * u * (1 - u);
      m4.makeTranslation(p.x, p.y, p.z); mesh.setMatrixAt(i, m4);
      const c = bulbCols[i % 4]; mesh.setColorAt(i, cc.setRGB(c[0] * 5, c[1] * 5, c[2] * 5));
    }
    mesh.userData.noDepth = false;
    scene.add(mesh); strings.push(mesh);
  };
  addString(new THREE.Vector3(-6.1, TY + 2.6, FZ - 0.1), new THREE.Vector3(-0.7, TY + 2.6, FZ - 0.1), 0.6, 40);
  addString(new THREE.Vector3(-6.1, TY + 2.6, FZ - 0.1), new THREE.Vector3(-3.4, TY + 2.9, FZ - 6), 0.5, 30);
  addString(new THREE.Vector3(-0.7, TY + 2.6, FZ - 0.1), new THREE.Vector3(-3.4, TY + 2.9, FZ - 6), 0.5, 30);
  addString(new THREE.Vector3(-6.1, TY + 1.05, FZ + 0.17), new THREE.Vector3(-0.7, TY + 1.05, FZ + 0.17), 0.0, 46);
  [[-6.1], [-0.7]].forEach(([x]) => {
    const p = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 2.6, 8), frameMat); p.position.set(x, TY + 1.3, FZ - 0.1); scene.add(p);
  });
  const partyLights = [[1, 0.3, 0.7], [1, 0.75, 0.3], [0.35, 0.7, 1]].map((c, k) => {
    const l = new THREE.PointLight(new THREE.Color(...c), 30, 12, 2); l.position.set(-5.2 + k * 1.8, TY + 2.2, FZ - 1.5); scene.add(l); return l;
  });
  // LED sign on the parapet
  const sign = new THREE.Mesh(new THREE.PlaneGeometry(2.2, 0.94), new THREE.MeshBasicMaterial({ map: signTexture(), color: new THREE.Color(3, 3, 3), transparent: true, blending: THREE.AdditiveBlending }));
  sign.position.set(party.cx + 0.5, TY + 0.5, FZ + 0.17); scene.add(sign);
  // speakers
  const spkMat = new THREE.MeshPhysicalMaterial({ color: 0x111113, roughness: 0.7 });
  const coneMat = new THREE.MeshPhysicalMaterial({ color: 0x050505, roughness: 0.35, clearcoat: 0.4 });
  const speakers = [];
  [-5.6, -1.2].forEach((x) => {
    const s = new THREE.Mesh(new RoundedBoxGeometry(0.7, 1.2, 0.6, 3, 0.04), spkMat); s.position.set(x, TY + 0.6, FZ - 0.8); s.castShadow = true; scene.add(s);
    [0.25, -0.2].forEach((y, k) => { const c = new THREE.Mesh(new THREE.CircleGeometry(k ? 0.24 : 0.13, 24), coneMat); c.position.set(x, TY + 0.6 + y, FZ - 0.49); scene.add(c); speakers.push(c); });
  });
  // DJ beams
  const beams = [[1, 0.25, 0.8], [0.3, 0.75, 1], [1, 0.7, 0.25], [0.6, 0.3, 1]].map((c, k) => {
    const b = L.beam({ length: 22, radius: 1.7, color: new THREE.Color(...c), intensity: 0.32, noiseScale: 0.6 });
    b.position.set(-5.4 + k * 1.4, TY + 0.4, FZ - 1.2); scene.add(b); return b;
  });
  // dancers (backlit silhouettes; one of them sways much more than the rest)
  const skin = new THREE.MeshPhysicalMaterial({ color: 0x1a1412, roughness: 0.7, sheen: 0.3 });
  const dancers = [];
  [[-5.1, 0], [-4.3, 1], [-3.5, 2], [-2.7, 3], [-1.9, 4]].forEach(([x, k]) => {
    const d = new THREE.Group();
    const torso = new THREE.Mesh(new THREE.CapsuleGeometry(0.2, 0.62, 6, 12), skin); torso.position.y = 1.0; d.add(torso);
    const head = new THREE.Mesh(new THREE.SphereGeometry(0.15, 16, 12), skin); head.position.y = 1.62; d.add(head);
    const legs = new THREE.Mesh(new THREE.CapsuleGeometry(0.15, 0.6, 6, 10), skin); legs.position.y = 0.42; d.add(legs);
    const arms = [-1, 1].map((s) => { const a = new THREE.Mesh(new THREE.CapsuleGeometry(0.06, 0.55, 4, 8), skin); a.position.set(s * 0.27, 1.15, 0); d.add(a); return a; });
    d.position.set(x, TY, FZ - 2.2 - (k % 2) * 0.9); d.userData = { k, arms }; d.traverse((o) => { o.castShadow = true; });
    scene.add(d); dancers.push(d);
  });

  const fw = fireworks(scene, [
    { o: new THREE.Vector3(-5.5, 17, -16), t: 0.25, c: 0xff4fb0, s: 1.0 },
    { o: new THREE.Vector3(-1.5, 19, -20), t: 1.15, c: 0xffd04a, s: 1.15 },
    { o: new THREE.Vector3(-8.5, 15, -14), t: 2.0, c: 0x55d8ff, s: 0.9 },
    { o: new THREE.Vector3(-3.5, 20, -22), t: 2.9, c: 0x9dff6a, s: 1.2 },
    { o: new THREE.Vector3(-6.5, 18, -18), t: 3.8, c: 0xff6a3a, s: 1.0 },
    { o: new THREE.Vector3(-2.0, 16, -15), t: 4.6, c: 0xc77dff, s: 0.95 },
    { o: new THREE.Vector3(-7.0, 19, -21), t: 5.5, c: 0xffd04a, s: 1.1 },
    { o: new THREE.Vector3(-4.0, 17, -17), t: 6.3, c: 0xff4fb0, s: 1.0 },
  ]);

  // smoke and haze
  const mists = [];
  for (let k = 0; k < 6; k++) {
    const m = L.mistLayer({ w: 26, h: 10, color: k < 3 ? 0x6a5a78 : 0x55627a, opacity: 0.2, scale: 0.16, seed: k * 2.3 });
    m.position.set(-4 + (k % 2) * 3, TY + 3 + (k % 3), FZ - 3 - k * 3); scene.add(m); mists.push(m);
  }
  const low = L.mistLayer({ w: 40, h: 4, color: 0x4a5266, opacity: 0.16, scale: 0.2, seed: 11 }); low.position.set(0, 1.4, -1.0); scene.add(low);
  scene.add(L.dust(600, [[-9, 0.3, -8], [9, 8, 1]], { size: 0.03, color: 0xffd9b0, opacity: 0.5 }));

  const P = L.pipeline(renderer, scene, camera, w, h, {
    exposure: 1.1, focus: 14, aperture: 0.0015, maxblur: 0.012,
    bloom: { strength: 0.75, radius: 0.6, threshold: 1.0 },
    god: { exposure: 0.08, density: 0.6, decay: 0.95, weight: 0.2, threshold: 2.5, tint: new THREE.Color(1, 0.85, 0.75) },
  });
  if (shot === 'party') { P.god.uniforms.exposure.value = 0.04; P.bloom.strength = 0.55; }
  if (params.nopost) { P.god.enabled = false; P.bokeh.enabled = false; P.bloom.enabled = false; }

  const paths = {
    wide: { a: [0.0, 1.6, 12.4], b: [0.0, 1.9, 10.6], la: [0, 5.0, -6], lb: [0, 5.3, -6], f: (t) => 17.0, light: (t) => new THREE.Vector3(-4, 18, -18) },
    party: { a: [-0.8, 10.2, 5.4], b: [-2.0, 9.6, 2.6], la: [-3.4, 7.2, -8.2], lb: [-3.3, 7.4, -8.4], f: (t) => L.lerp(14.6, 11.4, L.ease(t / 6)), light: (t) => new THREE.Vector3(-4, 18, -18) },
    quiet: { a: [0.2, 1.6, 7.4], b: [1.6, 1.9, 1.4], la: [-3.4, 6.2, -6], lb: [2.0, 1.7, -6], f: (t) => L.lerp(15, 7.6, L.smooth(0.3, 3.5, t)), light: (t) => new THREE.Vector3(0.1, 6.1, -1.6) },
  };
  const pth = paths[shot];
  const v3 = (a) => new THREE.Vector3(...a);
  return {
    async render(t) {
      const dur = { wide: 4.0, party: 6.0, quiet: 3.5 }[shot];
      const k = L.ease(t / dur), kl = shot === 'quiet' ? L.ease(L.smooth(0.0, 1.4, t)) : k;
      camera.position.lerpVectors(v3(pth.a), v3(pth.b), k);
      camera.lookAt(new THREE.Vector3().lerpVectors(v3(pth.la), v3(pth.lb), kl));
      camera.updateMatrixWorld();
      const tt = t + (shot === 'party' ? 0.6 : shot === 'quiet' ? 3.0 : 0);   // fireworks time
      fw(tt);
      beams.forEach((b, i) => {
        b.rotation.z = 0.55 * Math.sin(t * (1.3 + 0.2 * i) + i * 1.7);
        b.rotation.x = Math.PI + 0.35 * Math.sin(t * (0.9 + 0.15 * i) + i);
      });
      const beat = Math.pow(0.5 + 0.5 * Math.sin(t * Math.PI * 2 * 2.0), 3);   // 120 bpm
      partyLights.forEach((l, i) => { l.intensity = 22 + 26 * Math.pow(0.5 + 0.5 * Math.sin(t * 8 + i * 2.1), 2); });
      partyPanes.forEach((p, i) => { p.material.color.setHSL((t * 0.15 + i * 0.25) % 1, 0.8, 0.45).multiplyScalar(2.4); });
      speakers.forEach((s) => { s.scale.setScalar(1 + 0.08 * beat); });
      dancers.forEach((d) => {
        const { k: kk, arms } = d.userData, tight = kk === 2;
        const ph = t * Math.PI * 2 * 2.0 + kk * 0.9;
        d.position.y = TY + 0.06 * Math.abs(Math.sin(ph));
        d.rotation.z = tight ? 0.22 * Math.sin(t * 2.3) : 0.05 * Math.sin(ph);
        d.rotation.y = 0.4 * Math.sin(t * 0.8 + kk);
        arms.forEach((a, s) => { a.rotation.z = (s ? -1 : 1) * (tight ? 2.4 : 0.6 + 0.9 * Math.abs(Math.sin(ph + s))); a.position.y = tight ? 1.4 : 1.15; });
      });
      tvTex.draw(t);
      tvGlow.intensity = 4 + 3 * Math.abs(Math.sin(t * 3.1));
      P.setFocus(pth.f(t));
      P.setLight(pth.light(t));
      L.tick(scene, t);
      P.render();
    },
  };
}
