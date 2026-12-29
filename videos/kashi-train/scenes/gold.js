// 3D shot: gold on red velvet ("ఇక్కడే అసలు ట్విస్ట్… పావు తులం బంగారం కన్నా తక్కువ!").
// A gold chain snaking over draped velvet (sheen cloth with a fibre normal map), gold coins on a lacquered black
// tray that mirrors them (planar reflection), marigold petals (subsurface), a diya behind (emission, bloom,
// bokeh), a key spot through dust (volumetric shaft, shadows), soft-box reflections in the metal. The focus
// moves from the chain to the front coin as "పావు తులం బంగారం" is said.
import * as THREE from 'three';
import * as L from '/tools/three/lib.js';

function goldMaps() {
  const nz = new L.Noise(121);
  return L.makeMaps(512, (u, v) => {
    const n = nz.fbm(u * 12, v * 12, 4, 12, 12), s = nz.v2(u * 400, v * 8, 400, 8);
    const scr = s > 0.85 ? (s - 0.85) * 5 : 0;
    return [1.0, 0.78 + 0.04 * n, 0.36 + 0.05 * n, n * 0.05 - scr * 0.1, 0.12 + 0.12 * n + 0.15 * scr, 1, 1];
  }, { normal: 2 });
}

function coinMaps() {
  // a generic minted face: raised rim and bead border, a lotus in the middle (no real mint marks or text)
  const nz = new L.Noise(122);
  return L.makeMaps(512, (u, v) => {
    const x = u * 2 - 1, y = v * 2 - 1, r = Math.hypot(x, y), a = Math.atan2(y, x);
    let hgt = 0;
    if (r > 0.9) hgt = 0.9;
    else if (r > 0.8 && Math.abs(Math.sin(a * 36)) > 0.55 && r < 0.86) hgt = 0.6;
    const petal = Math.abs(Math.cos(a * 4)) ** 3 * 0.55 + 0.12;
    if (r < petal && r < 0.62) hgt = Math.max(hgt, 0.7 * (1 - r / 0.7));
    if (r < 0.12) hgt = 0.8;
    const n = nz.fbm(u * 20, v * 20, 3, 20, 20);
    return [1, 0.8, 0.4, hgt + n * 0.03, 0.1 + 0.1 * n + (hgt > 0.5 ? 0.05 : 0.12), 1 - 0.25 * (hgt < 0.3 && r < 0.9 ? 1 : 0), 1];
  }, { normal: 10 });
}

function velvetMaps() {
  const nz = new L.Noise(123);
  return L.makeMaps(512, (u, v) => {
    const f = nz.v2(u * 300, v * 300, 300, 300), n = nz.fbm(u * 6, v * 6, 4, 6, 6);
    const c = 0.55 + 0.25 * n;
    return [c * 0.34, c * 0.012, c * 0.03, f * 0.1 + n * 0.05, 0.95, 0.85 + 0.15 * n, 0];
  }, { normal: 1.2, repeat: [8, 8] });
}

