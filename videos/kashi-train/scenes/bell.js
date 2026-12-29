// 3D shot: a brass temple bell swinging in a dark granite mandapam ("మరి అయోధ్య రామయ్య దర్శనం ఎప్పుడు?").
// Morning light through a stone jali (key light, god rays and dusty shafts), diyas on a ledge (emission, bloom,
// out-of-focus bokeh), a marigold garland on the chain (subsurface petals), carved granite (normal and AO maps),
// a polished black floor mirroring it all. The bell stays sharp; the diyas and the window fall out of focus.
import * as THREE from 'three';
import * as L from '/tools/three/lib.js';

function granite(seed, { dark = 0.16, carve = null, rep = [1, 1], polish = 0.4 } = {}) {
  const nz = new L.Noise(seed);
  return L.makeMaps(1024, (u, v) => {
    const n = nz.fbm(u * 30, v * 30, 5, 30, 30), sp = nz.v2(u * 220, v * 220, 220, 220);
    const fleck = sp > 0.82 ? 0.25 : sp < 0.12 ? -0.06 : 0;
    let hgt = n * 0.15, ao = 1;
    if (carve) { const c = carve(u, v); hgt += c; ao = 0.55 + 0.45 * L.clamp(c * 3 + 0.4); }
    const c = (dark + 0.08 * n + fleck) * ao;
    return [c * 1.02, c, c * 0.96, hgt, L.clamp(polish + 0.25 * n - fleck), ao, 0];
  }, { normal: 6, repeat: rep });
}

function brassMaps() {
  const nz = new L.Noise(91);
  return L.makeMaps(512, (u, v) => {
    const sc = nz.v2(u * 300, v * 6, 300, 6), n = nz.fbm(u * 8, v * 8, 4, 8, 8);
    const scratch = sc > 0.8 ? (sc - 0.8) * 4 : 0;
    const ring = 0.5 + 0.5 * Math.sin(v * 140);
    const patina = L.smooth(0.62, 0.8, nz.fbm(u * 5 + 3, v * 5, 4, 5, 5));
    const col = [L.lerp(0.86, 0.36, patina), L.lerp(0.62, 0.42, patina), L.lerp(0.28, 0.3, patina)];
    return [...col.map((x) => x * (0.9 + 0.1 * n)), ring * 0.08 - scratch * 0.2, 0.18 + 0.25 * n + 0.3 * patina + 0.2 * scratch,
            1 - 0.3 * patina, 1 - 0.6 * patina];
  }, { normal: 2.5 });
}

function jaliTexture() {
  // the stone screen's openings glowing with morning sky (emissive), a lattice of eight-point stars
  return L.canvasTexture(512, 768, (g, w, h) => {
    g.fillStyle = '#000'; g.fillRect(0, 0, w, h);
    g.fillStyle = '#fff';
    const s = 64;
    for (let y = s / 2; y < h; y += s) {
      for (let x = s / 2; x < w; x += s) {
        g.save(); g.translate(x, y);
        for (let k = 0; k < 2; k++) { g.rotate(Math.PI / 4); g.fillRect(-17, -17, 34, 34); }
        g.restore();
      }
    }
  }, false);
}

