// 3D shot: a Telangana railway platform at night, a train arriving through the mist.
// Wet tiled platform mirroring the lamps (planar reflection), headlight beam and lamp shafts (volumetric light),
// the yellow station board with a Sankranti marigold garland (subsurface petals), focus pulls from the far
// headlight to the board and back to the arriving engine. All textures are generated here.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/addons/geometries/RoundedBoxGeometry.js';
import * as L from '/tools/three/lib.js';

const TRACK_X = -1.7, GAUGE = 1.676, PLAT_Y = 0.9;

function floorMaps() {
  // 9.6 m square of 60 cm concrete tiles, grooves, stains, a yellow safety line, and puddles (shiny, see-through
  // so the mirror below shows: alpha is the reflection mask).
  const nz = new L.Noise(21), nw = new L.Noise(22);
  return L.makeMaps(1536, (u, v) => {
    const tx = u * 16, ty = v * 16, fx = tx - Math.floor(tx), fy = ty - Math.floor(ty);
    const groove = Math.min(L.smooth(0, 0.035, fx), L.smooth(1, 0.965, fx), L.smooth(0, 0.035, fy), L.smooth(1, 0.965, fy));
    const tileId = Math.floor(tx) * 31 + Math.floor(ty) * 17;
    const tint = 0.92 + 0.08 * Math.sin(tileId * 12.9898);
    const n = nz.fbm(u * 24, v * 24, 5, 24, 24), stain = nz.fbm(u * 5 + 3, v * 5, 4, 5, 5);
    const wet = L.smooth(0.585, 0.64, nw.fbm(u * 4, v * 4, 5, 4, 4));
    let c = (0.46 + 0.14 * n) * tint * (0.8 + 0.2 * groove) * (1 - 0.25 * L.smooth(0.55, 0.8, stain));
    let r = c, g = c * 0.98, b = c * 0.95;
    const line = u > 0.07 && u < 0.092;
    if (line) { r = 0.85; g = 0.66; b = 0.08; }
    const dark = 1 - 0.45 * wet;
    const rough = L.lerp(line ? 0.55 : 0.72 + 0.15 * n, 0.04, wet);
    return [r * dark, g * dark, b * dark, groove * 0.6 + n * 0.25 + (line ? 0.15 : 0), rough,
            0.75 + 0.25 * groove, 0, 1 - 0.6 * wet];
  }, { normal: 5, repeat: [8 / 9.6, 135 / 9.6] });
}

function liveryMaps(kind) {
  // Engine and coach paint: bands keyed to height (v), panel seams, grime towards the bottom, a little gloss.
  const nz = new L.Noise(kind === 'loco' ? 31 : 32);
  return L.makeMaps(512, (u, v) => {
    const n = nz.fbm(u * 10, v * 10, 4, 10, 10);
    let col;
    if (kind === 'loco') {
      col = v < 0.22 ? [0.12, 0.12, 0.13] : v < 0.30 ? [0.93, 0.62, 0.1] : v < 0.36 ? [0.95, 0.92, 0.84]
        : v < 0.84 ? [0.42, 0.06, 0.06] : [0.55, 0.56, 0.58];
    } else {
      col = v < 0.2 ? [0.14, 0.13, 0.13] : v < 0.3 ? [0.75, 0.28, 0.05] : v < 0.38 ? [0.96, 0.9, 0.78]
        : v < 0.82 ? [0.96, 0.55, 0.12] : [0.7, 0.7, 0.7];
    }
    const seam = Math.abs(((u * 12) % 1) - 0.5) > 0.494 ? 1 : 0;
    const grime = (1 - L.smooth(0.0, 0.45, v)) * 0.35 * n;
    const c = col.map((x) => x * (1 - grime) * (1 - 0.3 * seam) * (0.92 + 0.12 * n));
    return [...c, n * 0.2 - seam * 0.5, 0.32 + 0.3 * n + grime, 1 - 0.5 * seam, 0.15];
  }, { normal: 3 });
}

function coachWindows() {
  return L.canvasTexture(1024, 256, (g, w, h) => {
    g.fillStyle = '#000'; g.fillRect(0, 0, w, h);
    for (let i = 0; i < 13; i++) {
      const x = 40 + i * 76;
      const warm = (i * 37) % 5 === 0 ? '#6b4a20' : '#ffd590';
      g.fillStyle = warm; g.fillRect(x, h * 0.42, 44, h * 0.2);
    }
  });
}

