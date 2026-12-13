#!/usr/bin/env node
// Studverse V9 capture CLI (run from studverse_v9/):
//   node renderer/capture.mjs --episode ep01_the_fence --dry-run [--mock-assets]
//   node renderer/capture.mjs --episode ep01_the_fence --proof [--watch] [--mock-assets]
//   node renderer/capture.mjs --episode ep01_the_fence --render --approved [--watch]
import { parseArgs } from 'node:util';
import { spawn } from 'node:child_process';
import { createHash } from 'node:crypto';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { validateStory, frameCheck, summaryLine } from '../engine/qa_gate.js';
import { buildAudioMix } from '../engine/sfx_mixer.js';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const { values: opt } = parseArgs({
  options: {
    episode: { type: 'string' }, 'dry-run': { type: 'boolean' }, proof: { type: 'boolean' }, render: { type: 'boolean' },
    approved: { type: 'boolean' }, watch: { type: 'boolean' }, 'mock-assets': { type: 'boolean' },
  },
});
const die = (msg) => { console.error(`[FAIL] ${msg}`); process.exit(1); };
if (!opt.episode) die('--episode <id> is required');
const mode = opt.render ? 'render' : opt.proof ? 'proof' : opt['dry-run'] ? 'dry-run' : die('choose --dry-run, --proof or --render');
if (mode === 'render' && !opt.approved) die('--render refuses to run without --approved (proof stills must be approved first)');
const mock = !!opt['mock-assets'];

const epDir = path.join(ROOT, 'episodes', opt.episode);
const outDir = path.join(epDir, 'output');
const readJSON = (p) => JSON.parse(fs.readFileSync(p, 'utf8'));
const story = readJSON(path.join(epDir, 'story.json'));
const rules = readJSON(path.join(ROOT, 'configs', 'engine_rules.json'));
const atmospheres = readJSON(path.join(ROOT, 'configs', 'atmospheres.json'));
fs.mkdirSync(outDir, { recursive: true });

const STEPS = { 'dry-run': 5, proof: 7, render: 7 }[mode];
let stepN = 0;
const step = (msg) => console.log(`[STEP ${++stepN}/${STEPS}] ${msg}`);
const counts = { schema: 0, lint: 0, collision: 0, framing: 0 };
const report = (kind, list) => { counts[kind] += list.length; list.forEach((m) => console.log(`  [${kind.toUpperCase()}] ${m}`)); };

// ---- Step 1: schema + lint on story.json (Node side) ----
step(`schema + lint: ${opt.episode} (${mode}${mock ? ', mock assets' : ''})`);
const exists = (rel) => fs.existsSync(path.join(ROOT, rel));
const v = validateStory(story, { atmospheres, rules, exists, mock, requireAudio: mode === 'render' });
v.warn.forEach((w) => console.log(`  [WARN] ${w}`));
report('schema', v.schema); report('lint', v.lint);
if (counts.schema) die(`schema errors, stopping. ${summaryLine(counts)}`);

// Audio plan (voice -14 LUFS, ducked BGM, frame-accurate SFX). Placeholders only warn here; --render uses the graph.
const mix = buildAudioMix(ROOT, story, 1);
mix.warnings.forEach((w) => console.log(`  [WARN] audio: ${w}`));
console.log(`  audio mix: ${mix.inputs.length} input(s)${mix.filter ? '' : ' -> render would be silent until audio is added'}`);

// Audio checksum lock written by scripts/build_ep01_audio.py: visual passes must never touch the audio.
const sumsFile = path.join(epDir, 'audio', 'checksums.json');
let audioDrift = 0;
if (fs.existsSync(sumsFile)) {
  for (const [rel, h] of Object.entries(readJSON(sumsFile))) {
    const ok = exists(rel) && createHash('md5').update(fs.readFileSync(path.join(ROOT, rel))).digest('hex') === h;
    if (!ok) { audioDrift++; console.log(`  [SCHEMA] audio checksum drift: ${rel}`); }
  }
  counts.schema += audioDrift;
  console.log(`  audio checksums: ${audioDrift ? `${audioDrift} DRIFT` : 'locked, unchanged'}`);
}
const missingAudio = v.warn.filter((w) => /audio/.test(w)).length + mix.warnings.length;

const audioFiles = ['voice_file', 'words_json', 'speakers_json', 'bgm_file'].map((k) => story.audio[k]).filter((f) => f && exists(f));
const md5 = (rel) => createHash('md5').update(fs.readFileSync(path.join(ROOT, rel))).digest('hex');
const audioLock = Object.fromEntries(audioFiles.map((f) => [f, md5(f)]));

