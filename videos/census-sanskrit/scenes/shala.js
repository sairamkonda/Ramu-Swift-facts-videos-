// 3D shots for the census reel's Sanskrit lines: an old Telangana study room (a pathshala corner).
// Lime-plaster walls and a polished red-oxide floor (textures, roughness, normal and baked AO maps; the floor mirrors
// the room: planar reflection), teak shelves stacked with palm-leaf manuscript bundles, some wrapped in red cloth
// (sheen), an open manuscript on an X-shaped reading stand, a tall brass lamp with five flames and a marigold garland
// (emission and bloom; petals let light through: subsurface), morning sun through a barred window (key light with
// shadows, volumetric beams and dust, god rays), focus pulls (depth of field), ACES filmic.
//   shot "words": dolly towards the reading stand, focus from the lamp to the manuscript (Body 1).
//   shot "diyas": the room at dusk, low over the floor, rows of diyas light up from front to back (Body 3).
import * as THREE from 'three';
import * as L from '/tools/three/lib.js';

function plasterMaps() {
  const nz = new L.Noise(301);
  return L.makeMaps(1024, (u, v) => {
    const n = nz.fbm(u * 14, v * 14, 5, 14, 14), d = nz.fbm(u * 3 + 2, v * 3, 4, 3, 3), s = nz.v2(u * 180, v * 180, 180, 180);
    const damp = L.smooth(0.0, 0.18, 0.18 - v) * (0.6 + 0.4 * d);          // darker damp band along the floor
    const c = 0.78 + 0.08 * n - 0.1 * L.smooth(0.55, 0.8, d) - 0.22 * damp;
    let r = c * 0.98, g = c * 0.9, b = c * 0.74;
    const dado = v < 0.16;                                                 // red-oxide skirting
    if (dado) { r = 0.42 + 0.06 * n; g = 0.13 + 0.03 * n; b = 0.09; }
    const ao = 0.6 + 0.4 * L.smooth(0.0, 0.1, v);
    return [r, g, b, n * 0.35 + s * 0.12 + (dado ? 0.3 : 0), dado ? 0.35 : 0.9 - 0.1 * d, ao, 0];
  }, { normal: 4, repeat: [2, 1] });
}

function floorMaps() {
  const nz = new L.Noise(302);
  return L.makeMaps(1024, (u, v) => {
    const n = nz.fbm(u * 12, v * 12, 5, 12, 12), sp = nz.v2(u * 260, v * 260, 260, 260);
    const tu = (u * 5) % 1, tv = (v * 5) % 1, joint = Math.min(tu, 1 - tu, tv, 1 - tv);
    const j = L.smooth(0, 0.01, joint), wear = L.smooth(0.55, 0.85, nz.fbm(u * 4 + 9, v * 4, 4, 4, 4));
    const c = 0.3 + 0.07 * n + 0.08 * wear;
    return [c * 1.15 * (0.6 + 0.4 * j), c * 0.36 * (0.6 + 0.4 * j), c * 0.26 * (0.6 + 0.4 * j),
            j * 0.4 + sp * 0.05, 0.12 + 0.25 * wear + 0.5 * (1 - j), 0.75 + 0.25 * j, 0];
  }, { normal: 2.5, repeat: [2, 2] });
}

function teakMaps() {
  const nz = new L.Noise(303);
  return L.makeMaps(512, (u, v) => {
    const grain = nz.fbm(u * 2, v * 40, 5, 2, 40), ring = 0.5 + 0.5 * Math.sin(v * 90 + grain * 12);
    const c = 0.2 + 0.1 * grain + 0.06 * ring;
    return [c * 1.25, c * 0.72, c * 0.4, ring * 0.3 + grain * 0.2, 0.42 + 0.25 * grain, 0.85 + 0.15 * ring, 0];
  }, { normal: 3 });
}

function brassMaps() {
  const nz = new L.Noise(304);
  return L.makeMaps(256, (u, v) => {
    const n = nz.fbm(u * 10, v * 10, 4, 10, 10), tarnish = L.smooth(0.55, 0.8, n);
    return [0.86 - 0.3 * tarnish, 0.62 - 0.25 * tarnish, 0.24 - 0.1 * tarnish, n * 0.2, 0.22 + 0.35 * tarnish, 1, 1];
  }, { normal: 2 });
}