function boardTexture() {
  return L.canvasTexture(1600, 560, (g, w, h) => {
    g.fillStyle = '#f2c511'; g.fillRect(0, 0, w, h);
    g.strokeStyle = '#141414'; g.lineWidth = 18; g.strokeRect(22, 22, w - 44, h - 44);
    g.fillStyle = '#111'; g.textAlign = 'center'; g.textBaseline = 'middle';
    g.font = '215px TeluguBold'; g.fillText('సికింద్రాబాద్', w / 2, h * 0.5);
    g.font = '700 84px InterBold'; g.fillText('SECUNDERABAD', w / 2, h * 0.84);
  });
}

export async function setup({ renderer, w, h, params = {} }) {
  await L.loadFont('TeluguBold', '/fonts/NotoSansTelugu-Bold.ttf');
  await L.loadFont('InterBold', '/fonts/Inter-Bold.otf');
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x05070c);
  scene.fog = new THREE.FogExp2(0x0b1018, 0.022);
  const camera = new THREE.PerspectiveCamera(44, w / h, 0.1, 400);

  // ---------------------------------------------------------------------------------------------- lights
  scene.add(new THREE.HemisphereLight(0x22324a, 0x0a0a0a, 0.35));
  const moon = new THREE.DirectionalLight(0x6f86b8, 0.25);
  moon.position.set(-20, 30, 10);
  scene.add(moon);

  // --------------------------------------------------------------------------------- platform and mirror
  const mirror = new L.Reflector(new THREE.PlaneGeometry(8, 135), { textureWidth: w / 2, textureHeight: h / 2,
                                                                      color: 0x6a6a6a, clipBias: 0.003 });
  mirror.rotation.x = -Math.PI / 2;
  mirror.position.set(4, PLAT_Y - 0.002, -57.5);
  mirror.userData.noDepth = true;
  scene.add(mirror);
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(8, 135),
                               L.pbr(floorMaps(), { transparent: true, envMapIntensity: 0.5 }));
  floor.rotation.x = -Math.PI / 2;
  floor.position.set(4, PLAT_Y, -57.5);
  floor.receiveShadow = true;
  scene.add(floor);

  const edgeMaps = (() => { const nz = new L.Noise(41); return L.makeMaps(512, (u, v) => {
    const n = nz.fbm(u * 40, v * 3, 5, 40, 3), ao = 0.45 + 0.55 * L.smooth(0.0, 0.7, v);
    const c = (0.42 + 0.15 * n) * ao, band = v > 0.86 ? 1.15 : 1;
    return [c * band, c * 0.97 * band, c * 0.92 * band, n * 0.5, 0.85, ao, 0];
  }, { normal: 4, repeat: [20, 1] }); })();
  const edge = new THREE.Mesh(new THREE.PlaneGeometry(135, PLAT_Y), L.pbr(edgeMaps));
  edge.rotation.y = -Math.PI / 2;
  edge.position.set(0, PLAT_Y / 2, -57.5);
  edge.receiveShadow = true;
  scene.add(edge);

  // ------------------------------------------------------------------------------------- track and ballast
  const ballastMaps = (() => { const nz = new L.Noise(51); return L.makeMaps(1024, (u, v) => {
    const s = nz.ridged(u * 64, v * 64, 3, 64, 64), n = nz.fbm(u * 8, v * 8, 4, 8, 8);
    const c = 0.22 + 0.22 * s * (0.8 + 0.4 * n);
    return [c * 0.95, c * 0.9, c * 0.85, s, 0.9 - 0.2 * s, 0.4 + 0.6 * s, 0];
  }, { normal: 8, repeat: [1.2, 34] }); })();
  const ballast = new THREE.Mesh(new THREE.PlaneGeometry(4.6, 140), L.pbr(ballastMaps));
  ballast.rotation.x = -Math.PI / 2;
  ballast.position.set(TRACK_X, 0.02, -60);
  ballast.receiveShadow = true;
  scene.add(ballast);
  const sleeperMaps = (() => { const nz = new L.Noise(52); return L.makeMaps(256, (u, v) => {
    const n = nz.fbm(u * 6, v * 6, 4, 6, 6); const c = 0.48 + 0.18 * n;
    return [c, c * 0.97, c * 0.92, n, 0.9, 0.7 + 0.3 * n, 0];
  }, { normal: 3 }); })();
  const nSl = 230, sl = new THREE.InstancedMesh(new THREE.BoxGeometry(2.75, 0.18, 0.26), L.pbr(sleeperMaps), nSl);
  const m4 = new THREE.Matrix4();
  for (let i = 0; i < nSl; i++) { m4.makeTranslation(TRACK_X, 0.1, 8 - i * 0.6); sl.setMatrixAt(i, m4); }
  sl.receiveShadow = true;
  scene.add(sl);
  const railMat = new THREE.MeshPhysicalMaterial({ color: 0x9a9894, metalness: 1, roughness: 0.22 });
  for (const s of [-1, 1]) {
    const rail = new THREE.Mesh(new THREE.BoxGeometry(0.075, 0.16, 145), railMat);
    rail.position.set(TRACK_X + s * GAUGE / 2, 0.27, -62);
    rail.castShadow = true;
    scene.add(rail);
  }

  // ------------------------------------------------------------------------------ canopy, pillars, lamps
  const roofMaps = (() => { const nz = new L.Noise(61); return L.makeMaps(512, (u, v) => {
    const corr = 0.5 + 0.5 * Math.sin(u * Math.PI * 2 * 24), n = nz.fbm(u * 6, v * 6, 4, 6, 6);
    const rust = L.smooth(0.6, 0.8, nz.fbm(u * 3 + 7, v * 3, 4, 3, 3));
    const c = 0.34 + 0.1 * n;
    return [L.lerp(c * 0.85, 0.32, rust), L.lerp(c * 0.92, 0.18, rust), L.lerp(c * 0.88, 0.1, rust), corr * 0.8,
            0.55 + 0.35 * rust, 0.6 + 0.4 * corr, 0.6 * (1 - rust)];
  }, { normal: 4, repeat: [2, 30] }); })();
  const roof = new THREE.Mesh(new THREE.PlaneGeometry(9.5, 135), L.pbr(roofMaps, { side: THREE.DoubleSide }));
  roof.rotation.x = Math.PI / 2;
  roof.position.set(3.75, 5.4, -57.5);
  roof.receiveShadow = true;
  scene.add(roof);
  const pillarMaps = (() => { const nz = new L.Noise(62); return L.makeMaps(256, (u, v) => {
    const n = nz.fbm(u * 4, v * 16, 4, 4, 16);
    const base = v < 0.2 ? [0.42, 0.08, 0.06] : [0.86, 0.8, 0.68];
    const ao = 0.55 + 0.45 * L.smooth(0, 0.25, v);
    return [...base.map((x) => x * (0.85 + 0.2 * n) * ao), n * 0.3, 0.6 + 0.2 * n, ao, 0];
  }, { normal: 2 }); })();
  const pillarGeo = new THREE.CylinderGeometry(0.17, 0.2, 5.4 - PLAT_Y, 24);
  const nP = 16, pillars = new THREE.InstancedMesh(pillarGeo, L.pbr(pillarMaps), nP);
  for (let i = 0; i < nP; i++) {
    m4.makeTranslation(4.6, PLAT_Y + (5.4 - PLAT_Y) / 2, -3 - i * 8);
    pillars.setMatrixAt(i, m4);
  }
  pillars.castShadow = pillars.receiveShadow = true;
  scene.add(pillars);
  const beams = new THREE.InstancedMesh(new THREE.BoxGeometry(9.5, 0.3, 0.2),
                                        new THREE.MeshPhysicalMaterial({ color: 0x3b3f44, roughness: 0.5, metalness: 0.6 }), nP);
  for (let i = 0; i < nP; i++) { m4.makeTranslation(3.75, 5.25, -3 - i * 8); beams.setMatrixAt(i, m4); }
  scene.add(beams);
  const tubeMat = new THREE.MeshBasicMaterial({ color: new THREE.Color(3.2, 2.6, 1.7) });
  const nL = 16, tubes = new THREE.InstancedMesh(new THREE.BoxGeometry(0.09, 0.06, 1.3), tubeMat, nL);
  for (let i = 0; i < nL; i++) { m4.makeTranslation(2.1, 5.0, -7 - i * 8); tubes.setMatrixAt(i, m4); }
  scene.add(tubes);
  const lampLights = [];
  for (let i = 0; i < 4; i++) {
    const pl = new THREE.PointLight(0xffc98a, 14, 0, 2);
    pl.position.set(2.1, 4.85, -7 - i * 8);
    scene.add(pl);
    lampLights.push(pl);
    const b = L.beam({ length: 4.2, radius: 1.6, color: 0xffcf96, intensity: 0.09, noiseScale: 1.2 });
    b.position.set(2.1, 4.95, -7 - i * 8);
    scene.add(b);
  }

  // ------------------------------------------------------------------------- station board with garland
  const board = new THREE.Group();
  const nzb = new L.Noise(71);
  const boardMaps = L.makeMaps(256, (u, v) => { const n = nzb.fbm(u * 6, v * 3, 4, 6, 3);
    return [1, 1, 1, n * 0.3, 0.35 + 0.3 * n, 0.85 + 0.15 * n, 0]; }, { normal: 2 });
  const panel = new THREE.Mesh(new THREE.BoxGeometry(3.3, 1.15, 0.06), [
    new THREE.MeshPhysicalMaterial({ color: 0x222222 }), new THREE.MeshPhysicalMaterial({ color: 0x222222 }),
    new THREE.MeshPhysicalMaterial({ color: 0x222222 }), new THREE.MeshPhysicalMaterial({ color: 0x222222 }),
    new THREE.MeshPhysicalMaterial({ map: boardTexture(), normalMap: boardMaps.normalMap, roughnessMap: boardMaps.ormMap,
                                     aoMap: boardMaps.ormMap, roughness: 1, emissive: 0x352a00, emissiveIntensity: 0.4 }),
    new THREE.MeshPhysicalMaterial({ color: 0x333333 }),
  ]);
  panel.castShadow = true;
  board.add(panel);
  const postMat = new THREE.MeshPhysicalMaterial({ color: 0x2a2d31, metalness: 0.8, roughness: 0.45 });
  for (const s of [-1, 1]) {
    const post = new THREE.Mesh(new THREE.CylinderGeometry(0.05, 0.05, 2.9, 12), postMat);
    post.position.set(s * 1.4, -1.0, -0.06);
    post.castShadow = true;
    board.add(post);
  }
  const top = 0.6;
  const gl = L.garland([new THREE.Vector3(-1.62, top, 0.06), new THREE.Vector3(1.62, top, 0.06)],
                       { sag: 0.12, flower: 0.034, spacing: 0.05, seed: 3 });
  board.add(gl);
  for (let k = 0; k < 7; k++) {
    const x = -1.5 + k * 0.5;
    const yTop = top - 0.12 * 0.5 * 4 * ((x + 1.62) / 3.24) * (1 - (x + 1.62) / 3.24) * 3.24 * 0.5;
    board.add(L.garland([new THREE.Vector3(x, yTop, 0.07), new THREE.Vector3(x, yTop - 0.16, 0.07)],
                        { sag: 0, flower: 0.03, spacing: 0.048, seed: 10 + k, colors: [0xff9500, 0xffc400] }));
  }
  const leafMat = new THREE.MeshPhysicalMaterial({ color: 0x2f6b1f, roughness: 0.45, transmission: 0.25, thickness: 0.1,
                                                   side: THREE.DoubleSide, sheen: 0.4, sheenColor: 0x9fd870 });
  const leafGeo = new THREE.PlaneGeometry(0.08, 0.16);
  for (let k = 0; k < 12; k++) {
    const leaf = new THREE.Mesh(leafGeo, leafMat);
    leaf.position.set(-1.45 + k * 0.265, top - 0.1 - 0.02 * Math.sin(k), 0.09);
    leaf.rotation.z = 0.15 * Math.sin(k * 2.3);
    board.add(leaf);
  }
  board.position.set(3.05, PLAT_Y + 2.35, -10.5);
  board.rotation.y = -0.78;
  scene.add(board);
  const boardLight = new THREE.SpotLight(0xffe0b0, 40, 0, 0.6, 0.6, 2);
  boardLight.position.set(3.0, 5.0, -6.4);
  boardLight.target = panel;
  scene.add(boardLight);

  // --------------------------------------------------------------------------------- chai bandi, signals
  const kiosk = new THREE.Group();
  const woodMaps = (() => { const nz = new L.Noise(81); return L.makeMaps(256, (u, v) => {
    const g = 0.5 + 0.5 * Math.sin(v * 80 + 6 * nz.fbm(u * 3, v * 3, 4, 3, 3)), n = nz.fbm(u * 8, v * 30, 3, 8, 30);
    const c = 0.3 + 0.12 * g + 0.08 * n;
    return [c * 1.0, c * 0.62, c * 0.36, g * 0.3, 0.7, 0.8 + 0.2 * g, 0];
  }, { normal: 3 }); })();
  const kb = new THREE.Mesh(new THREE.BoxGeometry(1.8, 1.1, 1.2), L.pbr(woodMaps));
  kb.position.y = 0.55;
  kiosk.add(kb);
  const awn = new THREE.Mesh(new THREE.PlaneGeometry(2.2, 1.0),
                             new THREE.MeshPhysicalMaterial({ color: 0xc23b22, roughness: 0.7, transmission: 0.3, thickness: 0.05,
                                                              side: THREE.DoubleSide, sheen: 0.5, sheenColor: 0xff9a70 }));
  awn.position.set(0, 2.25, 0.5); awn.rotation.x = -1.0;
  kiosk.add(awn);
  const bulb = new THREE.Mesh(new THREE.SphereGeometry(0.06, 16, 12), new THREE.MeshBasicMaterial({ color: new THREE.Color(4, 2.6, 1.2) }));
  bulb.position.set(0, 1.95, 0.4);
  kiosk.add(bulb);
  const kl = new THREE.PointLight(0xffa24a, 6, 0, 2); kl.position.set(0, 1.9, 0.5); kiosk.add(kl);
  const kettle = new THREE.Mesh(new THREE.CylinderGeometry(0.12, 0.16, 0.3, 20),
                                new THREE.MeshPhysicalMaterial({ color: 0xb08d57, metalness: 1, roughness: 0.3 }));
  kettle.position.set(-0.4, 1.25, 0.2); kiosk.add(kettle);
  kiosk.position.set(6.6, PLAT_Y, -27);
  kiosk.rotation.y = -0.9;
  scene.add(kiosk);
  const sigMat = (c) => new THREE.MeshBasicMaterial({ color: new THREE.Color(...c) });
  [[-5.5, 4.2, -70, [9, 0.4, 0.2]], [-6.1, 4.6, -95, [0.3, 7, 1.5]], [3, 6.5, -110, [6, 4, 1]]].forEach(([x, y, z, c]) => {
    const s = new THREE.Mesh(new THREE.SphereGeometry(0.12, 12, 8), sigMat(c)); s.position.set(x, y, z); scene.add(s);
  });

  // ------------------------------------------------------------------------------------------- the train
  const train = new THREE.Group();
  const locoMaps = liveryMaps('loco'), coachMaps = liveryMaps('coach');
  const loco = new THREE.Mesh(new RoundedBoxGeometry(3.1, 3.7, 19, 4, 0.3),
                              L.pbr(locoMaps, { metalness: 0.15, clearcoat: 0.6, clearcoatRoughness: 0.35 }));
  loco.position.set(0, 1.15 + 1.85, -9.5);
  loco.castShadow = true;
  train.add(loco);
  const glass = new THREE.MeshPhysicalMaterial({ color: 0x0a0d12, roughness: 0.05, metalness: 0.2, clearcoat: 1 });
  for (const s of [-1, 1]) {
    const win = new THREE.Mesh(new THREE.PlaneGeometry(1.15, 0.75), glass);
    win.position.set(s * 0.68, 3.75, 0.02);
    train.add(win);
  }
  const head = new THREE.Mesh(new THREE.CircleGeometry(0.2, 32), new THREE.MeshBasicMaterial({ color: new THREE.Color(7, 6.4, 5.2), fog: false }));
  head.position.set(0, 4.4, 0.04);
  train.add(head);
  for (const s of [-1, 1]) {
    const mk = new THREE.Mesh(new THREE.CircleGeometry(0.09, 20), new THREE.MeshBasicMaterial({ color: new THREE.Color(1.9, 1.6, 1.2) }));
    mk.position.set(s * 1.15, 1.8, 0.04);
    train.add(mk);
  }
  const bogieMat = new THREE.MeshPhysicalMaterial({ color: 0x111214, roughness: 0.6, metalness: 0.7 });
  [-3, -16].forEach((z) => { const bg = new THREE.Mesh(new THREE.BoxGeometry(2.6, 0.8, 3.6), bogieMat); bg.position.set(0, 0.7, z); train.add(bg); });
  const winTex = coachWindows();
  for (let k = 0; k < 4; k++) {
    const coach = new THREE.Mesh(new RoundedBoxGeometry(3.0, 3.4, 21.5, 3, 0.25),
                                 L.pbr(coachMaps, { metalness: 0.1, clearcoat: 0.4, emissiveMap: winTex,
                                                    emissive: new THREE.Color(1.6, 1.25, 0.8) }));
    coach.position.set(0, 1.1 + 1.7, -19.6 - k * 22.3 - 10.75);
    coach.castShadow = true;
    train.add(coach);
  }
  const headlight = new THREE.SpotLight(0xfff0d6, 520, 0, 0.32, 0.55, 2);
  headlight.position.set(0, 4.4, 0.3);
  headlight.castShadow = true;
  headlight.shadow.mapSize.set(2048, 2048);
  headlight.shadow.bias = -0.0004;
  headlight.shadow.camera.near = 0.5;
  headlight.shadow.camera.far = 150;
  const hlTarget = new THREE.Object3D(); hlTarget.position.set(0.6, 1.2, 40);
  train.add(hlTarget);
  headlight.target = hlTarget;
  train.add(headlight);
  const hb = L.beam({ length: 46, radius: 7.5, color: 0xfff1d8, intensity: 0.24, noiseScale: 0.5 });
  hb.position.set(0, 4.4, 0.2);
  hb.rotation.x = -Math.PI / 2 - 0.045;    // point along +Z (towards the camera), dipping slightly
  train.add(hb);
  train.position.x = TRACK_X;
  scene.add(train);

  // ------------------------------------------------------------------------------------ mist and motes
  const mists = [];
  for (let k = 0; k < 7; k++) {
    const m = L.mistLayer({ w: 22, h: 6.5, color: 0x6c7c92, opacity: 0.22, scale: 0.22, seed: k * 1.7 });
    m.position.set(-0.5 + (k % 2) * 2, 2.4, -12 - k * 11);
    scene.add(m);
    mists.push(m);
  }
  const low = L.mistLayer({ w: 30, h: 30, color: 0x7b8aa0, opacity: 0.12, scale: 0.18, seed: 9 });
  low.rotation.x = -Math.PI / 2; low.position.set(-1, 0.45, -30);
  scene.add(low);
  const motes = L.dust(1600, [[-6, 0.3, -60], [6, 6, 6]], { size: 0.035, color: 0xdfe7ff, opacity: 0.55 });
  scene.add(motes);

  const P = L.pipeline(renderer, scene, camera, w, h, {
    exposure: 1.05, focus: 30, aperture: 0.0016, maxblur: 0.014,
    bloom: { strength: 0.55, radius: 0.55, threshold: 1.0 },
    god: { exposure: 0.1, density: 0.55, decay: 0.955, weight: 0.3, threshold: 3.0, tint: new THREE.Color(1, 0.92, 0.8) },
  });

  if (params.nopost) { P.god.enabled = false; P.bokeh.enabled = false; P.bloom.enabled = false; }
  if (params.nogod) P.god.enabled = false;
  if (params.nobokeh) P.bokeh.enabled = false;
  if (params.nobloom) P.bloom.enabled = false;
  if (params.novol) scene.traverse((o) => { if (o.userData.noDepth && !(o === mirror)) o.visible = false; });
  if (params.nomirror) mirror.visible = false;
  const camA = new THREE.Vector3(2.9, 2.05, 5.5), camB = new THREE.Vector3(2.5, 1.95, 2.4);
  const lookA = new THREE.Vector3(-1.6, 2.6, -60), lookB = new THREE.Vector3(-1.9, 2.8, -28);
  const hw = new THREE.Vector3(), bw = new THREE.Vector3();
  return {
    async render(t) {
      // train: from far in the mist, decelerating to a stop with its nose just past the board
      const u = L.clamp(t / 5.3);
      const zFront = L.lerp(-150, -15.5, 1 - Math.pow(1 - u, 2.4));
      train.position.z = zFront;
      train.position.y = 0.012 * Math.sin(t * 23) * (1 - u);
      const k = L.ease(t / 6.2);
      camera.position.lerpVectors(camA, camB, k);
      camera.lookAt(new THREE.Vector3().lerpVectors(lookA, lookB, k));
      camera.updateMatrixWorld();
      head.getWorldPosition(hw);
      panel.getWorldPosition(bw);
      const dTrain = camera.position.distanceTo(hw), dBoard = camera.position.distanceTo(bw);
      // focus: the far headlight, then the board ("మన స్టేషన్"), then back to the arriving engine
      const toBoard = L.smooth(1.45, 2.0, t) * (1 - L.smooth(3.1, 3.7, t));
      P.setFocus(L.lerp(dTrain, dBoard, toBoard));
      P.setLight(hw);
      P.god.uniforms.exposure.value = 0.1 * (0.6 + 0.4 * L.smooth(0, 3, t));
      lampLights.forEach((l, i) => { l.intensity = 14 * (0.97 + 0.03 * Math.sin(t * 50 + i)); });
      L.tick(scene, t);
      P.render();
    },
  };
}
