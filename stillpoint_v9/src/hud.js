// Overhead HUD: a glowing counter that billboards toward the active camera (Sprite), redrawn into ONE canvas
// texture per counter (no new textures per frame), plus an overflow burst ring.
import * as THREE from 'three';

function counterCanvas() { const c = document.createElement('canvas'); c.width = 512; c.height = 200; return c; }

function drawHeart(g, cx, cy, r, fill, stroke, crack = 0) {
  g.save();
  g.translate(cx, cy);
  const s = r / 42;
  g.scale(s, s);
  const path = () => {
    g.beginPath();
    g.moveTo(0, 34);
    g.bezierCurveTo(-56, -4, -46, -48, -18, -46);
    g.bezierCurveTo(-4, -45, 0, -30, 0, -24);
    g.bezierCurveTo(0, -30, 4, -45, 18, -46);
    g.bezierCurveTo(46, -48, 56, -4, 0, 34);
    g.closePath();
  };
  path();
  g.lineWidth = 8;
  g.strokeStyle = stroke;
  g.stroke();
  g.fillStyle = fill;
  g.fill();
  // broken-heart crack on 0 ♥
  if (crack > 0.1) {
    g.beginPath(); g.moveTo(4, -36); g.lineTo(-10, -10); g.lineTo(10, 6); g.lineTo(-3, 28);
    g.lineWidth = 7; g.strokeStyle = '#1A080C'; g.stroke();
  } else {
    g.beginPath(); g.ellipse(-16, -20, 9, 5, -0.5, 0, Math.PI * 2);
    g.fillStyle = 'rgba(255,255,255,0.45)'; g.fill();
  }
  g.restore();
}

function draw(g, value, flash, style = 'auto', crack = 0, unit = 'none') {
  const w = 512, h = 200;
  g.clearRect(0, 0, w, h);
  const isInf = value === 'infinity';
  const hearts = unit === 'hearts';
  const over = isInf || (typeof value === 'number' && value >= 1000);
  const high = isInf || style === 'gold' || (style === 'auto' && typeof value === 'number' && value >= 900);
  const grey = style === 'grey' || (style === 'auto' && value === 0);
  const dim = style === 'dim' || (hearts && style === 'auto' && value === 1);

  let fg = '#7FE38D', glow = 'rgba(80,220,120,0.75)', bg = 'rgba(10,14,28,0.92)', heartFill = '#FF4D79';
  if (over || high) {
    fg = '#FFF5B8'; glow = 'rgba(255,212,55,1)'; bg = 'rgba(62,32,2,0.94)'; heartFill = '#FFD447';
  } else if (grey) {
    fg = crack > 0 ? '#FFF0F2' : '#E5B8BE';
    glow = crack > 0 ? '#FF2E4C' : 'rgba(180,75,90,0.85)';
    bg = crack > 0 ? 'rgba(26,8,12,0.96)' : 'rgba(22,16,22,0.93)';
    heartFill = crack > 0 ? '#FF2E4C' : '#A62C3E';
  } else if (dim) {
    fg = '#E8A8B6'; glow = 'rgba(215,95,125,0.72)'; bg = 'rgba(20,14,28,0.92)'; heartFill = '#D94F72';
  } else if (hearts) {
    const peak = typeof value === 'number' && value >= 100;
    fg = peak ? '#FFF2F6' : '#FFE4EC';
    glow = peak ? 'rgba(255,75,130,0.98)' : 'rgba(255,95,140,0.85)';
    bg = peak ? 'rgba(34,10,28,0.92)' : 'rgba(14,14,28,0.92)';
    heartFill = peak ? '#FF3B7A' : '#FF5C8D';
  }

  g.beginPath(); g.roundRect(18, 26, w - 36, h - 52, 74);
  g.fillStyle = bg; g.fill();
  g.lineWidth = over ? 10 : 8; g.strokeStyle = glow; g.stroke();

  const label = isInf ? '∞' : (typeof value === 'number' ? value.toLocaleString('en-US') : String(value));
  g.textAlign = 'center'; g.textBaseline = 'middle';
  g.shadowColor = glow; g.shadowBlur = (over ? 34 : 24) + flash * 42;

  if (hearts) {
    const fsize = isInf ? 132 : label.length >= 3 ? 104 : 116;
    g.font = `900 ${fsize}px "Segoe UI", system-ui, sans-serif`;
    const tw = g.measureText(label).width;
    const hr = isInf ? 40 : label.length >= 3 ? 34 : 38;
    const gap = isInf ? 22 : 20;
    const totalW = tw + gap + hr * 2;
    const textX = w / 2 - totalW / 2 + tw / 2;
    const heartX = w / 2 + totalW / 2 - hr;
    g.fillStyle = fg;
    g.fillText(label, textX, h / 2 + (isInf ? 0 : 6));
    drawHeart(g, heartX, h / 2 + 4, hr, heartFill, '#1A0812', crack);
  } else {
    g.font = '900 118px "Segoe UI", system-ui, sans-serif';
    g.fillStyle = fg; g.fillText(label, w / 2, h / 2 + 6);
  }
  g.shadowBlur = 0;

  if (crack > 0) {                                   // outer-rim shatter cracks so the center "0 ♥" stays 100% legible
    g.save(); g.beginPath(); g.roundRect(18, 26, w - 36, h - 52, 74); g.clip();
    g.strokeStyle = `rgba(255,46,76,${0.95 * crack})`; g.lineWidth = 5.5; g.lineJoin = 'round';
    for (const path of [
      [[42, 34], [92, 62], [68, 92], [116, 114]],
      [[92, 62], [134, 46]],
      [[470, 38], [418, 70], [442, 104], [396, 130]],
      [[418, 70], [376, 52]],
      [[102, 174], [138, 148], [154, 166]],
      [[408, 174], [378, 148], [356, 168]],
    ]) {
      g.beginPath(); path.forEach(([x, y], i) => (i ? g.lineTo(x, y) : g.moveTo(x, y))); g.stroke();
    }
    g.restore();
  }
}

