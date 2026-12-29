// 3D shot: a temple-corridor gallery of the six kshetrams ("పది రోజుల్ల ఆరు క్షేత్రాలు, హోటల్, భోజనం అన్నీ కలిపి!").
// Red-ochre lime-plaster walls with sandstone blocks (textures, normal, roughness and AO maps), a polished granite
// floor that mirrors everything (planar reflection), a picture light over each frame with a dusty cone (key light,
// volumetric light), diyas under each frame (emission, bloom), marigold garlands on the frames (subsurface), and
// focus pulled from frame to frame as the camera dollies down the corridor (depth of field). ACES filmic.
// The photos are shown whole and uncropped inside their frames (credits in notes.md and upload.txt).
import * as THREE from 'three';
import * as L from '/tools/three/lib.js';

const PHOTOS = ['puri', 'konark', 'aarti', 'ayodhya', 'sangam', 'deoghar'];

function wallMaps() {
  const nz = new L.Noise(201);
  return L.makeMaps(1024, (u, v) => {
    const n = nz.fbm(u * 16, v * 16, 5, 16, 16), d = nz.fbm(u * 3 + 7, v * 3, 4, 3, 3);
    const dado = v < 0.22;                       // sandstone blocks along the bottom
    let r, g, b, hgt, rough, ao = 1;
    if (dado) {
      const bx = (u * 8 + (Math.floor(v / 0.11) % 2) * 0.5) % 1, by = (v / 0.11) % 1;
      const joint = Math.min(bx, 1 - bx, by * 0.6, (1 - by) * 0.6);
      const j = L.smooth(0.0, 0.03, joint);
      const c = (0.5 + 0.12 * n) * (0.55 + 0.45 * j);
      [r, g, b] = [c * 0.92, c * 0.7, c * 0.5];
      hgt = j * 0.6 + n * 0.2; rough = 0.8; ao = 0.6 + 0.4 * j;
    } else {
      const c = 0.38 + 0.1 * n - 0.08 * L.smooth(0.55, 0.8, d);
      [r, g, b] = [c * 1.05, c * 0.38, c * 0.24];      // red ochre lime wash, patchy
      hgt = n * 0.25; rough = 0.88 - 0.1 * d;
      const band = Math.abs(v - 0.24);
      if (band < 0.012) { hgt = 0.6; ao = 0.8; r = g = b = 0.5; r *= 1; g *= 0.85; b *= 0.6; }
    }
    ao *= 0.55 + 0.45 * L.smooth(0.0, 0.1, v);     // darker where wall meets floor
    return [r, g, b, hgt, rough, ao, 0];
  }, { normal: 4, repeat: [3, 1] });
}

function floorMaps() {
  const nz = new L.Noise(202);
  return L.makeMaps(1024, (u, v) => {
    const n = nz.fbm(u * 20, v * 20, 5, 20, 20), sp = nz.v2(u * 300, v * 300, 300, 300);
    const tu = (u * 4) % 1, tv = (v * 4) % 1, joint = Math.min(tu, 1 - tu, tv, 1 - tv);
    const j = L.smooth(0, 0.012, joint);
    const c = (0.05 + 0.04 * n + (sp > 0.85 ? 0.12 : 0)) * (0.5 + 0.5 * j);
    return [c, c * 0.97, c * 0.94, j * 0.4 + n * 0.05, 0.08 + 0.1 * n + 0.5 * (1 - j), 0.7 + 0.3 * j, 0];
  }, { normal: 3, repeat: [3, 8] });
}

function frameMaps() {
  const nz = new L.Noise(203);
  return L.makeMaps(512, (u, v) => {
    const n = nz.fbm(u * 10, v * 10, 4, 10, 10);
    const groove = 0.5 + 0.5 * Math.sin(v * 80), bead = Math.abs(Math.sin(u * 120)) > 0.7 ? 0.3 : 0;
    const dirt = 0.2 * (1 - groove);
    return [0.9 - dirt, 0.68 - dirt, 0.3 - dirt * 0.5, groove * 0.4 + bead, 0.3 + 0.2 * n + dirt, 1 - 0.4 * (1 - groove), 1];
  }, { normal: 3 });
}

