// Kinetic one-word-at-a-time Shorts captions (+ the optional glitch title card), drawn on a display-space canvas
// that the Finish pass composites last, so captions are never blurred, bloomed or tone-mapped.
import * as THREE from 'three';

const CAPTION_Y = 0.72;           // fraction of frame height: under faces, above the Shorts UI buttons
const POP = [0.92, 1.05, 1.0];    // scale keys over the first 0.16 s of a word
const GOLD = '#FFC93C';

/**
 * One timeline of every spoken word: words.json (+ speakers.json) when present,
 * else even timing from the story's dialogue text (VO lines included).
 */
export function buildWordTimeline(story, words, speakers) {
  const list = words?.words ?? words;
  const segs = speakers?.segments ?? speakers;
  const shotAt = (t) => story.shots.find((s) => t >= s.start_s && t < s.end_s);
  if (Array.isArray(list) && list.length && list[0].speaker && list[0].mode) {
    return list.map((w) => ({ word: w.word, start: w.start, end: w.end, speaker: w.speaker, mode: w.mode })); // build_ep01_audio.py output
  }
  if (Array.isArray(list) && Array.isArray(segs)) {
    return list.map((w) => {
      const mid = (w.start + w.end) / 2;
      const seg = segs.find((s) => mid >= s.start && mid < s.end);
      const shot = shotAt(mid);
      const onScreen = !!(seg && shot?.actions.some((a) => a.actor === seg.speaker));
      return { word: w.word, start: w.start, end: w.end, speaker: seg?.speaker ?? null, mode: onScreen ? 'on_screen' : 'VO' };
    });
  }
  const out = [];
  for (const s of story.shots) {
    const n = s.dialogue.length;
    if (!n) continue;
    const slot = (s.end_s - s.start_s) / n;
    s.dialogue.forEach((d, k) => {
      const ws = d.text.split(/\s+/).filter(Boolean), weights = ws.map((w) => w.length + 2), total = weights.reduce((a, b) => a + b, 0);
      let t = s.start_s + k * slot + 0.3;
      const span = Math.min(slot - 0.7, total * 0.07);
      ws.forEach((w, i) => { const dur = span * weights[i] / total; out.push({ word: w, start: t, end: t + dur * 0.92, speaker: d.speaker, mode: d.mode }); t += dur; });
    });
  }
  return out;
}

export class CaptionOverlay {
  constructor(width, height, { emphasis = [] } = {}) {
    this.w = width; this.h = height;
    this.canvas = document.createElement('canvas');
    this.canvas.width = width; this.canvas.height = height;
    this.ctx = this.canvas.getContext('2d');
    this.texture = new THREE.CanvasTexture(this.canvas);
    this.texture.colorSpace = THREE.NoColorSpace; // composited in display space, no conversion
    this.texture.minFilter = THREE.LinearFilter;
    this.texture.generateMipmaps = false;
    this.emphasis = new Set(emphasis.map((e) => e.toLowerCase()));
    this.words = [];
    this.key = '';
    this.title = null;
  }

  setWords(words) { this.words = words; }
  setTitle(title) { this.title = title; } // {text, k: 0..1} or null

  wordAt(t) {
    for (const w of this.words) { if (t < w.start) break; if (t < w.end + 0.06) return w; }
    return null;
  }

  update(t) {
    const w = this.wordAt(t);
    let scale = 1;
    if (w) {
      const a = t - w.start;
      scale = a < 0.08 ? POP[0] + (POP[1] - POP[0]) * (a / 0.08) : a < 0.16 ? POP[1] + (POP[2] - POP[1]) * ((a - 0.08) / 0.08) : 1;
    }
    const key = `${w ? w.start : ''}|${scale.toFixed(3)}|${this.title ? `${this.title.text}${this.title.k.toFixed(2)}` : ''}`;
    if (key === this.key) return;
    this.key = key;
    const c = this.ctx;
    c.clearRect(0, 0, this.w, this.h);
    if (w) this.drawWord(w.word, scale);
    if (this.title) this.drawTitle(this.title);
    this.texture.needsUpdate = true;
  }

  drawWord(raw, scale) {
    const c = this.ctx;
    const clean = raw.replace(/^[^\w']+|[^\w'!?]+$/g, '');
    const text = clean.toUpperCase();
    const gold = this.emphasis.has(clean.toLowerCase().replace(/[^a-z0-9']/g, ''));
    let size = 150;
    c.font = `900 ${size}px "Arial Black", "Segoe UI Black", Arial, sans-serif`;
    const maxW = this.w * 0.84;
    const mw = c.measureText(text).width;
    if (mw > maxW) { size = Math.floor(size * maxW / mw); c.font = `900 ${size}px "Arial Black", "Segoe UI Black", Arial, sans-serif`; }
    c.save();
    c.translate(this.w / 2, this.h * CAPTION_Y);
    c.scale(scale, scale);
    c.textAlign = 'center'; c.textBaseline = 'middle'; c.lineJoin = 'round';
    c.shadowColor = 'rgba(0,0,0,0.55)'; c.shadowBlur = 24; c.shadowOffsetY = 10;
    c.lineWidth = size * 0.16; c.strokeStyle = '#000000'; c.strokeText(text, 0, 0);
    c.shadowColor = 'transparent';
    // #FAFAFA reads as white but keeps the 16x16 frame check's pure-white (NaN streak) detector meaningful.
    c.fillStyle = gold ? GOLD : '#FAFAFA'; c.fillText(text, 0, 0);
    c.restore();
  }

  drawTitle({ text, k }) {
    const c = this.ctx;
    c.save();
    c.globalAlpha = Math.min(1, k * 3, (1 - k) * 4);
    c.fillStyle = 'rgba(0,0,0,0.35)'; c.fillRect(0, this.h * 0.44, this.w, this.h * 0.12);
    c.font = `900 120px "Arial Black", Arial, sans-serif`;
    c.textAlign = 'center'; c.textBaseline = 'middle'; c.lineJoin = 'round';
    c.lineWidth = 16; c.strokeStyle = '#000'; c.strokeText(text, this.w / 2, this.h * 0.5);
    c.fillStyle = '#FAFAFA'; c.fillText(text, this.w / 2, this.h * 0.5);
    c.restore();
  }

  dispose() { this.texture.dispose(); }
}
