// R6 toy rig: pivot hierarchy, smooth Roblox CYLINDER head (lathe), toy-plastic skin + matte woven fabric, REAL V7
// layered face PNGs on curved arcs, REAL Roblox .glb hair with smooth normals + chest/armpit clearance.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';

const SKIN = '#F3C6A5';
const FACE_DIR = '/assets_cache/faces_layered/';
export const FACE_FILES = ['eyes-anime_normal.png', 'eyes-anime_happy.png', 'eyes-normal.png', 'mouth-smile.png',
  'mouth-a.png', 'mouth-o.png', 'mouth-e.png', 'mouth-closed.png', 'mouth-s.png', 'mouth-sad.png', 'mouth-wide.png',
  'eyes-wide.png', 'eyes-angry.png', 'eyes-sad.png', 'eyes-anime_terror.png', 'eyes-anime_closed.png', 'eyes-blink.png',
  'decal-dread_shadow.png', 'decal-blush_heavy.png', 'decal-sweat_drop.png', 'decal-tears_blue.png'];

export async function loadFaces() {
  const loader = new THREE.TextureLoader();
  const out = {};
  await Promise.all(FACE_FILES.map(async (f) => {
    const t = await loader.loadAsync(FACE_DIR + f);
    t.colorSpace = THREE.SRGBColorSpace;
    t.anisotropy = 16;
    t.userData.shared = true;                       // cached across rigs/stories: never disposed with a rig
    out[f.replace('.png', '')] = t;
  }));
  return out;
}

// ---------------------------------------------------------------- R6 cylinder head
export const HEAD_R = 0.6, HEAD_H = 1.2, HEAD_BEVEL = 0.18;
const FACE_H = 1.2, FACE_ARC = Math.PI * 0.62;   // face PNG spans ~112 deg of the round front (1.2-stud chord-ish)

export function r6HeadGeometry() {
  // lathe profile centred on y=0: flat-ish top/bottom caps + quarter-circle bevels (r 0.18) + straight sides
  const pts = [new THREE.Vector2(0, -HEAD_H / 2)];
  const arc = (cx, cy, a0, a1) => { for (let i = 0; i <= 10; i++) { const a = a0 + (a1 - a0) * (i / 10);
    pts.push(new THREE.Vector2(cx + Math.cos(a) * HEAD_BEVEL, cy + Math.sin(a) * HEAD_BEVEL)); } };
  arc(HEAD_R - HEAD_BEVEL, -HEAD_H / 2 + HEAD_BEVEL, -Math.PI / 2, 0);
  arc(HEAD_R - HEAD_BEVEL, HEAD_H / 2 - HEAD_BEVEL, 0, Math.PI / 2);
  pts.push(new THREE.Vector2(0, HEAD_H / 2));
  return new THREE.LatheGeometry(pts, 48, Math.PI, Math.PI * 2);   // seam at the BACK; lathe's own smooth seam normals
}

// ---------------------------------------------------------------- real .glb hair
const HEAD_SIZE = 1.2;                      // our R6 head (studs); head centre = HeadPivot + (0, 0.6, 0)
const HEAD_BOTTOM = 4.02;                   // rig-space Y of the head bottom (top of torso)
const TORSO = { x: 1.0, z: 0.5, yMin: 2.0, margin: 0.06 };
const SHOULDER = { xMin: 0.9, xMax: 2.1, yMin: 3.0, z: 0.55 };   // upper arm / armpit volume (arm raised in shot 1)

function smoothNormalsByPosition(geo, q = 1e-4) {
  // average face normals over vertices sharing a quantised position: silky shading WITHOUT welding (UV seams kept)
  const pos = geo.attributes.position, idx = geo.index;
  const n = pos.count, acc = new Map(), key = new Array(n);
  const a = new THREE.Vector3(), b = new THREE.Vector3(), c = new THREE.Vector3(), fn = new THREE.Vector3();
  for (let i = 0; i < n; i++) key[i] = `${Math.round(pos.getX(i) / q)},${Math.round(pos.getY(i) / q)},${Math.round(pos.getZ(i) / q)}`;
  const tri = idx ? idx.count / 3 : n / 3;
  for (let t = 0; t < tri; t++) {
    const i0 = idx ? idx.getX(t * 3) : t * 3, i1 = idx ? idx.getX(t * 3 + 1) : t * 3 + 1, i2 = idx ? idx.getX(t * 3 + 2) : t * 3 + 2;
    a.fromBufferAttribute(pos, i0); b.fromBufferAttribute(pos, i1); c.fromBufferAttribute(pos, i2);
    fn.subVectors(c, b).cross(a.clone().sub(b));                  // area-weighted face normal
    if (!(fn.lengthSq() > 1e-20)) continue;                        // skip degenerate tris (they caused NaN before)
    for (const i of [i0, i1, i2]) { const v = acc.get(key[i]) || acc.set(key[i], new THREE.Vector3()).get(key[i]); v.add(fn); }
  }
  const out = new Float32Array(n * 3);
  const old = geo.attributes.normal;
  for (let i = 0; i < n; i++) {
    const v = acc.get(key[i]);
    if (v && v.lengthSq() > 1e-20) { v.normalize(); out[i * 3] = v.x; out[i * 3 + 1] = v.y; out[i * 3 + 2] = v.z; }
    else if (old) { out[i * 3] = old.getX(i); out[i * 3 + 1] = old.getY(i); out[i * 3 + 2] = old.getZ(i); }
    else out[i * 3 + 1] = 1;
  }
  geo.setAttribute('normal', new THREE.BufferAttribute(out, 3));
}