export async function setup({ renderer, w, h, params = {} }) {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x020101);
  scene.fog = new THREE.FogExp2(0x090504, 0.04);
  scene.environment = L.envFrom(renderer, { color: 0x0a0605, panels: [
    { pos: [0, 6, -4], size: [3, 10], color: [1.6, 1.3, 1.0] }, { pos: [-6, 1, 0], size: [2, 4], color: [2.2, 1.2, 0.5] },
    { pos: [6, 1, -3], size: [2, 4], color: [2.2, 1.2, 0.5] }] });
  scene.environmentIntensity = 0.6;
  const camera = new THREE.PerspectiveCamera(40, w / h, 0.05, 60);
  scene.add(new THREE.HemisphereLight(0x40302a, 0x0a0504, 0.25));

  const texs = await Promise.all(PHOTOS.map((p) => L.loadTexture(`/tmp/kashi-train/photos/${p}.jpg`)));

  // ------------------------------------------------------------------------------------ mandapam
  const W = 3.4, H = 4.6, Z0 = 0, LEN = 9;
  const mirror = new L.Reflector(new THREE.PlaneGeometry(W, LEN), { textureWidth: w / 2, textureHeight: h / 2, color: 0x7a7672 });
  mirror.rotation.x = -Math.PI / 2;
  mirror.position.set(0, -0.002, LEN / 2);
  mirror.userData.noDepth = true;
  scene.add(mirror);
  const floor = new THREE.Mesh(new THREE.PlaneGeometry(W, LEN), L.pbr(floorMaps(), { transparent: true, opacity: 0.6 }));
  floor.rotation.x = -Math.PI / 2;
  floor.position.copy(mirror.position);
  floor.receiveShadow = true;
  scene.add(floor);
  const wm = L.pbr(wallMaps());
  for (const sx of [-1, 1]) {
    const wall = new THREE.Mesh(new THREE.PlaneGeometry(LEN, H), wm);
    wall.rotation.y = -sx * Math.PI / 2;
    wall.position.set(sx * W / 2, H / 2, LEN / 2);
    wall.receiveShadow = true;
    scene.add(wall);
  }
  const back = new THREE.Mesh(new THREE.PlaneGeometry(W, H), wm);
  back.position.set(0, H / 2, Z0);
  back.receiveShadow = true;
  scene.add(back);
  // a small jali window high on the back wall: the god-ray source
  const jali = new THREE.Mesh(new THREE.CircleGeometry(0.11, 8), new THREE.MeshBasicMaterial({ color: new THREE.Color(1.7, 1.4, 1.05) }));
  jali.position.set(0, 4.05, Z0 + 0.01);
  scene.add(jali);

  // ------------------------------------------------------------------------- the six framed photos
  const fmat = L.pbr(frameMaps(), { metalness: 1, envMapIntensity: 0.8 });
  const mat = new THREE.MeshStandardMaterial({ color: 0xd9ccb4, roughness: 0.9 });
  const diyas = [];
  const CW = 1.0, CH = 0.82;                    // the cell inside each frame; photos fit inside it uncropped
  PHOTOS.forEach((name, i) => {
    const col = i % 2, row = Math.floor(i / 2);
    const x = (col ? 1 : -1) * 0.62, y = 3.12 - row * 1.06;
    const img = texs[i].image, asp = img.width / img.height;
    let pw = CW - 0.08, ph = pw / asp;
    if (ph > CH - 0.08) { ph = CH - 0.08; pw = ph * asp; }
    const g = new THREE.Group();
    g.position.set(x, y, Z0 + 0.02);
    const board = new THREE.Mesh(new THREE.PlaneGeometry(CW, CH), mat);
    board.position.z = 0.02;
    board.receiveShadow = true;
    g.add(board);
    const photo = new THREE.Mesh(new THREE.PlaneGeometry(pw, ph),
                                 new THREE.MeshStandardMaterial({ map: texs[i], roughness: 0.4, emissive: 0xffffff,
                                                                  emissiveMap: texs[i], emissiveIntensity: 0.3 }));
    photo.position.z = 0.025;
    g.add(photo);
    const b = 0.06;
    [[CW + 2 * b, b, 0, CH / 2 + b / 2], [CW + 2 * b, b, 0, -CH / 2 - b / 2], [b, CH, -CW / 2 - b / 2, 0], [b, CH, CW / 2 + b / 2, 0]]
      .forEach(([fw, fh, fx, fy]) => {
        const m = new THREE.Mesh(new THREE.BoxGeometry(fw, fh, 0.06), fmat);
        m.position.set(fx, fy, 0.03);
        m.castShadow = true;
        g.add(m);
      });
    g.add(L.garland([new THREE.Vector3(-CW / 2 - 0.04, CH / 2 + 0.05, 0.08), new THREE.Vector3(CW / 2 + 0.04, CH / 2 + 0.05, 0.08)],
                    { sag: 0.2, flower: 0.026, spacing: 0.034, seed: 10 + i }));
    scene.add(g);
    const sp = new THREE.SpotLight(0xffe2b8, 2.2, 0, 0.55, 0.6, 2);
    sp.position.set(x * 1.1, y + 0.85, Z0 + 0.9);
    sp.target.position.set(x, y, Z0);
    sp.castShadow = i < 2;
    sp.shadow.mapSize.set(512, 512);
    scene.add(sp, sp.target);
  });
  // two dusty cones from the ceiling onto the grid
  for (const sx of [-1, 1]) {
    const bm = L.beam({ length: 4.4, radius: 0.85, color: 0xffe0b0, intensity: 0.028, noiseScale: 1.6 });
    bm.position.set(sx * 0.62, H - 0.05, Z0 + 1.6);
    bm.lookAt(sx * 0.62, 0.3, Z0 + 0.15);
    bm.rotateX(-Math.PI / 2);
    scene.add(bm);
  }
  // a row of diyas on the floor on both sides, leading the eye to the wall (and giving the focus pull a subject)
  for (let k = 0; k < 9; k++) {
    for (const sx of [-1, 1]) {
      const d = L.diya(scene, { intensity: k < 2 ? 0.3 : 0.18, distance: 0, scale: 1.4, light: k % 2 === 0 });
      d.position.set(sx * (1.25 - 0.02 * k), 0.025, Z0 + 0.6 + k * 0.8);
      d.rotation.y = sx > 0 ? Math.PI : 0;
      diyas.push(d);
    }
  }
  const motes = L.dust(1200, [[-W / 2, 0.2, 0.1], [W / 2, 3.8, 7]], { size: 0.012, color: 0xffe6c0, opacity: 0.5 });
  scene.add(motes);
  for (let k = 0; k < 3; k++) {
    const m = L.mistLayer({ w: W, h: 1.2, color: 0x6b5446, opacity: 0.06, scale: 0.8, seed: 20 + k });
    m.position.set(0, 0.45, 1 + k * 1.8);
    scene.add(m);
  }

  const P = L.pipeline(renderer, scene, camera, w, h, {
    exposure: 1.1, focus: 3, aperture: 0.006, maxblur: 0.013,
    bloom: { strength: 0.5, radius: 0.5, threshold: 1.1 },
    god: { exposure: 0.06, density: 0.55, decay: 0.95, weight: 0.3, threshold: 1.4, tint: new THREE.Color(1, 0.8, 0.55) },
  });
  if (params.nopost) { P.god.enabled = false; P.bokeh.enabled = false; P.bloom.enabled = false; }

  const camA = new THREE.Vector3(0.25, 1.15, 8.6), camB = new THREE.Vector3(0.05, 1.6, 6.6);
  const jw = new THREE.Vector3();
  return {
    async render(t) {
      const k = L.ease(t / 3.4);
      camera.position.lerpVectors(camA, camB, k);
      camera.lookAt(0, 1.95, Z0);
      camera.updateMatrixWorld();
      // rack focus: the nearest diya first, then the wall of photos
      const near = camera.position.distanceTo(diyas[12].position), far = camera.position.z - Z0 + 0.05;
      P.setFocus(L.lerp(near, far, L.smooth(0.35, 1.25, t)));
      jali.getWorldPosition(jw);
      P.setLight(jw);
      diyas.forEach((d) => L.flicker(d, t));
      L.tick(scene, t);
      P.render();
    },
  };
}
