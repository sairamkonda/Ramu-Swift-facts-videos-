// Shared kit for the reel's 3D scenes (the eleven-item cinematic look in CLAUDE.md).
// Everything is made in code: textures from noise (colour, roughness, normal and baked ambient occlusion),
// diyas, marigold garlands, light beams and dust. Post: render -> god rays -> depth of field -> bloom -> ACES.
import * as THREE from 'three';
import { EffectComposer } from 'three/addons/postprocessing/EffectComposer.js';
import { RenderPass } from 'three/addons/postprocessing/RenderPass.js';
import { UnrealBloomPass } from 'three/addons/postprocessing/UnrealBloomPass.js';
import { BokehPass } from 'three/addons/postprocessing/BokehPass.js';
import { ShaderPass } from 'three/addons/postprocessing/ShaderPass.js';
import { OutputPass } from 'three/addons/postprocessing/OutputPass.js';
import { Reflector } from 'three/addons/objects/Reflector.js';

export { Reflector };

// ------------------------------------------------------------------------------------------------ random ---
export function rng(seed = 1) {
  let s = (seed >>> 0) || 1;
  return () => ((s = (Math.imul(s, 1664525) + 1013904223) >>> 0) / 4294967296);
}
export const clamp = (x, a = 0, b = 1) => Math.min(b, Math.max(a, x));
export const smooth = (a, b, x) => { const t = clamp((x - a) / (b - a)); return t * t * (3 - 2 * t); };
export const ease = (x) => { x = clamp(x); return x * x * (3 - 2 * x); };
export const easeOut = (x) => 1 - Math.pow(1 - clamp(x), 3);
export const lerp = (a, b, t) => a + (b - a) * t;

export class Noise {
  // Periodic value noise (period in lattice cells), so textures tile.
  constructor(seed = 1) {
    const r = rng(seed);
    const v = [...Array(256).keys()];
    for (let i = 255; i > 0; i--) { const j = Math.floor(r() * (i + 1)); [v[i], v[j]] = [v[j], v[i]]; }
    this.p = new Uint16Array(512);
    for (let i = 0; i < 512; i++) this.p[i] = v[i & 255];
    this.g = new Float32Array(256);
    for (let i = 0; i < 256; i++) this.g[i] = r();
  }
  v2(x, y, px = 256, py = 256) {
    const xi = Math.floor(x), yi = Math.floor(y), xf = x - xi, yf = y - yi;
    const u = xf * xf * (3 - 2 * xf), w = yf * yf * (3 - 2 * yf);
    const X0 = (((xi % px) + px) % px) & 255, X1 = (((xi + 1) % px + px) % px) & 255;
    const Y0 = (((yi % py) + py) % py) & 255, Y1 = (((yi + 1) % py + py) % py) & 255;
    const p = this.p, g = this.g;
    const a = g[p[p[X0] + Y0]], b = g[p[p[X1] + Y0]], c = g[p[p[X0] + Y1]], d = g[p[p[X1] + Y1]];
    return a + (b - a) * u + (c - a) * w + (a - b - c + d) * u * w;
  }
  fbm(x, y, oct = 5, px = 256, py = 256) {
    let s = 0, amp = 0.5, f = 1, n = 0;
    for (let o = 0; o < oct; o++) { s += amp * this.v2(x * f, y * f, px * f, py * f); n += amp; amp *= 0.5; f *= 2; }
    return s / n;
  }
  ridged(x, y, oct = 4, px = 256, py = 256) {
    let s = 0, amp = 0.5, f = 1, n = 0;
    for (let o = 0; o < oct; o++) {
      s += amp * (1 - Math.abs(2 * this.v2(x * f, y * f, px * f, py * f) - 1)); n += amp; amp *= 0.5; f *= 2;
    }
    return s / n;
  }
}