export async function setup({ renderer, w, h, params = {} }) {
  const scene = new THREE.Scene();
  scene.background = new THREE.Color(0x030202);
  scene.fog = new THREE.FogExp2(0x050302, 0.5);
  scene.environment = L.envFrom(renderer, { color: 0x060403, panels: [
    { pos: [-5, 7, 3], size: [5, 3], color: [7, 6.2, 5] }, { pos: [6, 4, -4], size: [3, 5], color: [1.6, 1.9, 2.4] },
    { pos: [0, 3, 8], size: [8, 1.5], color: [2.5, 1.4, 0.6] }, { pos: [3, -3, 2], size: [4, 2], color: [0.6, 0.15, 0.1] }] });
  scene.environmentIntensity = 1.0;
  const camera = new THREE.PerspectiveCamera(34, w / h, 0.01, 30);
  scene.add(new THREE.HemisphereLight(0x302a24, 0x0a0505, 0.15));

  // ---------------------------------------------------------------------------------- lacquered tray
  const mirror = new L.Reflector(new THREE.PlaneGeometry(1.4, 1.8), { textureWidth: w / 2, textureHeight: h / 2, color: 0x6a6460 });
  mirror.rotation.x = -Math.PI / 2;
  mirror.userData.noDepth = true;
  scene.add(mirror);
  const nzt = new L.Noise(124);
  const trayMaps = L.makeMaps(512, (u, v) => { const n = nzt.fbm(u * 10, v * 10, 4, 10, 10), s = nzt.v2(u * 200, v * 200, 200, 200);
    return [0.02, 0.018, 0.016, n * 0.02, 0.05 + 0.08 * n + (s > 0.9 ? 0.2 : 0), 1, 0]; }, { normal: 1 });
  const tray = new THREE.Mesh(new THREE.PlaneGeometry(1.4, 1.8), L.pbr(trayMaps, { transparent: true, opacity: 0.5, clearcoat: 1, clearcoatRoughness: 0.05 }));
  tray.rotation.x = -Math.PI / 2;
  tray.position.y = 0.0008;
  tray.receiveShadow = true;
  scene.add(tray);

  // ---------------------------------------------------------------------------------- draped velvet
  const cloth = new THREE.PlaneGeometry(1.4, 0.8, 180, 110);
  const cp = cloth.attributes.position, nzc = new L.Noise(125);
  for (let i = 0; i < cp.count; i++) {
    const x = cp.getX(i), y = cp.getY(i);
    const fold = 0.028 * Math.sin(x * 9 + 2.0 * nzc.fbm(x * 2 + 5, y * 2 + 5, 3)) * L.smooth(-0.45, 0.2, y) +
                 0.012 * nzc.fbm(x * 6 + 1, y * 6 + 1, 4) + 0.06 * L.smooth(-0.1, 0.45, y);
    cp.setZ(i, fold * L.smooth(-0.4, -0.25, y) + 0.004 + 0.006 * L.smooth(-0.37, -0.4, y));
  }
  cloth.computeVertexNormals();
  const velvet = L.pbr(velvetMaps(), { sheen: 0.8, sheenColor: new THREE.Color(0.7, 0.05, 0.06), sheenRoughness: 0.45, specularIntensity: 0.12, envMapIntensity: 0.35, side: THREE.DoubleSide });
  const cm = new THREE.Mesh(cloth, velvet);
  cm.rotation.x = -Math.PI / 2;
  cm.position.set(0, 0.0, -0.5);
  cm.receiveShadow = cm.castShadow = true;
  scene.add(cm);
  const clothHeight = (x, z) => {        // height of the cloth surface at a world point (for placing the chain)
    const lx = x, ly = -(z + 0.5);
    const fold = 0.028 * Math.sin(lx * 9 + 2.0 * nzc.fbm(lx * 2 + 5, ly * 2 + 5, 3)) * L.smooth(-0.45, 0.2, ly) +
                 0.012 * nzc.fbm(lx * 6 + 1, ly * 6 + 1, 4) + 0.06 * L.smooth(-0.1, 0.45, ly);
    return fold * L.smooth(-0.4, -0.25, ly) + 0.004 + 0.006 * L.smooth(-0.37, -0.4, ly);
  };

  // ---------------------------------------------------------------------------------------- gold chain
  const gold = L.pbr(goldMaps(), { metalness: 1, color: new THREE.Color(1, 1, 1), envMapIntensity: 0.75 });
  const curve = new THREE.CatmullRomCurve3([
    [-0.3, -0.62], [-0.16, -0.48], [0.02, -0.55], [0.14, -0.4], [0.05, -0.27], [-0.1, -0.2], [-0.07, -0.08],
    [0.08, -0.02], [0.18, 0.05]].map(([x, z]) => new THREE.Vector3(x, 0, z)));
  const N = 260, linkGeo = new THREE.TorusGeometry(0.0052, 0.0016, 10, 20);
  const chain = new THREE.InstancedMesh(linkGeo, gold, N);
  const m4 = new THREE.Matrix4(), q = new THREE.Quaternion(), qa = new THREE.Quaternion(), sc = new THREE.Vector3(1.45, 1, 1);
  for (let i = 0; i < N; i++) {
    const t = i / (N - 1), p = curve.getPointAt(t), tan = curve.getTangentAt(t);
    p.y = (p.z < -0.1 ? clothHeight(p.x, p.z) : 0.002 * L.smooth(-0.04, -0.1, p.z)) + 0.0035;
    q.setFromUnitVectors(new THREE.Vector3(1, 0, 0), tan.setY(0).normalize());
    qa.setFromAxisAngle(new THREE.Vector3(1, 0, 0), (i % 2) * Math.PI / 2 + Math.PI / 2 * 0.0);
    if (i % 2 === 0) qa.setFromAxisAngle(new THREE.Vector3(1, 0, 0), Math.PI / 2);
    else qa.identity();
    m4.compose(p, q.clone().multiply(qa), sc);
    chain.setMatrixAt(i, m4);
  }
  chain.castShadow = true;
  scene.add(chain);
  const pend = new THREE.Mesh(new THREE.SphereGeometry(0.014, 32, 24), gold);
  pend.scale.set(1, 0.55, 1.25);
  pend.position.set(0.185, 0.008, 0.068);
  pend.castShadow = true;
  scene.add(pend);

  // ------------------------------------------------------------------------------------------- coins
  const cmaps = coinMaps();
  const faceMat = new THREE.MeshPhysicalMaterial({ map: cmaps.map, normalMap: cmaps.normalMap, roughnessMap: cmaps.ormMap,
                                                   metalnessMap: cmaps.ormMap, aoMap: cmaps.ormMap, roughness: 1, metalness: 1,
                                                   color: new THREE.Color(1, 0.86, 0.6), envMapIntensity: 0.9 });
  const coinGeo = new THREE.CylinderGeometry(0.02, 0.02, 0.0028, 64);
  const coins = [];
  [[-0.03, 0.12, 0, 0], [0.035, 0.16, 0.4, 0], [-0.08, 0.06, 1.2, 0], [-0.028, 0.124, 0.8, 0.0]].forEach(([x, z, ry], i) => {
    const c = new THREE.Mesh(coinGeo, [gold, faceMat, faceMat]);
    c.position.set(x, 0.0014 + (i === 3 ? 0.0028 : 0), z);
    c.rotation.y = ry;
    c.castShadow = c.receiveShadow = true;
    scene.add(c);
    coins.push(c);
  });
  const lean = new THREE.Mesh(coinGeo, [gold, faceMat, faceMat]);
  lean.position.set(0.08, 0.0195, 0.11);
  lean.rotation.set(0, 0.5, 1.3);
  lean.castShadow = true;

  // --------------------------------------------------------------------------------- petals and diya
  const petalGeo = new THREE.SphereGeometry(0.006, 12, 8, 0, Math.PI * 2, 0, Math.PI / 3);
  petalGeo.scale(1, 0.4, 1.6);
  const r = L.rng(9), NP = 26;
  const petals = new THREE.InstancedMesh(petalGeo, L.marigoldMaterial(0xff8a00), NP);
  for (let i = 0; i < NP; i++) {
    const x = (r() - 0.5) * 0.7, z = -0.7 + r() * (i < 20 ? 0.58 : 0.9);
    const y = (z < -0.1 ? clothHeight(x, z) : 0) + 0.002;
    m4.compose(new THREE.Vector3(x, y, z), new THREE.Quaternion().setFromEuler(new THREE.Euler(r() * 0.6 - 0.3, r() * 6, r() * 0.6 - 0.3)),
               new THREE.Vector3().setScalar(0.8 + 0.6 * r()));
    petals.setMatrixAt(i, m4);
  }
  petals.castShadow = true;
  scene.add(petals);
  const flowers = L.garland([new THREE.Vector3(-0.32, 0.07, -0.82), new THREE.Vector3(0.32, 0.08, -0.86)],
                            { sag: 0, flower: 0.03, spacing: 0.07, seed: 4 });
  scene.add(flowers);
  const dy = L.diya(scene, { intensity: 0.35, distance: 0, scale: 1.0 });
  dy.position.set(0.16, 0.07, -0.74);

  // ---------------------------------------------------------------------------------- key light, shaft
  const key = new THREE.SpotLight(0xfff1dc, 9, 0, 0.35, 0.65, 2);
  key.position.set(-0.55, 1.15, 0.25);
  key.target.position.set(0.0, 0, -0.12);
  key.castShadow = true;
  key.shadow.mapSize.set(2048, 2048);
  key.shadow.bias = -0.0002;
  key.shadow.camera.near = 0.3; key.shadow.camera.far = 3;
  scene.add(key, key.target);
  const rim = new THREE.SpotLight(0x9fb8ff, 3, 0, 0.5, 0.8, 2);
  rim.position.set(0.7, 0.5, -0.9);
  rim.target.position.set(0, 0, -0.1);
  scene.add(rim, rim.target);
  const shaft = L.beam({ length: 1.5, radius: 0.32, color: 0xffeccc, intensity: 0.05, noiseScale: 6 });
  shaft.position.copy(key.position);
  shaft.lookAt(key.target.position);
  shaft.rotateX(-Math.PI / 2);
  scene.add(shaft);
  const motes = L.dust(700, [[-0.5, 0.02, -0.7], [0.4, 0.9, 0.4]], { size: 0.0035, color: 0xfff0d0, opacity: 0.6 });
  scene.add(motes);

  const P = L.pipeline(renderer, scene, camera, w, h, {
    exposure: 1.0, focus: 0.5, aperture: 0.05, maxblur: 0.016,
    bloom: { strength: 0.45, radius: 0.4, threshold: 1.3 },
    god: { exposure: 0.06, density: 0.4, decay: 0.95, weight: 0.3, threshold: 6.0, tint: new THREE.Color(1, 0.85, 0.6) },
  });
  if (params.nopost) { P.god.enabled = false; P.bokeh.enabled = false; P.bloom.enabled = false; }

  const camA = new THREE.Vector3(0.26, 0.4, 0.5), camB = new THREE.Vector3(0.08, 0.26, 0.42);
  const look = new THREE.Vector3(), lookA = new THREE.Vector3(0.0, 0.0, -0.3), lookB = new THREE.Vector3(-0.01, 0.0, 0.0);
  const fw = new THREE.Vector3(), chainP = new THREE.Vector3(0.0, 0.0, -0.32), coinP = new THREE.Vector3();
  return {
    async render(t) {
      const k = L.ease(t / 6.4);
      camera.position.lerpVectors(camA, camB, k);
      const lk = L.smooth(1.8, 3.6, t);
      look.lerpVectors(lookA, lookB, lk);
      camera.lookAt(look);
      camera.updateMatrixWorld();
      coins[0].getWorldPosition(coinP);
      const f = L.lerp(camera.position.distanceTo(chainP), camera.position.distanceTo(coinP), L.smooth(2.2, 3.2, t));
      P.setFocus(f);
      dy.userData.flame.getWorldPosition(fw);
      P.setLight(fw);
      L.flicker(dy, t);
      L.tick(scene, t);
      P.render();
    },
  };
}
