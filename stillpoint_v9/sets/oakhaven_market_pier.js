// Oakhaven - Zone 1: Market Pier & Pier 9 Monument Plaza (STILLPOINT Hub 1). Flat y = 0 weathered plank deck on timber
// pilings over deep harbor teal water; striped market stalls (left edge) with cargo dressing; lattice red harbor crane whose
// cable hangs over the red-striped Drop Zone; Pier 9 Monument plaza (stone plinth + garlands); warm amber string lights.
// Background: Kenney harbor-town rows on the far quays, lighthouse, water tower + chimney, kit boats, rocky headlands.
// V3: CC0 Kenney .glb kits (/oakhaven_kits/* -> assets/v8_cache/oakhaven_kits) for the town, boats + cargo; bump-mapped
// animated water; stepped plinth; sun shafts. Missing kits fall back to nothing (the set still builds).
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { OAKHAVEN_MARKET_PIER_MARKS as marks } from './marks.js';
import { std, rbox, bx, cv, tex, rng } from '../src/sets.js';
import { createGodRay } from '../src/vfx.js';
import { loadStillpointGlbs, spGround } from '../src/glb.js';

// ---------------------------------------------------------------- kit loader (cached per file, shared geometry/textures)
const KIT = new GLTFLoader(), kitCache = new Map(), TOWN_TINT = new THREE.Color('#D98F6A');
async function kit(rel) {
  if (!kitCache.has(rel)) kitCache.set(rel, KIT.loadAsync(`/oakhaven_kits/${rel}`).then((g) => {
    g.scene.traverse((o) => { if (!o.isMesh) return; o.castShadow = o.receiveShadow = true; o.geometry.userData.shared = true;
      for (const m of [o.material].flat()) { m.userData.shared = true; if (m.map) { m.map.colorSpace = THREE.SRGBColorSpace; m.map.userData.shared = true; }
        if (rel.startsWith('city_')) m.color.multiply(TOWN_TINT); } });            // white concrete -> warm terracotta brick
    return g.scene;
  }).catch((e) => { console.warn('oakhaven kit missing:', rel, e.message); return null; }));
  const src = await kitCache.get(rel); return src ? src.clone(true) : null;
}
// place a kit model with its footprint centred on (x, z), base at y, scaled so its largest of (height | width) hits `size`
async function placeKit(parent, rel, x, y, z, size, ry = 0, by = 'h') {
  const m = await kit(rel); if (!m) return null;
  const b = new THREE.Box3().setFromObject(m), s = b.getSize(new THREE.Vector3());
  m.scale.setScalar(size / (by === 'h' ? s.y : Math.max(s.x, s.z)));
  const b2 = new THREE.Box3().setFromObject(m), c = b2.getCenter(new THREE.Vector3());
  const g = new THREE.Group(); m.position.set(-c.x, -b2.min.y, -c.z); g.add(m);
  g.position.set(x, y, z); g.rotation.y = ry; parent.add(g); g.userData.size = b2.getSize(new THREE.Vector3()); return g;
}

const DECK = { x0: -14, x1: 14, z0: -28, z1: 14 };
const PLINTH = { x: 0, z: -23, w: 3.2, d: 3.2, h: 1.2 };
const WATER_Y = -1.4;
const shade = (o) => { o.traverse((m) => { if (m.isMesh) { m.castShadow = true; m.receiveShadow = true; } }); return o; };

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
  shade(g); g.position.set(-11.6, 0, z); g.rotation.y = Math.PI / 2;
  return g;
}

// beam between two points (lattice members, boom chords)
function beam(a, b, t, mat) {
  const d = new THREE.Vector3().subVectors(b, a), m = bx(t, t, d.length(), mat);
  m.position.copy(a).addScaledVector(d, 0.5); m.lookAt(b); return m;
}