// ------------------------------------------------------------------------------------------------ textures ---
// fn(u, v) -> [r, g, b, height, rough, ao, metal, alpha]  (colour 0..1 sRGB; the rest 0..1)
// Returns { map, normalMap, ormMap } where ormMap packs AO (r), roughness (g) and metalness (b), as three.js reads.
export function makeMaps(size, fn, { normal = 3.0, repeat = [1, 1], aniso = 8 } = {}) {
  const n = size * size;
  const col = new Uint8Array(n * 4), orm = new Uint8Array(n * 4), nor = new Uint8Array(n * 4);
  const hgt = new Float32Array(n);
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const i = y * size + x;
      const o = fn((x + 0.5) / size, (y + 0.5) / size);
      col[i * 4] = clamp(o[0]) * 255; col[i * 4 + 1] = clamp(o[1]) * 255; col[i * 4 + 2] = clamp(o[2]) * 255;
      col[i * 4 + 3] = clamp(o[7] ?? 1) * 255;
      hgt[i] = o[3];
      orm[i * 4] = clamp(o[5] ?? 1) * 255; orm[i * 4 + 1] = clamp(o[4] ?? 0.7) * 255;
      orm[i * 4 + 2] = clamp(o[6] ?? 0) * 255; orm[i * 4 + 3] = 255;
    }
  }
  for (let y = 0; y < size; y++) {
    for (let x = 0; x < size; x++) {
      const h = (xx, yy) => hgt[((yy + size) % size) * size + ((xx + size) % size)];
      const dx = (h(x + 1, y) - h(x - 1, y)) * normal, dy = (h(x, y + 1) - h(x, y - 1)) * normal;
      const l = Math.hypot(dx, dy, 1), i = (y * size + x) * 4;
      nor[i] = (-dx / l * 0.5 + 0.5) * 255; nor[i + 1] = (dy / l * 0.5 + 0.5) * 255;
      nor[i + 2] = (1 / l * 0.5 + 0.5) * 255; nor[i + 3] = 255;
    }
  }
  const tex = (data, srgb) => {
    const t = new THREE.DataTexture(data, size, size, THREE.RGBAFormat);
    t.wrapS = t.wrapT = THREE.RepeatWrapping;
    t.repeat.set(repeat[0], repeat[1]);
    t.generateMipmaps = true;
    t.minFilter = THREE.LinearMipmapLinearFilter;
    t.magFilter = THREE.LinearFilter;
    t.anisotropy = aniso;
    if (srgb) t.colorSpace = THREE.SRGBColorSpace;
    t.needsUpdate = true;
    return t;
  };
  return { map: tex(col, true), normalMap: tex(nor, false), ormMap: tex(orm, false) };
}

export function pbr(maps, extra = {}) {
  // MeshPhysicalMaterial from makeMaps output: colour, roughness map, normal map and baked AO.
  return new THREE.MeshPhysicalMaterial({
    map: maps.map, normalMap: maps.normalMap, roughnessMap: maps.ormMap, metalnessMap: maps.ormMap,
    aoMap: maps.ormMap, aoMapIntensity: 1.0, roughness: 1, metalness: extra.metalness ?? 0, ...extra,
  });
}

export function canvasTexture(w, h, draw, srgb = true) {
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  draw(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c);
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}

export async function loadFont(name, url) {
  const f = new FontFace(name, `url(${url})`);
  await f.load();
  document.fonts.add(f);
}

export async function loadTexture(url) {
  const t = await new THREE.TextureLoader().loadAsync(url);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 8;
  return t;
}

// -------------------------------------------------------------------------------- volumetric light beams ---
const NOISE_GLSL = `
float h3(vec3 p){ p = fract(p * 0.3183099 + 0.1); p *= 17.0; return fract(p.x * p.y * p.z * (p.x + p.y + p.z)); }
float vn3(vec3 x){ vec3 i = floor(x), f = fract(x); f = f * f * (3.0 - 2.0 * f);
  return mix(mix(mix(h3(i), h3(i + vec3(1,0,0)), f.x), mix(h3(i + vec3(0,1,0)), h3(i + vec3(1,1,0)), f.x), f.y),
             mix(mix(h3(i + vec3(0,0,1)), h3(i + vec3(1,0,1)), f.x), mix(h3(i + vec3(0,1,1)), h3(i + vec3(1,1,1)), f.x), f.y), f.z); }
float fbm3(vec3 p){ float s = 0.0, a = 0.5; for (int i = 0; i < 4; i++) { s += a * vn3(p); p *= 2.03; a *= 0.5; } return s; }`;

