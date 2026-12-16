#!/usr/bin/env node
/**
 * StudVerse V11.1 Headless RTX 4060 Three.js Cinema Renderer CLI
 *
 * Zero-dependency local HTTP server + Playwright Chromium GPU orchestration +
 * direct FFmpeg image2pipe streaming (zero 10 GB temp PNG folders!).
 *
 * Modes:
 *   --mode animatic : 360x640, step 2 (15 fps) -> qa/gate05_animatic.mp4 (~20-30s)
 *   --mode gate05   : 1080x1920 key check frames + qa/gate05_lookdev_quad.jpg (~10s)
 *   --mode full     : 1080x1920 @ 30 fps, yuv420p bt709 H.264 CRF 18 + AAC 48kHz -> output/<ep>_final_v11.mp4
 *   --mode preview  : Interactive non-headless browser window with live 60 FPS frame scrubber
 */

import http from 'node:http';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { spawn } from 'node:child_process';
import { once } from 'node:events';

const __filename = fileURLToPath(import.meta.url);
const __dirname = path.dirname(__filename);
const REPO_ROOT = path.resolve(__dirname, '..');

// Windows RTX 4060 hardware-accelerated ANGLE D3D11 Chromium flags
const WINDOWS_RTX4060_GPU_FLAGS = [
  '--use-gl=angle',
  '--use-angle=d3d11',
  '--enable-webgl',
  '--ignore-gpu-blocklist',
  '--disable-gpu-sandbox',
];

const MIME_TYPES = {
  '.html': 'text/html; charset=utf-8',
  '.js': 'application/javascript; charset=utf-8',
  '.mjs': 'application/javascript; charset=utf-8',
  '.cjs': 'application/javascript; charset=utf-8',
  '.css': 'text/css; charset=utf-8',
  '.json': 'application/json; charset=utf-8',
  '.glb': 'model/gltf-binary',
  '.gltf': 'model/gltf+json',
  '.bin': 'application/octet-stream',
  '.exr': 'application/octet-stream',
  '.hdr': 'application/octet-stream',
  '.png': 'image/png',
  '.jpg': 'image/jpeg',
  '.jpeg': 'image/jpeg',
  '.webp': 'image/webp',
  '.wasm': 'application/wasm',
  '.svg': 'image/svg+xml',
};

function printHelp() {
  console.log(`
StudVerse V11.1 Cinema Renderer (render_v11.mjs)

Usage:
  node render_v11.mjs --export_dir <path> [options]

Options:
  --export_dir <dir>   Episode v11_export directory (contains scene_v11.glb & v11_manifest.json)
  --assets_dir <dir>   Repo assets directory (default: <repo_root>/assets)
  --audio <file>       Mixed audio track (.wav / .mp3 / .m4a) to mux into video
  --subs <file>        ASS subtitle file (.ass) to burn into video (alias: --ass)
  --ass <file>         Alias for --subs
  --fonts_dir <dir>    Fonts directory for libass (default: <assets_dir>/fonts)
  --out <file>         Output video or quad image path override
  --mode <mode>        animatic | gate05 | full | preview (default: full)
  --fps <num>          Override frame rate (default: manifest fps or 30)
  --start_frame <num>  Optional first frame index override
  --end_frame <num>    Optional last frame index override
  --quality <0.1-1.0>  JPEG pipe quality for full/animatic (default: 0.96)
  --help               Show this help message
`);
}

function parseArgs(argv) {
  const args = {
    mode: 'full',
    quality: 0.96,
  };
  for (let i = 0; i < argv.length; i++) {
    const token = argv[i];
    if (token === '--help' || token === '-h') {
      args.help = true;
      continue;
    }
    if (token.startsWith('--')) {
      const key = token.slice(2);
      const next = argv[i + 1];
      if (next !== undefined && !next.startsWith('--')) {
        args[key] = next;
        i++;
      } else {
        args[key] = true;
      }
    }
  }
  // Alias --ass -> --subs so neither flag is ever silently dropped
  if (!args.subs && args.ass) {
    args.subs = args.ass;
  }
  return args;
}

function ensureDir(dirPath) {
  fs.mkdirSync(dirPath, { recursive: true });
}

function formatDuration(sec) {
  if (!Number.isFinite(sec) || sec < 0) return '--:--';
  const m = Math.floor(sec / 60);
  const s = Math.floor(sec % 60);
  return `${String(m).padStart(2, '0')}:${String(s).padStart(2, '0')}`;
}