function crane() {                                       // lattice mast + angled boom; cable ends over the Drop Zone
  const g = new THREE.Group(), red = std({ color: '#C8221B', roughness: 0.5, metalness: 0.35 }), dark = std({ color: '#2A2F36', roughness: 0.5, metalness: 0.6 });
  const V = (x, y, z) => new THREE.Vector3(x, y, z);
  const base = rbox(2.4, 1.2, 2.4, dark, 0.08); base.position.y = 0.6; g.add(base);
  const c = [[-0.5, -0.5], [0.5, -0.5], [0.5, 0.5], [-0.5, 0.5]];
  for (const [x, z] of c) g.add(beam(V(x, 1.2, z), V(x, 12, z), 0.16, red));
  for (let y = 1.2; y < 12; y += 1.35) for (let i = 0; i < 4; i++) {              // X braces on all four faces
    const [x0, z0] = c[i], [x1, z1] = c[(i + 1) % 4];
    g.add(beam(V(x0, y, z0), V(x1, y + 1.35, z1), 0.07, red), beam(V(x1, y, z1), V(x0, y + 1.35, z0), 0.07, red));
  }
  const cab = rbox(1.8, 1.4, 1.8, std({ color: '#F2C230', roughness: 0.5 }), 0.1); cab.position.set(0, 12.7, 0); g.add(cab);
  const root = V(0, 13.5, 0.3), tip = V(-6, 15.4, 1.4);                         // tip sits over the Drop Zone (world 4, -2)
  for (const off of [-0.3, 0.3]) g.add(beam(root.clone().add(V(0, 0, off)), tip.clone().add(V(0, 0, off * 0.4)), 0.14, red));
  for (let k = 0; k < 6; k++) { const a = root.clone().lerp(tip, k / 6), b = root.clone().lerp(tip, (k + 1) / 6); g.add(beam(a.add(V(0, 0, -0.3)), b.add(V(0, 0, 0.3)), 0.06, red)); }
  g.add(beam(V(0, 13.5, 0), V(2.8, 13.2, -0.4), 0.18, red));
  const cw = bx(1.4, 1.2, 1.2, dark); cw.position.set(2.8, 12.7, -0.4); g.add(cw);
  g.add(beam(V(0, 14.6, 0), tip, 0.04, dark), beam(V(0, 14.6, 0), V(2.8, 13.3, -0.4), 0.04, dark));   // pendant stays
  const cable = new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.04, 1.1, 6), dark); cable.position.set(-6, 15.4 - 0.55, 1.4);   // V9: hook raised +2.5 (clear of f228 top edge) g.add(cable);
  const hook = rbox(0.55, 0.45, 0.55, std({ color: '#F2C230', roughness: 0.5 }), 0.08); hook.position.set(-6, 14.1, 1.4); g.add(hook);
  shade(g); g.position.set(10, 0, -3.4);
  return { g, base };
}

function monumentPlaza() {                                 // stepped, beveled weathered plinth + layered flower clusters
  const g = new THREE.Group(), stone = std({ color: '#8A847C', roughness: 0.92 }), darkStone = std({ color: '#6E6962', roughness: 0.95 });
  const pad = bx(12, 0.06, 10, std({ color: '#ACA498', roughness: 0.92 })); pad.position.set(0, 0.03, -21.5); g.add(pad);
  const step = rbox(PLINTH.w + 1.1, 0.36, PLINTH.d + 1.1, darkStone, 0.06); step.position.set(PLINTH.x, 0.18, PLINTH.z); g.add(step);
  const plinth = rbox(PLINTH.w, PLINTH.h - 0.18, PLINTH.d, stone, 0.07); plinth.position.set(PLINTH.x, 0.36 + (PLINTH.h - 0.18) / 2 - 0.09, PLINTH.z); g.add(plinth);
  const capSlab = rbox(PLINTH.w + 0.25, 0.14, PLINTH.d + 0.25, darkStone, 0.04); capSlab.position.set(PLINTH.x, PLINTH.h - 0.07, PLINTH.z); g.add(capSlab);
  const plaque = bx(1.8, 0.5, 0.05, std({ color: '#C9A24A', roughness: 0.32, metalness: 0.82 })); plaque.position.set(0, 0.7, PLINTH.z + PLINTH.d / 2 + 0.03); g.add(plaque);
  const leafMat = std({ color: '#3B6E42', roughness: 0.8 }), flowers = ['#FF5C8A', '#FFD447', '#FFF5E1', '#FF8A3D', '#E84A5F'], r = rng(17);
  for (let i = 0; i < 30; i++) {
    const a = (i / 30) * Math.PI * 2, rad = 2.75 + (r() - 0.5) * 0.25, fx = PLINTH.x + Math.sin(a) * rad, fz = PLINTH.z + Math.cos(a) * rad;
    const leaf = new THREE.Mesh(new THREE.DodecahedronGeometry(0.28, 0), leafMat); leaf.scale.y = 0.5; leaf.position.set(fx, 0.14, fz); g.add(leaf);
    for (let k = 0; k < 3; k++) { const f = new THREE.Mesh(new THREE.DodecahedronGeometry(0.13, 0), std({ color: flowers[(i + k) % flowers.length], roughness: 0.55 }));
      f.position.set(fx + (r() - 0.5) * 0.3, 0.26 + r() * 0.16, fz + (r() - 0.5) * 0.3); g.add(f); }
  }
  const wreath = spGround('memorial_wreath', 1.65);                 // leaning against the front face of the plinth, below the plaque
  if (wreath) { wreath.position.set(0.95, 0.36, PLINTH.z + PLINTH.d / 2 + 0.3); wreath.rotation.x = -0.22; wreath.scale.setScalar(0.62); g.add(wreath); }
  for (const x of [-4.5, 4.5]) {
    const lampGlb = spGround('harbor_streetlamp', 4.7);             // brass harbour lamp, LanternGlass glows #FFB54D @ 2.2
    const pool = new THREE.PointLight(0xffa64a, 9, 9, 1.8); pool.position.set(x, 4.2, -18.6); g.add(pool);   // V9 warm light pool under the hero lamps
    if (lampGlb) { lampGlb.position.set(x, 0, -19); g.add(lampGlb); continue; }
    const post = new THREE.Mesh(new THREE.CylinderGeometry(0.1, 0.14, 4.4, 10), std({ color: '#2A2F36', metalness: 0.6, roughness: 0.4 }));
    post.position.set(x, 2.2, -19); g.add(post);
    const lamp = new THREE.Mesh(new THREE.SphereGeometry(0.3, 16, 12), new THREE.MeshStandardMaterial({ color: '#FFE3A3', emissive: '#FFB54D', emissiveIntensity: 1.6 }));
    lamp.position.set(x, 4.5, -19); g.add(lamp);
  }
  shade(g); pad.castShadow = false;
  return { g, plinth: step };
}

