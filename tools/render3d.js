#!/usr/bin/env node
// Render a three.js scene frame by frame in headless Chromium (WebGL2 through SwiftShader, CPU only).
//
//   node tools/render3d.js <scene.js> <out_dir> [--dur 6] [--fps 30] [--w 1080] [--h 1920]
//                          [--from 0] [--to N] [--still 1.5,3.0] [--params '{"k":1}']
//
// The scene is an ES module (path relative to the repo) exporting
//   async setup({THREE, renderer, canvas, w, h, params, assets}) -> { render(t) }   (t in seconds)
// It is served from the repo at http://reel.local/, with "three" and "three/addons/" mapped to tools/three.
// Frames are written as PNG (f_00000.png ...); existing frames are skipped, so a stopped render resumes.
// --still renders only those times, as still_<t>.png, to check a scene before the full shot.
const path = require('path');
const fs = require('fs');
const { chromium } = require('playwright');

const REPO = path.resolve(__dirname, '..');
const args = process.argv.slice(2);
const opt = (k, d) => { const i = args.indexOf('--' + k); return i >= 0 ? args[i + 1] : d; };
const scene = args[0];
const outDir = path.resolve(args[1]);
const fps = +opt('fps', 30), dur = +opt('dur', 4), W = +opt('w', 1080), H = +opt('h', 1920);
const from = +opt('from', 0), to = +opt('to', Math.round(dur * fps));
const stills = opt('still', '') ? opt('still').split(',').map(Number) : null;
const params = JSON.parse(opt('params', '{}'));
const MIME = { '.js': 'text/javascript', '.html': 'text/html', '.png': 'image/png', '.jpg': 'image/jpeg',
               '.jpeg': 'image/jpeg', '.ttf': 'font/ttf', '.otf': 'font/otf', '.json': 'application/json' };

const PAGE = (w, h) => `<!doctype html><html><head><meta charset="utf-8">
<style>html,body{margin:0;background:#000}canvas{display:block}</style>
<script type="importmap">{"imports":{"three":"/tools/three/node_modules/three/build/three.module.js",
"three/addons/":"/tools/three/node_modules/three/examples/jsm/"}}</script></head>
<body><canvas id="c" width="${w}" height="${h}"></canvas>
<script type="module">
import * as THREE from 'three';
const P = window.__P;
const canvas = document.getElementById('c');
const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true,
                                           powerPreference: 'high-performance' });
renderer.setPixelRatio(1);
renderer.setSize(P.w, P.h, false);
try {
  const mod = await import(P.scene);
  const api = await mod.setup({ THREE, renderer, canvas, w: P.w, h: P.h, params: P.params });
  window.__render = async (t) => { await api.render(t); return canvas.toDataURL('image/png'); };
  window.__ready = 'ok';
} catch (e) { window.__ready = 'error: ' + (e && e.stack || e); }
</script></body></html>`;

(async () => {
  fs.mkdirSync(outDir, { recursive: true });
  const browser = await chromium.launch({ args: ['--use-angle=swiftshader', '--enable-unsafe-swiftshader',
                                                 '--ignore-gpu-blocklist', '--disable-gpu-sandbox'] });
  const page = await browser.newPage({ viewport: { width: Math.min(W, 1080), height: Math.min(H, 1920) } });
  page.setDefaultTimeout(0);
  page.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') console.log('[page]', m.text()); });
  page.on('pageerror', (e) => console.log('[pageerror]', e.message));
  await page.route('http://reel.local/**', async (route) => {
    const u = new URL(route.request().url());
    if (u.pathname === '/__page.html') return route.fulfill({ body: PAGE(W, H), contentType: 'text/html' });
    const f = path.join(REPO, decodeURIComponent(u.pathname));
    if (!f.startsWith(REPO) || !fs.existsSync(f)) return route.fulfill({ status: 404, body: 'not found' });
    route.fulfill({ body: fs.readFileSync(f), contentType: MIME[path.extname(f).toLowerCase()] || 'application/octet-stream' });
  });
  await page.addInitScript((P) => { window.__P = P; }, { w: W, h: H, scene: '/' + scene.replace(/^\/+/, ''), params });
  await page.goto('http://reel.local/__page.html');
  await page.waitForFunction(() => window.__ready, null, { timeout: 0, polling: 200 });
  const ready = await page.evaluate(() => window.__ready);
  if (ready !== 'ok') { console.error(ready); await browser.close(); process.exit(1); }

  const save = async (t, file) => {
    const url = await page.evaluate((tt) => window.__render(tt), t);
    fs.writeFileSync(file, Buffer.from(url.split(',')[1], 'base64'));
  };
  const t0 = Date.now();
  if (stills) {
    for (const t of stills) {
      const s = Date.now();
      await save(t, path.join(outDir, `still_${t.toFixed(2)}.png`));
      console.log(`still t=${t.toFixed(2)}  ${((Date.now() - s) / 1000).toFixed(1)}s`);
    }
  } else {
    let done = 0;
    for (let i = from; i < to; i++) {
      const file = path.join(outDir, `f_${String(i).padStart(5, '0')}.png`);
      if (fs.existsSync(file)) continue;
      await save(i / fps, file);
      done++;
      if (done % 10 === 0 || i === to - 1) {
        const el = (Date.now() - t0) / 1000;
        console.log(`frame ${i + 1}/${to}  ${(el / done).toFixed(2)} s/frame  ${el.toFixed(0)}s`);
      }
    }
  }
  await browser.close();
})();