export function beam({ length = 10, radius = 2, color = 0xffd9a0, intensity = 0.6, noiseScale = 0.8, seg = 48 } = {}) {
  // An additive light cone with drifting mist inside it: apex at the origin, pointing down -Y.
  // Brightness falls off along the beam and towards its silhouette, and a 3D noise makes the dust and mist.
  const g = new THREE.ConeGeometry(radius, length, seg, 16, true);
  g.translate(0, -length / 2, 0);
  const m = new THREE.ShaderMaterial({
    uniforms: { color: { value: new THREE.Color(color) }, intensity: { value: intensity }, time: { value: 0 },
                len: { value: length }, nscale: { value: noiseScale } },
    vertexShader: `varying vec3 vL; varying vec3 vW; varying vec3 vN; varying vec3 vV;
      void main(){ vL = position; vec4 w = modelMatrix * vec4(position, 1.0); vW = w.xyz;
        vN = normalize(mat3(modelMatrix) * normal); vV = normalize(cameraPosition - w.xyz);
        gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: NOISE_GLSL + `
      uniform vec3 color; uniform float intensity; uniform float time; uniform float len; uniform float nscale;
      varying vec3 vL; varying vec3 vW; varying vec3 vN; varying vec3 vV;
      void main(){
        float a = clamp(-vL.y / len, 0.0, 1.0);
        float edge = pow(abs(dot(normalize(vN), normalize(vV))), 1.6);
        float n = fbm3(vW * nscale + vec3(0.0, time * 0.15, time * 0.25));
        float k = intensity * pow(1.0 - a, 1.4) * smoothstep(0.0, 0.08, a) * edge * (0.45 + 0.9 * n);
        gl_FragColor = vec4(color * k, 1.0);
      }`,
    transparent: true, blending: THREE.AdditiveBlending, depthWrite: false, side: THREE.DoubleSide,
  });
  const mesh = new THREE.Mesh(g, m);
  mesh.userData.noDepth = true;
  mesh.renderOrder = 10;
  return mesh;
}

export function mistLayer({ w = 20, h = 6, color = 0x8899aa, opacity = 0.25, scale = 0.25, seed = 3 } = {}) {
  // A soft sheet of drifting fog (several are stacked in depth for a volume).
  const m = new THREE.ShaderMaterial({
    uniforms: { color: { value: new THREE.Color(color) }, opacity: { value: opacity }, time: { value: 0 },
                seed: { value: seed }, scale: { value: scale } },
    vertexShader: `varying vec2 vUv; varying vec3 vW; void main(){ vUv = uv; vec4 w = modelMatrix * vec4(position,1.0);
      vW = w.xyz; gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: NOISE_GLSL + `uniform vec3 color; uniform float opacity; uniform float time; uniform float seed;
      uniform float scale; varying vec2 vUv; varying vec3 vW;
      void main(){ float n = fbm3(vec3(vW.x * scale + time * 0.05, vW.y * scale * 1.6, seed + time * 0.03));
        float e = smoothstep(0.0, 0.25, vUv.x) * smoothstep(1.0, 0.75, vUv.x) * smoothstep(0.0, 0.35, vUv.y) *
                  smoothstep(1.0, 0.6, vUv.y);
        float a = opacity * e * smoothstep(0.3, 0.85, n);
        gl_FragColor = vec4(color, a); }`,
    transparent: true, depthWrite: false,
  });
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(w, h), m);
  mesh.userData.noDepth = true;
  mesh.renderOrder = 5;
  return mesh;
}