export function makeCounter(initial = 0, { unit = 'none' } = {}) {
  const c = counterCanvas(), g = c.getContext('2d');
  const t = new THREE.CanvasTexture(c); t.colorSpace = THREE.SRGBColorSpace; t.anisotropy = 16;
  const sprite = new THREE.Sprite(new THREE.SpriteMaterial({ map: t, transparent: true, depthWrite: false, depthTest: false, toneMapped: false }));
  sprite.renderOrder = 30;
  const burstTex = (() => { const bc = document.createElement('canvas'); bc.width = bc.height = 256; const bg = bc.getContext('2d');
    const gr = bg.createRadialGradient(128, 128, 60, 128, 128, 92); gr.addColorStop(0, 'rgba(255,255,255,0)');
    gr.addColorStop(0.5, 'rgba(255,255,255,1)'); gr.addColorStop(1, 'rgba(255,255,255,0)'); bg.fillStyle = gr; bg.fillRect(0, 0, 256, 256);
    const bt = new THREE.CanvasTexture(bc); bt.colorSpace = THREE.SRGBColorSpace; return bt; })();
  const burst = new THREE.Sprite(new THREE.SpriteMaterial({ map: burstTex, color: new THREE.Color(5, 3.2, 0.6), blending: THREE.AdditiveBlending,
    transparent: true, depthWrite: false, depthTest: false, toneMapped: false }));
  burst.renderOrder = 29; burst.visible = false;
  let last = null;
  const state = { sprite, burst, value: initial };
  state.set = (value, flash = 0, o = {}) => {
    const key = `${value}|${Math.round(flash * 10)}|${o.style}|${Math.round((o.crack || 0) * 4)}|${unit}`;
    if (key !== last) { draw(g, value, flash, o.style, o.crack || 0, unit); t.needsUpdate = true; last = key; }
    state.value = value;
  };
  // follow a rig: above head + hair, scaled with the rig
  state.follow = (rig, headWorld, size = 1.0) => {
    const s = rig.scale.x;
    sprite.position.copy(headWorld).add(new THREE.Vector3(0, 1.55 * s, 0));
    sprite.scale.set(2.05 * size * s, 0.8 * size * s, 1);
    burst.position.copy(sprite.position);
  };
  state.burstAt = (u) => {                       // u 0..1 over the burst: ring expands and fades
    burst.visible = u > 0 && u < 1;
    if (!burst.visible) return;
    const k = 1 + u * 5; burst.scale.set(k, k, 1); burst.material.opacity = 1 - u;
  };
  state.dispose = () => { t.dispose(); sprite.material.dispose(); burstTex.dispose(); burst.material.dispose(); sprite.removeFromParent(); burst.removeFromParent(); };
  state.set(initial);
  return state;
}