// ---------------------------------------------------------------- dock dressing (all collide; kept off the walking lanes)
const wood = std({ color: '#6B4A2E', roughness: 0.9 }), ropeMat = std({ color: '#C9A877', roughness: 0.95 });
function bollard(x, z) { const gl = spGround('mooring_bollard', 1.1); if (gl) { gl.position.set(x, 0, z); return gl; }
  const b = new THREE.Mesh(new THREE.CylinderGeometry(0.3, 0.36, 1.0, 14), wood); b.position.set(x, 0.5, z);
  const capT = new THREE.Mesh(new THREE.CylinderGeometry(0.38, 0.32, 0.16, 14), wood); capT.position.y = 0.55; b.add(capT); return shade(b); }
function rope(pts, r = 0.05) { return shade(new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 24, r, 6), ropeMat)); }
function sag(a, b, s, n = 8) { const out = []; for (let i = 0; i <= n; i++) { const t = i / n; out.push(a.clone().lerp(b, t).add(new THREE.Vector3(0, -s * Math.sin(Math.PI * t), 0))); } return out; }
async function crateStack(x, z, seed) {                 // Kenney pirate crates (+ a procedural rope coil)
  const g = new THREE.Group(), r = rng(seed);
  await Promise.all([[0, 0, 0, 'crate.glb'], [1.2, 0, 0.1, 'crate-bottles.glb'], [0.55, 1.1, 0.05, 'crate.glb']].map(([dx, y, dz, f]) =>
    placeKit(g, `pirate_kit/${f}`, dx, y, dz, 1.1, (r() - 0.5) * 0.4)));
  const coil = new THREE.Mesh(new THREE.TorusGeometry(0.42, 0.13, 8, 20), ropeMat); coil.rotation.x = Math.PI / 2; coil.position.set(-0.9, 0.13, 0.3); g.add(coil);
  g.position.set(x, 0, z); return shade(g);
}
async function barrels(x, z) {
  const g = new THREE.Group();
  await Promise.all([[0, 0, 0.2], [0.9, 0.2, 1.1], [0.4, -0.8, 2.3]].map(([dx, dz, ry]) => placeKit(g, 'pirate_kit/barrel.glb', dx, 0, dz, 1.15, ry)));
  g.position.set(x, 0, z); return shade(g);
}