export async function loadHairAssets(allow = null) {
  const man = await (await fetch('/assets_glb/hair/manifest.json')).json();
  const loader = new GLTFLoader();
  const out = {};
  for (const [name, m] of Object.entries(man)) {
    if (allow && !allow[name]) continue;                   // blacklisted assets are never even loaded
    const g = await loader.loadAsync(`/assets_glb/hair/${m.file}`);
    g.scene.traverse((o) => {                       // cached asset: shared geometry/textures survive rig disposal
      if (!o.isMesh) return;
      o.geometry.userData.shared = true;
      if (o.material.map) o.material.map.userData.shared = true;
    });
    out[name] = { scene: g.scene, meta: m };
  }
  return out;
}

const HAIR_TINT = { girl: 0x5a3220 };     // V7 color_tint: girl_long ships blonde; the cast wears dark brown

function hairMaterial(src, style, tintOverride) {
  // V7.4 toy-plastic hair sheen; keep the real diffuse texture in sRGB; double-sided so thin shells never look hollow
  const map = src.map || null;
  if (map) { map.colorSpace = THREE.SRGBColorSpace; map.anisotropy = 16; }
  const tint = tintOverride ?? HAIR_TINT[style];
  return rimify(new THREE.MeshPhysicalMaterial({ map, color: tint ?? (map ? 0xffffff : src.color), metalness: 0.0, roughness: 0.48,
    clearcoat: 0.10, clearcoatRoughness: 0.35, side: THREE.DoubleSide, alphaTest: map ? 0.5 : 0, transparent: false }), 0.16);
}

function chestClear(rigSpace, geo) {
  // JS port of V7.4 hair_chest_clear(): only vertices BELOW the head that sit inside the torso volume (+margin) move,
  // pushed out along the shortest of +Z (front), -Z (back) or +/-X (sides). Crown/back/top never move.
  const pos = geo.attributes.position;
  const inv = rigSpace.clone().invert();
  const v = new THREE.Vector3();
  let moved = 0;
  const X = TORSO.x + TORSO.margin, Z = TORSO.z + TORSO.margin;
  for (let i = 0; i < pos.count; i++) {
    v.fromBufferAttribute(pos, i).applyMatrix4(rigSpace);
    if (v.y < HEAD_BOTTOM + 0.1 && v.y >= SHOULDER.yMin && Math.abs(v.x) > SHOULDER.xMin && Math.abs(v.x) < SHOULDER.xMax
        && Math.abs(v.z) < SHOULDER.z) {                          // armpit/shoulder: tuck strands BEHIND the shoulder
      v.z = -SHOULDER.z - 0.06;
      v.applyMatrix4(inv); pos.setXYZ(i, v.x, v.y, v.z); moved++;
      continue;
    }
    if (v.y < HEAD_BOTTOM && v.y > 2.9 && Math.abs(v.x) > 0.35 && v.z < 0.1 && v.z > -Z) {
      // upper back corners (collar -> mid chest, |x| > 0.35): tuck back hair OUTWARD and behind so a raised arm or
      // shoulder never shows a dark strand poking through
      v.z = -Z - 0.08;
      if (Math.abs(v.x) < X) v.x = Math.sign(v.x) * Math.max(Math.abs(v.x), 0.35);
      v.applyMatrix4(inv); pos.setXYZ(i, v.x, v.y, v.z); moved++;
      continue;
    }
    if (v.y >= HEAD_BOTTOM || v.y < TORSO.yMin || Math.abs(v.x) >= X || Math.abs(v.z) >= Z) continue;
    const opts = [[Z - v.z, 'z', Z], [v.z + Z, 'z', -Z], [X - v.x, 'x', X], [v.x + X, 'x', -X]];
    opts.sort((a, b) => a[0] - b[0]);
    const [, axis, target] = opts[0];
    v[axis] = target;
    v.applyMatrix4(inv);
    pos.setXYZ(i, v.x, v.y, v.z);
    moved++;
  }
  return moved;
}

