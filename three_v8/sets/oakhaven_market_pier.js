// Oakhaven - Zone 1: Market Pier & Pier 9 Monument Plaza (STILLPOINT Hub 1). Flat y = 0 weathered plank deck on timber
// pilings over a calm harbor, striped canvas market stalls (left edge), red harbor crane + red-striped Drop Zone,
// Pier 9 Monument plaza (stone plinth + flower garlands) at the far end, breakwaters + harbor skyline: no void horizon.
import * as THREE from 'three';
import { OAKHAVEN_MARKET_PIER_MARKS as marks } from './marks.js';
import { std, rbox, bx, cv, tex, rng } from '../src/sets.js';
import { buildSkyline } from '../props/skyline.js';

const DECK = { x0: -14, x1: 14, z0: -28, z1: 14 };
const PLINTH = { x: 0, z: -23, w: 3.2, d: 3.2, h: 1.2 };

function planks() {
  return tex(cv(512, 512, (g, w, h) => {
    const r = rng(3);
    for (let y = 0; y < h; y += 32) {
      const v = 120 + r() * 30; g.fillStyle = `rgb(${v + 22},${v},${v - 28})`; g.fillRect(0, y, w, 32);
      for (let i = 0; i < 60; i++) { g.fillStyle = 'rgba(40,28,18,0.12)'; g.fillRect(r() * w, y + r() * 30, 30 + r() * 80, 1); }
      g.fillStyle = 'rgba(30,20,12,0.7)'; g.fillRect(0, y + 30, w, 2);
      const seam = r() * w; g.fillRect(seam, y, 2, 32);
      g.fillStyle = 'rgba(25,25,25,0.6)'; [seam - 8, seam + 10].forEach((x) => { g.fillRect(x, y + 8, 3, 3); g.fillRect(x, y + 21, 3, 3); });
    }
  }), [7, 10]);
}

function dropZone() {                                    // red / white hazard stripes painted on the planks
  const t = tex(cv(256, 256, (g, w, h) => {
    g.fillStyle = '#F2EDE4'; g.fillRect(0, 0, w, h);
    g.fillStyle = '#C8221B'; for (let i = -w; i < w * 2; i += 48) { g.beginPath(); g.moveTo(i, 0); g.lineTo(i + 24, 0); g.lineTo(i + 24 - h, h); g.lineTo(i - h, h); g.fill(); }
    g.fillStyle = '#F2EDE4'; g.fillRect(36, 36, w - 72, h - 72);
    g.fillStyle = '#C8221B'; g.font = '900 44px Segoe UI'; g.textAlign = 'center'; g.fillText('DROP', w / 2, h / 2 - 6); g.fillText('ZONE', w / 2, h / 2 + 42);
  }), [1, 1]);
  const m = new THREE.Mesh(new THREE.PlaneGeometry(5.6, 5.6), std({ map: t, roughness: 0.8, polygonOffset: true, polygonOffsetFactor: -2 }));
  m.rotation.x = -Math.PI / 2; m.position.set(marks.drop_zone.x, 0.01, marks.drop_zone.z); m.receiveShadow = true;
  return m;
}

function stall(z, seed) {
  const g = new THREE.Group(), wood = std({ color: '#8A5A34', roughness: 0.8 });
  const awn = tex(cv(256, 64, (c, w, h) => { for (let x = 0; x < w; x += 32) { c.fillStyle = (x / 32) % 2 ? '#F3E9D2' : '#C84B31'; c.fillRect(x, 0, 32, h); } }), [1, 1]);
  const counter = rbox(4.2, 2.3, 1.6, std({ color: '#A8744A', roughness: 0.75 }), 0.06); counter.position.set(0, 1.15, 0); g.add(counter);
  for (const x of [-2, 2]) for (const zz of [-0.7, 0.7]) { const p = bx(0.16, 4.6, 0.16, wood); p.position.set(x, 2.3, zz); g.add(p); }
  const canopy = new THREE.Mesh(new THREE.BoxGeometry(4.8, 0.12, 2.4), std({ map: awn, roughness: 0.9 })); canopy.position.set(0, 4.7, 0.2); canopy.rotation.x = 0.12; g.add(canopy);
  const r = rng(seed), goods = ['#E85D2A', '#F6C945', '#3FB36B', '#5C7CFA'];
  for (let i = 0; i < 6; i++) { const b = rbox(0.5, 0.35, 0.5, std({ color: goods[(i + seed) % 4] }), 0.08); b.position.set(-1.6 + i * 0.64, 2.48, -0.2 + r() * 0.3); g.add(b); }
  g.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
  g.position.set(-11.6, 0, z); g.rotation.y = Math.PI / 2;
  return g;
}

