// Records the motion-graphics clips in graphics.html to ../clips/<name>.mp4 (1080x1920, 30 fps)
// and writes a storyboard sheet to ../clips/graphics-storyboard.jpg.
//   node videos/hyderabad-contraflow/graphics/render.mjs [g_route g_how ...]
import { createRequire } from 'module';
import { spawn, execFileSync } from 'child_process';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const require = createRequire(import.meta.url);
let chromium;
try { ({ chromium } = require('playwright')); } catch { ({ chromium } = require('/opt/node22/lib/node_modules/playwright')); }

const HERE = path.dirname(fileURLToPath(import.meta.url));
const OUT = path.join(HERE, '..', 'clips');
const FPS = 30;
fs.mkdirSync(OUT, { recursive: true });

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
page.on('pageerror', (e) => console.error('page error:', e.message));
await page.goto('file://' + path.join(HERE, 'graphics.html'));
await page.evaluate(() => window.ready);
const scenes = await page.evaluate(() => window.SCENES);
const want = process.argv.slice(2).length ? process.argv.slice(2) : Object.keys(scenes);
const b64 = (u) => Buffer.from(u.slice(u.indexOf(',') + 1), 'base64');
const thumbs = [];

for (const name of want) {
  const frames = Math.round(scenes[name] * FPS);
  const file = path.join(OUT, `${name}.mp4`);
  const ff = spawn('ffmpeg', ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-framerate', String(FPS), '-c:v', 'mjpeg', '-i', '-',
    '-c:v', 'libx264', '-preset', 'medium', '-crf', '18', '-pix_fmt', 'yuv420p', '-r', String(FPS), file], { stdio: ['pipe', 'inherit', 'inherit'] });
  for (let f = 0; f < frames; f++) {
    const u = await page.evaluate(([n, t]) => { window.draw(n, t); return document.getElementById('c').toDataURL('image/jpeg', 0.93); }, [name, f / FPS]);
    if (!ff.stdin.write(b64(u))) await new Promise((r) => ff.stdin.once('drain', r));
  }
  ff.stdin.end();
  await new Promise((r) => ff.on('close', r));
  for (const frac of [0.45, 0.98]) {
    const u = await page.evaluate(([n, t]) => { window.draw(n, t); return document.getElementById('c').toDataURL('image/jpeg', 0.85); }, [name, scenes[name] * frac]);
    const p = path.join(OUT, `thumb_${name}_${frac}.jpg`); fs.writeFileSync(p, b64(u)); thumbs.push(p);
  }
  console.log(`${name}: ${frames} frames -> ${path.relative(process.cwd(), file)}`);
}
await browser.close();

// storyboard: two frames per clip, 360x640 each, 6 per row
const n = thumbs.length, cols = 6;
execFileSync('ffmpeg', ['-y', '-loglevel', 'error', ...thumbs.flatMap((p) => ['-i', p]), '-filter_complex',
  thumbs.map((_, i) => `[${i}:v]scale=360:640[v${i}]`).join(';') + ';' + thumbs.map((_, i) => `[v${i}]`).join('') +
  `xstack=inputs=${n}:layout=` + thumbs.map((_, i) => `${(i % cols) * 360}_${Math.floor(i / cols) * 640}`).join('|') + ':fill=black',
  '-frames:v', '1', '-q:v', '3', path.join(OUT, 'graphics-storyboard.jpg')]);
thumbs.forEach((p) => fs.unlinkSync(p));
console.log('storyboard -> ' + path.relative(process.cwd(), path.join(OUT, 'graphics-storyboard.jpg')));