// Scalp envelope: rounded-cylinder SDF of the R6 head (r 0.6, h 1.2, bevel 0.18). Only vertices INSIDE headR + 0.015 move,
// pushed along the SDF gradient to exactly +0.018 => no beige skull pokes through; bangs already clear stay untouched.
const ENV_IN = 0.015, ENV_OUT = 0.018, CORE = HEAD_R - HEAD_BEVEL;
function scalpEnvelope(geo, toHead) {
  const pos = geo.attributes.position, inv = toHead.clone().invert(), v = new THREE.Vector3();
  let moved = 0;
  for (let i = 0; i < pos.count; i++) {
    v.fromBufferAttribute(pos, i).applyMatrix4(toHead);            // head-centred space (y 0 = head centre)
    const r = Math.hypot(v.x, v.z), dx = r - CORE, dy = Math.abs(v.y) - CORE;
    const sdf = Math.hypot(Math.max(dx, 0), Math.max(dy, 0)) + Math.min(Math.max(dx, dy), 0) - HEAD_BEVEL;
    if (sdf >= ENV_IN || v.y < -0.45) continue;                     // already clear, or under the jaw (neck / long-hair zone)
    let gr, gy;                                                     // outward SDF gradient (radial, vertical)
    if (dx > 0 && dy > 0) { const l = Math.hypot(dx, dy); gr = dx / l; gy = dy / l; } else if (dx >= dy) { gr = 1; gy = 0; } else { gr = 0; gy = 1; }
    const push = ENV_OUT - sdf, nx = r > 1e-5 ? v.x / r : 0, nz = r > 1e-5 ? v.z / r : 1;
    v.x += nx * gr * push; v.z += nz * gr * push; v.y += (v.y >= 0 ? 1 : -1) * gy * push;
    v.applyMatrix4(inv); pos.setXYZ(i, v.x, v.y, v.z); moved++;
  }
  return moved;
}

export function mountHair(headPivot, asset, style, tint) {
  const { meta } = asset;
  const fit = new THREE.Group();                 // catalog head -> our head: uniform scale, 180 deg (faces -Z -> +Z)
  const k = HEAD_SIZE / ((meta.head_size[0] + meta.head_size[1] + meta.head_size[2]) / 3);
  fit.position.set(0, 0.6, 0);
  fit.rotation.y = Math.PI;
  fit.scale.setScalar(k);
  const hair = asset.scene.clone(true);
  hair.position.set(-meta.head_center[0], -meta.head_center[1], -meta.head_center[2]);
  fit.add(hair);
  headPivot.add(fit);
  headPivot.updateMatrixWorld(true);
  const rigRoot = headPivot.parent;
  rigRoot.updateMatrixWorld(true);
  const toRig = rigRoot.matrixWorld.clone().invert();
  const toHeadC = new THREE.Matrix4().makeTranslation(0, -0.6, 0).multiply(headPivot.matrixWorld.clone().invert());
  let moved = 0, scalp = 0;
  hair.traverse((o) => {
    if (!o.isMesh) return;
    o.material = hairMaterial(o.material, style, tint);
    fit.userData.materials = (fit.userData.materials || []).concat(o.material);
    o.castShadow = true;
    o.receiveShadow = true;
    const geo = o.geometry.clone();
    geo.userData = {};                                // per-rig copy, NOT shared (clone() copies userData: was a leak)
    moved += chestClear(toRig.clone().multiply(o.matrixWorld), geo);
    scalp += scalpEnvelope(geo, toHeadC.clone().multiply(o.matrixWorld));
    smoothNormalsByPosition(geo);                     // never computeVertexNormals on split-vertex glTF data (flat facets)
    o.geometry = geo;
  });
  fit.userData.chestMoved = moved; fit.userData.scalpMoved = scalp;
  return fit;
}

export const easeOutBack = (x, s = 1.70158) => 1 + (s + 1) * Math.pow(x - 1, 3) + s * Math.pow(x - 1, 2);
export const clamp01 = (x) => Math.min(1, Math.max(0, x));
export const smooth = (x) => { x = clamp01(x); return x * x * (3 - 2 * x); };

function rimify(mat, strength = 0.28) {
  mat.onBeforeCompile = (sh) => {
    sh.fragmentShader = sh.fragmentShader.replace('#include <emissivemap_fragment>', `#include <emissivemap_fragment>
      { float rim = pow(clamp(1.0 - abs(dot(normal, normalize(vViewPosition))), 0.0, 1.0), 3.0);
        totalEmissiveRadiance += vec3(1.0, 0.95, 0.88) * rim * ${strength.toFixed(2)}; }`);
  };
  return mat;
}

function crossfade(mat) {
  // outfit crossfade: diffuse = mix(map, uMap2, uMix) => magic recolours lerp over ~12 frames, never a 1-frame snap
  const prev = mat.onBeforeCompile, u = { uMap2: { value: mat.map }, uMix: { value: 0 } };
  mat.onBeforeCompile = (sh) => {
    prev(sh); Object.assign(sh.uniforms, u);
    sh.fragmentShader = 'uniform sampler2D uMap2; uniform float uMix;\n' + sh.fragmentShader.replace('#include <map_fragment>',
      '#ifdef USE_MAP\n diffuseColor *= mix(texture2D(map, vMapUv), texture2D(uMap2, vMapUv), uMix);\n#endif');
  };
  mat.customProgramCacheKey = () => 'xfade';
  mat.userData.xf = u;
  return mat;
}

