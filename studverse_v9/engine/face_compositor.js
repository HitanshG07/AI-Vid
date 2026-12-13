// Procedural 1024x1024 Canvas2D anime-Roblox face + viseme renderer, drawn onto a CanvasTexture on FaceArc.
// Almond eyes (white sclera, tapered lash line, gradient iris, two catchlights), thin brows, blush, tears, 9 visemes.
import * as THREE from 'three';

export const EXPRESSIONS = ['normal', 'determined', 'worried', 'wide', 'angry', 'happy', 'sad', 'blink'];
export const VISEMES = ['closed', 'a', 'e', 'o', 's', 'smile', 'sad', 'determined', 'wide'];
const EYE_SCALE = 1.05, EYE_Y = 535, EYE_X = 188; // centred on the front plane of the Roblox head (outer edges ~512 +/- 285)
const INK = '#1A120F', MOUTH = '#4A1A22', TONGUE = '#E58A97', LIP = '#2A0F14', BLUSH = 'rgba(235, 125, 115, 0.34)';
const IDLE_MOUTH = { normal: 'closed', determined: 'determined', worried: 'sad', wide: 'o', angry: 'determined', happy: 'smile', sad: 'sad', blink: 'closed' };
// open: eye height factor. tiltIn: inner-corner lid drop (+ angry, - worried). brow: [raise, innerTilt]. tears: 0..1.
const EXPR = {
  normal:     { open: 1.0,  tiltIn: 0,     topFlat: 0,    brow: [0, 0],      iris: 1.0,  pupil: 1.0, tears: 0 },
  determined: { open: 0.78, tiltIn: 0.12,  topFlat: 0.35, brow: [10, -0.18], iris: 1.0,  pupil: 0.95, tears: 0 },
  worried:    { open: 1.05, tiltIn: -0.14, topFlat: 0,    brow: [-16, 0.32], iris: 0.95, pupil: 0.9, tears: 0.35 },
  wide:       { open: 1.12, tiltIn: 0,     topFlat: 0,    brow: [-20, 0.06], iris: 0.92, pupil: 0.78, tears: 0 },
  angry:      { open: 0.8,  tiltIn: 0.26,  topFlat: 0.4,  brow: [16, -0.42], iris: 0.95, pupil: 0.85, tears: 0 },
  happy:      { open: 0.62, tiltIn: 0,     topFlat: 0,    brow: [-12, 0.05], iris: 1.0,  pupil: 1.0, tears: 0, smileLid: 0.55 },
  sad:        { open: 0.82, tiltIn: -0.2,  topFlat: 0.15, brow: [-8, 0.4],   iris: 1.0,  pupil: 1.0, tears: 1.0 },
  blink:      { open: 0.0,  tiltIn: 0,     topFlat: 0,    brow: [4, 0],      iris: 1.0,  pupil: 1.0, tears: 0 },
};

/** Mulberry32: tiny deterministic RNG. */
export function rng(seed) {
  let a = seed >>> 0;
  return () => { a = (a + 0x6D2B79F5) >>> 0; let t = a; t = Math.imul(t ^ (t >>> 15), t | 1); t ^= t + Math.imul(t ^ (t >>> 7), t | 61); return ((t ^ (t >>> 14)) >>> 0) / 4294967296; };
}
const hash = (s) => [...s].reduce((h, c) => Math.imul(h ^ c.charCodeAt(0), 16777619), 2166136261);

/** Rough grapheme -> viseme mapping for one word (good enough for stylized 2D mouths). */
export function wordToViseme(word) {
  const w = word.toLowerCase().replace(/[^a-z]/g, '');
  if (!w) return 'closed';
  if (/^(m|b|p)/.test(w) && w.length <= 3) return 'closed';
  if (/(oo|ou|ow|o|u|w)/.test(w.slice(0, 3))) return 'o';
  if (/(ee|ea|i|e|y)/.test(w.slice(0, 3))) return 'e';
  if (/(s|z|sh|ch|t|d)/.test(w.slice(0, 2))) return 's';
  if (/a/.test(w)) return 'a';
  return 'e';
}

// Illustrated eye sprites (assets/faces/*.png, 1024x512 true alpha), drawn into rect 192,340 640x320.
const SPRITE_FILES = ['normal', 'wide', 'determined', 'worried'];
const SPRITE_FOR = { normal: 'normal', happy: 'normal', wide: 'wide', determined: 'determined', angry: 'determined', worried: 'worried', sad: 'worried' };
const SPRITE_RECT = [232, 365, 560, 280];
let SPRITES = null; // null = procedural Canvas2D eyes (fallback)

