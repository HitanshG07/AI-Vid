// STILLPOINT V9 CLI:  node render_episode.mjs <story.json> [--dry-run] [--quick [--frames a,b] [--out dir]] [--watch] [--aspect 16:9] [--nopost ao,dof,san,bloom,msaa,smaa,rim,env,nosun,nofill,nrm,direct] [--bisect f,x,y] [--pix f,x,y] [--lights f] [--probe f]
//  schema + lint (Node) -> audio RMS (python) -> vite build -> static server (+ binary capture POST) -> warm persistent Chrome
//  (ANGLE D3D11, NVIDIA asserted) -> mount story.json -> smart OBB + framing QA -> in-page WebCodecs capture -> ffmpeg -c copy
//  -> mux_audio.py (voice, frame-exact SFX, ducked BGM, safe-zone captions) -> thumbnail + contact sheet + v8_benchmark.json
import { build } from 'vite';
import { chromium } from 'playwright';
import http from 'node:http';
import { spawn, spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { validateSchema, lint } from './src/story_linter.js';

const HERE = path.dirname(fileURLToPath(import.meta.url));
const args = process.argv.slice(2), flag = (k) => args.includes(k), opt = (k, d) => (args.includes(k) ? args[args.indexOf(k) + 1] : d);
const HERE0 = path.dirname(fileURLToPath(import.meta.url));
// accept cwd-relative, three_v8-relative or repo-root-relative (e.g. stories/019_x/story.json) paths
const storyArg = args.find((a) => a.endsWith('.json'));
const storyPath = storyArg && [path.resolve(storyArg), path.resolve(HERE0, storyArg), path.resolve(HERE0, '..', storyArg)].find((p) => fs.existsSync(p));
if (storyArg && !storyPath) { console.error('story not found:', storyArg); process.exit(1); }
const IN_STORIES = storyPath && path.relative(path.resolve(HERE0, '..', 'stories'), storyPath).split(path.sep)[0] !== '..';
const MARKS_ONLY = flag('--render-marks') && !storyPath;

const SFX_DIR = path.resolve(HERE, '..', 'assets', 'sfx');
const t00 = Date.now();

// ---------------------------------------------------------------- 1. schema + lint (Node, < 50 ms)
const sroot0 = () => path.dirname(path.resolve(storyPath));
let story = null, OUT = path.join(HERE, 'output'), lintMs = 0;
if (storyPath) {
  const a = performance.now();
  story = JSON.parse(fs.readFileSync(storyPath, 'utf8'));
  const se = validateSchema(story, JSON.parse(fs.readFileSync(path.join(HERE, 'story.schema.json'), 'utf8')));
  const lr = lint(story, { root: path.dirname(path.resolve(storyPath)), sfxDir: SFX_DIR });
  lintMs = performance.now() - a;
  [...se, ...lr.errors].forEach((e) => console.log('ERROR', e)); lr.warnings.forEach((w) => console.log('WARN ', w));
  console.log(`LINT schema ${se.length} errors, lint ${lr.errors.length} errors, ${lr.warnings.length} warnings, ${lr.duration.toFixed(2)} s of shots (${lintMs.toFixed(0)} ms)`);
  if (se.length || lr.errors.length) process.exit(1);
  const fpsArg = +opt('--fps', story.meta.fps);
  if (fpsArg !== story.meta.fps) story.meta.fps = fpsArg;
  OUT = IN_STORIES ? path.join(path.dirname(storyPath), 'output') : path.join(HERE, 'output', story.meta.id);
  if (opt('--out')) OUT = path.resolve(sroot0(), opt('--out'));
  fs.mkdirSync(OUT, { recursive: true });
}
fs.mkdirSync(OUT, { recursive: true });
const ASPECT = opt('--aspect', story?.meta?.aspect || '9:16');
if (!['9:16', '16:9'].includes(ASPECT)) { console.error('bad --aspect', ASPECT); process.exit(1); }
const [VW, VH] = ASPECT === '16:9' ? [2560, 1440] : [1440, 2560];
const SHEET = ASPECT === '16:9' ? 'scale=640:360' : 'scale=360:640';
const sroot = storyPath ? path.dirname(path.resolve(storyPath)) : HERE;
const rp = (p) => path.resolve(sroot, p);

// ---------------------------------------------------------------- 2. audio analysis
const audio = {};
if (story?.audio?.voice) {
  const rms = path.join(OUT, 'rms.json');
  if (!fs.existsSync(rms) || JSON.parse(fs.readFileSync(rms)).fps !== story.meta.fps)
    spawnSync('python', [path.join(HERE, 'scripts', 'extract_rms.py'), rp(story.audio.voice), String(story.meta.fps), rms], { stdio: 'inherit' });
  audio.rms = JSON.parse(fs.readFileSync(rms));
  if (story.audio.words) audio.words = JSON.parse(fs.readFileSync(rp(story.audio.words), 'utf8'));
  if (story.audio.speakers) audio.speakers = JSON.parse(fs.readFileSync(rp(story.audio.speakers), 'utf8'));
  const vd = +spawnSync('ffprobe', ['-v', 'error', '-show_entries', 'format=duration', '-of', 'csv=p=0', rp(story.audio.voice)]).stdout.toString();
  const sd = story.shots.reduce((a, s) => a + s.dur, 0);
  if (sd < vd - 0.05) console.log(`WARN  shots total ${sd.toFixed(2)} s < voice ${vd.toFixed(2)} s -> extend the last shot by ${(vd - sd).toFixed(2)} s`);
}

// ---------------------------------------------------------------- 3. server (static + read-only V7 mounts + capture sinks)
const CACHE = path.resolve(HERE, '..', 'assets', 'v8_cache');
const MOUNTS = [['/assets_cache/', CACHE], ['/kits/', path.join(CACHE, 'v38_pack', 'kits')], ['/oakhaven_kits/', path.join(CACHE, 'oakhaven_kits')], ['/assets_glb/', path.join(HERE, 'assets_glb')], ['/', path.join(HERE, 'dist')]];
const MIME = { '.html': 'text/html', '.js': 'text/javascript', '.png': 'image/png', '.json': 'application/json', '.gltf': 'model/gltf+json',
  '.glb': 'model/gltf-binary', '.bin': 'application/octet-stream' };
const misses = [];
const raw = path.join(OUT, 'video.h264');
const server = http.createServer((req, res) => {
  const url = decodeURIComponent(req.url.split('?')[0]);
  if (req.method === 'POST' && (url.startsWith('/cap/') || url.startsWith('/file/'))) {
    const file = url.startsWith('/cap/') ? raw : path.join(OUT, path.basename(url.slice(6)));
    const w = fs.createWriteStream(file, { flags: url.startsWith('/cap/') ? 'a' : 'w' });
    req.pipe(w); w.on('finish', () => { res.writeHead(200); res.end(); }); return;
  }
  for (const [p, base] of MOUNTS) {
    if (!url.startsWith(p)) continue;
    const f = path.resolve(base, url.slice(p.length));
    if (!f.startsWith(base) || !fs.existsSync(f) || fs.statSync(f).isDirectory()) continue;
    res.writeHead(200, { 'Content-Type': MIME[path.extname(f).toLowerCase()] || 'application/octet-stream', 'Cache-Control': 'no-store' });
    return fs.createReadStream(f).pipe(res);
  }
  misses.push(url); res.writeHead(404); res.end();
});
const ff = (a, cwd) => { const p = spawnSync('ffmpeg', ['-y', '-v', 'error', ...a], { cwd }); if (p.status) throw new Error('ffmpeg: ' + p.stderr.toString().slice(-500)); };

let browser;
const DONE = Symbol('done'), done = (c) => { process.exitCode = c; throw DONE; };
try {
  await build({ configFile: path.join(HERE, 'vite.config.js'), logLevel: 'warn', build: { outDir: path.join(HERE, 'dist'), emptyOutDir: true, chunkSizeWarningLimit: 4000 } });
  await new Promise((r) => server.listen(5196, r));
  browser = await chromium.launchPersistentContext(path.join(HERE, '.chrome_profile'), {
    channel: 'chrome', headless: !flag('--watch'), viewport: flag('--watch') ? (ASPECT === '16:9' ? { width: 800, height: 450 } : { width: 450, height: 800 }) : { width: VW, height: VH }, deviceScaleFactor: 1,   // --watch: visible window, watch it render live
    args: [...(flag('--watch') ? ['--window-position=40,20'] : []), '--use-gl=angle', '--use-angle=d3d11', '--enable-webgl', '--ignore-gpu-blocklist', '--disable-software-rasterizer', '--force-high-performance-gpu'] });
  const page = browser.pages()[0] || await browser.newPage();
  // --watch: window fits a laptop (450x800 CSS); the canvas keeps its full VWxVH drawing buffer, only CSS-scaled
  const WATCH_CSS = `canvas{width:${ASPECT === '16:9' ? 800 : 450}px!important;height:${ASPECT === '16:9' ? 450 : 800}px!important}html,body{overflow:hidden;background:#000}`;
  if (flag('--watch')) page.on('load', () => page.addStyleTag({ content: WATCH_CSS }).catch(() => {}));
  const errors = [];
  page.on('pageerror', (e) => { console.log('[pageerror]', e.message); errors.push(e.message); });
  page.on('console', (m) => { if (m.type() === 'error' || m.type() === 'warning') { console.log('[page]', m.text()); if (m.type() === 'error') errors.push(m.text()); } });
  await page.goto(`http://localhost:5196/episode.html?aspect=${encodeURIComponent(ASPECT)}&nopost=${opt('--nopost', '')}`, { waitUntil: 'load' });
  const eng = await page.evaluate(() => window.engineReady);
  console.log('ENGINE', JSON.stringify(eng));
  if (!/nvidia/i.test(eng.gpu.renderer) || /swiftshader|basic render/i.test(eng.gpu.renderer)) throw new Error('REFUSED non-NVIDIA renderer: ' + eng.gpu.renderer);
  if (misses.length) throw new Error('404s: ' + misses.join(', '));

  if (flag('--render-marks')) {
    for (const [s, z] of [['town_street'], ['school_campus', 'hallway'], ['school_campus', 'classroom'], ['school_campus', 'rooftop'], ['pinecrest_park'], ['oakhaven_market_pier']])
      console.log('MARKS', s, z || '', await page.evaluate(([a, b]) => window.renderMarks(a, b), [s, z]));
    if (MARKS_ONLY) done(0);
  }

  // ---------------------------------------------------------------- 4. mount + QA gates
  const info = await page.evaluate(([s, a]) => window.mountJson(s, a), [story, audio]);
  console.log('MOUNT', JSON.stringify({ ...info, sfx: info.sfx.length }));
  const qa = await page.evaluate(() => window.storyQa(2));
  console.log(`QA collisions ${qa.collisions}  framing ${qa.framing_errors}  (${qa.frames_checked} frames @ step ${qa.step}, ${qa.ms.toFixed(0)} ms)`);
  Object.entries(qa.groups).forEach(([k, [a, b, n]]) => console.log(`  f${a}-${b} x${n}  ${k}`));
  const dryMs = lintMs + qa.ms;
  console.log(`DRY-RUN gates: schema+lint ${lintMs.toFixed(0)} ms + OBB/framing ${qa.ms.toFixed(0)} ms = ${dryMs.toFixed(0)} ms`);
  if (process.env.DBG) console.log('PROPS', JSON.stringify(await page.evaluate(() => window.__props('town_street'))));
  if (opt('--lights')) { console.log('LIGHTS', JSON.stringify(await page.evaluate((f) => window.__lightProbe(f), +opt('--lights')))); done(0); }
  if (opt('--pix')) { const [f, x, y] = opt('--pix').split(',').map(Number); console.log('PIX', JSON.stringify(await page.evaluate(([a, b, c]) => window.__pix(a, b, c), [f, x, y]))); done(0); }
  if (opt('--bisect')) { const [f, x, y] = opt('--bisect').split(',').map(Number); (await page.evaluate(([a, b, c]) => window.__passBisect(a, b, c), [f, x, y])).forEach((r) => console.log('PASS', ...r)); done(0); }
  if (opt('--probe')) { console.log('PROBE', JSON.stringify(await page.evaluate((f) => window.__glbProbe(f), +opt('--probe')))); done(0); }
  if (flag('--dry-run')) done(qa.collisions || qa.framing_errors ? 2 : 0);

  if (flag('--quick')) {                                                  // key stills + contact sheet only
    const frames = opt('--frames', null)?.split(',').map(Number) || info.contact;
    for (const [i, f] of frames.entries()) await page.evaluate(([n, fr]) => window.snap(n, fr), [`q_${String(i).padStart(2, '0')}_f${f}.jpg`, f]);
    const list = fs.readdirSync(OUT).filter((f) => /^q_\d+_f\d+\.jpg$/.test(f)).sort();
    const tmp = path.join(OUT, '_q'); fs.rmSync(tmp, { recursive: true, force: true }); fs.mkdirSync(tmp);
    list.forEach((f, i) => ff(['-i', path.join(OUT, f), '-vf', `${SHEET},drawtext=fontfile='C\\:/Windows/Fonts/arialbd.ttf':text='${f.replace('.jpg', '')}':x=10:y=10:fontsize=24:fontcolor=yellow:box=1:boxcolor=black@0.6`,
      path.join(tmp, `t${i}.png`)]));
    ff(['-i', path.join(tmp, 't%d.png'), '-vf', `tile=${Math.min(6, list.length)}x${Math.ceil(list.length / 6)}:padding=6:color=0x181818`, '-frames:v', '1', path.join(OUT, 'quick_sheet.png')]);
    fs.rmSync(tmp, { recursive: true, force: true });
    console.log('QUICK', path.join(OUT, 'quick_sheet.png'));
    done(0);
  }

  // ---------------------------------------------------------------- 5. full capture
  const fps = story.meta.fps;
  const memBefore = await page.evaluate(() => window.mem());
  fs.writeFileSync(raw, '');
  const cap = await page.evaluate(([id, f]) => window.captureStory(id, f), [story.meta.id, fps]);
  const msf = cap.ms / cap.frames;
  console.log('CAPTURE', JSON.stringify(cap), `${msf.toFixed(1)} ms/frame`);
  const video = path.join(OUT, 'video_silent.mp4');
  ff(['-r', String(fps), '-f', 'h264', '-i', raw, '-c', 'copy', video]);
  const nb = +spawnSync('ffprobe', ['-v', 'error', '-count_packets', '-select_streams', 'v:0', '-show_entries', 'stream=nb_read_packets', '-of', 'csv=p=0', video]).stdout.toString();
  const switches = await page.evaluate(() => window.storySwitches());
  const memAfter = await page.evaluate(() => window.mem());
  // captions safe-zone data + sfx cues -> mux
  const boxes = await page.evaluate(() => window.captionBoxes());
  fs.writeFileSync(path.join(OUT, 'cues.json'), JSON.stringify({ fps, width: VW, height: VH, aspect: ASPECT, frames: info.frames, sfx: info.sfx, shots: boxes }));
  const final = path.join(OUT, `final_${fps}fps.mp4`), tm = Date.now();
  const mx = spawnSync('python', [path.join(HERE, 'scripts', 'mux_audio.py'), path.resolve(storyPath), video, path.join(OUT, 'cues.json'), final, SFX_DIR], { stdio: 'inherit' });
  if (mx.status) throw new Error('mux failed');
  const muxS = (Date.now() - tm) / 1000;
  // thumbnail: tagged frame, full frame, boosted rim light, zero captions
  await page.evaluate((f) => window.snap('thumbnail.png', f, { rimBoost: 1.8 }), info.thumbnail);
  ff(['-i', path.join(OUT, 'thumbnail.png'), '-q:v', '2', path.join(OUT, 'thumbnail.jpg')]); fs.rmSync(path.join(OUT, 'thumbnail.png'));
  // contact sheet from the FINAL video (one frame per shot)
  const tmp = path.join(OUT, '_cs'); fs.rmSync(tmp, { recursive: true, force: true }); fs.mkdirSync(tmp);
  info.shots.forEach(([id, a, b], i) => ff(['-ss', String(((a + b) / 2) / fps), '-i', final, '-frames:v', '1', '-vf',
    `${SHEET},drawtext=fontfile='C\\:/Windows/Fonts/arialbd.ttf':text='${id}':x=10:y=10:fontsize=24:fontcolor=yellow:box=1:boxcolor=black@0.6`, path.join(tmp, `t${i}.png`)]));
  const n = info.shots.length;
  ff(['-i', path.join(tmp, 't%d.png'), '-vf', `tile=${Math.min(6, n)}x${Math.ceil(n / 6)}:padding=6:color=0x181818`, '-frames:v', '1', path.join(OUT, 'contact_sheet.png')]);
  fs.rmSync(tmp, { recursive: true, force: true });
  const memUnmount = await page.evaluate(() => window.unmountStory());
  // ---------------------------------------------------------------- 6. memory steady state (3 mount -> render -> unmount cycles)
  const cycles = [];
  if (!flag('--no-cycles')) for (let k = 0; k < 3; k++) {
    await page.evaluate(([s, a]) => window.mountJson(s, a), [story, audio]);
    await page.evaluate((nf) => { for (let f = 0; f < nf; f += 12) window.renderFrame(f); }, info.frames);
    cycles.push(await page.evaluate(() => window.unmountStory()));
  }
  const size = fs.statSync(final).size;
  const bench = {
    gpu_renderer: eng.gpu.renderer, engine_load_ms: Math.round(eng.loadMs), resolution: `${VW}x${VH}`, aspect: ASPECT, fps, frames: cap.frames,
    duration_s: +(cap.frames / fps).toFixed(2), capture: { mode: cap.mode, codec: cap.codec, hw: cap.hw, bitrate_bps: 4_500_000, gop: 60 },
    render_seconds: +(cap.ms / 1000).toFixed(2), ms_per_frame: +msf.toFixed(1), gate_ms_per_frame: 60, gate_pass: msf <= 60,
    projected_40s_60fps_minutes: +((msf * 2400) / 60000).toFixed(2), mux_seconds: +muxS.toFixed(1), packets_in_mp4: nb,
    dry_run_gate_ms: Math.round(dryMs), qa_frames_checked: qa.frames_checked, qa_step: qa.step,
    qa_live_collisions: qa.collisions, qa_framing_errors: qa.framing_errors, black_frames: cap.black, scene_switches: switches,
    memory_before: memBefore, memory_after: memAfter, memory_after_unmount: memUnmount,
    memory_steady_state: { cycles, geometries_flat: cycles.every((c) => c.geometries === cycles[0]?.geometries),
      textures_flat: cycles.every((c) => c.textures === cycles[0]?.textures) },
    gpu_memory_leak: cycles.length ? !(cycles.every((c) => c.geometries === cycles[0].geometries && c.textures === cycles[0].textures)) : null,
    final_mp4_mb: +(size / 1e6).toFixed(2), wall_clock_total_s: +((Date.now() - t00) / 1000).toFixed(1), page_errors: errors,
  };
  fs.writeFileSync(path.join(OUT, 'v8_benchmark.json'), JSON.stringify(bench, null, 1));
  console.log('BENCH', JSON.stringify({ ms_per_frame: bench.ms_per_frame, gate_pass: bench.gate_pass, collisions: bench.qa_live_collisions,
    framing: bench.qa_framing_errors, black: bench.black_frames, leak: bench.gpu_memory_leak, mb: bench.final_mp4_mb, wall_s: bench.wall_clock_total_s }));
} catch (e) { if (e !== DONE) throw e; } finally {
  if (browser) await browser.close();
  server.close();
}
