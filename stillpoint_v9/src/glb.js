// STILLPOINT V9 sanitized PBR .glb kit (stillpoint_v9/assets_glb/*.glb, served at /assets_glb/).
// Loaded ONCE per page; geo/mat/tex flagged userData.shared so disposal never frees them (gpu_memory_leak stays false).
// Sanitizer guarantees perturbNormal2Arb() can never emit NaN/+Inf (the white-streak / black-block source):
//  - broken vertex normals (len < 1e-4 or NaN) -> recomputed;  - normalMap stripped when the mesh has no TANGENT.
import * as THREE from 'three';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';

export const SP_GLB = ['pier9_monument', 'kova_hair', 'kova_jacket', 'rory_beanie', 'rory_hoodie', 'maren_hair', 'maren_jacket',
  'maren_slate_knuckles', 'cargo_crate_400lb', 'mooring_bollard', 'dock_pilings', 'harbor_streetlamp', 'memorial_wreath'];
// GLOBAL NaN/Inf firewall on every three.js material output. D3D (ANGLE) optimises isnan() and min/max(NaN) away, so the
// test is on the IEEE bit pattern (exponent all-ones = NaN or Inf). Non-finite -> 0, finite clamped to 64 so the MSAA
// resolve / SMAA / bloom can never smear a bad sample into a white streak or a black block.
export const FINITE_GLSL = `
bool spBad(float v) { return (floatBitsToUint(v) & 0x7f800000u) == 0x7f800000u; }
vec3 spFinite(vec3 c) { return vec3(spBad(c.r) ? 0.0 : min(c.r, 64.0), spBad(c.g) ? 0.0 : min(c.g, 64.0), spBad(c.b) ? 0.0 : min(c.b, 64.0)); }`;
if (!THREE.ShaderChunk.opaque_fragment.includes('spFinite')) {
  THREE.ShaderChunk.common += FINITE_GLSL;
  THREE.ShaderChunk.opaque_fragment = THREE.ShaderChunk.opaque_fragment.replace('gl_FragColor = vec4( outgoingLight', 'gl_FragColor = vec4( spFinite( outgoingLight )');
  if (!THREE.ShaderChunk.opaque_fragment.includes('spFinite')) throw new Error('opaque_fragment patch failed (three.js chunk changed)');
}
const METAL = /Brass|Iron|Metal|Zipper|Aglet/i;
const TEX = ['map', 'normalMap', 'roughnessMap', 'metalnessMap', 'emissiveMap', 'aoMap', 'bumpMap', 'alphaMap', 'clearcoatNormalMap'];
const cache = {};
export const glbStats = { meshes: 0, normalsRebuilt: 0, normalMapsStripped: 0 };
let loading = null;

export function sanitizeGeometry(geo) {
  const n = geo.attributes.normal;
  let bad = !n;
  if (n) for (let i = 0; i < n.count && !bad; i++) {
    const x = n.getX(i), y = n.getY(i), z = n.getZ(i), l = Math.hypot(x, y, z);
    if (!(l >= 1e-4)) bad = true;                                   // catches NaN too
  }
  if (bad) { geo.deleteAttribute('normal'); geo.computeVertexNormals(); glbStats.normalsRebuilt++; }
  // vertices touching only zero-area tris still get a 0-length normal -> normalize() = NaN in the shader: patch to +Y
  const m = geo.attributes.normal;
  for (let i = 0; i < m.count; i++) {
    const l = Math.hypot(m.getX(i), m.getY(i), m.getZ(i));
    if (!(l >= 1e-4)) { m.setXYZ(i, 0, 1, 0); glbStats.zeroNormalsPatched = (glbStats.zeroNormalsPatched || 0) + 1; }
  }
  m.needsUpdate = true;
  return bad;
}

// Physical extensions (anisotropy, sheen, iridescence, transmission, clearcoat normal) reuse the derivative TBN that
// NaNs on zero-area UV tris. Non-metals are rebuilt as a plain MeshStandardMaterial carrying only colour/maps/emission.
const KEEP = ['name', 'color', 'map', 'emissive', 'emissiveMap', 'emissiveIntensity', 'aoMap', 'aoMapIntensity', 'alphaMap',
  'transparent', 'opacity', 'alphaTest', 'side', 'vertexColors'];
