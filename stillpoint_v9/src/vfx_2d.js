// Screen-space 2D anime/comic layer. Drawn into ONE offscreen 2D canvas, uploaded as a CanvasTexture and composited as
// the LAST GPU pass (after AgX/SMAA), so WebCodecs' VideoFrame(webglCanvas) captures it and it can never clip behind hair.
// Texture is only re-uploaded on frames where something is visible.
//   types: rule_card, impact_lines, comic_accent (! ? sweat anger sparkles hearts heartbreak), vignette_pulse, gold_flash
import * as THREE from 'three';
import { Effect } from 'postprocessing';
import { W, H } from './renderer.js';

export class OverlayEffect extends Effect {
  constructor(tex) {
    super('Overlay2D', `uniform sampler2D uOv; uniform float uOn;
      void mainImage(const in vec4 c, const in vec2 uv, out vec4 o) {
        if (uOn < 0.5) { o = c; return; }
        vec4 v = texture2D(uOv, uv);                         // premultiplied alpha
        o = vec4(c.rgb * (1.0 - v.a) + v.rgb, c.a); }`,
    { uniforms: new Map([['uOv', new THREE.Uniform(tex)], ['uOn', new THREE.Uniform(0)]]) });
  }
}

const back = (x) => { x = Math.min(1, Math.max(0, x)); const s = 1.9; return 1 + (s + 1) * (x - 1) ** 3 + s * (x - 1) ** 2; };
const hash = (n) => { const s = Math.sin(n * 127.1) * 43758.5453; return s - Math.floor(s); };