export function dust(count, box, { size = 0.03, color = 0xffe2b0, opacity = 0.8, seed = 7 } = {}) {
  // Motes that catch the light: additive points drifting slowly (they turn into soft bokeh out of focus).
  const r = rng(seed), pos = new Float32Array(count * 3), ph = new Float32Array(count);
  for (let i = 0; i < count; i++) {
    pos[i * 3] = lerp(box[0][0], box[1][0], r()); pos[i * 3 + 1] = lerp(box[0][1], box[1][1], r());
    pos[i * 3 + 2] = lerp(box[0][2], box[1][2], r()); ph[i] = r() * 6.283;
  }
  const g = new THREE.BufferGeometry();
  g.setAttribute('position', new THREE.BufferAttribute(pos, 3));
  g.setAttribute('phase', new THREE.BufferAttribute(ph, 1));
  const m = new THREE.ShaderMaterial({
    uniforms: { time: { value: 0 }, size: { value: size }, color: { value: new THREE.Color(color) },
                opacity: { value: opacity }, scale: { value: 900 } },
    vertexShader: `attribute float phase; uniform float time; uniform float size; uniform float scale; varying float vA;
      void main(){ vec3 p = position + vec3(sin(time * 0.3 + phase) * 0.08, sin(time * 0.2 + phase * 2.0) * 0.06,
                   cos(time * 0.25 + phase) * 0.08);
        vec4 mv = modelViewMatrix * vec4(p, 1.0); gl_Position = projectionMatrix * mv;
        gl_PointSize = size * scale / -mv.z; vA = 0.5 + 0.5 * sin(time * 1.3 + phase * 3.0); }`,
    fragmentShader: `uniform vec3 color; uniform float opacity; varying float vA;
      void main(){ float d = length(gl_PointCoord - 0.5); float a = smoothstep(0.5, 0.0, d) * opacity * vA;
        gl_FragColor = vec4(color * a, 1.0); }`,
    transparent: true, blending: THREE.AdditiveBlending, depthWrite: false,
  });
  const pts = new THREE.Points(g, m);
  pts.userData.noDepth = true;
  return pts;
}

// --------------------------------------------------------------------------------------------- props ---
export function flame({ h = 0.06, color = 0xffb347, core = 3.6 } = {}) {
  // Diya flame: an emissive teardrop (white core, orange edge) that flickers; bloom makes it glow.
  const g = new THREE.SphereGeometry(h * 0.32, 20, 16);
  const pos = g.attributes.position;
  for (let i = 0; i < pos.count; i++) {
    const y = pos.getY(i) / (h * 0.32);
    const k = y > 0 ? 1 - 0.75 * y : 1;
    pos.setX(i, pos.getX(i) * k); pos.setZ(i, pos.getZ(i) * k);
    pos.setY(i, y > 0 ? y * h * 0.9 : y * h * 0.3);
  }
  g.computeVertexNormals();
  const m = new THREE.ShaderMaterial({
    uniforms: { time: { value: 0 }, color: { value: new THREE.Color(color) }, h: { value: h }, core: { value: core } },
    vertexShader: `varying vec3 vL; varying vec3 vN; varying vec3 vV; void main(){ vL = position;
      vec4 w = modelMatrix * vec4(position, 1.0); vN = normalize(mat3(modelMatrix) * normal);
      vV = normalize(cameraPosition - w.xyz); gl_Position = projectionMatrix * viewMatrix * w; }`,
    fragmentShader: `uniform vec3 color; uniform float h; uniform float core; varying vec3 vL; varying vec3 vN; varying vec3 vV;
      void main(){ float f = pow(abs(dot(normalize(vN), normalize(vV))), 1.3); float y = clamp(vL.y / h, -0.3, 1.0);
        vec3 cc = vec3(1.0, 0.95, 0.8) * core; vec3 edge = color * 2.2 * min(1.0, core / 3.6 + 0.3); vec3 c = mix(edge, cc, f * (1.0 - y * 0.8));
        gl_FragColor = vec4(c * (0.5 + f), 1.0); }`,
  });
  const mesh = new THREE.Mesh(g, m);
  mesh.userData.flame = true;
  return mesh;
}

let _clay = null;
function clayMaps() {
  if (_clay) return _clay;
  const nz = new Noise(11);
  _clay = makeMaps(256, (u, v) => {
    const n = nz.fbm(u * 8, v * 8, 5, 8, 8), s = nz.v2(u * 64, v * 64, 64, 64);
    const c = 0.55 + 0.25 * n;
    return [c * 0.78, c * 0.42, c * 0.26, n * 0.5 + s * 0.15, 0.75 + 0.2 * s, 0.85 + 0.15 * n, 0];
  }, { normal: 4 });
  return _clay;
}

