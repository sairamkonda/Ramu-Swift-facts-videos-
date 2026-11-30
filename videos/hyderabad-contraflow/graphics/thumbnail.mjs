// Renders the reel's thumbnail / cover to out/contraflow-thumbnail.png (1080x1920)
// and a 3:4 preview of how Instagram's profile grid crops it.
//   node videos/hyderabad-contraflow/graphics/thumbnail.mjs [seconds into sources/heygen.mp4, default 0.4]
import { createRequire } from 'module';
import { execFileSync } from 'child_process';
import fs from 'fs';
import path from 'path';
import { fileURLToPath } from 'url';

const require = createRequire(import.meta.url);
let chromium;
try { ({ chromium } = require('playwright')); } catch { ({ chromium } = require('/opt/node22/lib/node_modules/playwright')); }

const HERE = path.dirname(fileURLToPath(import.meta.url));
const REEL = path.join(HERE, '..');
const REPO = path.join(REEL, '..', '..');
const OUT = path.join(REPO, 'out');
fs.mkdirSync(OUT, { recursive: true });
const at = process.argv[2] || '0.4';

// avatar frame from the HeyGen render, upscaled to 1080 wide with a light sharpen
const heygen = path.join(REEL, 'sources', 'heygen.mp4');
if (!fs.existsSync(heygen)) throw new Error('missing ' + heygen);
const frame = path.join(OUT, 'contraflow-thumb-avatar.png');
execFileSync('ffmpeg', ['-y', '-v', 'error', '-ss', at, '-i', heygen, '-frames:v', '1',
  '-vf', 'scale=1080:-1:flags=lanczos,unsharp=5:5:0.6', frame]);
const dataUrl = (p, type) => `data:${type};base64,` + fs.readFileSync(p).toString('base64');

const browser = await chromium.launch();
const page = await browser.newPage({ viewport: { width: 1080, height: 1920 } });
page.on('pageerror', (e) => console.error('page error:', e.message));
await page.goto('file://' + path.join(HERE, 'graphics.html'));
await page.evaluate(() => window.ready);
const telugu = 'file://' + path.join(REPO, 'fonts', 'NotoSansTelugu-Bold.ttf');
await page.addStyleTag({ content: `@font-face{font-family:NotoTe;src:url(${telugu})}` });
await page.evaluate(() => document.fonts.load('40px NotoTe', 'లో'));
await page.addScriptTag({ path: path.join(HERE, 'thumbnail.js') });
const png = await page.evaluate(async ([a, b]) => {
  const load = (src) => new Promise((ok, no) => { const i = new Image(); i.onload = () => ok(i); i.onerror = no; i.src = src; });
  window.drawThumb(await load(a), await load(b));
  return document.getElementById('c').toDataURL('image/png');
}, [dataUrl(frame, 'image/png'), dataUrl(path.join(REPO, 'brand', 'corner-badge.png'), 'image/png')]);
await browser.close();

const out = path.join(OUT, 'contraflow-thumbnail.png');
fs.writeFileSync(out, Buffer.from(png.split(',')[1], 'base64'));
fs.unlinkSync(frame);
execFileSync('ffmpeg', ['-y', '-v', 'error', '-i', out, '-vf', 'crop=1080:1440:0:240', path.join(OUT, 'contraflow-thumbnail-grid-preview.png')]);
console.log('wrote ' + path.relative(process.cwd(), out));