/**
 * Escape a filesystem path for FFmpeg libass filter syntax (Windows drive colons + backslashes).
 */
function escapeFfmpegFilterPath(p) {
  return path.resolve(p).replace(/\\/g, '/').replace(/:/g, '\\:').replace(/'/g, "\\'");
}

/**
 * Resolve an optional npm package's ESM entry file from node_modules/<pkg>/package.json.
 */
function resolvePackageEsmEntry(nodeModulesDir, pkgName) {
  const pkgDir = path.join(nodeModulesDir, pkgName);
  const pkgJsonPath = path.join(pkgDir, 'package.json');
  if (!fs.existsSync(pkgJsonPath)) return null;
  try {
    const pkg = JSON.parse(fs.readFileSync(pkgJsonPath, 'utf8'));
    let rel = null;
    if (typeof pkg.exports === 'string') {
      rel = pkg.exports;
    } else if (pkg.exports?.['.']) {
      const dot = pkg.exports['.'];
      rel = typeof dot === 'string' ? dot : dot.import || dot.module || dot.default;
    }
    rel = rel || pkg.module || pkg.main;
    if (!rel) return null;
    const candidate = path.resolve(pkgDir, rel);
    return fs.existsSync(candidate) ? candidate : null;
  } catch {
    return null;
  }
}

/**
 * Safe static file responder preventing path traversal outside rootDir.
 */
function serveFileFromRoot(rootDir, relPath, res) {
  if (!rootDir) return false;
  const decoded = decodeURIComponent(relPath.split('?')[0]);
  const fullPath = path.resolve(rootDir, decoded.replace(/^\/+/, ''));
  const normalizedRoot = path.resolve(rootDir);
  if (!fullPath.startsWith(normalizedRoot)) {
    res.writeHead(403);
    res.end('Forbidden');
    return true;
  }
  if (!fs.existsSync(fullPath) || !fs.statSync(fullPath).isFile()) {
    return false;
  }
  const ext = path.extname(fullPath).toLowerCase();
  res.writeHead(200, {
    'Content-Type': MIME_TYPES[ext] || 'application/octet-stream',
    'Cache-Control': 'no-store',
  });
  fs.createReadStream(fullPath).pipe(res);
  return true;
}

/**
 * Start a zero-dependency local HTTP server serving v11_renderer/, node_modules/,
 * repo assets/, and episode v11_export/.
 */
async function startLocalServer({ exportDir, assetsDir }) {
  const nodeModulesDir = path.join(__dirname, 'node_modules');

  const server = http.createServer((req, res) => {
    const urlPath = (req.url || '/').split('?')[0];

    // Dynamic ESM package bridge for optional n8ao (three-csm removed in V11.1; built-in CSM used)
    if (urlPath === '/pkg/n8ao') {
      const entry = resolvePackageEsmEntry(nodeModulesDir, 'n8ao');
      if (entry) {
        res.writeHead(200, { 'Content-Type': 'application/javascript; charset=utf-8' });
        fs.createReadStream(entry).pipe(res);
      } else {
        res.writeHead(200, { 'Content-Type': 'application/javascript; charset=utf-8' });
        res.end('export default null;\n');
      }
      return;
    }
    if (urlPath === '/pkg/three-csm') {
      res.writeHead(200, { 'Content-Type': 'application/javascript; charset=utf-8' });
      res.end('export default null;\n');
      return;
    }

    if (urlPath === '/' || urlPath === '/renderer.html') {
      if (serveFileFromRoot(path.join(__dirname, 'src'), 'renderer.html', res)) return;
    }
    if (urlPath.startsWith('/src/')) {
      if (serveFileFromRoot(__dirname, urlPath, res)) return;
    }
    if (urlPath.startsWith('/node_modules/')) {
      if (serveFileFromRoot(__dirname, urlPath, res)) return;
    }
    if (urlPath.startsWith('/export/')) {
      if (serveFileFromRoot(exportDir, urlPath.slice('/export/'.length), res)) return;
    }
    if (urlPath.startsWith('/assets/')) {
      if (serveFileFromRoot(assetsDir, urlPath.slice('/assets/'.length), res)) return;
    }

    res.writeHead(404, { 'Content-Type': 'text/plain; charset=utf-8' });
    res.end(`Not Found: ${urlPath}`);
  });

  await new Promise((resolve) => server.listen(0, '127.0.0.1', resolve));
  const { port } = server.address();
  return {
    server,
    baseUrl: `http://127.0.0.1:${port}`,
    close: () => new Promise((resolve) => server.close(resolve)),
  };
}

/**
 * Spawn FFmpeg configured for direct MJPEG image2pipe streaming.
 */
function spawnFfmpegPipe({ fps, outPath, audioPath, subsPath, fontsDir, crf = 18, preset = 'medium' }) {
  ensureDir(path.dirname(outPath));

  const ffArgs = [
    '-y',
    '-loglevel', 'warning',
    '-f', 'image2pipe',
    '-vcodec', 'mjpeg',
    '-framerate', String(fps),
    '-i', '-',
  ];

  const hasAudio = audioPath && fs.existsSync(audioPath);
  if (hasAudio) {
    ffArgs.push('-i', path.resolve(audioPath));
  }

  const hasSubs = subsPath && fs.existsSync(subsPath);
  if (hasSubs) {
    const escapedSubs = escapeFfmpegFilterPath(subsPath);
    const hasFonts = fontsDir && fs.existsSync(fontsDir);
    const filter = hasFonts
      ? `ass='${escapedSubs}':fontsdir='${escapeFfmpegFilterPath(fontsDir)}'`
      : `ass='${escapedSubs}'`;
    ffArgs.push('-vf', filter);
  }

  ffArgs.push(
    '-c:v', 'libx264',
    '-crf', String(crf),
    '-preset', preset,
    '-pix_fmt', 'yuv420p',
    '-colorspace', 'bt709',
    '-color_primaries', 'bt709',
    '-color_trc', 'bt709',
    '-movflags', '+faststart'
  );

  if (hasAudio) {
    ffArgs.push('-c:a', 'aac', '-b:a', '192k', '-ar', '48000', '-shortest');
  } else {
    ffArgs.push('-an');
  }

  ffArgs.push(path.resolve(outPath));

  const proc = spawn('ffmpeg', ffArgs, { stdio: ['pipe', 'inherit', 'inherit'] });
  return proc;
}

/**
 * Composite 4 Gate-0.5 check frames into a 2x2 contact sheet via FFmpeg.
 */
async function buildLookdevQuad(framePaths, quadOutPath) {
  ensureDir(path.dirname(quadOutPath));
  const ffArgs = ['-y', '-loglevel', 'warning'];
  for (const fp of framePaths.slice(0, 4)) {
    ffArgs.push('-i', fp);
  }
  const n = Math.min(4, framePaths.length);
  if (n === 4) {
    ffArgs.push(
      '-filter_complex',
      '[0:v]scale=540:960[v0];[1:v]scale=540:960[v1];[2:v]scale=540:960[v2];[3:v]scale=540:960[v3];[v0][v1]hstack=inputs=2[top];[v2][v3]hstack=inputs=2[bot];[top][bot]vstack=inputs=2[out]',
      '-map', '[out]',
      '-q:v', '2',
      quadOutPath
    );
  } else {
    ffArgs.push('-q:v', '2', quadOutPath);
  }

  const proc = spawn('ffmpeg', ffArgs, { stdio: 'inherit' });
  const [code] = await once(proc, 'close');
  if (code !== 0) {
    throw new Error(`FFmpeg quad composite exited with code ${code}`);
  }
}

async function run() {
  const args = parseArgs(process.argv.slice(2));
  if (args.help) {
    printHelp();
    process.exit(0);
  }

  const mode = String(args.mode || 'full').toLowerCase();
  if (!['animatic', 'gate05', 'full', 'preview'].includes(mode)) {
    console.error(`[V11.1] Invalid --mode "${mode}". Expected: animatic | gate05 | full | preview`);
    process.exit(1);
  }

  const exportDir = path.resolve(args.export_dir || path.join(REPO_ROOT, 'v11_export'));
  const assetsDir = path.resolve(args.assets_dir || path.join(REPO_ROOT, 'assets'));
  const fontsDir = path.resolve(args.fonts_dir || path.join(assetsDir, 'fonts'));
  const episodeRoot = path.dirname(exportDir);
  const episodeName = path.basename(episodeRoot) || 'episode';

  if (!fs.existsSync(exportDir)) {
    console.error(`[V11.1] Export directory not found: ${exportDir}`);
    process.exit(1);
  }

  // Lazy-import playwright so --help works even before `npm run setup`
  const { chromium } = await import('playwright');
  const { baseUrl, close: closeServer } = await startLocalServer({ exportDir, assetsDir });

  const isPreview = mode === 'preview';
  const renderWidth = mode === 'animatic' ? 360 : 1080;
  const renderHeight = mode === 'animatic' ? 640 : 1920;
  const viewportWidth = isPreview ? 540 : renderWidth;
  const viewportHeight = isPreview ? 960 : renderHeight;

  const launchArgs =
    process.platform === 'win32'
      ? [...WINDOWS_RTX4060_GPU_FLAGS]
      : ['--use-gl=angle', '--enable-webgl', '--ignore-gpu-blocklist', '--disable-gpu-sandbox'];

  console.log(`[V11.1] Starting ${mode.toUpperCase()} render | Server: ${baseUrl}`);

  const browser = await chromium.launch({
    headless: !isPreview,
    args: launchArgs,
  });

  try {
    const context = await browser.newContext({
      viewport: { width: viewportWidth, height: viewportHeight },
      deviceScaleFactor: 1,
    });
    const page = await context.newPage();

    page.on('console', (msg) => {
      if (msg.type() === 'error') {
        console.error(`[Browser Console Error] ${msg.text()}`);
      }
    });
    page.on('pageerror', (err) => {
      console.error(`[Browser Page Error] ${err.message}`);
    });

    const query = new URLSearchParams({
      w: String(renderWidth),
      h: String(renderHeight),
      manifest: '/export/v11_manifest.json',
      ...(mode === 'animatic' ? { ao: '0' } : {}),
      ...(isPreview ? { interactive: '1' } : {}),
    });

    await page.goto(`${baseUrl}/renderer.html?${query.toString()}`, { waitUntil: 'networkidle' });

    if (isPreview) {
      await page.waitForFunction(() => Boolean(window.__V11), { timeout: 30000 });
      const gpuInfo = await page.evaluate(() => window.__V11.getGpuInfo());
      logGpuStatus(gpuInfo);
      console.log('[V11.1] Interactive preview running. Close the browser window or press Ctrl+C to exit.');
      await new Promise((resolve) => {
        browser.on('disconnected', resolve);
        process.once('SIGINT', resolve);
      });
      return;
    }

    const meta = await page.evaluate(async () => {
      return await window.__V11.init({ manifestUrl: '/export/v11_manifest.json' });
    });

    logGpuStatus(meta.gpuInfo);
    console.log(
      `[V11.1] Scene ready | ${meta.width}x${meta.height} @ ${meta.fps}fps | ${meta.totalFrames} frames | CSM=${meta.hasCSM} N8AO=${meta.hasN8AO} VFX=${meta.vfxCount}`
    );

    const manifestFps = Number(args.fps || meta.fps || 30);
    const totalFrames = meta.totalFrames;
    const startFrame = Math.max(0, Number(args.start_frame ?? 0));
    const endFrame = Math.min(totalFrames - 1, Number(args.end_frame ?? totalFrames - 1));
    const jpegQuality = Math.max(0.5, Math.min(1.0, Number(args.quality || 0.96)));

    if (mode === 'gate05') {
      const qaDir = path.join(episodeRoot, 'qa');
      ensureDir(qaDir);

      const manifest = await page.evaluate(() => window.__V11.getManifest());
      let checkFrames = manifest?.qa_frames || manifest?.gate05_frames;
      if (!Array.isArray(checkFrames) || checkFrames.length === 0) {
        const span = Math.max(1, endFrame - startFrame);
        checkFrames = [
          startFrame,
          startFrame + Math.round(span * 0.33),
          startFrame + Math.round(span * 0.66),
          startFrame + Math.round(span * 0.92),
        ];
      }

      const savedPaths = [];
      const t0 = performance.now();
      for (const f of checkFrames) {
        const clamped = Math.max(0, Math.min(totalFrames - 1, Math.round(Number(f))));
        const b64 = await page.evaluate(
          ({ frameIdx, q }) => {
            window.__V11.renderFrame(frameIdx);
            return window.__V11.captureFrame('jpeg', q);
          },
          { frameIdx: clamped, q: 0.95 }
        );
        const frameFile = path.join(qaDir, `gate05_frame_${String(clamped).padStart(4, '0')}.jpg`);
        fs.writeFileSync(frameFile, Buffer.from(b64, 'base64'));
        savedPaths.push(frameFile);
        console.log(`[V11.1 Gate-0.5] Captured frame ${clamped} -> ${frameFile}`);
      }

      const quadPath = path.resolve(args.out || path.join(qaDir, 'gate05_lookdev_quad.jpg'));
      await buildLookdevQuad(savedPaths, quadPath);
      const elapsedSec = ((performance.now() - t0) / 1000).toFixed(2);
      console.log(`[V11.1 Gate-0.5] Look-dev quad ready in ${elapsedSec}s -> ${quadPath}`);
      return;
    }

    // Animatic (step 2, 15 fps) or Full (step 1, 30 fps) streamed directly to FFmpeg
    const step = mode === 'animatic' ? 2 : 1;
    const outFps = mode === 'animatic' ? Math.max(1, Math.round(manifestFps / 2)) : manifestFps;
    const defaultOut =
      mode === 'animatic'
        ? path.join(episodeRoot, 'qa', 'gate05_animatic.mp4')
        : path.join(episodeRoot, 'output', `${episodeName}_final_v11.mp4`);
    const outPath = path.resolve(args.out || defaultOut);

    const ffmpeg = spawnFfmpegPipe({
      fps: outFps,
      outPath,
      audioPath: args.audio,
      subsPath: args.subs,
      fontsDir,
      crf: mode === 'animatic' ? 23 : 18,
      preset: mode === 'animatic' ? 'veryfast' : 'medium',
    });

    const framesToRender = [];
    for (let f = startFrame; f <= endFrame; f += step) {
      framesToRender.push(f);
    }

    const totalRenderCount = framesToRender.length;
    const tStart = performance.now();
    let rendered = 0;

    for (const frameIdx of framesToRender) {
      const b64 = await page.evaluate(
        ({ idx, q }) => {
          window.__V11.renderFrame(idx);
          return window.__V11.captureFrame('jpeg', q);
        },
        { idx: frameIdx, q: jpegQuality }
      );

      const buf = Buffer.from(b64, 'base64');
      if (!ffmpeg.stdin.write(buf)) {
        await once(ffmpeg.stdin, 'drain');
      }

      rendered++;
      if (rendered % 60 === 0 || rendered === totalRenderCount) {
        const elapsed = (performance.now() - tStart) / 1000;
        const curFps = rendered / Math.max(0.001, elapsed);
        const remaining = (totalRenderCount - rendered) / Math.max(0.001, curFps);
        const pct = ((rendered / totalRenderCount) * 100).toFixed(1);
        console.log(
          `[V11.1 ${mode.toUpperCase()}] ${rendered}/${totalRenderCount} (${pct}%) | ${curFps.toFixed(1)} fps | Elapsed ${formatDuration(elapsed)} | ETA ${formatDuration(remaining)}`
        );
      }
    }

    ffmpeg.stdin.end();
    const [ffCode] = await once(ffmpeg, 'close');
    if (ffCode !== 0) {
      throw new Error(`FFmpeg exited with status code ${ffCode}`);
    }

    const totalElapsed = ((performance.now() - tStart) / 1000).toFixed(1);
    console.log(`[V11.1] Completed ${mode.toUpperCase()} render in ${totalElapsed}s -> ${outPath}`);
  } finally {
    await browser.close().catch(() => {});
    await closeServer().catch(() => {});
  }
}

function logGpuStatus(gpuInfo) {
  console.log(`[V11.1 GPU] Vendor: ${gpuInfo.vendor}`);
  console.log(`[V11.1 GPU] Renderer: ${gpuInfo.renderer} (${gpuInfo.webglVersion}, maxTex=${gpuInfo.maxTextureSize})`);
  if (gpuInfo.isSwiftShader) {
    console.warn('========================================================================');
    console.warn('[V11.1 WARNING] Software/CPU WebGL fallback detected (SwiftShader/llvmpipe)!');
    console.warn('Hardware RTX 4060 GPU acceleration is NOT active. Renders will be slow.');
    console.warn('Verify NVIDIA drivers & Windows Graphics Settings for Chromium.');
    console.warn('========================================================================');
  }
}

run().catch((err) => {
  console.error('[V11.1 Fatal Error]', err);
  process.exit(1);
});