/** Load all 4 eye PNGs before frame 0. strict: throw if any fails; else warn and keep procedural eyes. */
export async function preloadSprites(base = '/assets/faces', { strict = false, log = console.log } = {}) {
  const one = (n) => new Promise((ok, no) => { const i = new Image(); i.onload = () => ok([n, i]); i.onerror = () => no(new Error(`${base}/eyes_${n}.png`)); i.src = `${base}/eyes_${n}.png`; });
  try { SPRITES = Object.fromEntries(await Promise.all(SPRITE_FILES.map(one))); log('[face] 4 eye sprites loaded'); }
  catch (e) {
    SPRITES = null;
    if (strict) throw new Error(`[face] eye sprite failed to load: ${e.message}`);
    log(`[WARN] [face] eye sprite missing (${e.message}); using procedural Canvas2D eyes`);
  }
  return !!SPRITES;
}

export class FaceCompositor {
  constructor(actorId, skinColor, duration, eyeColor = '#4A2C1C') {
    this.canvas = document.createElement('canvas');
    this.canvas.width = this.canvas.height = 1024;
    this.ctx = this.canvas.getContext('2d');
    this.skin = skinColor;
    this.eyeColor = eyeColor;
    this.texture = new THREE.CanvasTexture(this.canvas);
    this.texture.colorSpace = THREE.SRGBColorSpace;
    this.texture.anisotropy = 8;
    this.key = '';
    const r = rng(hash(actorId));
    this.blinks = [];
    for (let t = 1 + r() * 2; t < duration + 6; t += 2.5 + r() * 3) this.blinks.push(t);
    this.words = [];
  }

  setWords(words) { this.words = words.map((w) => ({ ...w, viseme: wordToViseme(w.word) })); }

  visemeAt(t) {
    for (const w of this.words) {
      if (t < w.start) break;
      if (t < w.end) return ((t - w.start) / (w.end - w.start) < 0.72) ? w.viseme : 'closed';
    }
    return null;
  }

  /** Redraws only when expression, blink or viseme changes. */
  update(t, expression) {
    const base = EXPR[expression] ? expression : 'normal';
    const blinking = this.blinks.some((b) => t >= b && t < b + 0.12);
    const viseme = this.visemeAt(t) ?? IDLE_MOUTH[base];
    const key = `${base}|${blinking}|${viseme}`;
    if (key === this.key) return;
    this.key = key;
    this.draw(base, blinking, viseme);
    this.texture.needsUpdate = true;
  }

  draw(base, blinking, viseme) {
    const c = this.ctx, p = EXPR[base];
    c.clearRect(0, 0, 1024, 1024);
    // Blush first so lashes and tears sit on top.
    for (const side of [-1, 1]) {
      const g = c.createRadialGradient(512 + side * 210, 675, 8, 512 + side * 210, 675, 95);
      g.addColorStop(0, SPRITES ? 'rgba(235, 125, 115, 0.30)' : BLUSH); g.addColorStop(1, 'rgba(235,125,115,0)');
      c.fillStyle = g; c.fillRect(512 + side * 210 - 100, 575, 200, 200);
    }
    if (SPRITES) {
      if (blinking || p.open === 0) for (const side of [-1, 1]) this.closedEye(c, 512 + side * 160, SPRITE_RECT[1] + SPRITE_RECT[3] / 2, side, 1);
      else c.drawImage(SPRITES[SPRITE_FOR[base]], ...SPRITE_RECT);
      this.mouth(c, viseme, 755);
      return;
    }
    for (const side of [-1, 1]) {
      // Big anime-Roblox eyes (~1.6x), set low so the 3D fringe frames the brows and upper lash line.
      this.brow(c, 512 + side * EYE_X, 385 + p.brow[0], side, p.brow[1]);
      if (blinking || p.open === 0) this.closedEye(c, 512 + side * EYE_X, EYE_Y, side, EYE_SCALE);
      else this.eye(c, 512 + side * EYE_X, EYE_Y, side, p, EYE_SCALE);
      if (p.tears) this.tear(c, 512 + side * EYE_X, EYE_Y, side, p.tears, EYE_SCALE);
    }
    this.mouth(c, viseme);
  }

  brow(c, cx, y, side, tilt) {
    const inner = cx - side * 80, outer = cx + side * 85;
    const yi = y - tilt * 90, yo = y + tilt * 30;
    c.fillStyle = INK;
    c.beginPath();
    c.moveTo(inner, yi - 9);
    c.quadraticCurveTo(cx, Math.min(yi, yo) - 26, outer, yo - 2);
    c.quadraticCurveTo(cx, Math.min(yi, yo) - 12, inner, yi + 9);
    c.closePath();
    c.fill();
  }

