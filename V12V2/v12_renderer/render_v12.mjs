#!/usr/bin/env node
// StudVerse V12V2 renderer driver.
//   node render_v12.mjs --build <ep>/build --mode calibration|animatic|gate05|full [--frames 0,30,60] [--out path]
//        [--compare-ref <image|video>] [--no-audio]
// calibration : PNG stills of --frames at 540x960 (no fog, no bloom/vignette: parity with Cycles)
// animatic    : 360x640, every 2nd frame (15 fps), audio + captions -> <build>/animatic.mp4
// gate05      : 540x960 @ 30 fps, audio + captions -> <build>/gate05.mp4 + START/MID/END PNGs per shot
// full        : 1080x1920 @ 30 fps master, yuv420p BT.709 TV range, H.264 CRF 16 + AAC -> <build>/master.mp4
// --compare-ref: ffmpeg hstack of the output next to a reference (same height) -> <out>_compare.(jpg|mp4)
import { spawn, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import http from 'node:http';
import path from 'node:path';
import { fileURLToPath } from 'node:url';

const NVENC = spawnSync('ffmpeg', ['-v', 'error', '-f', 'lavfi', '-i', 'color=s=256x256:d=0.1', '-c:v', 'h264_nvenc',
  '-f', 'null', '-']).status === 0;
const HERE = path.dirname(fileURLToPath(import.meta.url));
const REPO = path.resolve(HERE, '..', '..');
const args = Object.fromEntries(process.argv.slice(2).reduce((acc, a, i, all) => {
  if (a.startsWith('--')) acc.push([a.slice(2), all[i + 1] && !all[i + 1].startsWith('--') ? all[i + 1] : true]);
  return acc;
}, []));
const mode = args.mode || 'gate05';
const build = path.resolve(args.build || '.');
const manifest = JSON.parse(fs.readFileSync(path.join(build, 'manifest.json'), 'utf8'));
const epDir = path.dirname(build);
const SIZES = { calibration: [540, 960], animatic: [360, 640], gate05: [540, 960], full: [1080, 1920] };
const [W, H] = (args.size ? args.size.split('x').map(Number) : SIZES[mode]);

const MIME = { '.js': 'text/javascript', '.mjs': 'text/javascript', '.html': 'text/html', '.json': 'application/json',
  '.glb': 'model/gltf-binary', '.exr': 'application/octet-stream', '.png': 'image/png', '.jpg': 'image/jpeg' };
function serve() {
  return new Promise((res) => {
    const srv = http.createServer((req, rsp) => {
      const p = path.join(REPO, decodeURIComponent(req.url.split('?')[0]));
      if (!p.startsWith(REPO) || !fs.existsSync(p) || fs.statSync(p).isDirectory()) { rsp.writeHead(404); rsp.end(); return; }
      rsp.writeHead(200, { 'Content-Type': MIME[path.extname(p)] || 'application/octet-stream' });
      fs.createReadStream(p).pipe(rsp);
    }).listen(0, '127.0.0.1', () => res(srv));
  });
}

function ffmpegPipe(out, fps, withAudio) {
  const audio = withAudio && manifest.audio ? path.join(epDir, manifest.audio) : null;
  const ass = path.join(epDir, 'audio', 'captions.ass');
  const fonts = path.join(REPO, 'assets', 'fonts');
  const esc = (p) => p.replace(/\\/g, '/').replace(/^([A-Za-z]):/, '$1\\:');
  const vf = [];
  if (withAudio && fs.existsSync(ass)) vf.push(`ass='${esc(ass)}':fontsdir='${esc(fonts)}'`);
  vf.push('scale=out_color_matrix=bt709:out_range=tv',
    'setparams=color_primaries=bt709:color_trc=bt709:colorspace=bt709:range=tv', 'format=yuv420p');
  const a = ['-y', '-loglevel', 'error', '-f', 'image2pipe', '-c:v', 'mjpeg', '-framerate', String(fps), '-i', '-'];
  if (audio && fs.existsSync(audio)) a.push('-i', audio);
  // RTX NVENC when present (CPU x264 'slow' throttled the master); x264 fallback keeps the old settings
  const enc = NVENC ? ['-c:v', 'h264_nvenc', '-preset', 'p6', '-tune', 'hq', '-rc', 'vbr', '-cq', mode === 'full' ? '17' : '21', '-b:v', '0']
    : ['-c:v', 'libx264', '-preset', mode === 'full' ? 'slow' : 'veryfast', '-crf', mode === 'full' ? '16' : '20'];
  a.push('-vf', vf.join(','), ...enc, '-color_range', 'tv', '-colorspace', 'bt709', '-color_primaries', 'bt709',
    '-color_trc', 'bt709', '-movflags', '+faststart');
  if (audio && fs.existsSync(audio)) a.push('-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-shortest');
  a.push(out);
  return spawn('ffmpeg', a, { stdio: ['pipe', 'inherit', 'inherit'] });
}

function compare(out, ref) {
  const isVid = /\.(mp4|mov|webm)$/i.test(out);
  const target = out.replace(/\.(\w+)$/, isVid ? '_compare.mp4' : '_compare.jpg');
  const r = spawnSync('ffmpeg', ['-y', '-loglevel', 'error', '-i', out, '-i', ref, '-filter_complex',
    `[1:v]scale=-2:${H}[r];[0:v][r]hstack=inputs=2`, ...(isVid ? ['-c:v', 'libx264', '-crf', '20'] : []), target]);
  console.log(r.status === 0 ? `[V12V2] compare -> ${target}` : `[V12V2] compare failed: ${r.stderr}`);
}

async function main() {
  const { chromium } = await import('playwright');
  const srv = await serve();
  const url = `http://127.0.0.1:${srv.address().port}`;
  const browser = await chromium.launch({ headless: true, args: ['--use-angle=d3d11', '--enable-gpu',
    '--ignore-gpu-blocklist', '--enable-unsafe-webgpu', '--disable-gpu-sandbox'] });
  const page = await browser.newPage({ viewport: { width: W, height: H } });
  page.on('console', (m) => { if (m.type() === 'error') console.log('[page]', m.text()); });
  page.on('pageerror', (e) => console.log('[pageerror]', e.message));
  await page.goto(`${url}/V12V2/v12_renderer/viewer.html`);
  await page.waitForFunction(() => window.__v12_loaded === true);
  const rel = path.relative(REPO, path.join(build, 'manifest.json')).replace(/\\/g, '/');
  const calib = mode === 'calibration';
  const t0 = Date.now();
  const report = await page.evaluate(([m, o]) => window.V12.load(m, o), [`/${rel}`,
    { width: W, height: H, post: !calib, fog: !calib, ...(args.ao ? { ao: args.ao !== 'off' } : {}), envYawSign: Number(args.envsign || -1), ...(args.ev !== undefined ? { ev: Number(args.ev) } : {}),
      ...(args.bounce !== undefined ? { bounce: { color: [0.55, 0.47, 0.40], intensity: Number(args.bounce) } } : {}),
      ...(args.tonemap ? { tonemap: args.tonemap } : {}),
      ...(args.probegain !== undefined ? { probeGain: Number(args.probegain) } : {}),
      ...(args.bgain !== undefined ? { bounceGain: Number(args.bgain) } : {}),
      ...(args.shelter !== undefined ? { shelterSky: Number(args.shelter) } : {}),
      ...(args.envyawoff !== undefined ? { envYawOffset: Number(args.envyawoff) } : {}),
      ...(args.groundsky !== undefined ? { groundSky: Number(args.groundsky) } : {}) }]);
  report.gpu = await page.evaluate(() => window.V12.gpu());
  report.load_s = (Date.now() - t0) / 1000;
  console.log('[V12V2] loaded', JSON.stringify(report));
  fs.writeFileSync(path.join(build, `render_report_${mode}.json`), JSON.stringify(report, null, 1));

  const total = manifest.total_frames;
  const tR = Date.now();
  if (calib || args.frames) {
    const frames = String(args.frames || '0').split(',').map(Number);
    const dir = args.out || path.join(build, 'calib_three');
    fs.mkdirSync(dir, { recursive: true });
    for (const f of frames) {
      await page.evaluate((x) => window.V12.frame(x), f);
      const b64 = await page.evaluate(() => window.V12.grab('png'));
      fs.writeFileSync(path.join(dir, `f${String(f).padStart(4, '0')}.png`), Buffer.from(b64, 'base64'));
    }
    console.log(`[V12V2] ${frames.length} stills -> ${dir} in ${((Date.now() - tR) / 1000).toFixed(2)}s`);
  } else {
    const step = mode === 'animatic' ? 2 : 1;
    const fps = manifest.fps / step;
    const out = args.out || path.join(build, mode === 'full' ? 'master.mp4' : `${mode}.mp4`);
    const ff = ffmpegPipe(out, fps, !args['no-audio']);
    const stills = mode === 'gate05' ? new Map() : null;
    if (stills) for (const s of manifest.shots) {
      for (const [tag, f] of [['START', s.f0], ['MID', (s.f0 + s.f1) >> 1], ['END', s.f1]]) stills.set(f, `s${s.id}_${tag}`);
    }
    const sdir = path.join(build, 'gate05_frames');
    if (stills) fs.mkdirSync(sdir, { recursive: true });
    let n = 0;
    const all = []; for (let f = 0; f < total; f += step) all.push(f);
    const BATCH = 16;
    for (let i = 0; i < all.length; i += BATCH) {
      const fr = all.slice(i, i + BATCH);
      const b64s = await page.evaluate(([x, q]) => window.V12.renderBatch(x, q), [fr, 0.93]);
      for (let k = 0; k < fr.length; k++) {
        const buf = Buffer.from(b64s[k], 'base64');
        if (!ff.stdin.write(buf)) await new Promise((r) => ff.stdin.once('drain', r));
        if (stills && stills.has(fr[k])) fs.writeFileSync(path.join(sdir, `${stills.get(fr[k])}.jpg`), buf);
        if (++n % 60 === 0) process.stdout.write(`
[V12V2 ${mode}] ${fr[k]}/${total} ${(n / ((Date.now() - tR) / 1000)).toFixed(1)} fps   `);
      }
    }
    ff.stdin.end();
    await new Promise((r) => ff.on('close', r));
    const sec = (Date.now() - tR) / 1000;
    console.log(`\n[V12V2] ${mode} ${n} frames in ${sec.toFixed(1)}s (${(n / sec).toFixed(1)} fps) -> ${out}`);
    report.render_s = sec; report.frames = n;
    fs.writeFileSync(path.join(build, `render_report_${mode}.json`), JSON.stringify(report, null, 1));
    if (args['compare-ref']) compare(out, path.resolve(args['compare-ref']));
  }
  await browser.close();
  srv.close();
}
main().catch((e) => { console.error(e); process.exit(1); });