function toy(params) {
  return rimify(new THREE.MeshPhysicalMaterial({ roughness: 0.34, clearcoat: 0.20, clearcoatRoughness: 0.25, ...params }));
}

function canvasTex(w, h, draw) {
  const c = document.createElement('canvas');
  c.width = w; c.height = h;
  draw(c.getContext('2d'), w, h);
  const t = new THREE.CanvasTexture(c);
  t.colorSpace = THREE.SRGBColorSpace;
  t.anisotropy = 16;
  return t;
}

export const OUTFITS = {   // name: [shirt base, stripe/band colour or null, long sleeves?]
  girl: ['#E8337A', '#FFF1D6', false], boy: ['#1F5FD6', null, false], pink_white: ['#FF5C93', '#FFFFFF', false], burgundy_knit: ['#7E1F35', '#5E1424', true],
  white_long: ['#F2F0EA', null, true], cream_puffer: ['#F3E6CF', '#D9C3A0', true], pastel_cardigan: ['#9CC8F0', '#FFFFFF', true],
  grey_knit: ['#8A8E96', '#6E727A', true], gold_knit: ['#F4B531', '#FFE7A0', true], red_hoodie: ['#D63A3A', '#FFFFFF', true],
  // STILLPOINT
  kova_age11_rain: ['#D98A16', '#2B2F36', true], rory_age11_hoodie: ['#2F3E3A', '#C1121F', true], maren_age16_guild: ['#2C6E7F', '#E9C435', true],
  haldane_suit: ['#14161A', '#C8CCD2', true], arthur_flannel: ['#B85334', '#E9C435', true],
  green_tee: ['#3FB36B', null, false], yellow_tee: ['#F6C945', null, false], purple_tee: ['#7B4FD6', '#FFFFFF', false],
  orange_tee: ['#F0802E', null, false], teal_tee: ['#22A7A0', '#FFFFFF', false],
};
const OUTFIT_CACHE = {};
function outfitTextures(name) {
  if (OUTFIT_CACHE[name]) return OUTFIT_CACHE[name];
  const [base, band, longSleeve] = OUTFITS[name] || OUTFITS.boy;
  const shirt = canvasTex(256, 256, (g, w, h) => {
    if (name === 'girl' || name === 'boy') { drawLegacyShirt(g, w, h, name); return; }
    if (name === 'pink_white') {
      g.fillStyle = '#FFFFFF'; g.fillRect(0, 0, w, h);
      g.fillStyle = '#FF5C93'; g.fillRect(0, h * 0.24, w, h * 0.70);
      g.fillStyle = '#FF8FB8'; g.fillRect(0, h * 0.20, w, h * 0.05);
      g.fillStyle = '#D62B6B'; g.fillRect(0, h * 0.92, w, h * 0.08);
      g.fillStyle = '#FFFFFF'; g.fillRect(w * 0.36, 0, w * 0.28, h * 0.14);
      return;
    }
    g.fillStyle = base; g.fillRect(0, 0, w, h);
    if (band) { g.fillStyle = band; g.fillRect(0, h * 0.48, w, h * 0.1); g.fillRect(0, h * 0.66, w, h * 0.04); }
    if (name.includes('knit')) for (let x = 0; x < w; x += 8) { g.fillStyle = 'rgba(0,0,0,0.08)'; g.fillRect(x, 0, 2, h); }
    g.fillStyle = 'rgba(0,0,0,0.18)'; g.fillRect(0, h * 0.94, w, h * 0.06);
  });
  const sleeve = canvasTex(64, 256, (g, w, h) => {
    g.fillStyle = SKIN; g.fillRect(0, 0, w, h);
    g.fillStyle = base; g.fillRect(0, 0, w, h * (longSleeve ? 0.9 : 0.42));
    g.fillStyle = 'rgba(0,0,0,0.18)'; g.fillRect(0, h * (longSleeve ? 0.88 : 0.40), w, h * 0.03);
  });
  shirt.userData.shared = sleeve.userData.shared = true;
  return (OUTFIT_CACHE[name] = { shirt, sleeve });
}

function drawLegacyShirt(g, w, h, style) {
    if (style === 'girl') {
      g.fillStyle = '#E8337A'; g.fillRect(0, 0, w, h);
      g.fillStyle = '#FFF1D6'; g.fillRect(0, h * 0.50, w, h * 0.13);
      g.fillStyle = '#9C1F52'; g.fillRect(0, h * 0.70, w, h * 0.04);
      g.fillStyle = '#C42566'; g.fillRect(0, h * 0.94, w, h * 0.06);       // clean waist hem band
    } else {
      g.fillStyle = '#1F5FD6'; g.fillRect(0, 0, w, h);
      g.fillStyle = '#174AA8'; g.fillRect(w * 0.47, h * 0.0, w * 0.06, h * 0.45);   // placket
      g.fillStyle = '#F4F4F4'; [0.2, 0.32].forEach((y) => g.fillRect(w * 0.485, h * y, w * 0.03, w * 0.03));
      g.fillStyle = '#174AA8'; g.fillRect(0, h * 0.94, w, h * 0.06);
    }
}