  /** Almond outline through inner/outer corners; returns the path builder. */
  almond(c, cx, cy, side, hw, hh, p) {
    const ix = cx - side * hw, ox = cx + side * hw;
    const iy = cy + 10 + p.tiltIn * 60, oy = cy - 8;
    const topY = cy - hh * 2.0 * (1 - p.topFlat * 0.35) + p.tiltIn * 20;
    const botY = cy + hh * 1.25;
    return () => {
      c.beginPath();
      c.moveTo(ix, iy);
      c.bezierCurveTo(cx - side * hw * 0.6, topY, cx + side * hw * 0.55, topY - p.tiltIn * 40, ox, oy);
      c.bezierCurveTo(cx + side * hw * 0.5, botY, cx - side * hw * 0.5, botY, ix, iy);
      c.closePath();
    };
  }

  eye(c, cx, cy, side, p, k = 1) {
    const hw = 88 * k, hh = 58 * p.open * k; // clean almond/oval, height:width ~0.66
    const path = this.almond(c, cx, cy, side, hw, hh / 1.6, p); // almond() spans ~3.25x its hh input
    path(); c.fillStyle = '#FFFFFF'; c.fill();
    c.save();
    path(); c.clip();
    const top = cy - hh * 1.25, sh = c.createLinearGradient(0, top, 0, cy);
    sh.addColorStop(0, 'rgba(120,80,70,0.30)'); sh.addColorStop(1, 'rgba(120,80,70,0)');
    c.fillStyle = sh; c.fillRect(cx - hw, top, hw * 2, hh * 1.25);
    // Iris: 3-stop vertical gradient (deep upper shadow -> mid -> warm lower crescent), centred so it is never chopped.
    const ir = 52 * k * p.iris, ix = cx - side * 4, iy = cy - 2;
    const g = c.createLinearGradient(0, iy - ir, 0, iy + ir);
    g.addColorStop(0, shade(this.eyeColor, 0.30)); g.addColorStop(0.5, this.eyeColor); g.addColorStop(0.82, shade(this.eyeColor, 1.45)); g.addColorStop(1, shade(this.eyeColor, 1.2));
    c.fillStyle = g; c.beginPath(); c.ellipse(ix, iy, ir * 0.9, ir, 0, 0, Math.PI * 2); c.fill();
    c.strokeStyle = shade(this.eyeColor, 0.25); c.lineWidth = 4; c.stroke();
    c.fillStyle = '#120B08'; c.beginPath(); c.ellipse(ix, iy, ir * 0.42 * p.pupil, ir * 0.5 * p.pupil, 0, 0, Math.PI * 2); c.fill();
    c.fillStyle = '#FFFFFF';
    c.beginPath(); c.ellipse(ix - ir * 0.35, iy - ir * 0.42, ir * 0.26, ir * 0.2, -0.5, 0, Math.PI * 2); c.fill();
    c.beginPath(); c.arc(ix + ir * 0.36, iy + ir * 0.4, ir * 0.09, 0, Math.PI * 2); c.fill();
    if (p.smileLid) { c.fillStyle = this.skin; c.beginPath(); c.ellipse(cx, cy + hh * 1.6, hw * 1.4, hh * (1.9 - p.smileLid * 1.0), 0, 0, Math.PI * 2); c.fill(); }
    c.restore();
    // Crisp tapered upper lash arc: ~4px at the inner corner -> ~20px at the outer arch, short ~22px flick.
    const ix0 = cx - side * hw, iy0 = cy + 6 + p.tiltIn * 40, ox = cx + side * hw, oy = cy - 6;
    const topY = cy - hh * 1.25 * (1 - p.topFlat * 0.35) + p.tiltIn * 14;
    c.fillStyle = INK;
    c.beginPath();
    c.moveTo(ix0, iy0);
    c.bezierCurveTo(cx - side * hw * 0.6, topY - 2, cx + side * hw * 0.5, topY - 10 - p.tiltIn * 26, ox + side * 4, oy - 8);
    c.lineTo(ox + side * 22, oy - 20);
    c.lineTo(ox + side * 4, oy + 6);
    c.bezierCurveTo(cx + side * hw * 0.5, topY + 10 - p.tiltIn * 26, cx - side * hw * 0.6, topY + 4, ix0 + side * 2, iy0 + 2);
    c.closePath(); c.fill();
    c.strokeStyle = 'rgba(26,18,15,0.4)'; c.lineWidth = 3; c.lineCap = 'round';
    c.beginPath(); c.moveTo(cx - side * hw * 0.6, cy + hh * 0.72); c.quadraticCurveTo(cx, cy + hh * 0.9, ox - side * 6, oy + hh * 0.45); c.stroke();
  }