export const glbMaterials = {};
export function sanitizeMesh(o) {
  glbStats.meshes++;
  sanitizeGeometry(o.geometry);
  const hasTangent = !!o.geometry.attributes.tangent;
  const mats = [o.material].flat().map((m) => {
    glbMaterials[m.name] = m.type;
    let n = m;
    if (!METAL.test(m.name)) {                                      // true matte PBR: hair, fabric, wood, foliage, stone
      n = new THREE.MeshStandardMaterial();
      for (const k of KEEP) if (m[k] !== undefined) n[k] = m[k]?.isColor ? m[k].clone() : m[k];
      n.roughness = 0.88; n.metalness = 0;
      m.dispose();
    } else {
      for (const k of ['anisotropy', 'iridescence', 'transmission', 'sheen', 'clearcoat']) if (k in m) m[k] = 0;
    }
    if (n.normalMap && !hasTangent) { n.normalMap = null; glbStats.normalMapsStripped++; }
    if (n.name === 'HarbourFrostSlate') {                     // V9 icy blue-silver crystal: faceted, catches golden rim light
      n.color.set('#CBE3F5'); n.roughness = 0.24; n.metalness = 0.12; n.emissive = new THREE.Color('#6EB8E8'); n.emissiveIntensity = 0.22;
      n.flatShading = true; n.map = null; n.bumpMap = crystalFacets(); n.bumpScale = 1.4; n.needsUpdate = true; }
    if (n.name === 'LanternGlass') { n.emissive = new THREE.Color('#FFB54D'); n.emissiveIntensity = 2.2; }
    return n;
  });
  o.material = Array.isArray(o.material) ? mats : mats[0];
}

// procedural crystal facets (linear bump data): Voronoi-ish flat cells with bright ridges, shared by every Slate surface
let _facets = null;
export function crystalFacets() {
  if (_facets) return _facets;
  const c = document.createElement('canvas'); c.width = c.height = 256; const g = c.getContext('2d'), img = g.createImageData(256, 256);
  let sd = 11; const r = () => ((sd = (sd * 1664525 + 1013904223) >>> 0) / 4294967296);
  const pts = Array.from({ length: 38 }, () => [r() * 256, r() * 256, 60 + r() * 140]);
  for (let y = 0; y < 256; y++) for (let x = 0; x < 256; x++) {
    let d1 = 1e9, d2 = 1e9, v = 0;
    for (const [px, py, pv] of pts) for (const ox of [-256, 0, 256]) for (const oy of [-256, 0, 256]) {
      const d = (x - px - ox) ** 2 + (y - py - oy) ** 2; if (d < d1) { d2 = d1; d1 = d; v = pv; } else if (d < d2) d2 = d; }
    const edge = Math.sqrt(d2) - Math.sqrt(d1), val = edge < 2.2 ? 235 : v, i = (y * 256 + x) * 4;
    img.data[i] = img.data[i + 1] = img.data[i + 2] = val; img.data[i + 3] = 255;
  }
  g.putImageData(img, 0, 0);
  _facets = new THREE.CanvasTexture(c); _facets.wrapS = _facets.wrapT = THREE.RepeatWrapping; _facets.userData.shared = true;
  return _facets;
}

export function loadStillpointGlbs() {
  if (loading) return loading;
  const loader = new GLTFLoader();
  loading = Promise.all(SP_GLB.map((name) => loader.loadAsync(`/assets_glb/${name}.glb`).then((g) => {
    g.scene.traverse((o) => {
      if (!o.isMesh) return;
      o.castShadow = o.receiveShadow = true;
      sanitizeMesh(o);
      o.geometry.userData.shared = true;
      for (const m of [o.material].flat()) { m.userData.shared = true; for (const k of TEX) if (m[k]) m[k].userData.shared = true; }
    });
    cache[name] = g.scene;
  }).catch((e) => { console.warn('stillpoint glb missing -> procedural fallback:', name, e.message); cache[name] = null; })))
    .then(() => glbStats);
  return loading;
}

export function spGlb(name) { return cache[name] ? cache[name].clone(true) : null; }

// deck props: footprint centred on the origin, base at y = 0, uniform scale so the Y height hits `h` studs
export function spGround(name, h) {
  const m = spGlb(name); if (!m) return null;
  const s = new THREE.Box3().setFromObject(m).getSize(new THREE.Vector3()); m.scale.setScalar(h / s.y);
  const b = new THREE.Box3().setFromObject(m), c = b.getCenter(new THREE.Vector3());
  m.position.set(-c.x, -b.min.y, -c.z);
  const g = new THREE.Group(); g.add(m); return g;
}