function stringLights(root) {                            // warm amber lantern strands high above the walking lanes
  const pole = std({ color: '#3B2A1A', roughness: 0.8 }), wire = std({ color: '#1E1E1E', roughness: 0.6 });
  const V = (x, y, z) => new THREE.Vector3(x, y, z), bulbs = [];
  const poles = [[-10.3, 8], [-10.3, 2], [-10.3, -10], [13.2, 8], [13.2, 2], [13.2, -10]];
  for (const [x, z] of poles) { const p = new THREE.Mesh(new THREE.CylinderGeometry(0.08, 0.1, 9.1, 8), pole); p.position.set(x, 4.55, z); root.add(shade(p)); }
  const strands = [[V(-10.3, 9.0, 8), V(13.2, 9.0, 8), 0.6], [V(-10.3, 9.0, 2), V(13.2, 9.0, 2), 0.6], [V(-10.3, 9.0, -10), V(13.2, 9.0, -10), 0.6],
    [V(-10.3, 9.0, -10), V(-4.5, 4.7, -19), 0.4], [V(13.2, 9.0, -10), V(4.5, 4.7, -19), 0.4], [V(-10.3, 9.0, 8), V(-10.3, 9.0, -10), 0.5]];
  for (const [a, b, s] of strands) {
    const pts = sag(a, b, s, 16); root.add(new THREE.Mesh(new THREE.TubeGeometry(new THREE.CatmullRomCurve3(pts), 48, 0.025, 4), wire));
    const n = Math.round(a.distanceTo(b) / 1.3); for (let i = 1; i < n; i++) bulbs.push(new THREE.CatmullRomCurve3(pts).getPoint(i / n).add(V(0, -0.14, 0)));
  }
  const im = new THREE.InstancedMesh(new THREE.SphereGeometry(0.13, 10, 8), new THREE.MeshStandardMaterial({ color: '#FFD08A', emissive: '#FFAA33', emissiveIntensity: 3.2 }), bulbs.length);
  const o = new THREE.Object3D(); bulbs.forEach((p, i) => { o.position.copy(p); o.updateMatrix(); im.setMatrixAt(i, o.matrix); }); root.add(im);
}

// ---------------------------------------------------------------- coastal background (Kenney town rows, lighthouse, rocky headlands)
function lighthouse() {
  const g = new THREE.Group(), stripes = tex(cv(64, 256, (c, w, h) => { for (let y = 0; y < h; y += 64) { c.fillStyle = '#F2EDE4'; c.fillRect(0, y, w, 32); c.fillStyle = '#B9312A'; c.fillRect(0, y + 32, w, 32); } }));
  const tower = new THREE.Mesh(new THREE.CylinderGeometry(2.2, 3.4, 30, 20), std({ map: stripes, roughness: 0.7 })); tower.position.y = 15; g.add(tower);
  const lamp = new THREE.Mesh(new THREE.CylinderGeometry(2.0, 2.0, 2.6, 16), new THREE.MeshStandardMaterial({ color: '#FFE3A3', emissive: '#FFB54D', emissiveIntensity: 2.4 })); lamp.position.y = 31.3; g.add(lamp);
  const capL = new THREE.Mesh(new THREE.ConeGeometry(2.6, 2.6, 16), std({ color: '#2E3440' })); capL.position.y = 33.9; g.add(capL);
  return g;
}
function rockyHeadland(seed, sx, sy, sz) {                 // faceted rock mass: displaced icosphere, flat shaded
  const geo = new THREE.IcosahedronGeometry(1, 3), p = geo.attributes.position, r = rng(seed);
  const n = new Map();
  for (let i = 0; i < p.count; i++) {
    const k = `${p.getX(i).toFixed(3)},${p.getY(i).toFixed(3)},${p.getZ(i).toFixed(3)}`; if (!n.has(k)) n.set(k, 0.82 + r() * 0.36);
    const f = n.get(k); p.setXYZ(i, p.getX(i) * f, Math.max(p.getY(i) * f, -0.05), p.getZ(i) * f);
  }
  geo.computeVertexNormals();
  const m = new THREE.Mesh(geo, std({ color: '#6E6A66', roughness: 1, flatShading: true })); m.scale.set(sx, sy, sz); return m;
}
// brick industrial harbor sheds only (the white commercial blocks wash out to grey in the golden haze)
const TOWN = 'abcdefghijklmnopqrst'.split('').map((c) => `city_industrial/building-${c}.glb`);