export async function setup({ renderer, w, h, params = {} }) {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x020203);
  scene.fog = new THREE.FogExp2(0x0a0806, 0.05);
  const camera = new THREE.PerspectiveCamera(38, w / h, 0.05, 60);
  scene.add(new THREE.HemisphereLight(0x3a4250, 0x0d0906, 0.18));
  scene.environment = L.envFrom(renderer, { color: 0x080605, panels: [
    { pos: [-6, 5, -8], size: [3, 4], color: [6, 5.4, 4.4] }, { pos: [-4, -1, 6], size: [6, 1.2], color: [3, 1.6, 0.6] },
    { pos: [7, 2, 4], size: [4, 6], color: [0.5, 0.42, 0.36] }, { pos: [0, 9, 0], size: [8, 8], color: [0.25, 0.22, 0.2] }] });
  scene.environmentIntensity = 0.9;

  // ------------------------------------------------------------------------------------- floor and mirror


  // ---------------------------------------------------------------------- back wall with the glowing jali
  const wallMaps = granite(102, { dark: 0.2, rep: [3, 2], polish: 0.65,
    carve: (u, v) => { const b = Math.abs(((v * 6) % 1) - 0.5); return b > 0.46 ? -0.3 : 0; } });
  const wall = new THREE.Mesh(new THREE.PlaneGeometry(8, 5), L.pbr(wallMaps));
  wall.position.set(0, 2.5, -1.6);
  wall.receiveShadow = true;
  scene.add(wall);
  const jali = new THREE.Mesh(new THREE.PlaneGeometry(0.5, 0.75),
                              new THREE.MeshBasicMaterial({ color: new THREE.Color(2.6, 2.35, 2.0), map: jaliTexture(), fog: false }));
  jali.position.set(-1.35, 3.05, -1.58);
  scene.add(jali);
  const sun = new THREE.SpotLight(0xfff0d8, 70, 0, 0.42, 0.7, 2);
  sun.position.set(-1.35, 3.05, -1.5);
  sun.target.position.set(0.2, 1.9, 0.6);
  sun.castShadow = true;
  sun.shadow.mapSize.set(2048, 2048);
  sun.shadow.bias = -0.0005;
  scene.add(sun, sun.target);
  const shafts = [];
  for (let k = 0; k < 3; k++) {
    const b = L.beam({ length: 4.2, radius: 0.55 + 0.15 * k, color: 0xffe6c0, intensity: 0.05, noiseScale: 2.2 });
    b.position.set(-1.35 + (k - 1) * 0.08, 3.05 + (k - 1) * 0.1, -1.55);
    b.lookAt(0.3 + 0.1 * k, 1.3, 1.2);
    b.rotateX(-Math.PI / 2);
    scene.add(b);
    shafts.push(b);
  }

  // ------------------------------------------------------------------------------------- carved pillar
  const pillarMaps = granite(103, { dark: 0.22, polish: 0.5, carve: (u, v) => {
    const bands = Math.abs(((v * 7) % 1) - 0.5);
    const lotus = Math.max(0, Math.cos((u * 8) * Math.PI * 2)) * (bands < 0.18 ? 1 : 0);
    return (bands > 0.42 ? -0.25 : 0) + lotus * 0.12; } });
  const pillar = new THREE.Mesh(new THREE.BoxGeometry(0.42, 4.2, 0.42), L.pbr(pillarMaps));
  pillar.position.set(1.05, 2.1, -0.55);
  pillar.castShadow = pillar.receiveShadow = true;
  scene.add(pillar);
  const beamTop = new THREE.Mesh(new THREE.BoxGeometry(4, 0.35, 0.4), L.pbr(pillarMaps));
  beamTop.position.set(0, 3.05, 0);
  beamTop.castShadow = true;
  scene.add(beamTop);

  // ----------------------------------------------------------------------------------- the bell + chain
  const pivot = new THREE.Group();
  pivot.position.set(0, 2.87, 0);
  scene.add(pivot);
  const brass = L.pbr(brassMaps(), { metalness: 1, clearcoat: 0.3, clearcoatRoughness: 0.4, envMapIntensity: 1 });
  const linkGeo = new THREE.TorusGeometry(0.03, 0.008, 10, 20);
  for (let i = 0; i < 9; i++) {
    const link = new THREE.Mesh(linkGeo, brass);
    link.position.y = -0.03 - i * 0.048;
    link.rotation.y = (i % 2) * Math.PI / 2;
    link.castShadow = true;
    pivot.add(link);
  }
  const prof = [[0.0, 0.0], [0.05, 0.0], [0.09, -0.02], [0.12, -0.06], [0.135, -0.13], [0.14, -0.22], [0.15, -0.3],
                [0.175, -0.37], [0.21, -0.425], [0.235, -0.45], [0.24, -0.462], [0.228, -0.468], [0.2, -0.445],
                [0.16, -0.39], [0.128, -0.3], [0.118, -0.18], [0.1, -0.07], [0.06, -0.03], [0.0, -0.025]]
    .map(([r, y]) => new THREE.Vector2(r, y));
  const bellGeo = new THREE.LatheGeometry(prof, 96);
  const bell = new THREE.Mesh(bellGeo, brass);
  bell.position.y = -0.47;
  bell.castShadow = bell.receiveShadow = true;
  pivot.add(bell);
  const crown = new THREE.Mesh(new THREE.SphereGeometry(0.045, 24, 16), brass);
  crown.position.y = -0.45; pivot.add(crown);
  const lip = new THREE.Mesh(new THREE.TorusGeometry(0.236, 0.01, 12, 96), brass);
  lip.rotation.x = Math.PI / 2; lip.position.y = -0.47 - 0.458; pivot.add(lip);
  for (let k = 0; k < 3; k++) {
    const band = new THREE.Mesh(new THREE.TorusGeometry(0.139 + k * 0.004, 0.006, 8, 96), brass);
    band.rotation.x = Math.PI / 2; band.position.y = -0.47 - 0.15 - k * 0.07; pivot.add(band);
  }
  const clapper = new THREE.Group();
  clapper.position.y = -0.52;
  const rod = new THREE.Mesh(new THREE.CylinderGeometry(0.008, 0.008, 0.3, 8), brass);
  rod.position.y = -0.15; clapper.add(rod);
  const ball = new THREE.Mesh(new THREE.SphereGeometry(0.035, 20, 14), brass);
  ball.position.y = -0.32; clapper.add(ball);
  pivot.add(clapper);
  // garland looped on the chain, hanging in two strands
  const g1 = L.garland([new THREE.Vector3(-0.02, -0.08, 0.03), new THREE.Vector3(-0.2, -0.62, 0.08),
                        new THREE.Vector3(-0.24, -0.98, 0.1)], { sag: 0.05, flower: 0.03, spacing: 0.042, seed: 5 });
  const g2 = L.garland([new THREE.Vector3(0.02, -0.08, 0.03), new THREE.Vector3(0.2, -0.62, 0.08),
                        new THREE.Vector3(0.25, -1.0, 0.1)], { sag: 0.05, flower: 0.03, spacing: 0.042, seed: 6,
                                                                 colors: [0xffb000, 0xff7a00] });
  pivot.add(g1, g2);

  // ---------------------------------------------------------------------------- ledge with the diyas
  const LY = 1.24, LZ = 1.05;
  const ledge = new THREE.Mesh(new THREE.BoxGeometry(2.4, 0.12, 0.5), L.pbr(granite(104, { dark: 0.2, polish: 0.4 })));
  ledge.position.set(-0.3, LY - 0.061, LZ);
  ledge.castShadow = ledge.receiveShadow = true;
  scene.add(ledge);
  const mirror = new L.Reflector(new THREE.PlaneGeometry(2.4, 0.5), { textureWidth: w / 2, textureHeight: h / 2, color: 0x8a8480 });
  mirror.rotation.x = -Math.PI / 2;
  mirror.position.set(-0.3, LY + 0.001, LZ);
  mirror.userData.noDepth = true;
  scene.add(mirror);
  const ltop = new THREE.Mesh(new THREE.PlaneGeometry(2.4, 0.5),
                              L.pbr(granite(105, { dark: 0.06, polish: 0.06, rep: [2, 0.5] }), { transparent: true, opacity: 0.55 }));
  ltop.rotation.x = -Math.PI / 2;
  ltop.position.set(-0.3, LY + 0.002, LZ);
  ltop.receiveShadow = true;
  scene.add(ltop);
  const diyas = [];
  for (let k = 0; k < 6; k++) {
    const d = L.diya(scene, { intensity: k % 2 ? 0.6 : 0.9, distance: 0, scale: 1.25 });
    d.position.set(-1.2 + k * 0.33, LY + 0.032, LZ - 0.05 + 0.08 * Math.sin(k * 1.7));
    d.rotation.y = 0.4 + k;
    diyas.push(d);
  }
  const ledgeSmoke = [];
  for (let k = 0; k < 4; k++) {
    const m = L.mistLayer({ w: 2.6, h: 2.2, color: 0x5e5650, opacity: 0.05, scale: 1.4, seed: 4 + k });
    m.position.set(-0.4 + k * 0.3, 1.9, 0.4 - k * 0.45);
    scene.add(m);
    ledgeSmoke.push(m);
  }
  const motes = L.dust(900, [[-1.6, 0.4, -1.4], [1.2, 3.0, 1.2]], { size: 0.012, color: 0xffe7c4, opacity: 0.55 });
  scene.add(motes);

  const P = L.pipeline(renderer, scene, camera, w, h, {
    exposure: 1.0, focus: 2.2, aperture: 0.006, maxblur: 0.014,
    bloom: { strength: 0.5, radius: 0.5, threshold: 1.1 },
    god: { exposure: 0.08, density: 0.5, decay: 0.95, weight: 0.3, threshold: 3.0, tint: new THREE.Color(1, 0.9, 0.75) },
  });
  if (params.nopost) { P.god.enabled = false; P.bokeh.enabled = false; P.bloom.enabled = false; }

  const camA = new THREE.Vector3(0.55, 1.46, 2.5), camB = new THREE.Vector3(0.42, 1.5, 2.1);
  const bw = new THREE.Vector3(), jw = new THREE.Vector3();
  return {
    async render(t) {
      // struck just before the shot: a decaying swing, the clapper lagging behind
      const sw = 0.3 * Math.exp(-0.35 * t);
      pivot.rotation.z = sw * Math.sin(2 * Math.PI * 0.85 * t + 1.2);
      pivot.rotation.x = 0.05 * Math.sin(2 * Math.PI * 0.6 * t);
      clapper.rotation.z = -0.6 * sw * Math.sin(2 * Math.PI * 0.85 * t + 0.4);
      const k = L.ease(t / 2.2);
      camera.position.lerpVectors(camA, camB, k);
      bell.getWorldPosition(bw);
      camera.lookAt(bw.x * 0.4, 1.95, 0);
      camera.updateMatrixWorld();
      P.setFocus(camera.position.distanceTo(bw) + 0.05);
      jali.getWorldPosition(jw);
      P.setLight(jw);
      diyas.forEach((d) => L.flicker(d, t));
      L.tick(scene, t);
      P.render();
    },
  };
}
