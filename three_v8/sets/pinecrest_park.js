// Pinecrest Park & Clearing: bonfire (real flickering shadow-casting PointLight via the magical_night mood), organic
// dusted pines, a deep INSTANCED pine treeline, walking path, park benches, distant twilight mountain silhouettes.
import * as THREE from 'three';
import { PINECREST_PARK_MARKS as marks } from './marks.js';
import { buildBonfire, pineTierGeos, std, rbox, bx, rng } from '../src/sets.js';
import { mergeGeometries } from 'three/examples/jsm/utils/BufferGeometryUtils.js';


function treeline(n = 160) {
  const tiers = pineTierGeos().map((t) => { const g = t.geo.clone(); g.translate(0, t.y, 0); return g; });
  const trunk = new THREE.CylinderGeometry(0.24, 0.34, 1.8, 8); trunk.translate(0, 0.9, 0);
  const tc = new Float32Array(trunk.attributes.position.count * 3).fill(0.25); trunk.setAttribute('color', new THREE.BufferAttribute(tc, 3));
  trunk.deleteAttribute('uv'); tiers.forEach((g) => g.deleteAttribute('uv'));
  const geo = mergeGeometries([trunk, ...tiers]);
  const mesh = new THREE.InstancedMesh(geo, std({ vertexColors: true, roughness: 0.88 }), n);
  const r = rng(41), o = new THREE.Object3D();
  for (let i = 0; i < n; i++) {
    const a = (i / n) * Math.PI * 2 + r() * 0.05, rad = 22 + r() * 26;
    if (Math.cos(a) > 0.86 && rad < 34) { o.scale.setScalar(0); }             // keep the walking path (toward +z) open
    else o.scale.setScalar(1.3 + r() * 1.3);
    o.position.set(Math.sin(a) * rad, 0, Math.cos(a) * rad - 2); o.rotation.y = r() * 6; o.updateMatrix(); mesh.setMatrixAt(i, o.matrix);
  }
  mesh.castShadow = false; mesh.receiveShadow = true; mesh.name = 'treeline';
  return mesh;
}

function mountains() {
  // far silhouettes: jagged ring, cool violet-blue with a faint dusk rim near the peaks (unlit, fog-like)
  const r = rng(9), pts = [], N = 90;
  for (let i = 0; i <= N; i++) { const h = 16 + 22 * Math.abs(Math.sin(i * 0.37)) + r() * 10; pts.push(h); }
  const geo = new THREE.CylinderGeometry(170, 170, 1, N, 1, true), p = geo.attributes.position, col = new Float32Array(p.count * 3);
  for (let i = 0; i < p.count; i++) {
    const top = p.getY(i) > 0, k = Math.round(((Math.atan2(p.getZ(i), p.getX(i)) + Math.PI) / (Math.PI * 2)) * N);
    p.setY(i, top ? pts[k % N] : -2);
    const c = top ? [0.22, 0.18, 0.32] : [0.10, 0.11, 0.22]; col.set(c, i * 3);
  }
  geo.setAttribute('color', new THREE.BufferAttribute(col, 3));
  const m = new THREE.Mesh(geo, new THREE.MeshBasicMaterial({ vertexColors: true, side: THREE.BackSide, fog: false }));
  m.renderOrder = -0.5; m.name = 'mountains';
  return m;
}

export async function build() {
  const b = buildBonfire();
  const root = b.root; root.name = 'set_pinecrest_park';
  root.add(treeline(), mountains());
  // trodden walking path toward the camera side
  const path = new THREE.Mesh(new THREE.PlaneGeometry(3.2, 26, 1, 20), std({ color: '#B9C3D6', roughness: 0.95 }));
  const pp = path.geometry.attributes.position;
  for (let i = 0; i < pp.count; i++) pp.setX(i, pp.getX(i) + 1.2 * Math.sin(pp.getY(i) * 0.18));
  path.rotation.x = -Math.PI / 2; path.position.set(0.6, 0.2, 12); path.receiveShadow = true; root.add(path);
  // two park benches (wood slats on iron legs)
  const wood = std({ color: '#7B4F2C', roughness: 0.7 }), iron = std({ color: '#22252B', roughness: 0.4, metalness: 0.6 });
  const benches = [];
  for (const [x, z, ry] of [[-9.0, 3.6, 0.6], [9.2, 3.6, -0.6]]) {
    const g = new THREE.Group();
    for (let k = 0; k < 3; k++) { const s = rbox(3.4, 0.14, 0.4, wood, 0.04); s.position.set(0, 2.2, -0.45 + k * 0.45); g.add(s); }
    const backRest = rbox(3.4, 0.9, 0.14, wood, 0.04); backRest.position.set(0, 2.9, -0.75); g.add(backRest);
    for (const lx of [-1.5, 1.5]) { const l = bx(0.14, 2.2, 1.2, iron); l.position.set(lx, 1.1, -0.2); g.add(l); }
    g.traverse((o) => { if (o.isMesh) { o.castShadow = true; o.receiveShadow = true; } });
    g.position.set(x, 0, z); g.rotation.y = ry; root.add(g); benches.push(g);
  }
  return { ...b, name: 'pinecrest_park', root, marks, colliders: [...b.colliders, ...benches], groundY: () => 0.2 };
}
export default { id: 'pinecrest_park', build, marks, defaultMood: 'magical_night', weatherAllowed: ['snow', 'none'] };
