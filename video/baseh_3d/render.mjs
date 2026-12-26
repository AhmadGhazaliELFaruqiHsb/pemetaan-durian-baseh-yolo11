// Render film.html frame demi frame lewat Chrome headless (CDP), lalu gabung dengan ffmpeg.
// Butuh Node 22+, Google Chrome, dan ffmpeg. Tanpa npm install.
//
//   node video/baseh_3d/render.mjs --gambar 2,20,45 --out outputs/video/gambar
//   node video/baseh_3d/render.mjs --dari 0 --sampai 12 --w 960 --h 540 --out outputs/video/klip.mp4
import http from 'node:http';
import fs from 'node:fs';
import os from 'node:os';
import path from 'node:path';
import { spawn } from 'node:child_process';
import { fileURLToPath } from 'node:url';

const arg = (n, d) => { const i = process.argv.indexOf('--' + n); return i > 0 ? process.argv[i + 1] : d; };
const HERE = path.dirname(fileURLToPath(import.meta.url));
const ROOT = path.resolve(HERE, '../..');
const W = +arg('w', 1920), H = +arg('h', 1080), FPS = +arg('fps', 30), SUB = +arg('sub', 1);
const GAMBAR = arg('gambar', null), OUT = path.resolve(arg('out', 'outputs/video/hasil.mp4'));
const DARI = +arg('dari', 0), SAMPAI = +arg('sampai', 10), AUDIO = arg('audio', null);
const EKSTRA = arg('q', ''), HAL = arg('hal', 'film.html');

const MIME = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.json': 'application/json', '.jpg': 'image/jpeg' };
const BOLEH = [HERE, path.join(ROOT, 'outputs', 'video', 'data')];
const server = http.createServer((req, res) => {
  const full = path.resolve(ROOT, '.' + decodeURIComponent(req.url.split('?')[0]));
  if (!BOLEH.some((b) => full.startsWith(b + path.sep)) || !fs.existsSync(full)) { res.writeHead(404); res.end(); return; }
  res.writeHead(200, { 'Content-Type': MIME[path.extname(full)] || 'application/octet-stream' });
  fs.createReadStream(full).pipe(res);
});
await new Promise((r) => server.listen(0, '127.0.0.1', r));
const url = `http://127.0.0.1:${server.address().port}/video/baseh_3d/${HAL}?w=${W}&h=${H}&sub=${SUB}&fps=${FPS}&${EKSTRA}`;

const prof = fs.mkdtempSync(path.join(os.tmpdir(), 'baseh3d-'));
const chrome = spawn(process.env.CHROME_PATH || 'C:/Program Files/Google/Chrome/Application/chrome.exe', [
  '--headless=new', '--use-angle=d3d11', '--ignore-gpu-blocklist', '--force_high_performance_gpu', '--hide-scrollbars',
  '--mute-audio', '--no-first-run', '--force-device-scale-factor=1', `--user-data-dir=${prof}`, `--window-size=${W},${H}`,
  '--remote-debugging-port=0', 'about:blank'], { stdio: ['ignore', 'ignore', 'pipe'] });