function shirtTex(style) { return outfitTextures(style).shirt; }

function armTex(style) {
  if (OUTFITS[style] && style !== 'girl' && style !== 'boy') return outfitTextures(style).sleeve;
  const col = style === 'girl' ? '#E8337A' : '#1F5FD6';
  return canvasTex(64, 256, (g, w, h) => {
    g.fillStyle = SKIN; g.fillRect(0, 0, w, h);
    g.fillStyle = col; g.fillRect(0, 0, w, h * 0.42);            // UV v=1 is the top of the side faces
    g.fillStyle = 'rgba(0,0,0,0.18)'; g.fillRect(0, h * 0.40, w, h * 0.03);
  });
}

function fabricBump() {
  // fine orthogonal woven grain (linear data): warp + weft threads, no diagonals
  const c = document.createElement('canvas'); c.width = c.height = 128;
  const g = c.getContext('2d');
  g.fillStyle = '#808080'; g.fillRect(0, 0, 128, 128);
  for (let i = 0; i < 128; i += 2) {
    g.fillStyle = i % 4 ? 'rgba(255,255,255,0.10)' : 'rgba(0,0,0,0.10)'; g.fillRect(i, 0, 1, 128);
    g.fillStyle = i % 4 ? 'rgba(0,0,0,0.08)' : 'rgba(255,255,255,0.08)'; g.fillRect(0, i, 128, 1);
  }
  const t = new THREE.CanvasTexture(c); t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(4, 4);
  return t;
}

function jeansTex() {
  return canvasTex(128, 256, (g, w, h) => {
    g.fillStyle = '#22335A'; g.fillRect(0, 0, w, h);
    for (let x = 0; x < w; x += 2) { g.fillStyle = x % 4 ? 'rgba(255,255,255,0.04)' : 'rgba(0,0,0,0.06)'; g.fillRect(x, 0, 1, h); }
    for (let y = 0; y < h; y += 3) { g.fillStyle = 'rgba(0,0,0,0.035)'; g.fillRect(0, y, w, 1); }   // orthogonal weft only
    g.strokeStyle = '#C9A24A'; g.lineWidth = 2;
    g.beginPath(); g.moveTo(w * 0.5, 0); g.lineTo(w * 0.5, h); g.stroke();     // gold seam
    g.fillStyle = '#ECECEC'; g.fillRect(0, h * 0.88, w, h * 0.12);              // sneakers
    g.fillStyle = '#2B2B2B'; g.fillRect(0, h * 0.94, w, h * 0.06);
  });
}

function _unusedHairTex(base) {
  return canvasTex(128, 256, (g, w, h) => {
    g.fillStyle = base; g.fillRect(0, 0, w, h);
    for (let x = 0; x < w; x += 6) {                               // soft strand grooves
      g.fillStyle = x % 12 ? 'rgba(255,255,255,0.06)' : 'rgba(0,0,0,0.12)';
      g.fillRect(x, 0, 3, h);
    }
  });
}

function box(w, h, d, mat, r = 0.12) {
  const m = new THREE.Mesh(new RoundedBoxGeometry(w, h, d, 8, r), mat);      // 8 bevel segments: speculars roll smoothly
  m.castShadow = true; m.receiveShadow = true;
  return m;
}