async function background(root) {
  const r = rng(29), jobs = [];
  const QUAY_TOP = WATER_Y + 2.1;
  for (const row of [{ z: -120, face: 0 }, { z: 70, face: Math.PI }]) {
    const quay = bx(340, 3, 14, std({ color: '#8F918E', roughness: 0.95 })); quay.position.set(0, WATER_Y + 0.6, row.z); root.add(quay);
    for (let x = -150; x < 150; x += 14 + r() * 6) jobs.push(placeKit(root, TOWN[Math.floor(r() * TOWN.length)], x, QUAY_TOP, row.z + (row.face ? 2 : -2), 9 + r() * 10, row.face + (r() - 0.5) * 0.2));
  }
  for (const sx of [-1, 1]) {
    const quay = bx(14, 3, 200, std({ color: '#8F918E', roughness: 0.95 })); quay.position.set(sx * 112, WATER_Y + 0.6, -20); root.add(quay);
    for (let z = -100; z < 60; z += 15 + r() * 6) jobs.push(placeKit(root, TOWN[Math.floor(r() * TOWN.length)], sx * 113, QUAY_TOP, z, 9 + r() * 9, -sx * Math.PI / 2));
  }
  jobs.push(placeKit(root, 'city_industrial/water-tower.glb', -30, QUAY_TOP, -128, 24), placeKit(root, 'city_industrial/chimney-large.glb', 34, QUAY_TOP, -130, 30));
  const placed = (await Promise.all(jobs)).filter(Boolean);
  // Warm glowing amber windows attached flush to each harbor building facade (0 floating windows)
  // V9: small recessed amber panes in dark frames, varied brightness (no flat yellow stickers)
  const winMats = [0.5, 0.9, 1.4].map((k) => new THREE.MeshStandardMaterial({ color: '#3A2412', emissive: '#FF9A3C', emissiveIntensity: k, roughness: 0.5 }));
  const frameMat = new THREE.MeshStandardMaterial({ color: '#1C1612', roughness: 0.9 });
  const winGeo = new THREE.PlaneGeometry(0.7, 0.95), frameGeo = new THREE.PlaneGeometry(0.92, 1.18);
  for (const b of placed) {
    const sz = b.userData.size; if (!sz || sz.y > 21 || sz.x < 3) continue; // skip water-tower & chimney
    const rows = sz.y > 12 ? 2 : 1, cols = sz.x > 8 ? 3 : 2;
    for (let ri = 0; ri < rows; ri++) for (let ci = 0; ci < cols; ci++) {
      if (r() < 0.45) continue;
      const wx = (ci - (cols - 1) / 2) * sz.x * 0.26, wy = sz.y * (rows === 2 ? (ri === 0 ? 0.34 : 0.64) : 0.45);
      const fr = new THREE.Mesh(frameGeo, frameMat); fr.position.set(wx, wy, sz.z * 0.5 + 0.06); b.add(fr);
      const w = new THREE.Mesh(winGeo, winMats[Math.floor(r() * 3)]); w.position.set(wx, wy, sz.z * 0.5 + 0.07); b.add(w);
    }
  }
  const lh = lighthouse(); lh.position.set(-62, WATER_Y, -138); root.add(lh);
  for (const [x, z, sx, sy, sz, sd] of [[-170, -235, 110, 40, 60, 3], [40, -265, 150, 52, 70, 5], [215, -205, 90, 32, 60, 7], [-235, 125, 110, 34, 70, 9], [150, 205, 140, 40, 70, 11]]) {
    const h = rockyHeadland(sd, sx, sy, sz); h.position.set(x, WATER_Y, z); root.add(h);
  }
}

function waterBump() {                                   // soft elongated ripple blobs (grey = flat), tiled + scrolled in update()
  return tex(cv(256, 256, (g, w, h) => {
    g.fillStyle = '#808080'; g.fillRect(0, 0, w, h); const r = rng(91);
    for (let i = 0; i < 180; i++) {
      const x = r() * w, y = r() * h, rx = 14 + r() * 34, ry = 3 + r() * 6, gr = g.createRadialGradient(0, 0, 1, 0, 0, rx);
      gr.addColorStop(0, r() > 0.5 ? 'rgba(255,255,255,0.22)' : 'rgba(0,0,0,0.22)'); gr.addColorStop(1, 'rgba(128,128,128,0)');
      g.save(); g.translate(x, y); g.scale(1, ry / rx); g.beginPath(); g.arc(0, 0, rx, 0, Math.PI * 2); g.fillStyle = gr; g.fill(); g.restore();
    }
  }), [28, 28], false);
}

