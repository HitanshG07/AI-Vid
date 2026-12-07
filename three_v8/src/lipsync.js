// Audio-driven lip-sync at the video frame rate. Only DIALOGUE spans (speakers.json) move a mouth; narration never does.
// Mouth shape per frame from the RMS envelope (normalised to p95) gated by words.json:
//   closed (silence / between words) -> small_o (soft) -> wide_open (loud); smile for 0.4 s after a sentence-final word.
// Peak syllables add a small head-nod emphasis.
export const MOUTH = { closed: 'mouth-closed', small_o: 'mouth-o', wide_open: 'mouth-a', wide_scream: 'mouth-wide', smile: 'mouth-smile', sad: 'mouth-sad' };
const TENSE_FACES = new Set(['shock', 'terror', 'sad', 'worried', 'angry', 'sneer']);

export function makeLipsync({ rms = [], words = [], speakers = [], fps = 60 }) {
  const at = (f) => rms[Math.max(0, Math.min(rms.length - 1, Math.round(f)))] || 0;
  function sample(f, face = 'neutral') {
    const t = f / fps;
    const seg = speakers.find((s) => t >= s.start - 0.05 && t <= s.end + 0.05);
    if (!seg) return null;
    const w = words.find((x) => t >= x.start - 0.03 && t <= x.end + 0.03);
    const tense = TENSE_FACES.has(face);
    let shape = tense ? (face === 'angry' || face === 'sneer' ? 'closed' : 'sad') : 'closed';
    if (w) {
      const v = at(f);
      if (tense) shape = v < 0.16 ? 'sad' : v < 0.54 ? 'small_o' : 'wide_scream';
      else shape = v < 0.12 ? 'closed' : v < 0.42 ? 'small_o' : 'wide_open';
    } else if (!tense && words.some((x) => /[.!?]["')]*$/.test(x.word) && t > x.end && t - x.end < 0.4)) shape = 'smile';
    const v = at(f), peak = w && v > 0.6 && v >= at(f - 2) && v >= at(f + 2);
    return { speaker: seg.speaker, mouth: MOUTH[shape], shape, nod: peak ? 0.07 * Math.min(1, (v - 0.6) / 0.4 + 0.4) : 0 };
  }
  return { sample };
}

// self-check (node src/lipsync.js): narration -> null, word -> open/closed by loudness, sentence end -> smile
if (typeof process !== 'undefined' && process.argv?.[1]?.endsWith('lipsync.js')) {
  const ls = makeLipsync({ rms: Array.from({ length: 120 }, (_, i) => (i > 20 && i < 40 ? 0.9 : 0.05)), fps: 60,
    words: [{ word: 'Move', start: 0.3, end: 0.6 }, { word: 'it.', start: 0.6, end: 0.7 }], speakers: [{ speaker: 'Vance', start: 0.3, end: 0.7 }] });
  console.assert(ls.sample(100) === null, 'narration must not move a mouth');
  console.assert(ls.sample(30).shape === 'wide_open', 'loud word -> wide_open');
  console.assert(ls.sample(41).shape === 'closed', 'quiet word -> closed');
  console.assert(ls.sample(45).shape === 'smile', 'sentence end -> smile');
  console.log('lipsync self-check ok');
}