const tutup = (kode) => { try { chrome.kill(); } catch {} server.close(); setTimeout(() => { try { fs.rmSync(prof, { recursive: true, force: true }); } catch {} process.exit(kode); }, 600); };
const dev = await new Promise((ok, no) => {
  let b = ''; const to = setTimeout(() => no(new Error('Chrome tidak merespons')), 30000);
  chrome.stderr.on('data', (c) => { b += c; const m = b.match(/listening on (ws:\S+)/); if (m) { clearTimeout(to); ok(m[1]); } });
});
const daftar = await (await fetch(dev.replace('ws:', 'http:').replace(/\/devtools.*/, '/json'))).json();
const ws = new WebSocket(daftar.find((t) => t.type === 'page').webSocketDebuggerUrl);
await new Promise((r) => ws.addEventListener('open', r, { once: true }));
let id = 0; const tunggu = new Map();
ws.addEventListener('message', (e) => {
  const m = JSON.parse(e.data);
  if (m.id) { const p = tunggu.get(m.id); tunggu.delete(m.id); m.error ? p.no(new Error(m.error.message)) : p.ok(m.result); }
  else if (m.method === 'Runtime.exceptionThrown') console.error('JS:', m.params.exceptionDetails.exception?.description || m.params.exceptionDetails.text);
  else if (m.method === 'Runtime.consoleAPICalled') console.log('[hal]', m.params.args.map((a) => a.value ?? a.description).join(' ').slice(0, 1500));
});
const kirim = (method, params = {}) => new Promise((ok, no) => { tunggu.set(++id, { ok, no }); ws.send(JSON.stringify({ id, method, params })); });
const jalankan = async (x) => {
  const r = await kirim('Runtime.evaluate', { expression: x, awaitPromise: true, returnByValue: true });
  if (r.exceptionDetails) throw new Error(r.exceptionDetails.exception?.description || r.exceptionDetails.text);
  return r.result.value;
};

try {
  await kirim('Runtime.enable'); await kirim('Page.enable');
  await kirim('Emulation.setDeviceMetricsOverride', { width: W, height: H, deviceScaleFactor: 1, mobile: false });
  await kirim('Page.navigate', { url });
  const t0 = Date.now();
  while (!(await jalankan('window.SIAP===true').catch(() => false))) {
    if (await jalankan('window.GAGAL===true').catch(() => false)) throw new Error('Halaman galat saat disiapkan');
    if (Date.now() - t0 > 180000) throw new Error('Halaman tidak siap dalam 180 detik');
    await new Promise((r) => setTimeout(r, 300));
  }
  console.log('siap dalam', ((Date.now() - t0) / 1000).toFixed(1), 'dtk;', await jalankan('window.INFO'));
  const potret = async (t, format) => {
    await jalankan(`renderAt(${t})`);
    const r = await kirim('Page.captureScreenshot', { format, ...(format === 'jpeg' ? { quality: 96 } : {}) });
    return Buffer.from(r.data, 'base64');
  };
  if (GAMBAR) {
    fs.mkdirSync(OUT, { recursive: true });
    for (const s of GAMBAR.split(',')) {
      const f = path.join(OUT, `t${s.replace('.', '_')}.png`); const a = Date.now();
      fs.writeFileSync(f, await potret(+s, 'png')); console.log(f, Date.now() - a, 'ms');
    }
  } else {
    fs.mkdirSync(path.dirname(OUT), { recursive: true });
    const ff = spawn('ffmpeg', ['-y', '-v', 'error', '-f', 'image2pipe', '-c:v', 'mjpeg', '-r', String(FPS), '-i', '-',
      ...(AUDIO ? ['-i', AUDIO, '-c:a', 'aac', '-b:a', '192k', '-shortest'] : []),
      '-c:v', 'libx264', '-crf', arg('crf', '17'), '-preset', 'medium', '-pix_fmt', 'yuv420p', '-movflags', '+faststart', OUT], { stdio: ['pipe', 'inherit', 'inherit'] });
    const n = Math.round((SAMPAI - DARI) * FPS); const a = Date.now();
    for (let i = 0; i < n; i++) {
      const b = await potret(DARI + i / FPS, 'jpeg');
      if (!ff.stdin.write(b)) await new Promise((r) => ff.stdin.once('drain', r));
      if (i % 60 === 59) console.log(`${i + 1}/${n} frame, ${((Date.now() - a) / (i + 1)).toFixed(0)} ms/frame`);
    }
    ff.stdin.end(); const k = await new Promise((r) => ff.on('close', r));
    if (k) throw new Error('ffmpeg gagal'); console.log('jadi:', OUT);
  }
  tutup(0);
} catch (e) { console.error(e.message); tutup(1); }