export function createOverlay() {
  const cv = document.createElement('canvas'); cv.width = W; cv.height = H;
  const g = cv.getContext('2d');
  const tex = new THREE.CanvasTexture(cv);
  tex.colorSpace = THREE.NoColorSpace; tex.premultiplyAlpha = true; tex.flipY = true; tex.generateMipmaps = false;
  tex.minFilter = tex.magFilter = THREE.LinearFilter;
  const effect = new OverlayEffect(tex);
  let dirty = false;

  // ---------------------------------------------------------------- primitives
  function outlinedText(txt, x, y, size, fill, stroke = '#111', weight = 900) {
    g.font = `${weight} ${size}px "Segoe UI Black", "Segoe UI", system-ui, sans-serif`; g.textAlign = 'center'; g.textBaseline = 'middle';
    g.lineJoin = 'round'; g.lineWidth = size * 0.16; g.strokeStyle = stroke; g.strokeText(txt, x, y); g.fillStyle = fill; g.fillText(txt, x, y);
  }
  function heart(x, y, s, fill, broken = false) {
    g.save(); g.translate(x, y); g.scale(s / 100, s / 100);
    const path = () => { g.beginPath(); g.moveTo(0, 30); g.bezierCurveTo(-60, -10, -40, -60, 0, -30); g.bezierCurveTo(40, -60, 60, -10, 0, 30); g.closePath(); };
    path(); g.lineWidth = 12; g.strokeStyle = '#111'; g.stroke(); g.fillStyle = fill; g.fill();
    if (broken) { g.beginPath(); g.moveTo(2, -30); g.lineTo(-8, -12); g.lineTo(8, 0); g.lineTo(-4, 14); g.lineTo(2, 30);
      g.lineWidth = 9; g.strokeStyle = '#111'; g.stroke(); }
    g.restore();
  }
  function star(x, y, r, fill) {
    g.beginPath(); for (let i = 0; i < 8; i++) { const a = (i / 8) * Math.PI * 2 - Math.PI / 2, rr = i % 2 ? r * 0.28 : r;
      g.lineTo(x + Math.cos(a) * rr, y + Math.sin(a) * rr); } g.closePath();
    g.lineWidth = r * 0.14; g.strokeStyle = '#3a2a00'; g.stroke(); g.fillStyle = fill; g.fill();
  }
  function sweat(x, y, s) {
    g.save(); g.translate(x, y); g.scale(s / 100, s / 100); g.beginPath(); g.moveTo(0, -55);
    g.bezierCurveTo(30, -10, 38, 20, 0, 40); g.bezierCurveTo(-38, 20, -30, -10, 0, -55); g.closePath();
    g.lineWidth = 9; g.strokeStyle = '#123'; g.stroke(); g.fillStyle = '#8FD3FF'; g.fill();
    g.beginPath(); g.ellipse(-10, 8, 7, 14, -0.4, 0, 6.3); g.fillStyle = '#fff'; g.fill(); g.restore();
  }
  function anger(x, y, s) {                                  // manga cross-vein mark
    g.save(); g.translate(x, y); g.lineCap = 'round';
    for (const [a, b] of [[0.3, 1.2], [1.9, 2.8], [3.5, 4.4], [5.0, 5.9]]) {
      g.beginPath(); g.arc(Math.cos((a + b) / 2) * s * 0.55, Math.sin((a + b) / 2) * s * 0.55, s * 0.42, a + Math.PI, b + Math.PI);
      g.lineWidth = s * 0.26; g.strokeStyle = '#111'; g.stroke(); g.lineWidth = s * 0.15; g.strokeStyle = '#FF2B3A'; g.stroke(); }
    g.restore();
  }
  function accent(kind, x, y, k, t) {
    const s = 150 * back(k);
    if (s <= 1) return;
    if (kind === '!') outlinedText('!', x, y, s * 1.3, '#FFE14D');
    else if (kind === '?') outlinedText('?', x, y, s * 1.3, '#7FE3FF');
    else if (kind === 'sweat') sweat(x, y + 20 * Math.sin(t * 6), s);
    else if (kind === 'anger') anger(x, y, s * 0.6);
    else if (kind === 'sparkles') [[0, 0, 1], [-70, 60, 0.6], [60, 80, 0.5]].forEach(([dx, dy, m], i) =>
      star(x + dx, y + dy, s * 0.45 * m * (0.8 + 0.2 * Math.sin(t * 9 + i * 2)), '#FFE98A'));
    else if (kind === 'hearts') [[0, 0, 1], [-80, 50, 0.6], [70, 70, 0.5]].forEach(([dx, dy, m], i) =>
      heart(x + dx, y + dy - 30 * ((t * 0.8 + i * 0.3) % 1), s * 0.8 * m, '#FF5C8A'));
    else if (kind === 'heartbreak') heart(x, y, s * 0.9, '#B33A5A', true);
  }
  function impactLines(k, f) {
    const cx = W / 2, cy = H / 2, R = Math.hypot(W, H) / 2;
    g.save(); g.globalAlpha = Math.min(1, k * 1.6); g.fillStyle = '#fff';
    for (let i = 0; i < 90; i++) {
      const a = (i / 90) * Math.PI * 2 + hash(i + f * 13) * 0.05, inner = R * (0.55 + 0.22 * hash(i * 7 + f)), w = 0.004 + 0.008 * hash(i * 3 + f);
      g.beginPath(); g.moveTo(cx + Math.cos(a - w) * R, cy + Math.sin(a - w) * R); g.lineTo(cx + Math.cos(a) * inner, cy + Math.sin(a) * inner);
      g.lineTo(cx + Math.cos(a + w) * R, cy + Math.sin(a + w) * R); g.closePath(); g.fill();
    }
    g.globalAlpha = Math.min(1, k * 1.6) * 0.85; g.fillStyle = '#111';
    for (let i = 0; i < 40; i++) {
      const a = (i / 40) * Math.PI * 2 + 0.04 + hash(i * 5 + f * 3) * 0.06, inner = R * (0.62 + 0.2 * hash(i * 11 + f)), w = 0.003;
      g.beginPath(); g.moveTo(cx + Math.cos(a - w) * R, cy + Math.sin(a - w) * R); g.lineTo(cx + Math.cos(a) * inner, cy + Math.sin(a) * inner);
      g.lineTo(cx + Math.cos(a + w) * R, cy + Math.sin(a + w) * R); g.closePath(); g.fill();
    }
    g.restore();
  }
  function vignette(k, color = '10,0,25') {
    const gr = g.createRadialGradient(W / 2, H / 2, H * 0.28, W / 2, H / 2, H * 0.62);
    gr.addColorStop(0, `rgba(${color},0)`); gr.addColorStop(1, `rgba(${color},${0.72 * k})`); g.fillStyle = gr; g.fillRect(0, 0, W, H);
  }
  function goldFlash(k) {
    const gr = g.createRadialGradient(W / 2, H * 0.42, 0, W / 2, H * 0.42, H * 0.7);
    gr.addColorStop(0, `rgba(255,236,170,${0.45 * k})`); gr.addColorStop(1, `rgba(255,170,40,${0.18 * k})`); g.fillStyle = gr; g.fillRect(0, 0, W, H);
  }
  function ruleCard(text, k, kOut, label = 'RULE') {
    const a = Math.min(k, kOut); if (a <= 0) return;
    const y = H * 0.17, s = back(k), w = Math.min(W * 0.86, 1238), h = 250;   // min(W,H) = 1440 in both aspects
    g.save(); g.globalAlpha = a; g.translate(W / 2, y); g.scale(s, s); g.rotate(-0.025);
    g.beginPath(); g.roundRect(-w / 2, -h / 2, w, h, 34); g.fillStyle = 'rgba(14,16,30,0.9)'; g.fill();
    g.lineWidth = 10; g.strokeStyle = '#FFD447'; g.stroke();
    if (label) outlinedText(label, 0, -h / 2 + 4, 64, '#FFD447', '#111');
    const words = text.replace(/^RULE:\s*/i, '').split(' '), lines = [''];
    g.font = '900 78px "Segoe UI Black", system-ui';
    for (const wd of words) { const tl = (lines[lines.length - 1] + ' ' + wd).trim(); if (g.measureText(tl).width > w - 90) lines.push(wd); else lines[lines.length - 1] = tl; }
    lines.forEach((l, i) => outlinedText(l, 0, 30 + (i - (lines.length - 1) / 2) * 84, 76, '#FFFFFF', '#111'));
    g.restore();
  }

  // ---------------------------------------------------------------- per frame: list of {type, k, ...} already resolved
  //   heads: { name: {x, y, r} } in canvas px (projected head centre + radius) for accent anchoring
  function draw(items, heads, f, t) {
    if (!items.length) { if (dirty) { g.clearRect(0, 0, W, H); tex.needsUpdate = true; dirty = false; } effect.uniforms.get('uOn').value = 0; return; }
    g.clearRect(0, 0, W, H);
    for (const it of items) {
      if (it.type === 'vignette_pulse') vignette(it.k * (0.75 + 0.25 * Math.sin(t * 7)));
      else if (it.type === 'gold_flash') goldFlash(it.k);
      else if (it.type === 'impact_lines') impactLines(it.k, f);
    }
    for (const it of items) {
      if (it.type === 'comic_accent') {
        const h = heads[it.target]; if (!h) continue;
        // beside the head, toward screen centre, above eye line; never over the face
        const side = h.x > W * 0.62 ? -1 : 1, x = h.x + side * (h.r * 1.85 + 95), y = h.y - h.r * 1.05;
        accent(it.symbol, Math.min(W - 110, Math.max(110, x)), Math.max(130, y), it.k, t);
      } else if (it.type === 'rule_card') ruleCard(it.text, it.k, it.kOut, it.label ?? 'RULE');
    }
    tex.needsUpdate = true; dirty = true; effect.uniforms.get('uOn').value = 1;
  }
  return { effect, draw, dispose: () => tex.dispose() };
}