function crane() {
  const g = new THREE.Group(), red = std({ color: '#C8221B', roughness: 0.55, metalness: 0.3 }), dark = std({ color: '#2A2F36', roughness: 0.5, metalness: 0.5 });
  const base = rbox(2.4, 1.2, 2.4, dark, 0.08); base.position.y = 0.6; g.add(base);
  const mast = bx(0.9, 12, 0.9, red); mast.position.y = 7.2; g.add(mast);
  const cab = rbox(1.8, 1.4, 1.8, std({ color: '#F2C230', roughness: 0.5 }), 0.1); cab.position.set(0, 12.6, 0); g.add(cab);
  const jib = bx(9.5, 0.6, 0.6, red); jib.position.set(-3.6, 13.4, 1.4); g.add(jib);
  const counterW = bx(1.4, 1.2, 1.2, dark); counterW.position.set(2.2, 13.1, 1.4); g.add(counterW);
  const cable = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 5.2, 6), dark); cable.position.set(-6, 10.5, 1.4); g.add(cable);
  const hook = rbox(0.5, 0.5, 0.5, dark, 0.08); hook.position.set(-6, 7.9, 1.4); g.add(hook);
  g.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
  g.position.set(10, 0, -3.4);
  return { g, base };
}

function monumentPlaza() {
  const g = new THREE.Group(), stone = std({ color: '#9A958C', roughness: 0.9 });
  const pad = bx(12, 0.06, 10, std({ color: '#B8B0A2', roughness: 0.9 })); pad.position.set(0, 0.03, -21.5); pad.castShadow = false; g.add(pad);
  const plinth = rbox(PLINTH.w, PLINTH.h, PLINTH.d, stone, 0.08); plinth.position.set(PLINTH.x, PLINTH.h / 2, PLINTH.z); g.add(plinth);
  const plaque = bx(1.8, 0.5, 0.04, std({ color: '#C9A24A', roughness: 0.35, metalness: 0.8 })); plaque.position.set(0, 0.6, PLINTH.z + PLINTH.d / 2 + 0.02); g.add(plaque);
  const flowers = ['#FF5C8A', '#FFD447', '#FFFFFF', '#FF8A3D'], r = rng(17);
  for (let i = 0; i < 26; i++) {                                     // garland ring around the plinth base
    const a = (i / 26) * Math.PI * 2, f = new THREE.Mesh(new THREE.IcosahedronGeometry(0.22, 0), std({ color: flowers[i % 4], roughness: 0.6 }));
    f.position.set(PLINTH.x + Math.sin(a) * 2.1, 0.22 + r() * 0.1, PLINTH.z + Math.cos(a) * 2.1); g.add(f);
  }
  for (const x of [-4.5, 4.5]) {                                     // lamp posts flanking the plaza
    const post = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.14, 4.4, 10), std({ color: '#2A2F36', metalness: 0.6, roughness: 0.4 }));
    post.position.set(x, 2.2, -19); g.add(post);
    const lamp = new THREE.Mesh(new THREE.SphereGeometry(0.3, 16, 12), new THREE.MeshStandardMaterial({ color: '#FFE3A3', emissive: '#FFB54D', emissiveIntensity: 1.2 }));
    lamp.position.set(x, 4.5, -19); g.add(lamp);
  }
  g.traverse((o) => { if (o.isMesh && o !== pad) { o.castShadow = true; o.receiveShadow = true; } });
  return { g, plinth };
}

