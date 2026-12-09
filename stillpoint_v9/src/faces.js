// V9 procedural STILLPOINT faces: crisp 1024x1024 layers drawn on canvas (eyes+brows, mouths, soft shading) that map onto the
// same 112-deg cylinder arc as the old PNG decals (eyes ~y 240-450, mouth ~y 700-800). Keys keep the old names so vocab.js /
// lipsync / story.json are unchanged. Per-character iris sets are prefixed ('rory/eyes-normal'); decals stay as PNGs.
import * as THREE from 'three';

const S = 1024, EX = [372, 652], EY = 352;           // eye centres (texture px)
const IRIS = { default: ['#6B3E1E', '#2E1708'], rory: ['#4F4640', '#1E1A18'] };   // warm dark brown | deep slate-brown (top, bottom)
const INK = '#1B1210';

function tex(draw) {
  const c = document.createElement('canvas'); c.width = c.height = S;
  const g = c.getContext('2d'); g.lineCap = g.lineJoin = 'round'; draw(g);
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 16; t.userData.shared = true;
  return t;
}

// brow shapes: [inner dy, outer dy, arch] (negative = up); inner end is toward the nose
const BROWS = { neutral: [0, 0, -10], worried: [-26, 10, -4], shocked: [-34, -30, -16], determined: [16, -8, -2], angry: [26, -12, 2], sad: [-20, 14, -2] };
function brow(g, kind, side) {
  const [di, dO, arch] = BROWS[kind], cx = EX[side], dir = side ? 1 : -1, y = EY - 128;
  const xi = cx - dir * 70, xo = cx + dir * 78;      // inner (nose side) -> outer
  g.beginPath(); g.moveTo(xi, y + di); g.quadraticCurveTo(cx, y + (di + dO) / 2 + arch, xo, y + dO);
  g.lineWidth = 30; g.strokeStyle = '#2A1A14'; g.stroke();
  g.lineWidth = 18; g.strokeStyle = '#3B261C'; g.stroke();
}

// eye: open (0..1 lid height), lidTilt (+ = outer corner down, sad), narrow (lower-lid push for determined)
function eye(g, side, iris, { open = 1, scale = 1, tilt = 0, narrow = 0, pupil = 1 }) {
  const cx = EX[side], dir = side ? 1 : -1, rx = 74 * scale, ry = 92 * scale * open;
  g.save(); g.translate(cx, EY);
  if (open < 0.12) {                                   // closed / blink: soft curved lash line
    g.beginPath(); g.moveTo(-rx, 4); g.quadraticCurveTo(0, 30, rx, 4); g.lineWidth = 16; g.strokeStyle = INK; g.stroke(); g.restore(); return;
  }
  const clip = () => { g.beginPath(); g.ellipse(0, 0, rx, ry, 0, 0, Math.PI * 2); };
  clip(); g.fillStyle = '#FFFDF8'; g.fill();
  g.save(); clip(); g.clip();
  const ir = 60 * scale, iy = 10 * scale, gr = g.createLinearGradient(0, iy - ir, 0, iy + ir);   // iris vertical gradient
  gr.addColorStop(0, iris[1]); gr.addColorStop(0.55, iris[0]); gr.addColorStop(1, '#A0683A');
  g.beginPath(); g.ellipse(0, iy, ir * 0.92, ir, 0, 0, Math.PI * 2); g.fillStyle = gr; g.fill();
  g.beginPath(); g.ellipse(0, iy + 4, ir * 0.42 * pupil, ir * 0.5 * pupil, 0, 0, Math.PI * 2); g.fillStyle = '#0B0605'; g.fill();
  g.fillStyle = 'rgba(40,20,10,0.28)'; g.fillRect(-rx, -ry, rx * 2, ry * 0.42);                 // upper-lid shadow on the eyeball
  if (narrow) { g.beginPath(); g.moveTo(-rx, ry); g.lineTo(-rx, ry * (1 - narrow)); g.quadraticCurveTo(0, ry * (1 - narrow * 1.5), rx, ry * (1 - narrow)); g.lineTo(rx, ry); g.fillStyle = '#F3C6A5'; g.fill(); }
  if (tilt) { g.beginPath(); g.moveTo(-dir * rx, -ry); g.lineTo(rx * dir, -ry); g.lineTo(rx * dir, -ry + ry * tilt); g.closePath(); g.fillStyle = '#F3C6A5'; g.fill(); }
  g.restore();
  // dual catchlights (crisp)
  g.fillStyle = '#FFFFFF'; g.beginPath(); g.ellipse(-dir * 20 * scale, iy - 26 * scale, 19 * scale, 22 * scale, 0, 0, Math.PI * 2); g.fill();
  g.beginPath(); g.ellipse(dir * 22 * scale, iy + 30 * scale, 8 * scale, 8 * scale, 0, 0, Math.PI * 2); g.fill();
  // dark upper lash line (thick, flicks outward) + thin lower line
  g.beginPath(); g.ellipse(0, 0, rx, ry, 0, Math.PI * 1.04, Math.PI * 1.96); g.lineWidth = 17; g.strokeStyle = INK; g.stroke();
  g.beginPath(); g.moveTo(dir * rx * 0.9, -ry * 0.35); g.lineTo(dir * (rx + 22), -ry * 0.55 - 6); g.lineWidth = 12; g.stroke();
  g.beginPath(); g.ellipse(0, 0, rx, ry, 0, Math.PI * 0.2, Math.PI * 0.8); g.lineWidth = 5; g.strokeStyle = 'rgba(27,18,16,0.6)'; g.stroke();
  g.restore();
}