  closedEye(c, cx, cy, side, s = 1) {
    c.strokeStyle = INK; c.lineWidth = 20; c.lineCap = 'round';
    c.beginPath(); c.moveTo(cx - side * 100 * s, cy + 4); c.quadraticCurveTo(cx, cy + 34 * s, cx + side * 104 * s, cy - 2); c.stroke();
    c.lineWidth = 9;
    for (const k of [0.55, 0.8]) { const x = cx + side * 104 * s * k; c.beginPath(); c.moveTo(x, cy + (14 - k * 10) * s); c.lineTo(x + side * 22, cy + (30 - k * 8) * s); c.stroke(); }
  }

  tear(c, cx, cy, side, amount, k = 1) {
    c.save();
    c.globalAlpha = 0.55 * amount;
    c.fillStyle = '#BFE6FF';
    c.beginPath(); c.ellipse(cx - side * 10, cy + 54 * k, 80 * k, 14 * k, 0, 0, Math.PI * 2); c.fill(); // pooled tear on the lower lid
    if (amount > 0.6) {
      const x = cx + side * 50;
      const g = c.createLinearGradient(0, cy + 60, 0, cy + 260);
      g.addColorStop(0, 'rgba(190,230,255,0.75)'); g.addColorStop(1, 'rgba(190,230,255,0)');
      c.globalAlpha = 1; c.fillStyle = g;
      c.beginPath(); c.moveTo(x - 10, cy + 60); c.quadraticCurveTo(x - 16, cy + 160, x - 4, cy + 260); c.lineTo(x + 8, cy + 260); c.quadraticCurveTo(x + 4, cy + 160, x + 12, cy + 60); c.closePath(); c.fill();
      c.fillStyle = 'rgba(255,255,255,0.9)'; c.beginPath(); c.arc(x - 2, cy + 120, 5, 0, Math.PI * 2); c.fill();
    }
    c.restore();
  }

  mouth(c, v, cy = 790) {
    const cx = 512;
    c.lineCap = 'round'; c.lineJoin = 'round';
    const line = (w, curve, lw = 11, lift = 0) => {
      c.strokeStyle = LIP; c.lineWidth = lw;
      c.beginPath(); c.moveTo(cx - w, cy - lift); c.quadraticCurveTo(cx, cy + curve, cx + w, cy - lift); c.stroke();
    };
    // Open mouth: dark cavity, shaded upper lip band, optional top teeth and pink tongue.
    const open = (w, top, bot, { tongue = true, teeth = false } = {}) => {
      const shape = () => { c.beginPath(); c.moveTo(cx - w, cy); c.quadraticCurveTo(cx, cy - top * 2, cx + w, cy); c.quadraticCurveTo(cx, cy + bot * 2, cx - w, cy); c.closePath(); };
      shape(); c.fillStyle = MOUTH; c.fill();
      c.save(); shape(); c.clip();
      if (teeth) { c.fillStyle = '#FBF7F0'; c.fillRect(cx - w, cy - top * 2, w * 2, top * 1.15); }
      if (tongue) { c.fillStyle = TONGUE; c.beginPath(); c.ellipse(cx, cy + bot * 1.55, w * 0.62, bot * 0.9, 0, 0, Math.PI * 2); c.fill(); }
      const lip = c.createLinearGradient(0, cy - top * 1.2, 0, cy - top * 0.2);
      lip.addColorStop(0, 'rgba(20,6,8,0.55)'); lip.addColorStop(1, 'rgba(20,6,8,0)');
      c.fillStyle = lip; c.fillRect(cx - w, cy - top * 2, w * 2, top * 1.9);
      c.restore();
      shape(); c.strokeStyle = LIP; c.lineWidth = 8; c.stroke();
    };
    switch (v) {
      case 'closed': line(40, 10); break;
      case 'smile': open(70, 6, 30, { tongue: true, teeth: true }); break;
      case 'sad': line(48, -26, 11, -6); break;
      case 'determined': line(46, -4, 12); c.beginPath(); c.moveTo(cx + 40, cy - 2); c.lineTo(cx + 52, cy + 6); c.stroke(); break;
      case 'a': open(54, 14, 42); break;
      case 'e': open(66, 10, 20, { tongue: false, teeth: true }); break;
      case 'o': open(30, 26, 30); break;
      case 'wide': open(58, 28, 62); break;
      case 's': open(60, 8, 12, { tongue: false, teeth: true }); break;
    }
  }

  dispose() { this.texture.dispose(); }
}

function shade(hex, k) {
  const n = parseInt(hex.slice(1), 16);
  const f = (x) => Math.max(0, Math.min(255, Math.round(x * k)));
  return `rgb(${f(n >> 16)},${f((n >> 8) & 255)},${f(n & 255)})`;
}