function leafTexture(seed) {
  // a palm leaf: ochre with fibres, incised lines of script inked dark, two string holes
  const r = L.rng(seed);
  const syl = 'అఆఇకఖగఘచజటడతదధనపబమయరలవశసహక్షశ్రీ'.split('');
  return L.canvasTexture(1024, 96, (g, w, h) => {
    const grd = g.createLinearGradient(0, 0, 0, h);
    grd.addColorStop(0, '#c09a55'); grd.addColorStop(0.5, '#e8cf92'); grd.addColorStop(1, '#b38d4c');
    g.fillStyle = grd; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 90; i++) {
      g.strokeStyle = `rgba(90,60,25,${0.08 + r() * 0.12})`; g.lineWidth = 1;
      const y = r() * h; g.beginPath(); g.moveTo(0, y); g.lineTo(w, y + (r() - 0.5) * 4); g.stroke();
    }
    g.fillStyle = 'rgba(30,16,6,0.9)';
    g.font = '24px NotoTe';
    for (let line = 0; line < 3; line++) {
      let x = 26, s = '';
      while (s.length < 56) s += syl[Math.floor(r() * syl.length)] + (r() < 0.15 ? ' ' : '');
      g.fillText(s, x, 28 + line * 27);
    }
    g.fillStyle = '#2a1a0c';
    for (const hx of [0.3, 0.7]) { g.beginPath(); g.arc(w * hx, h / 2, 6, 0, 6.3); g.fill(); }
    const e = g.createLinearGradient(0, 0, w, 0);
    e.addColorStop(0, 'rgba(60,40,15,0.6)'); e.addColorStop(0.04, 'rgba(0,0,0,0)');
    e.addColorStop(0.96, 'rgba(0,0,0,0)'); e.addColorStop(1, 'rgba(60,40,15,0.6)');
    g.fillStyle = e; g.fillRect(0, 0, w, h);
  });
}

let _brass = null;
function brassLater() { return _brass || (_brass = L.pbr(brassMaps(), { metalness: 1, envMapIntensity: 1.2 })); }