const EYES = {                                         // key -> [eye opts, brow]
  'eyes-normal': [{}, 'neutral'],
  'eyes-anime_normal': [{ scale: 1.08 }, 'neutral'],
  'eyes-wide': [{ scale: 1.14, open: 1.08, pupil: 0.7 }, 'shocked'],
  'eyes-anime_terror': [{ scale: 1.16, open: 1.1, pupil: 0.55 }, 'worried'],
  'eyes-angry': [{ open: 0.78, narrow: 0.32 }, 'determined'],
  'eyes-sad': [{ open: 0.9, tilt: 0.45 }, 'sad'],
  'eyes-blink': [{ open: 0 }, 'neutral'],
  'eyes-anime_closed': [{ open: 0 }, 'neutral'],
};
function happyEyes(g) {                                // ^ ^ smiling arcs
  for (const side of [0, 1]) { g.beginPath(); g.arc(EX[side], EY + 40, 66, Math.PI * 1.12, Math.PI * 1.88); g.lineWidth = 20; g.strokeStyle = INK; g.stroke(); brow(g, 'neutral', side); }
}

// mouths: dark interior + tongue / tooth highlight, centred x 512, y ~748
function mouth(g, kind) {
  const cx = 512, cy = 748;
  const open = (w, h, teeth = true, tongue = true) => {
    g.beginPath(); g.ellipse(cx, cy, w, h, 0, 0, Math.PI * 2); g.fillStyle = '#3A0E12'; g.fill();
    g.save(); g.clip();
    if (teeth) { g.fillStyle = '#FBF6EE'; g.fillRect(cx - w, cy - h, w * 2, h * 0.32); }
    if (tongue) { g.beginPath(); g.ellipse(cx, cy + h * 0.75, w * 0.62, h * 0.55, 0, 0, Math.PI * 2); g.fillStyle = '#D9545E'; g.fill(); }
    g.restore();
    g.beginPath(); g.ellipse(cx, cy, w, h, 0, 0, Math.PI * 2); g.lineWidth = 9; g.strokeStyle = INK; g.stroke();
  };
  const line = (pts, w = 12) => { g.beginPath(); g.moveTo(...pts[0]); g.quadraticCurveTo(...pts[1], ...pts[2]); g.lineWidth = w; g.strokeStyle = INK; g.stroke(); };
  if (kind === 'a') open(64, 50);
  else if (kind === 'o') open(36, 44, false, true);
  else if (kind === 'e') open(72, 26, true, false);
  else if (kind === 'wide') open(84, 62);
  else if (kind === 's') { open(62, 16, true, false); }
  else if (kind === 'closed') line([[cx - 52, cy], [cx, cy + 8], [cx + 52, cy]]);
  else if (kind === 'sad') line([[cx - 54, cy + 16], [cx, cy - 14], [cx + 54, cy + 16]]);
  else if (kind === 'determined') { line([[cx - 56, cy + 4], [cx, cy - 2], [cx + 56, cy + 6]], 14); }
  else if (kind === 'smile') {                         // open grin
    g.beginPath(); g.moveTo(cx - 74, cy - 14); g.quadraticCurveTo(cx, cy + 82, cx + 74, cy - 14); g.quadraticCurveTo(cx, cy + 6, cx - 74, cy - 14);
    g.fillStyle = '#3A0E12'; g.fill(); g.save(); g.clip(); g.fillStyle = '#FBF6EE'; g.fillRect(cx - 80, cy - 20, 160, 22);
    g.beginPath(); g.ellipse(cx, cy + 46, 34, 18, 0, 0, Math.PI * 2); g.fillStyle = '#D9545E'; g.fill(); g.restore();
    g.lineWidth = 9; g.strokeStyle = INK; g.beginPath(); g.moveTo(cx - 74, cy - 14); g.quadraticCurveTo(cx, cy + 82, cx + 74, cy - 14); g.quadraticCurveTo(cx, cy + 6, cx - 74, cy - 14); g.stroke();
  }
}
const MOUTHS = { 'mouth-a': 'a', 'mouth-o': 'o', 'mouth-e': 'e', 'mouth-s': 's', 'mouth-closed': 'closed', 'mouth-sad': 'sad', 'mouth-smile': 'smile', 'mouth-wide': 'wide', 'mouth-determined': 'determined' };