export function makeRig(name, style, faces, hairAsset = null, opts = {}) {
  const root = new THREE.Group(); root.name = name;
  const outfit = opts.outfit || style;
  const skin = toy({ color: SKIN, roughness: 0.35, clearcoat: 0.18 });
  const weave = fabricBump();
  const fabric = (map) => rimify(new THREE.MeshPhysicalMaterial({ map, roughness: 0.62, clearcoat: 0.0, bumpMap: weave,
    bumpScale: 0.8 }), 0.14);                       // matte cloth vs shiny toy-plastic skin
  const shirt = crossfade(fabric(shirtTex(outfit)));
  const arm = crossfade(toy({ map: armTex(outfit), roughness: 0.45, clearcoat: 0.08 }));
  if (opts.skin) skin.color.set(opts.skin);
  const legs = fabric(jeansTex());
  const parts = {};

  const torso = box(2, 2, 1, shirt); torso.position.y = 3; root.add(torso); parts.Torso = torso;
  const head = new THREE.Group(); head.position.set(0, 4.02, 0); root.add(head); parts.HeadPivot = head;
  const headMesh = new THREE.Mesh(r6HeadGeometry(), skin);                 // smooth Roblox R6 cylinder head
  headMesh.position.y = 0.6; headMesh.castShadow = headMesh.receiveShadow = true; head.add(headMesh); parts.Head = headMesh;
  for (const [side, x] of [['R', -1.5], ['L', 1.5]]) {               // character faces +Z: its right is -X
    const sp = new THREE.Group(); sp.position.set(x, 3.9, 0); root.add(sp);
    const a = box(1, 2, 1, arm); a.position.y = -0.9; sp.add(a);
    parts[`Arm${side}`] = sp; parts[`ArmMesh${side}`] = a;
    const sock = new THREE.Group(); sock.name = `hand${side}`; sock.position.set(0, -1.95, 0); sp.add(sock);   // palm: moves with the arm
    parts[`Hand${side}`] = sock;
    const hp = new THREE.Group(); hp.position.set(x / 3, 2.0, 0); root.add(hp);
    const l = box(1, 2, 1, legs, 0.1); l.position.y = -1.0; hp.add(l);
    parts[`Leg${side}`] = hp; parts[`LegMesh${side}`] = l;
  }
  if (outfit === 'boy') {                                          // shirt collar
    const collar = box(1.3, 0.16, 1.06, toy({ color: '#174AA8' }), 0.06);
    collar.position.y = 3.96; root.add(collar);
  }

  // layered face decals on CURVED cylinder arcs flush with the round head (+0.004 / +0.010), facing +Z, un-mirrored
  const layer = (tex, order, off) => {
    const geo = new THREE.CylinderGeometry(HEAD_R + off, HEAD_R + off, FACE_H, 48, 1, true, -FACE_ARC / 2, FACE_ARC);
    const m = new THREE.Mesh(geo, new THREE.MeshStandardMaterial({ map: tex, transparent: true, depthWrite: false,
      roughness: 0.5, side: THREE.FrontSide, polygonOffset: true, polygonOffsetFactor: -1, polygonOffsetUnits: -order }));
    m.position.set(0, 0.6, 0); m.renderOrder = order; head.add(m);
    return m;
  };
  parts.eyes = layer(style === 'girl' ? faces['eyes-anime_normal'] : faces['eyes-normal'], 10, 0.004);
  parts.decal = layer(faces['decal-blush_heavy'], 11, 0.007); parts.decal.visible = false;
  parts.mouth = layer(faces['mouth-smile'], 12, 0.010);
  parts.shirtMat = shirt; parts.armMat = arm;

  // real Roblox catalog hair (.glb exported from the V7 .blend files), exact V7 head fit + chest clearance
  if (hairAsset && !opts.hat) parts.hair = mountHair(head, hairAsset, style, opts.hairTint);   // hats replace hair
  if (parts.hair && opts.hairLift) parts.hair.position.y += opts.hairLift;   // long-bang assets: keep the eyes readable
  if (parts.hair) parts.hair.userData.baseY = parts.hair.position.y;
  root.userData.bodyMeshes = [torso, headMesh, parts.ArmMeshR, parts.ArmMeshL, parts.LegMeshR, parts.LegMeshL];
  stillpointExtras(root, parts, opts);
  if (opts.scale) root.scale.setScalar(opts.scale);

  root.userData.parts = parts;
  root.rightHandSocket = parts.HandR; root.leftHandSocket = parts.HandL;
  root.rotation.order = 'YXZ';                                      // yaw first, then local lean / sway
  root.userData.bodyMeshes = [torso, headMesh, parts.ArmMeshR, parts.ArmMeshL, parts.LegMeshR, parts.LegMeshL];
  return root;
}

export function setOutfit(rig, name, next = null, mix = 0) {
  // engine-only: driven by the story's declared wardrobe schedule (stories cannot change outfits directly)
  const p = rig.userData.parts, a = outfitTextures(name), b = outfitTextures(next || name);
  if (p.shirtMat.map !== a.shirt) { p.shirtMat.map = a.shirt; p.shirtMat.needsUpdate = true; }
  if (p.armMat.map !== a.sleeve) { p.armMat.map = a.sleeve; p.armMat.needsUpdate = true; }
  p.shirtMat.userData.xf.uMap2.value = b.shirt; p.armMat.userData.xf.uMap2.value = b.sleeve;
  p.shirtMat.userData.xf.uMix.value = p.armMat.userData.xf.uMix.value = next ? mix : 0;
}

export function setHairColor(rig, color, emissive = null, emissiveIntensity = 0) {
  const mats = rig.userData.parts.hair?.userData.materials || [];
  mats.forEach((m) => {
    m.color.copy(color);
    if (emissive) { m.emissive.copy(emissive); m.emissiveIntensity = emissiveIntensity; } else m.emissiveIntensity = 0;
  });
}

export function setDecal(rig, faces, decal) {
  const d = rig.userData.parts.decal;
  d.visible = !!decal;
  if (decal && d.material.map !== faces[decal]) { d.material.map = faces[decal]; d.material.needsUpdate = true; }
}

