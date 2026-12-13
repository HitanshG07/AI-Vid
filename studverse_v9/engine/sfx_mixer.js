// FFmpeg filtergraph builder for the final mix (Node side, used by renderer/capture.mjs --render --approved).
//   voice  : loudnorm to -14 LUFS, natural 1.00x pace (no atempo)
//   bgm    : ducked under the voice with sidechaincompress (~-14 dB while voice is active), looped/trimmed to length
//   sfx    : each shot's sfx[] placed frame-accurately with adelay at the shot start (+ optional offsets), short fades
//   master : amix (no auto-normalisation) -> alimiter at -1 dBTP, so nothing clips
import fs from 'node:fs';
import path from 'node:path';

/**
 * @param root     studverse_v9 absolute path
 * @param story    parsed story.json
 * @param firstInput index of the first audio input (video is usually input 0)
 * @returns {{ inputs: string[], filter: string|null, map: string|null, warnings: string[] }}
 */
export function buildAudioMix(root, story, firstInput = 1) {
  const warnings = [];
  const inputs = [];
  const abs = (rel) => path.join(root, rel);
  const have = (rel) => rel && fs.existsSync(abs(rel));
  const add = (file) => { inputs.push(file); return firstInput + inputs.length - 1; };
  const dur = story.duration_seconds;
  const sfxDir = story.audio.sfx_dir || 'assets/sfx'; // studverse_v9-local SFX library
  const chains = [], mixLabels = [];

  let voiceLabel = null;
  if (have(story.audio.voice_file)) {
    const i = add(abs(story.audio.voice_file));
    chains.push(`[${i}:a]aresample=48000,loudnorm=I=-14:TP=-1.5:LRA=11,asplit=2[voice][vkey]`);
    voiceLabel = '[voice]';
    mixLabels.push('[voice]');
  } else warnings.push(`voice missing: ${story.audio.voice_file}`);

  if (have(story.audio.bgm_file)) {
    const i = add(abs(story.audio.bgm_file));
    chains.push(`[${i}:a]aresample=48000,aloop=loop=-1:size=2e9,atrim=0:${dur},volume=0.35[bgmraw]`);
    if (voiceLabel) {
      // ratio 8 above threshold ~= 14 dB of gain reduction while dialogue plays.
      chains.push('[bgmraw][vkey]sidechaincompress=threshold=0.03:ratio=8:attack=20:release=400:makeup=1[bgm]');
    } else chains.push('[bgmraw]anull[bgm]');
    mixLabels.push('[bgm]');
  } else {
    warnings.push(`bgm missing: ${story.audio.bgm_file}`);
    if (voiceLabel) chains.push('[vkey]anullsink');
  }

  let n = 0;
  for (const s of story.shots) {
    for (const entry of s.sfx || []) {
      const name = typeof entry === 'string' ? entry : entry.file;
      const offset = typeof entry === 'string' ? 0 : entry.offset_s ?? 0;
      const gain = typeof entry === 'string' ? 0.8 : entry.gain ?? 0.8;
      const rel = path.join(sfxDir, name);
      if (!have(rel)) { warnings.push(`sfx missing (shot ${s.shot}): ${rel.replace(/\\/g, '/')}`); continue; }
      const i = add(abs(rel));
      const ms = Math.round((s.start_s + offset) * 1000);
      const label = `[sfx${n++}]`;
      chains.push(`[${i}:a]aresample=48000,afade=t=in:d=0.01,volume=${gain},adelay=${ms}|${ms},apad=whole_dur=${dur}${label}`);
      mixLabels.push(label);
    }
  }

  if (!mixLabels.length) return { inputs, filter: null, map: null, warnings };
  chains.push(`${mixLabels.join('')}amix=inputs=${mixLabels.length}:duration=longest:normalize=0,atrim=0:${dur},afade=t=out:st=${Math.max(0, dur - 0.4)}:d=0.4,alimiter=limit=0.89:level=false[mix]`);
  return { inputs, filter: chains.join(';'), map: '[mix]', warnings };
}