// ---- Step 2: Vite + Chromium ----
step('starting Vite + Chromium (WebGL2)');
const { createServer } = await import('vite');
const server = await createServer({ configFile: path.join(ROOT, 'vite.config.js'), root: ROOT, appType: 'mpa', server: { port: 5199, strictPort: false, host: '127.0.0.1' } });
await server.listen();
const base = server.resolvedUrls.local[0].replace(/\/$/, '');
const { chromium } = await import('playwright');
const browser = await chromium.launch({
  headless: !opt.watch,
  args: ['--use-angle=d3d11', '--enable-gpu', '--ignore-gpu-blocklist', '--enable-unsafe-swiftshader', '--window-size=470,880'],
});
// deviceScaleFactor stays 1: the canvas backing buffer is fixed at 1440x2560 and CSS-scaled to 450x800.
const page = await browser.newPage({ viewport: { width: 450, height: 800 }, deviceScaleFactor: 1 });
page.on('console', (m) => { const t = m.text(); if (/^\[(WARN|gl|mock|rig|post)\]/.test(t) || m.type() === 'error') console.log(`  ${t}`); });
page.on('pageerror', (e) => console.log(`  [page error] ${e.message}`));
const shutdown = async (code) => { await browser.close().catch(() => {}); await server.close().catch(() => {}); process.exit(code); };