export function disposeRig(rig) {
  // frees ONLY what this rig allocated (shared hair/face/outfit assets stay cached) -> renderer.info stays flat
  const seen = new Set();
  rig.traverse((o) => {
    if (o.geometry && !o.geometry.userData.shared && !seen.has(o.geometry)) { seen.add(o.geometry); o.geometry.dispose(); }
    const mats = o.material ? (Array.isArray(o.material) ? o.material : [o.material]) : [];
    mats.forEach((m) => {
      if (seen.has(m)) return; seen.add(m);
      for (const k of ['map', 'bumpMap', 'roughnessMap', 'normalMap', 'emissiveMap', 'alphaMap']) {
        const t = m[k];
        if (t && !t.userData.shared && !seen.has(t)) { seen.add(t); t.dispose(); }
      }
      m.dispose();
    });
  });
  rig.removeFromParent();
}

export function setFace(rig, faces, eyes, mouth) {
  const p = rig.userData.parts;
  if (eyes && p.eyes.material.map !== faces[eyes]) { p.eyes.material.map = faces[eyes]; p.eyes.material.needsUpdate = true; }
  if (mouth && p.mouth.material.map !== faces[mouth]) { p.mouth.material.map = faces[mouth]; p.mouth.material.needsUpdate = true; }
}

const TALK = ['mouth-a', 'mouth-o', 'mouth-closed', 'mouth-e', 'mouth-a', 'mouth-s', 'mouth-o', 'mouth-closed'];
export function talkMouth(f) { return TALK[Math.floor(f / 3) % TALK.length]; }   // deterministic 8 fps visemes

export function headWorld(rig) {
  const v = new THREE.Vector3();
  rig.userData.parts.Head.getWorldPosition(v);
  return v;
}

// ---------------------------------------------------------------- STILLPOINT optional extras (no opts -> nothing added)
// Every extra is a CHILD mesh: ArmMeshL/ArmMeshR stay plain THREE.Mesh (qa_framing + OBB QA read their geometry).
const SLATE = { color: '#565B63', roughness: 0.92, metalness: 0.05, clearcoat: 0.0 };
const BRASS = { color: '#C9A24A', roughness: 0.32, metalness: 0.85 };
// arm mesh local space: centre y 0, spans -1 (hand end) .. +1 (shoulder)
const SLATE_SEG = { left_hand: ['L', -0.75, 0.5], left_forearm: ['L', -0.5, 1.0], left_arm: ['L', 0, 2.0], right_hand: ['R', -0.75, 0.5], knuckles: ['L', -0.9, 0.2] };

function cap(armMesh, y, h, mat, pad = 0.03) {
  const m = box(1 + pad, h, 1 + pad, mat, 0.1); m.position.y = y; armMesh.add(m); return m;
}

function slateTex(color) {
  return canvasTex(128, 256, (g, w, h) => {                       // matte basalt with dark hairline cracks
    g.fillStyle = color; g.fillRect(0, 0, w, h);
    let s = 7; const r = () => ((s = (s * 1664525 + 1013904223) >>> 0) / 4294967296);
    for (let i = 0; i < 900; i++) { g.fillStyle = `rgba(${r() > 0.5 ? '255,255,255' : '0,0,0'},0.05)`; g.fillRect(r() * w, r() * h, 2, 2); }
    g.strokeStyle = 'rgba(20,22,26,0.75)'; g.lineWidth = 1.6;
    for (let i = 0; i < 7; i++) { g.beginPath(); let x = r() * w, y = r() * h; g.moveTo(x, y);
      for (let k = 0; k < 6; k++) { x += (r() - 0.5) * 30; y += r() * 26; g.lineTo(x, y); } g.stroke(); }
  });
}

function crimsonBeanie(head, bangs = true) {
  const knit = new THREE.MeshPhysicalMaterial({ color: '#C1121F', roughness: 0.85, clearcoat: 0 });
  const g = new THREE.Group(); g.name = 'crimson_beanie';
  const dome = new THREE.SphereGeometry(HEAD_R + 0.06, 64, 16, 0, Math.PI * 2, 0, Math.PI / 2), p = dome.attributes.position;
  for (let i = 0; i < p.count; i++) {                             // vertical knit ribs: radial ripple, 32 ribs
    const a = Math.atan2(p.getZ(i), p.getX(i)), k = 1 + 0.025 * Math.sign(Math.cos(a * 32));
    p.setX(i, p.getX(i) * k); p.setZ(i, p.getZ(i) * k);
  }
  dome.computeVertexNormals();
  const top = new THREE.Mesh(dome, knit); top.scale.y = 0.8; top.position.y = 1.0;
  const cuff = new THREE.Mesh(new THREE.CylinderGeometry(HEAD_R + 0.08, HEAD_R + 0.08, 0.26, 64), knit); cuff.position.y = 1.0;
  g.add(top, cuff);
  if (bangs) {
    const b = box(0.9, 0.16, 0.12, toy({ color: '#121212', roughness: 0.5 }), 0.05);
    b.position.set(0.06, 0.9, HEAD_R + 0.02); b.rotation.z = -0.12; g.add(b);
  }
  g.traverse((o) => { if (o.isMesh) o.castShadow = o.receiveShadow = true; });
  head.add(g); return g;
}