export async function build() {
  const root = new THREE.Group(); root.name = 'set_oakhaven_market_pier';
  const W = DECK.x1 - DECK.x0, D = DECK.z1 - DECK.z0;
  await loadStillpointGlbs();                                       // cached: custom Pier 9 kit (null entries -> procedural)
  const pMap = planks();
  const pRough = tex(cv(512, 512, (g, w, h) => {
    const r = rng(19); g.fillStyle = '#E6E6E6'; g.fillRect(0, 0, w, h);
    for (let y = 0; y < h; y += 32) { g.fillStyle = '#FFFFFF'; g.fillRect(0, y + 30, w, 2); }
    for (let i = 0; i < 18; i++) {
      const px = r() * w, py = r() * h, rx = 35 + r() * 75, ry = 18 + r() * 38;
      const gr = g.createRadialGradient(0, 0, 2, 0, 0, rx);
      gr.addColorStop(0, 'rgba(72,72,72,0.85)'); gr.addColorStop(1, 'rgba(230,230,230,0)');
      g.save(); g.translate(px, py); g.scale(1, ry / rx); g.beginPath(); g.arc(0, 0, rx, 0, Math.PI * 2); g.fillStyle = gr; g.fill(); g.restore();
    }
  }), [7, 10], false);
  const deck = new THREE.Mesh(new THREE.BoxGeometry(W, 0.4, D), std({ map: pMap, bumpMap: pMap, bumpScale: 0.08, roughnessMap: pRough, roughness: 0.92 }));
  deck.position.set((DECK.x0 + DECK.x1) / 2, -0.2, (DECK.z0 + DECK.z1) / 2); deck.receiveShadow = true; root.add(deck);
  // timber pilings + edge beams + foam collars at the waterline
  const timber = std({ color: '#5E4630', roughness: 0.9 });
  const pil = new THREE.InstancedMesh(new THREE.CylinderGeometry(0.32, 0.36, 4, 10), timber, 64), foam = new THREE.InstancedMesh(new THREE.RingGeometry(0.38, 0.7, 20),
    new THREE.MeshBasicMaterial({ color: '#E8F2F2', transparent: true, opacity: 0.55, depthWrite: false }), 64);
  let n = 0; const o = new THREE.Object3D();
  for (let z = DECK.z0 + 1; z <= DECK.z1 - 1 && n < 64; z += 3.5) for (const x of [DECK.x0 + 0.4, DECK.x1 - 0.4]) {
    o.position.set(x, -1.6, z); o.rotation.set(0, 0, 0); o.updateMatrix(); pil.setMatrixAt(n, o.matrix);
    o.position.set(x, WATER_Y + 0.03, z); o.rotation.set(-Math.PI / 2, 0, 0); o.updateMatrix(); foam.setMatrixAt(n++, o.matrix);
  }
  pil.count = foam.count = n; pil.castShadow = true; root.add(pil, foam);
  for (const x of [DECK.x0 + 0.15, DECK.x1 - 0.15]) { const b = bx(0.3, 0.5, D, timber); b.position.set(x, 0.05, (DECK.z0 + DECK.z1) / 2); root.add(b); }
  // deep harbor teal water: clearcoat sheen + two scrolling ripple bump layers (sun glints, Fresnel-ish env reflection)
  const wBump = waterBump();
  const water = new THREE.Mesh(new THREE.PlaneGeometry(700, 700), new THREE.MeshPhysicalMaterial({ color: '#143B52', roughness: 0.10, metalness: 0.28,
    clearcoat: 0.95, clearcoatRoughness: 0.08, bumpMap: wBump, bumpScale: 0.34, envMapIntensity: 1.85 }));
  water.rotation.x = -Math.PI / 2; water.position.y = WATER_Y; water.receiveShadow = true; root.add(water);
  await background(root);
  // moored kit boats along both pier edges (bob gently)
  const boats = (await Promise.all([[18.4, 6, 'boat-row-large.glb', 6.2, 0.1], [19.5, -11, 'ship-small.glb', 11, Math.PI], [18.2, -23, 'boat-row-small.glb', 5, -0.15],
    [-18.6, -16, 'boat-row-large.glb', 6.2, Math.PI + 0.12], [-18.4, 10, 'boat-row-small.glb', 5, Math.PI - 0.1]]
    .map(([x, z, f, len, ry]) => placeKit(root, `pirate_kit/${f}`, x, WATER_Y - 0.25, z, len, ry, 'w')))).filter(Boolean);
  boats.forEach((b, i) => { b.userData.ph = i * 1.7; b.userData.y0 = b.position.y; });
  // bollards with draped mooring ropes (right edge + plaza corners), ropes run out to the boats
  const bz = [8, 0, -8, -16, -24], bol = bz.map((z) => bollard(DECK.x1 - 0.9, z)); bol.forEach((b) => root.add(b));
  for (let i = 0; i < bz.length - 1; i++) root.add(rope(sag(new THREE.Vector3(DECK.x1 - 0.9, 0.85, bz[i]), new THREE.Vector3(DECK.x1 - 0.9, 0.85, bz[i + 1]), 0.35)));
  root.add(rope([new THREE.Vector3(DECK.x1 - 0.9, 0.9, 8), new THREE.Vector3(16, -0.2, 7.2), new THREE.Vector3(17.6, -0.3, 6.4)]));
  root.add(rope([new THREE.Vector3(DECK.x1 - 0.9, 0.9, -8), new THREE.Vector3(16, -0.2, -8.6), new THREE.Vector3(18, -0.3, -9)]));
  const extraBol = [bollard(-6.5, -26.8), bollard(6.5, -26.8)]; extraBol.forEach((b) => root.add(b));
  // cargo dressing: between/behind stalls (x < -9.5) and by the crane (x > 8.5)
  const cargo = await Promise.all([crateStack(-12.9, 1.6, 41), crateStack(-12.9, -4.4, 43), barrels(-12.8, -11), barrels(-12.6, 9.2), crateStack(11.6, 3.2, 47), barrels(12.0, -9.4)]);
  cargo.forEach((c) => root.add(c));
  // market stalls (left edge), crane + Drop Zone, monument plaza, lantern strands
  const stalls = [5, -1, -7].map((z, i) => stall(z, i + 3)); stalls.forEach((s) => root.add(s));
  const c = crane(); root.add(c.g, dropZone());
  const plaza = monumentPlaza(); root.add(plaza.g);
  for (const [x, z] of [[DECK.x0 + 0.5, DECK.z1 - 0.5], [DECK.x1 - 0.5, DECK.z1 - 0.5], [DECK.x0 + 0.5, DECK.z0 + 0.5], [DECK.x1 - 0.5, DECK.z0 + 0.5]]) {
    const p = spGround('dock_pilings', 2.8); if (p) { p.position.set(x, -0.3, z); root.add(p); }   // lashed piling clusters at the pier corners
  }
  stringLights(root);
  // golden sun shafts slanting across the market pier and the monument plaza (golden mood only)
  const rays = [createGodRay([-26, 30, -40], [-6, 0, -6], 1.4, 4.6, '#FFD9A0', 0.26), createGodRay([-22, 30, -52], [-2, 0, -22], 1.4, 5.0, '#FFCF8A', 0.24), createGodRay([-30, 26, -24], [2, 0, 2], 1.1, 3.8, '#FFE2B3', 0.16)];
  rays.forEach((r) => root.add(r));
  const inPlinth = (x, z) => Math.abs(x - PLINTH.x) < PLINTH.w / 2 && Math.abs(z - PLINTH.z) < PLINTH.d / 2;
  return {
    name: 'oakhaven_market_pier', root, marks,
    shadowBox: { l: -16, r: 16, t: 16, b: -16, center: [0, 0, -6] },
    colliders: [...stalls, c.base, plaza.plinth, ...bol, ...extraBol, ...cargo],
    groundY: (x, z) => (inPlinth(x, z) ? PLINTH.h + 0.02 : 0),
    update: (t) => {
      water.position.y = WATER_Y + 0.04 * Math.sin(t * 0.9);
      wBump.offset.set(t * 0.035, t * 0.022);
      for (const b of boats) { b.position.y = b.userData.y0 + 0.12 * Math.sin(t * 1.1 + b.userData.ph); b.rotation.z = 0.025 * Math.sin(t * 0.8 + b.userData.ph * 2); }
    },
    setMood(m) { water.material.color.set(m === 'harbor_golden' ? '#143B52' : '#25607A'); rays.forEach((r) => { r.visible = m === 'harbor_golden'; }); },
  };
}
export default { id: 'oakhaven_market_pier', build, marks, defaultMood: 'harbor_golden', weatherAllowed: ['none', 'rain', 'golden_dust_motes'] };