export async function setup({ renderer, w, h, params = {} }) {
  const shot = params.shot || 'words';
  await L.loadFont('NotoTe', '/fonts/NotoSansTelugu-Bold.ttf');
  const dusk = shot === 'diyas';
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(dusk ? 0x050302 : 0x0c0906);
  scene.fog = new THREE.FogExp2(dusk ? 0x070403 : 0x1a120c, 0.05);
  scene.environment = L.envFrom(renderer, { color: 0x120c08, panels: [
    { pos: [-8, 2, -1], size: [3, 3], color: dusk ? [0.5, 0.4, 0.6] : [4, 3.4, 2.6] },
    { pos: [2, 3, 6], size: [4, 3], color: [1.2, 0.8, 0.5] }] });
  scene.environmentIntensity = dusk ? 0.25 : 0.55;
  const camera = new THREE.PerspectiveCamera(38, w / h, 0.05, 40);
  camera.layers.enable(1);
  scene.add(new THREE.HemisphereLight(0x6a5040, 0x1a0c08, dusk ? 0.03 : 0.28));

  // ------------------------------------------------------------------------------------------- room
  const RW = 5, RD = 6, RH = 3.2, ZB = -3;
  const mirror = new L.Reflector(new THREE.PlaneGeometry(RW, RD), { textureWidth: w / 2, textureHeight: h / 2, color: 0x8a7a72 });
  mirror.rotation.x = -Math.PI / 2; mirror.position.set(0, -0.002, 0); mirror.userData.noDepth = true;
  scene.add(mirror);
  if (params.nomirror) mirror.visible = false;
  const reflCam = mirror.getReflectionCamera.bind(mirror);   // the mirror clones the main camera, layers included:
  mirror.getReflectionCamera = (cam) => { const rc = reflCam(cam); rc.layers.disable(1); return rc; };  // skip layer 1
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(RW, RD), L.pbr(floorMaps(), { transparent: true, opacity: 0.72 }));
  floor.rotation.x = -Math.PI / 2; floor.receiveShadow = true;
  scene.add(floor);
  const pm = L.pbr(plasterMaps());
  const back = new THREE.Mesh(new THREE.PlaneGeometry(RW, RH), pm);
  back.position.set(0, RH / 2, ZB); back.receiveShadow = true; scene.add(back);
  // left wall with a window opening (four panels around it)
  const WX = -RW / 2, wz0 = -1.6, wz1 = -0.4, wy0 = 1.05, wy1 = 2.35;
  const lw = (zA, zB, yA, yB) => {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(zB - zA, yB - yA), pm);
    m.rotation.y = Math.PI / 2; m.position.set(WX, (yA + yB) / 2, (zA + zB) / 2); m.receiveShadow = true; m.castShadow = true;
    scene.add(m);
  };
  lw(ZB, wz0, 0, RH); lw(wz1, RD / 2, 0, RH); lw(wz0, wz1, 0, wy0); lw(wz0, wz1, wy1, RH);
  const right = new THREE.Mesh(new THREE.PlaneGeometry(RD, RH), pm);
  right.rotation.y = -Math.PI / 2; right.position.set(RW / 2, RH / 2, 0); right.receiveShadow = true; scene.add(right);
  const ceil = new THREE.Mesh(new THREE.PlaneGeometry(RW, RD), new THREE.MeshStandardMaterial({ color: 0x3a2a1c, roughness: 0.9 }));
  ceil.rotation.x = Math.PI / 2; ceil.position.y = RH; scene.add(ceil);
  const teak = L.pbr(teakMaps());
  // window frame and bars
  const frame = (sx, sy, sz, x, y, z) => { const m = new THREE.Mesh(new THREE.BoxGeometry(sx, sy, sz), teak);
    m.position.set(x, y, z); m.castShadow = true; m.receiveShadow = true; scene.add(m); return m; };
  frame(0.16, 0.1, wz1 - wz0 + 0.2, WX, wy0 - 0.05, (wz0 + wz1) / 2);
  frame(0.16, 0.1, wz1 - wz0 + 0.2, WX, wy1 + 0.05, (wz0 + wz1) / 2);
  for (const z of [wz0 - 0.05, wz1 + 0.05]) frame(0.16, wy1 - wy0 + 0.2, 0.1, WX, (wy0 + wy1) / 2, z);
  for (let k = 1; k < 6; k++) frame(0.035, wy1 - wy0, 0.035, WX, (wy0 + wy1) / 2, wz0 + (wz1 - wz0) * k / 6);
  const sky = new THREE.Mesh(new THREE.PlaneGeometry(2.4, 2.2),
    new THREE.MeshBasicMaterial({ color: dusk ? new THREE.Color(0.25, 0.18, 0.3) : new THREE.Color(3.2, 2.7, 2.0) }));
  sky.rotation.y = Math.PI / 2; sky.position.set(WX - 0.6, (wy0 + wy1) / 2, (wz0 + wz1) / 2); scene.add(sky);

  // sun through the window: key light with shadows of the bars on the floor
  const sun = new THREE.DirectionalLight(0xffd6a0, dusk ? 0.0 : 5.5);
  sun.position.set(WX - 3.0, 3.7, (wz0 + wz1) / 2 + 0.6);
  sun.target.position.set(0.45, 0.38, -0.95);
  sun.castShadow = true; sun.shadow.mapSize.set(1024, 1024);
  Object.assign(sun.shadow.camera, { left: -3, right: 3, top: 3, bottom: -3, near: 0.5, far: 12 });
  sun.shadow.bias = -0.0008; sun.shadow.radius = 3;
  scene.add(sun, sun.target);
  if (true) {
    for (let k = 0; k < (dusk ? 0 : 3); k++) {
      const bm = L.beam({ length: 5.2, radius: 0.55, color: 0xffd9a8, intensity: 0.16, noiseScale: 1.4 });
      bm.position.set(WX - 0.1, wy1 - 0.15 - k * 0.35, wz0 + 0.3 + k * 0.32);
      bm.lookAt(0.55, 0.2, -1.0 + k * 0.15); bm.rotateX(-Math.PI / 2);
      scene.add(bm);
    }
    scene.add(L.dust(900, [[-2.3, 0.1, -2.2], [1.2, 2.6, 1.2]], { size: 0.011, color: 0xffe8c8, opacity: 0.55 }));
  }

  // ----------------------------------------------------------------------------- shelves of manuscripts
  const leafMats = [1, 2, 3, 4].map((s) => new THREE.MeshPhysicalMaterial({ map: leafTexture(s), roughness: 0.62,
    sheen: 0.5, sheenColor: new THREE.Color(0xe0b870), sheenRoughness: 0.6, transmission: 0.12, thickness: 0.02,
    attenuationColor: new THREE.Color(0xc08030), attenuationDistance: 0.05 }));
  const cloth = new THREE.MeshPhysicalMaterial({ color: 0x8a1410, roughness: 0.55, sheen: 1, sheenColor: new THREE.Color(0xff6040),
    sheenRoughness: 0.35 });
  const r = L.rng(33);
  for (let row = 0; row < 4; row++) {
    const y = 0.45 + row * 0.55;
    frame(2.6, 0.045, 0.42, 0.55, y, ZB + 0.22);
    for (let k = 0; k < 7; k++) {
      const x = -0.55 + k * 0.33 + (r() - 0.5) * 0.05;
      const bundle = new THREE.Group();
      const n = 3 + Math.floor(r() * 3);
      const wrapped = r() < 0.18;
      if (wrapped) {
        const b = new THREE.Mesh(new THREE.BoxGeometry(0.31, 0.075, 0.075, 4, 2, 2), cloth);
        const bp = b.geometry.attributes.position;
        for (let i = 0; i < bp.count; i++) { const v = new THREE.Vector3().fromBufferAttribute(bp, i);
          const k = 1 - 0.18 * (Math.abs(v.y) / 0.0375) * (Math.abs(v.z) / 0.0375); bp.setXYZ(i, v.x, v.y * k, v.z * k); }
        b.geometry.computeVertexNormals();
        b.position.y = 0.04; b.castShadow = true; bundle.add(b);
        const knot = new THREE.Mesh(new THREE.TorusGeometry(0.04, 0.005, 6, 16), new THREE.MeshStandardMaterial({ color: 0xd8b060, roughness: 0.6 }));
        knot.rotation.y = Math.PI / 2; knot.position.set(0.06, 0.04, 0); bundle.add(knot);
      } else {
        for (let i = 0; i < n; i++) {
          const leaf = new THREE.Mesh(new THREE.BoxGeometry(0.3, 0.012, 0.045), leafMats[(i + k) % 4]);
          leaf.position.set((r() - 0.5) * 0.01, 0.01 + i * 0.013, 0); leaf.rotation.y = (r() - 0.5) * 0.04;
          leaf.castShadow = true; leaf.receiveShadow = true; bundle.add(leaf);
        }
        const cover = new THREE.Mesh(new THREE.BoxGeometry(0.31, 0.018, 0.05), teak);
        cover.position.y = 0.012 + n * 0.013; cover.castShadow = true; bundle.add(cover);
        const str = new THREE.Mesh(new THREE.TorusGeometry(0.03, 0.003, 6, 16), cloth);
        str.rotation.y = Math.PI / 2; str.position.set(0.05, 0.03, 0); bundle.add(str);
      }
      bundle.position.set(x, y + 0.025, ZB + 0.22 + (r() - 0.5) * 0.08);
      bundle.rotation.y = (r() - 0.5) * 0.2;
      scene.add(bundle);
    }
  }
  for (const x of [-0.77, 1.87]) frame(0.06, 2.3, 0.42, x, 1.15, ZB + 0.22);

  // ------------------------------------------------------------- low teak desk with an open manuscript
  const stand = new THREE.Group();
  const deskTop = new THREE.Mesh(new THREE.BoxGeometry(0.9, 0.05, 0.52), teak);
  deskTop.position.y = 0.36; deskTop.castShadow = true; deskTop.receiveShadow = true; stand.add(deskTop);
  for (const [x, z] of [[-0.4, -0.21], [0.4, -0.21], [-0.4, 0.21], [0.4, 0.21]]) {
    const leg = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.03, 0.34, 12), teak);
    leg.position.set(x, 0.17, z); leg.castShadow = true; stand.add(leg);
  }
  const apron = new THREE.Mesh(new THREE.BoxGeometry(0.84, 0.06, 0.46), teak);
  apron.position.y = 0.31; stand.add(apron);
  const open = new THREE.Group();
  for (let i = 0; i < 7; i++) {                       // leaves fanned out from the left string hole
    const leaf = new THREE.Mesh(new THREE.BoxGeometry(0.5, 0.003, 0.06), leafMats[i % 4]);
    leaf.geometry.translate(0.18, 0, 0);
    leaf.position.set(-0.18, 0.003 * i, 0.0);
    leaf.rotation.y = -0.34 + i * 0.1;
    leaf.castShadow = true; leaf.receiveShadow = true; open.add(leaf);
  }
    const coverA = new THREE.Mesh(new THREE.BoxGeometry(0.52, 0.02, 0.066), teak);
  coverA.position.set(0.0, 0.0, 0.17); coverA.rotation.y = 0.08; coverA.castShadow = true; open.add(coverA);
  const stylus = new THREE.Mesh(new THREE.CylinderGeometry(0.004, 0.0015, 0.2, 10), brassLater());
  stylus.rotation.z = Math.PI / 2; stylus.rotation.y = 0.5; stylus.position.set(0.12, 0.012, -0.16); open.add(stylus);
  const str = new THREE.Mesh(new THREE.TorusGeometry(0.025, 0.002, 6, 24), new THREE.MeshStandardMaterial({ color: 0x3a1a0c, roughness: 0.8 }));
  str.rotation.x = Math.PI / 2; str.position.set(-0.18, 0.02, 0.0); open.add(str);
  open.position.set(0, 0.388, 0); stand.add(open);
  stand.position.set(0.35, 0, -0.9); stand.rotation.y = -0.15;
  scene.add(stand);
  const mat = new THREE.Mesh(new THREE.CircleGeometry(0.55, 40).rotateX(-Math.PI / 2),
    new THREE.MeshPhysicalMaterial({ color: 0x7a2a14, roughness: 0.9, sheen: 0.8, sheenColor: new THREE.Color(0xd06030) }));
  mat.position.set(0.35, 0.004, -0.55); mat.receiveShadow = true; scene.add(mat);

  // ------------------------------------------------------------------------------ brass lamp, five flames
  const brass = brassLater();
  const prof = [[0, 0], [0.2, 0], [0.2, 0.03], [0.12, 0.06], [0.05, 0.1], [0.035, 0.3], [0.05, 0.34], [0.03, 0.38],
                [0.03, 0.95], [0.06, 1.0], [0.035, 1.05], [0.035, 1.18], [0.17, 1.22], [0.19, 1.26], [0.15, 1.25], [0, 1.24]]
    .map(([x, y]) => new THREE.Vector2(x, y));
  const lampG = new THREE.LatheGeometry(prof, 48);
  lampG.setAttribute('uv1', lampG.attributes.uv);
  const lamp = new THREE.Mesh(lampG, brass);
  lamp.castShadow = true; lamp.receiveShadow = true;
  const lampGrp = new THREE.Group();
  lampGrp.add(lamp);
  const flames = [];
  for (let k = 0; k < 5; k++) {
    const a = k / 5 * Math.PI * 2;
    const f = L.flame({ h: 0.075 });
    f.position.set(Math.cos(a) * 0.17, 1.27, Math.sin(a) * 0.17); lampGrp.add(f); flames.push(f);
  }
  const lampLight = new THREE.PointLight(0xff9a40, dusk ? 1.2 : 1.6, 0, 2);
  lampLight.position.set(0, 1.42, 0); lampGrp.add(lampLight);
  scene.add(L.garland([new THREE.Vector3(-0.75, 2.12, ZB + 0.46), new THREE.Vector3(0.55, 2.12, ZB + 0.46),
    new THREE.Vector3(1.85, 2.12, ZB + 0.46)], { sag: 0.35, flower: 0.03, spacing: 0.036, seed: 4 }));
  lampGrp.position.set(-0.75, 0, -1.35);
  scene.add(lampGrp);

  // ---------------------------------------------------------------------- rows of diyas (the "diyas" shot)
  const diyas = [];
  if (dusk) {
    for (let row = 0; row < 7; row++) {
      for (let c = 0; c < 7; c++) {
        const d = L.diya(scene, { light: false, scale: 1.25, flameCore: 1.25, flameColor: 0xff7410, flameH: 0.042 });
        // flames live on layer 1, which the floor mirror's camera skips: a flame reflects as the soft
        // glint its row light makes on the polished floor, not as a hard upside-down cone
        d.userData.flame.traverse((o) => o.layers.set(1));
        d.position.set(-1.35 + c * 0.45 + (row % 2) * 0.12, 0.03, 1.5 - row * 0.42);
        d.rotation.y = r() * 6.28;
        d.userData.row = row;
        d.userData.flame.visible = false;
        diyas.push(d);
      }
    }
  }
  const rowLights = dusk ? [0, 1, 2].map((k) => { const pl = new THREE.PointLight(0xff9440, 0, 0, 2);
    pl.position.set(0.1, 0.22, 1.1 - k * 1.1); scene.add(pl); return pl; }) : [];

  const P = L.pipeline(renderer, scene, camera, w, h, {
    exposure: dusk ? 0.95 : 1.05, focus: 2.5, aperture: 0.005, maxblur: 0.012,
    bloom: { strength: dusk ? 0.38 : 0.45, radius: 0.45, threshold: dusk ? 1.3 : 1.0 },
    god: { exposure: 0.0, density: 0.7, decay: 0.955, weight: 0.35, threshold: 1.2,
           tint: new THREE.Color(1, 0.85, 0.62) },
  });
  if (params.nopost) { P.god.enabled = false; P.bokeh.enabled = false; P.bloom.enabled = false; }

  const sw = new THREE.Vector3(), tmp = new THREE.Vector3();
  const dur = params.dur || 10, lit = params.lit || [0.8, 3.2];
  return {
    async render(t) {
      const k = L.ease(t / dur);
      if (shot === 'words') {
        camera.position.set(L.lerp(0.9, 0.62, k), L.lerp(1.55, 1.08, k), L.lerp(2.7, 0.2, k));
        camera.lookAt(L.lerp(-0.15, 0.46, k), L.lerp(1.05, 0.4, k), L.lerp(-1.1, -0.9, k));
        camera.updateMatrixWorld();
        lampGrp.getWorldPosition(tmp); tmp.y += 1.25;
        const dl = camera.position.distanceTo(tmp);
        stand.getWorldPosition(sw); sw.y += 0.39;
        const ds = camera.position.distanceTo(sw);
        P.setFocus(L.lerp(dl, ds, L.smooth(0.3, 0.65, t / dur)));
        P.setLight(sky.position);
      } else {
        camera.position.set(0.12, L.lerp(1.2, 1.32, k), L.lerp(3.15, 2.75, k));
        camera.lookAt(0, 0.3, -0.5);
        camera.updateMatrixWorld();
        const front = L.smooth(lit[0], lit[1], t);             // 0..1: how far back the lit rows reach
        diyas.forEach((d) => {
          const on = front * 7.6 - d.userData.row > 0;
          d.userData.flame.visible = on;
          if (on) L.flicker(d, t);
        });
        rowLights.forEach((pl, i) => { pl.intensity = 0.7 * L.smooth(i / 3, i / 3 + 0.3, front); });
        P.setFocus(L.lerp(2.2, 3.6, front));
        P.setLight(new THREE.Vector3(-0.75, 1.3, -1.35));
      }
      flames.forEach((f, i) => { f.scale.set(1, 0.92 + 0.12 * Math.sin(t * 13 + i * 2.1) + 0.05 * Math.sin(t * 31 + i), 1);
        f.rotation.z = 0.06 * Math.sin(t * 4 + i); });
      lampLight.intensity = (dusk ? 1.2 : 1.6) * (0.9 + 0.06 * Math.sin(t * 17) + 0.04 * Math.sin(t * 29));
      L.tick(scene, t);
      P.render();
    },
  };
}