export function stillPin(scale = 1) {
  const g = new THREE.Group(); g.name = 'still_pin';
  const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.03 * scale, 0.012 * scale, 0.36 * scale, 12), toy(BRASS)); shaft.position.y = -0.1 * scale;
  const headC = new THREE.Mesh(new THREE.CylinderGeometry(0.07 * scale, 0.07 * scale, 0.05 * scale, 16), toy(BRASS)); headC.position.y = 0.1 * scale;
  const quartz = new THREE.Mesh(new THREE.OctahedronGeometry(0.06 * scale), new THREE.MeshPhysicalMaterial({ color: '#FFE6B8', roughness: 0.05,
    emissive: '#FF9F1C', emissiveIntensity: 0.25 }));
  quartz.position.y = 0.17 * scale; g.add(shaft, headC, quartz); return g;
}

function stillpointExtras(root, parts, o) {
  if (o.slateSegments?.length) {
    const slate = toy(SLATE);
    for (const seg of o.slateSegments) {
      const [side, y, h] = SLATE_SEG[seg] || []; if (!side) continue;
      parts[`slate_${seg}`] = cap(parts[`ArmMesh${side}`], y, h, slate, seg === 'left_arm' ? 0.02 : 0.03);
    }
  }
  if (o.hairStreak) {
    const lock = box(0.2, 0.5, 0.12, toy({ color: o.hairStreak.color || '#F4A21A', roughness: 0.45 }), 0.05);
    lock.position.set(0.24, 1.12, HEAD_R + 0.16); lock.rotation.z = 0.35; lock.name = 'hair_streak';
    parts.HeadPivot.add(lock); parts.hairStreak = lock;
  }
  if (o.hat === 'crimson_beanie') parts.hat = crimsonBeanie(parts.HeadPivot, o.bangs !== false);
  const acc = new Set(o.accessories || []);
  if (acc.has('red_cord_pin')) {
    const cord = toy({ color: '#B3141E', roughness: 0.6 });
    for (const sx of [-1, 1]) { const c = new THREE.Mesh(new THREE.CylinderGeometry(0.025, 0.025, 0.75, 8), cord);
      c.position.set(sx * 0.2, 3.62, 0.52); c.rotation.z = sx * 0.5; root.add(c); }
    const pin = stillPin(); pin.position.set(0, 3.2, 0.56); root.add(pin); parts.chestPin = pin;
  }
  if (acc.has('brass_clamp_brace')) parts.brace = cap(parts.ArmMeshL, -0.25, 0.2, toy(BRASS), 0.1);
  if (acc.has('white_gloves')) { const wg = toy({ color: '#F7F7F5', roughness: 0.5 }); parts.gloves = ['L', 'R'].map((sd) => cap(parts[`ArmMesh${sd}`], -0.78, 0.44, wg, 0.04)); }
  if (acc.has('guild_badge')) {
    const b = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.16, 0.04, 20), toy({ ...BRASS, color: '#E9C435' }));
    b.rotation.x = Math.PI / 2; b.position.set(-0.5, 3.55, 0.52); root.add(b);
  }
  if (o.monument) {
    const stone = toy({ color: '#ffffff', roughness: 0.95, metalness: 0, clearcoat: 0, map: slateTex('#4C5158') });
    for (const m of root.userData.bodyMeshes) m.material = stone;
    parts.shirtMat = parts.armMat = crossfade(toy({ color: '#4C5158' }));   // setOutfit() targets: off-body, so outfits never repaint the statue
    (parts.hair?.userData.materials || []).forEach((m) => { m.map = null; m.color.set('#4C5158'); m.roughness = 0.95; m.clearcoat = 0; m.needsUpdate = true; });
    parts.eyes.visible = parts.mouth.visible = false;
    const glow = new THREE.MeshBasicMaterial({ color: '#FF9F1C', transparent: true, opacity: 0, toneMapped: false, depthWrite: false });
    parts.monumentEyes = [-0.2, 0.2].map((x) => { const e = new THREE.Mesh(new THREE.PlaneGeometry(0.14, 0.09), glow);
      e.position.set(x, 0.72, HEAD_R + 0.012); e.renderOrder = 13; parts.HeadPivot.add(e); return e; });
    const big = new THREE.Group(); big.name = 'master_pin';                 // giant brass pin gripped in both blocky hands
    const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.05, 3.3, 16), toy(BRASS)); shaft.position.y = 1.65;   // top stays below the chin: face clear
    const top = new THREE.Mesh(new THREE.CylinderGeometry(0.42, 0.42, 0.22, 24), toy(BRASS)); top.position.y = 3.35;
    big.add(shaft, top); big.position.set(0, 0, 1.2); root.add(big); parts.masterPin = big;
  }
}

export function setMonumentEyes(rig, intensity) {
  const e = rig.userData.parts.monumentEyes; if (!e) return;
  const k = Math.max(0, Math.min(1, intensity));
  e[0].material.opacity = k; e[0].material.color.set('#FF9F1C').multiplyScalar(1 + 2.5 * k);
}
