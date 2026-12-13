#!/usr/bin/env node
// Render the final audio mix alone (no video) to episodes/<id>/output/audio_mix_preview.wav and report loudness.
// Usage: node scripts/preview_audio_mix.mjs [episode]
import { spawnSync } from 'node:child_process';
import fs from 'node:fs';
import path from 'node:path';
import { fileURLToPath } from 'node:url';
import { buildAudioMix } from '../engine/sfx_mixer.js';

const ROOT = path.resolve(path.dirname(fileURLToPath(import.meta.url)), '..');
const ep = process.argv[2] || 'ep01_the_fence';
const story = JSON.parse(fs.readFileSync(path.join(ROOT, 'episodes', ep, 'story.json'), 'utf8'));
const mix = buildAudioMix(ROOT, story, 0);
mix.warnings.forEach((w) => console.log(`[WARN] ${w}`));
if (!mix.filter) { console.error('[FAIL] nothing to mix'); process.exit(1); }
const out = path.join(ROOT, 'episodes', ep, 'output', 'audio_mix_preview.wav');
fs.mkdirSync(path.dirname(out), { recursive: true });
const args = ['-y', '-v', 'error', ...mix.inputs.flatMap((f) => ['-i', f]), '-filter_complex', mix.filter, '-map', mix.map, '-ar', '48000', '-ac', '2', out];
const r = spawnSync('ffmpeg', args, { stdio: 'inherit' });
if (r.status !== 0) process.exit(r.status);
const loud = (file, filter = '') => {
  const p = spawnSync('ffmpeg', ['-hide_banner', '-nostats', '-i', file, '-af', `${filter}ebur128=peak=true`, '-f', 'null', '-'], { encoding: 'utf8' });
  const tail = p.stderr.slice(p.stderr.lastIndexOf('Summary:'));
  return { I: +(tail.match(/I:\s+(-?[\d.]+) LUFS/) || [])[1], peak: +(tail.match(/Peak:\s+(-?[\d.]+) dBFS/) || [])[1] };
};
const m = loud(out);
// BGM level with and without dialogue: shot 5 (35-48 s) has no lines, shot 3 (12-24 s) is full of them.
const quiet = loud(out, 'atrim=36:46,'), busy = loud(out, 'atrim=13:23,');
console.log(`[ok] ${path.relative(ROOT, out)}  ${mix.inputs.length} inputs | integrated ${m.I} LUFS | true peak ${m.peak} dBFS`);
console.log(`     no-dialogue window ${quiet.I} LUFS vs dialogue window ${busy.I} LUFS`);