export function diya(scene, { light = true, intensity = 1.2, distance = 3, scale = 1, flameCore = 3.6, flameColor = 0xffb347, flameH = 0.07 } = {}) {
  // A clay oil lamp: lathe bowl with a pinched spout, oil, a wick and its flame (+ a flickering point light).
  const grp = new THREE.Group();
  const pts = [];
  for (let i = 0; i <= 16; i++) {
    const t = i / 16;
    pts.push(new THREE.Vector2(0.06 * Math.sin(t * Math.PI * 0.5) + 0.004, -0.025 + 0.03 * (1 - Math.cos(t * Math.PI * 0.5))));
  }
  for (let i = 16; i >= 0; i--) {
    const t = i / 16;
    pts.push(new THREE.Vector2(0.054 * Math.sin(t * Math.PI * 0.5), -0.019 + 0.026 * (1 - Math.cos(t * Math.PI * 0.5))));
  }
  const g = new THREE.LatheGeometry(pts, 40);
  const pos = g.attributes.position;
  for (let i = 0; i < pos.count; i++) {   // pinch one side into a spout
    const x = pos.getX(i), z = pos.getZ(i), a = Math.atan2(z, x);
    const k = 1 + 0.35 * Math.pow(Math.max(0, Math.cos(a)), 6);
    pos.setX(i, x * k);
  }
  g.computeVertexNormals();
  g.setAttribute('uv1', g.attributes.uv);
  const bowl = new THREE.Mesh(g, pbr(clayMaps(), { side: THREE.DoubleSide }));
  bowl.castShadow = true; bowl.receiveShadow = true;
  grp.add(bowl);
  const oil = new THREE.Mesh(new THREE.CircleGeometry(0.05, 24).rotateX(-Math.PI / 2),
                             new THREE.MeshPhysicalMaterial({ color: 0x6b4a12, roughness: 0.08, clearcoat: 1 }));
  oil.position.y = -0.0;
  grp.add(oil);
  const fl = flame({ h: flameH, core: flameCore, color: flameColor });
  fl.position.set(0.072, 0.012, 0);
  grp.add(fl);
  if (light) {
    const pl = new THREE.PointLight(0xff9a3c, intensity, distance, 2);
    pl.position.set(0.072, 0.07, 0);
    pl.userData.base = intensity;
    grp.add(pl);
    grp.userData.light = pl;
  }
  grp.userData.flame = fl;
  grp.userData.seed = Math.random() * 10;
  grp.scale.setScalar(scale);
  scene.add(grp);
  return grp;
}

export function flicker(diyaGroup, t) {
  const s = diyaGroup.userData.seed;
  const f = 0.85 + 0.1 * Math.sin(t * 17 + s) + 0.06 * Math.sin(t * 29 + s * 3) + 0.04 * Math.sin(t * 47 + s * 5);
  const fl = diyaGroup.userData.flame;
  fl.scale.set(1, 0.9 + 0.2 * f, 1);
  fl.rotation.z = 0.08 * Math.sin(t * 5 + s);
  if (diyaGroup.userData.light) diyaGroup.userData.light.intensity = diyaGroup.userData.light.userData.base * f;
}

let _petal = null;
export function marigoldMaterial(color = 0xff8c00) {
  // Petals let light through (transmission + thickness, warm attenuation) and have a soft sheen: subsurface look.
  if (!_petal) {
    const nz = new Noise(5);
    _petal = makeMaps(256, (u, v) => {
      const r = nz.ridged(u * 12, v * 12, 3, 12, 12);
      return [1, 1, 1, r, 0.55, 0.8 + 0.2 * r, 0];
    }, { normal: 6 });
  }
  return new THREE.MeshPhysicalMaterial({
    color, roughness: 0.85, specularIntensity: 0.25, normalMap: _petal.normalMap, normalScale: new THREE.Vector2(1.6, 1.6),
    aoMap: _petal.ormMap, transmission: 0.45, thickness: 0.35, attenuationColor: new THREE.Color(0xff5a00),
    attenuationDistance: 0.25, sheen: 0.6, sheenColor: new THREE.Color(0xffc060), sheenRoughness: 0.5,
    emissive: new THREE.Color(color), emissiveIntensity: 0.04,
  });
}

