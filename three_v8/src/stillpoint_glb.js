// STILLPOINT Ep01 custom PBR .glb kit (three_v8/assets_glb/stillpoint/*.glb, served at /assets_glb/stillpoint/).
// Loaded ONCE per page; every geometry/material/texture is flagged userData.shared so rig/prop/set disposal never frees
// them (gpu_memory_leak stays false). A missing/broken file resolves to null -> callers keep their procedural geometry.
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';

export const SP_GLB = ['pier9_monument', 'kova_hair', 'kova_jacket', 'rory_beanie', 'rory_hoodie', 'maren_hair', 'maren_jacket',
  'maren_slate_knuckles', 'cargo_crate_400lb', 'mooring_bollard', 'dock_pilings', 'harbor_streetlamp', 'memorial_wreath'];
// matte floor (zero white specular glare) on hair / fabric / stone / wood; metals keep their authored PBR
const METAL = /Brass|Iron|Metal|Zipper|Aglet|Glass/i;
const cache = {};
let loading = null;

export function loadStillpointGlbs() {
  if (loading) return loading;
  const loader = new GLTFLoader();
  loading = Promise.all(SP_GLB.map((name) => loader.loadAsync(`/assets_glb/stillpoint/${name}.glb`).then((g) => {
    g.scene.traverse((o) => {
      if (!o.isMesh) return;
      o.castShadow = o.receiveShadow = true; o.geometry.userData.shared = true;
      for (const m of [o.material].flat()) {
        m.userData.shared = true;
        m.normalMap = null;   // zero-area UV tris + no TANGENT -> perturbNormal2Arb Inf/NaN = white streaks + black frames
        for (const k of ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'emissiveMap', 'aoMap', 'bumpMap', 'alphaMap']) if (m[k]) m[k].userData.shared = true;
        if (!METAL.test(m.name)) { m.roughness = 0.88; m.metalness = 0; m.roughnessMap = m.metalnessMap = null; m.clearcoat = 0; }   // baked low-roughness texels caused white glints
        if (m.name === 'LanternGlass') { m.emissive = new THREE.Color('#FFB54D'); m.emissiveIntensity = 2.2; }
      }
    });
    cache[name] = g.scene;
  }).catch((e) => { console.warn('stillpoint glb missing -> procedural fallback:', name, e.message); cache[name] = null; })));
  return loading;
}

// shared-geometry clone (no GPU allocation) or null when the asset is missing / not loaded yet
export function spGlb(name) { return cache[name] ? cache[name].clone(true) : null; }

// deck props: footprint centred on the origin, base at y = 0, uniform scale so the Y height hits `h` studs
export function spGround(name, h) {
  const m = spGlb(name); if (!m) return null;
  const s = new THREE.Box3().setFromObject(m).getSize(new THREE.Vector3()); m.scale.setScalar(h / s.y);
  const b = new THREE.Box3().setFromObject(m), c = b.getCenter(new THREE.Vector3());
  m.position.set(-c.x, -b.min.y, -c.z);
  const g = new THREE.Group(); g.add(m); return g;
}