try {
  await page.goto(`${base}/renderer/index.html`);
  await page.waitForFunction(() => window.svReady === true, null, { timeout: 60000 });

  // ---- Step 3: load the episode ----
  step('loading hub, cast, animation bank, props, atmosphere');
  const info = await page.evaluate((a) => window.sv.load(a), { episode: opt.episode, mock, strictFaces: !!opt.render });
  console.log(`  ${info.shots} shots, ${info.frames} frames @ ${story.fps} fps, ${story.resolution.join('x')}`);

  // ---- Step 4: scene QA (anchors, clips, collisions, framing) ----
  step('scene QA: anchors, clips, look targets, collisions, framing');
  const q = await page.evaluate(() => window.sv.validate());
  for (const k of Object.keys(counts)) report(k, q[k]);
  const lip = q.lipsync;
  const lipLine = `lip-sync viseme active check: ${lip.frozen.length ? 'FAIL' : 'PASS'} (${lip.lines} on-screen lines, ${lip.changes} mouth changes, ${lip.frozen.length} frozen)`;
  const audioLine = `missing audio/SFX warnings: ${missingAudio}`;
  console.log(`  ${lipLine}
  ${audioLine}`);
  const gateOk = () => Object.values(counts).every((c) => c === 0);

  if (mode === 'dry-run') {
    step('GPU memory leak check');
    const leak = await page.evaluate(() => window.sv.dispose());
    console.log(`  renderer.info.memory baseline ${JSON.stringify(leak.baseline)} -> after ${JSON.stringify(leak.after)}`);
    console.log(`\n${summaryLine(counts)}\ngpu_memory_leak: ${leak.gpu_memory_leak}
${audioLine}
${lipLine}`);
    await shutdown(gateOk() && !leak.gpu_memory_leak ? 0 : 1);
  }
  if (!gateOk()) { console.log(`\n${summaryLine(counts)}`); die('dry-run gate not clean, fix errors before proof/render'); }

  const grab = async (frame, type = 'image/png', quality = 0.95) => {
    const meta = await page.evaluate((f) => window.sv.render(f), frame);
    const url = await page.evaluate(([t, qq]) => window.sv.grab(t, qq), [type, quality]);
    return { meta, buf: Buffer.from(url.slice(url.indexOf(',') + 1), 'base64') };
  };
  const sharp = (await import('sharp')).default;
  const checkFrame = async (buf, label) => {
    const { data, info: i } = await sharp(buf).raw().toBuffer({ resolveWithObject: true });
    if (i.width !== story.resolution[0] || i.height !== story.resolution[1]) return { ok: false, errors: [`${label}: frame is ${i.width}x${i.height}`] };
    const r = frameCheck(data, i.width, i.height, i.channels);
    return { ...r, errors: r.errors.map((e) => `${label}: ${e}`) };
  };

  if (mode === 'proof') {
    // ---- Step 5: proof stills ----
    step(`rendering proof stills for shots [${story.proof_still_shots.join(', ')}]`);
    const files = [];
    let bad = 0;
    for (const n of story.proof_still_shots) {
      const s = story.shots.find((x) => x.shot === n);
      const frame = Math.round((s.start_s + 0.45 * (s.end_s - s.start_s)) * story.fps);
      const { buf, meta } = await grab(frame);
      const f = path.join(outDir, `proof_shot${n}.png`);
      fs.writeFileSync(f, buf);
      const fc = await checkFrame(buf, `shot ${n}`);
      console.log(`  shot ${n} frame ${frame} focus ${meta.focus.toFixed(2)}m -> ${path.relative(ROOT, f)} | 16x16 mean luma ${fc.mean?.toFixed(3)} white ${(100 * (fc.whiteFrac ?? 0)).toFixed(3)}% ${fc.ok ? 'OK' : 'FAIL'}`);
      fc.errors.forEach((e) => console.log(`  [FRAME] ${e}`));
      if (!fc.ok) bad++;
      files.push({ f, n, s });
    }
    // ---- Step 6: quick sheet ----
    step('compositing 2x2 quick_sheet.png');
    const [cw, ch] = [720, 1280];
    const tiles = await Promise.all(files.map(async ({ f, n, s }, i) => {
      const label = Buffer.from(`<svg width="${cw}" height="70"><rect width="100%" height="100%" fill="rgba(0,0,0,0.55)"/><text x="18" y="46" font-family="Arial" font-size="34" font-weight="bold" fill="#fff">SHOT ${n} · ${s.camera_anchor} · ${s.camera_motion}</text></svg>`);
      const tile = await sharp(f).resize(cw, ch).composite([{ input: label, top: 0, left: 0 }]).png().toBuffer();
      return { input: tile, left: (i % 2) * cw, top: Math.floor(i / 2) * ch };
    }));
    const sheet = path.join(outDir, 'quick_sheet.png');
    await sharp({ create: { width: cw * 2, height: ch * 2, channels: 3, background: '#000' } }).composite(tiles).png().toFile(sheet);
    console.log(`  -> ${path.relative(ROOT, sheet)}`);
    // ---- Step 7: leak check + stop ----
    step('GPU memory leak check, then STOP for approval');
    const leak = await page.evaluate(() => window.sv.dispose());
    console.log(`\n${summaryLine(counts)}\nblack/NaN frame check: ${bad ? `${bad} FAIL` : 'pass'}\ngpu_memory_leak: ${leak.gpu_memory_leak}
${audioLine}
${lipLine}`);
    console.log('PROOF READY: review quick_sheet.png. Full render needs: --render --approved');
    await shutdown(bad || leak.gpu_memory_leak ? 1 : 0);
  }

  // ---- render: deterministic 60 fps capture piped into FFmpeg ----
  step(`capturing ${info.frames} frames -> FFmpeg (yuv420p, crf ${rules.format.ffmpeg_crf})`);
  const outFile = path.join(outDir, `final_${opt.episode}.mp4`);
  const inputs = ['-y', '-f', 'image2pipe', '-framerate', String(story.fps), '-c:v', 'mjpeg', '-i', '-'];
  for (const f of mix.inputs) inputs.push('-i', f);
  const audioArgs = mix.filter ? ['-filter_complex', mix.filter, '-map', '0:v', '-map', mix.map, '-c:a', 'aac', '-b:a', '192k', '-ar', '48000'] : [];
  const ff = spawn('ffmpeg', [...inputs, ...audioArgs, '-c:v', 'libx264', '-preset', 'slow', '-pix_fmt', rules.format.ffmpeg_pix_fmt, '-crf', String(rules.format.ffmpeg_crf), '-r', String(story.fps), '-t', String(story.duration_seconds), '-movflags', '+faststart', outFile], { stdio: ['pipe', 'ignore', 'inherit'] });
  const ffDone = new Promise((res, rej) => ff.on('close', (c) => (c === 0 ? res() : rej(new Error(`ffmpeg exited ${c}`)))));
  let frameErrors = 0;
  for (let f = 0; f < info.frames; f++) {
    const { buf } = await grab(f, 'image/jpeg', 0.96);
    if (f % 30 === 0) {
      const fc = await checkFrame(buf, `frame ${f}`);
      if (!fc.ok) { frameErrors++; fc.errors.forEach((e) => console.log(`  [FRAME] ${e}`)); }
      if (f % 300 === 0) console.log(`  frame ${f}/${info.frames}`);
    }
    if (!ff.stdin.write(buf)) await new Promise((r) => ff.stdin.once('drain', r));
  }
  ff.stdin.end();
  step('waiting for FFmpeg');
  await ffDone;
  step('audio checksum lock + GPU leak check');
  const changed = Object.entries(audioLock).filter(([f, h]) => md5(f) !== h).map(([f]) => f);
  if (changed.length) console.log(`  [FAIL] audio changed during render: ${changed.join(', ')}`);
  const leak = await page.evaluate(() => window.sv.dispose());
  console.log(`\n-> ${path.relative(ROOT, outFile)}\nframe errors: ${frameErrors}\ngpu_memory_leak: ${leak.gpu_memory_leak}`);
  await shutdown(frameErrors || changed.length || leak.gpu_memory_leak ? 1 : 0);
} catch (e) {
  console.error(`[FAIL] ${e.stack || e.message}`);
  await shutdown(1);
}