export function garland(points, { flower = 0.032, spacing = 0.045, colors = [0xff8c00, 0xffb000], sag = 0.25,
                                   seed = 2 } = {}) {
  // Marigold strings: flowers (ruffled icosahedra) placed along sagging curves between the given points.
  const r = rng(seed), grp = new THREE.Group();
  const base = new THREE.IcosahedronGeometry(flower, 3);
  const p = base.attributes.position, v = new THREE.Vector3();
  for (let i = 0; i < p.count; i++) {
    v.fromBufferAttribute(p, i);
    const n = v.clone().normalize();
    const ruff = 1 + 0.16 * Math.sin(n.x * 23) * Math.sin(n.y * 19) * Math.sin(n.z * 21) + 0.1 * Math.sin(n.x * 47 + n.z * 41) * Math.sin(n.y * 43);
    v.multiplyScalar(ruff); v.y *= 0.8;
    p.setXYZ(i, v.x, v.y, v.z);
  }
  base.computeVertexNormals();
  base.setAttribute('uv1', base.attributes.uv);
  colors.forEach((c, ci) => {
    const pos = [];
    for (let k = 0; k + 1 < points.length; k++) {
      const a = points[k], b = points[k + 1], len = a.distanceTo(b), n = Math.max(2, Math.floor(len / spacing));
      for (let i = 0; i <= n; i++) {
        const t = i / n;
        if ((i + k) % colors.length !== ci) continue;
        const q = a.clone().lerp(b, t);
        q.y -= sag * len * 4 * t * (1 - t) * 0.5;
        pos.push(q);
      }
    }
    const im = new THREE.InstancedMesh(base, marigoldMaterial(c), pos.length);
    const m4 = new THREE.Matrix4(), qq = new THREE.Quaternion(), s = new THREE.Vector3();
    pos.forEach((q, i) => {
      qq.setFromEuler(new THREE.Euler(r() * 6, r() * 6, r() * 6));
      s.setScalar(0.85 + 0.3 * r());
      m4.compose(q, qq, s);
      im.setMatrixAt(i, m4);
    });
    im.castShadow = true;
    grp.add(im);
  });
  return grp;
}

// ------------------------------------------------------------------------------------------- post chain ---
const GodRaysShader = {
  // Screen-space light scattering (GPU Gems 3, ch. 13): bright pixels are smeared along rays from the light.
  uniforms: { tDiffuse: { value: null }, lightPos: { value: new THREE.Vector2(0.5, 0.5) }, exposure: { value: 0.35 },
              decay: { value: 0.965 }, density: { value: 0.9 }, weight: { value: 0.4 }, threshold: { value: 0.9 },
              tint: { value: new THREE.Color(1, 0.85, 0.65) }, on: { value: 1 } },
  vertexShader: `varying vec2 vUv; void main(){ vUv = uv; gl_Position = projectionMatrix * modelViewMatrix * vec4(position, 1.0); }`,
  fragmentShader: `uniform sampler2D tDiffuse; uniform vec2 lightPos; uniform float exposure, decay, density, weight, threshold, on;
    uniform vec3 tint; varying vec2 vUv;
    void main(){ vec3 base = texture2D(tDiffuse, vUv).rgb; if (on < 0.5) { gl_FragColor = vec4(base, 1.0); return; }
      const int N = 96; vec2 d = (vUv - lightPos) * density / float(N); float j = fract(sin(dot(vUv * 1000.0, vec2(12.9898, 78.233))) * 43758.5453); vec2 uv = vUv - d * j; float ill = 1.0; vec3 acc = vec3(0.0);
      for (int i = 0; i < N; i++) { uv -= d; vec3 s = min(texture2D(tDiffuse, clamp(uv, 0.0, 1.0)).rgb, vec3(8.0));
        float l = max(dot(s, vec3(0.3, 0.5, 0.2)) - threshold, 0.0); acc += s * l * ill * weight; ill *= decay; }
      gl_FragColor = vec4(base + acc * exposure * tint, 1.0); }`,
};

