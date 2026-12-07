// Instanced multi-storey background skyline (ONE InstancedMesh, one lit-window texture): wide pans never see a void.
import * as THREE from 'three';
import { rng, cv, tex } from '../src/sets.js';

let WIN = null;
function windowTex() {
  if (WIN) return WIN;
  WIN = tex(cv(128, 256, (g, w, h) => { g.fillStyle = '#fff'; g.fillRect(0, 0, w, h);
    const r = rng(4);
    for (let y = 10; y < h - 8; y += 18) for (let x = 10; x < w - 10; x += 22) {
      const lit = r(); g.fillStyle = lit > 0.82 ? '#FFE3A3' : lit > 0.4 ? '#5E86B8' : '#3D5675'; g.fillRect(x, y, 14, 10); } }), [1, 1]);
  WIN.userData.shared = true;
  return WIN;
}
// ring: { cx, cz, rMin, rMax, a0, a1 (radians, 0 = -z), n, hMin, hMax, y0 (ground), seed, skip(x,z) }
export function buildSkyline({ cx = 0, cz = 0, rMin = 55, rMax = 95, a0 = -Math.PI, a1 = Math.PI, n = 120, hMin = 14, hMax = 48, y0 = 0, seed = 7,
  palette = ['#C9D6E8', '#E8D5C0', '#B7C4D9', '#D9C4B0', '#A8B8CF', '#EFE6D8'] } = {}) {
  const r = rng(seed), geo = new THREE.BoxGeometry(1, 1, 1);
  geo.translate(0, 0.5, 0);
  const mat = new THREE.MeshStandardMaterial({ map: windowTex(), roughness: 0.6, metalness: 0.1, emissive: '#FFD9A0', emissiveIntensity: 0.0 });
  const m = new THREE.InstancedMesh(geo, mat, n), o = new THREE.Object3D(), col = new THREE.Color();
  for (let i = 0; i < n; i++) {
    const a = a0 + (a1 - a0) * ((i + r() * 0.8) / n), rad = rMin + r() * (rMax - rMin), h = hMin + Math.pow(r(), 1.6) * (hMax - hMin);
    const w = 7 + r() * 9, d = 7 + r() * 9;
    o.position.set(cx + Math.sin(a) * rad, y0, cz - Math.cos(a) * rad); o.rotation.y = -a + (r() - 0.5) * 0.3; o.scale.set(w, h, d); o.updateMatrix();
    m.setMatrixAt(i, o.matrix); m.setColorAt(i, col.set(palette[i % palette.length]).multiplyScalar(0.85 + r() * 0.2));
  }
  m.instanceColor.needsUpdate = true;
  m.receiveShadow = false; m.castShadow = false; m.name = 'skyline';
  m.userData.setNight = (night) => { mat.emissiveIntensity = night ? 0.9 : 0; mat.emissiveMap = night ? mat.map : null; mat.needsUpdate = true; };
  return m;
}