export async function build() {
  const root = new THREE.Group(); root.name = 'set_oakhaven_market_pier';
  const W = DECK.x1 - DECK.x0, D = DECK.z1 - DECK.z0;
  const deck = new THREE.Mesh(new THREE.BoxGeometry(W, 0.4, D), std({ map: planks(), roughness: 0.85 }));
  deck.position.set((DECK.x0 + DECK.x1) / 2, -0.2, (DECK.z0 + DECK.z1) / 2); deck.receiveShadow = true; root.add(deck);
  // timber pilings + edge beams
  const timber = std({ color: '#5E4630', roughness: 0.9 });
  const pil = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.32, 0.36, 4, 10), timber, 64); let n = 0; const o = new THREE.Object3D();
  for (let z = DECK.z0 + 1; z <= DECK.z1 - 1 && n < 64; z += 3.5) for (const x of [DECK.x0 + 0.4, DECK.x1 - 0.4]) { o.position.set(x, -1.6, z); o.updateMatrix(); pil.setMatrixAt(n++, o.matrix); }
  pil.count = n; pil.castShadow = true; root.add(pil);
  for (const x of [DECK.x0 + 0.15, DECK.x1 - 0.15]) { const b = bx(0.3, 0.5, D, timber); b.position.set(x, 0.05, (DECK.z0 + DECK.z1) / 2); root.add(b); }
  const bollards = [];
  for (const z of [6, -6, -14]) { const b = new THREE.Mesh(new THREE.CylinderGeometry(0.3, 0.36, 0.9, 14), std({ color: '#2A2F36', metalness: 0.5, roughness: 0.5 }));
    b.position.set(DECK.x1 - 1.0, 0.45, z); b.castShadow = true; root.add(b); bollards.push(b); }
  // calm harbor water + shoreline + breakwaters + far harbor skyline
  const water = new THREE.Mesh(new THREE.PlaneGeometry(600, 600), new THREE.MeshStandardMaterial({ color: '#3E6E86', roughness: 0.12, metalness: 0.2, envMapIntensity: 1.2 }));
  water.rotation.x = -Math.PI / 2; water.position.y = -1.4; water.receiveShadow = true; root.add(water);
  const shore = bx(220, 2.2, 40, std({ color: '#B9A98E', roughness: 0.95 })); shore.position.set(0, -0.9, 52); root.add(shore);
  for (const [x, z, w] of [[-60, -95, 90], [55, -110, 80]]) { const bw = bx(w, 2.4, 5, std({ color: '#8F918E', roughness: 0.95 })); bw.position.set(x, -0.4, z); root.add(bw); }
  const skyline = buildSkyline({ rMin: 140, rMax: 190, n: 110, seed: 19, hMin: 10, hMax: 34, y0: -1.4 }); root.add(skyline);
  // market stalls (left edge), crane + Drop Zone, monument plaza
  const stalls = [5, -1, -7].map((z, i) => stall(z, i + 3)); stalls.forEach((s) => root.add(s));
  const c = crane(); root.add(c.g, dropZone());
  const plaza = monumentPlaza(); root.add(plaza.g);
  const inPlinth = (x, z) => Math.abs(x - PLINTH.x) < PLINTH.w / 2 && Math.abs(z - PLINTH.z) < PLINTH.d / 2;
  let mood = 'harbor_overcast';
  return {
    name: 'oakhaven_market_pier', root, marks, skyline,
    shadowBox: { l: -16, r: 16, t: 16, b: -16, center: [0, 0, -6] },
    colliders: [...stalls, c.base, plaza.plinth, ...bollards],
    groundY: (x, z) => (inPlinth(x, z) ? PLINTH.h + 0.02 : 0),
    update: (t) => { water.position.y = -1.4 + 0.04 * Math.sin(t * 0.9); },
    setMood(m) { mood = m; water.material.color.set(m === 'harbor_golden' ? '#3E5F7A' : '#3E6E86'); skyline.userData.setNight?.(false); },
  };
}
export default { id: 'oakhaven_market_pier', build, marks, defaultMood: 'harbor_overcast', weatherAllowed: ['none', 'rain', 'golden_dust_motes'] };