class DepthAwareBokeh extends BokehPass {
  // Volumetric sheets, beams, dust and mirrors are hidden from the depth render, so they don't read as solid.
  render(renderer, writeBuffer, readBuffer, deltaTime, maskActive) {
    const hidden = [];
    this.scene.traverse((o) => { if (o.userData.noDepth && o.visible) { o.visible = false; hidden.push(o); } });
    super.render(renderer, writeBuffer, readBuffer, deltaTime, maskActive);
    hidden.forEach((o) => { o.visible = true; });
  }
}

export function pipeline(renderer, scene, camera, w, h, o = {}) {
  renderer.toneMapping = THREE.ACESFilmicToneMapping;          // filmic tone mapping (applied by OutputPass)
  renderer.toneMappingExposure = o.exposure ?? 1.0;
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  renderer.shadowMap.enabled = true;
  renderer.shadowMap.type = THREE.PCFSoftShadowMap;
  const composer = new EffectComposer(renderer);
  composer.setPixelRatio(1);
  composer.setSize(w, h);
  composer.addPass(new RenderPass(scene, camera));
  const god = new ShaderPass(GodRaysShader);
  Object.entries(o.god || {}).forEach(([k, v]) => { if (k in god.uniforms) god.uniforms[k].value = v; });
  composer.addPass(god);
  const bokeh = new DepthAwareBokeh(scene, camera, { focus: o.focus ?? 5, aperture: o.aperture ?? 0.002,
                                                     maxblur: o.maxblur ?? 0.012 });
  composer.addPass(bokeh);
  const bloom = new UnrealBloomPass(new THREE.Vector2(w, h), o.bloom?.strength ?? 0.8, o.bloom?.radius ?? 0.6,
                                    o.bloom?.threshold ?? 0.85);
  composer.addPass(bloom);
  composer.addPass(new OutputPass());
  const v = new THREE.Vector3();
  return {
    composer, god, bokeh, bloom,
    setLight(world) {           // screen position of the god-ray source
      v.copy(world).project(camera);
      god.uniforms.lightPos.value.set(v.x * 0.5 + 0.5, v.y * 0.5 + 0.5);
      god.uniforms.on.value = v.z < 1 ? 1 : 0;
    },
    setFocus(dist, aperture) {
      bokeh.uniforms.focus.value = dist;
      if (aperture !== undefined) bokeh.uniforms.aperture.value = aperture;
    },
    render() {
      renderer.shadowMap.autoUpdate = false;   // shadows once per frame, not again for mirrors and depth
      renderer.shadowMap.needsUpdate = true;
      composer.render();
    },
  };
}

export function tick(root, t) {
  // advance the time uniform of every shader that has one
  root.traverse((ob) => {
    const m = ob.material;
    if (m && m.uniforms && m.uniforms.time) m.uniforms.time.value = t;
  });
}

// ------------------------------------------------------------------------------------ environment light ---
export function envFrom(renderer, { color = 0x0a0807, panels = [] } = {}) {
  // Image-based lighting for metals and glossy surfaces, built from a small scene: a dark room with glowing
  // panels (windows, lamps), prefiltered with PMREM. No HDRI files needed.
  const s = new THREE.Scene();
  s.add(new THREE.Mesh(new THREE.BoxGeometry(20, 20, 20), new THREE.MeshBasicMaterial({ color, side: THREE.BackSide })));
  panels.forEach(({ pos, size = [2, 2], color: c = [4, 4, 4] }) => {
    const m = new THREE.Mesh(new THREE.PlaneGeometry(size[0], size[1]), new THREE.MeshBasicMaterial({ color: new THREE.Color(...c), side: THREE.DoubleSide }));
    m.position.set(...pos);
    m.lookAt(0, 0, 0);
    s.add(m);
  });
  const pm = new THREE.PMREMGenerator(renderer);
  const tex = pm.fromScene(s, 0.03).texture;
  pm.dispose();
  return tex;
}