function shading(g) {                                  // soft nose-bridge hint, warm cheeks, under-chin tint
  const rad = (x, y, r, c) => { const gr = g.createRadialGradient(x, y, 0, x, y, r); gr.addColorStop(0, c); gr.addColorStop(1, 'rgba(0,0,0,0)'); g.fillStyle = gr; g.fillRect(0, 0, S, S); };
  rad(300, 560, 120, 'rgba(232,120,110,0.22)'); rad(724, 560, 120, 'rgba(232,120,110,0.22)');
  const n = g.createLinearGradient(0, 470, 0, 620); n.addColorStop(0, 'rgba(150,80,50,0)'); n.addColorStop(1, 'rgba(150,80,50,0.18)');
  g.fillStyle = n; g.beginPath(); g.ellipse(522, 560, 18, 70, 0, 0, Math.PI * 2); g.fill();
  rad(512, 612, 34, 'rgba(150,80,50,0.12)');
  const c = g.createLinearGradient(0, 860, 0, S); c.addColorStop(0, 'rgba(140,70,60,0)'); c.addColorStop(1, 'rgba(140,70,60,0.32)');
  g.fillStyle = c; g.fillRect(0, 860, S, S - 860);
}

export function buildFaces() {
  const out = {};
  for (const [kit, iris] of Object.entries(IRIS)) {
    const pre = kit === 'default' ? '' : kit + '/';
    for (const [k, [o, b]] of Object.entries(EYES)) out[pre + k] = tex((g) => { for (const s of [0, 1]) { eye(g, s, iris, o); brow(g, b, s); } });
    out[pre + 'eyes-anime_happy'] = tex(happyEyes);
  }
  for (const [k, m] of Object.entries(MOUTHS)) out[k] = tex((g) => mouth(g, m));
  out['face-shading'] = tex(shading);
  return out;
}
