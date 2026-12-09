// R6 toy rig: pivot hierarchy, smooth Roblox CYLINDER head (lathe), toy-plastic skin + matte woven fabric, REAL V7
// layered face PNGs on curved arcs, REAL Roblox .glb hair with smooth normals + chest/armpit clearance.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import { GLTFLoader } from 'three/examples/jsm/loaders/GLTFLoader.js';
import { spGlb, crystalFacets } from './glb.js';
import { buildFaces } from './faces.js';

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
  return Object.assign(out, buildFaces());          // V9: procedural 1024px eyes/brows/mouths/shading override the PNGs (decals stay PNG)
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
  return rimify(new THREE.MeshPhysicalMaterial({ map, color: tint ?? (map ? 0xffffff : src.color), metalness: 0.0, roughness: 0.88,
    clearcoat: 0.0, clearcoatRoughness: 0.85, side: THREE.DoubleSide, alphaTest: map ? 0.5 : 0, transparent: false }), 0.04);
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

function rimify(mat, strength = 0.05) {   // V9: was 0.28 (glossy vinyl look)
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
  kova_age11_rain: ['#D98A16', '#2B2F36', true], rory_age11_hoodie: ['#222628', '#B81822', true], maren_age16_guild: ['#1B2845', '#D9A928', true],
  haldane_suit: ['#14161A', '#C8CCD2', true], arthur_flannel: ['#B85334', '#E9C435', true],
  green_tee: ['#3FB36B', null, false], yellow_tee: ['#F6C945', null, false], purple_tee: ['#7B4FD6', '#FFFFFF', false],
  orange_tee: ['#F0802E', null, false], teal_tee: ['#22A7A0', '#FFFFFF', false],
};
// STILLPOINT torso designs (front-readable; the same canvas wraps every torso face)
function weave(g, w, h, a = 0.06) { for (let y = 0; y < h; y += 4) { g.fillStyle = `rgba(0,0,0,${a})`; g.fillRect(0, y, w, 1); } for (let x = 0; x < w; x += 6) { g.fillStyle = `rgba(255,255,255,${a * 0.6})`; g.fillRect(x, 0, 1, h); } }
function stitch(g, x, y, w, h) { g.save(); g.setLineDash([5, 4]); g.strokeStyle = 'rgba(30,20,10,0.55)'; g.lineWidth = 2; g.strokeRect(x, y, w, h); g.restore(); }
const STILLPOINT_SHIRTS = {
  kova_age11_rain(g, w, h) {                         // mustard rain jacket: charcoal zipper, hood collar, pocket flaps
    g.fillStyle = '#D98A16'; g.fillRect(0, 0, w, h); weave(g, w, h);                     // V3: 3D open jacket panels sit over this
    g.fillStyle = '#2B2F36'; g.fillRect(w * 0.3, 0, w * 0.4, h); weave(g, w, h, 0.04);         // charcoal inner tee between the panels
    g.fillStyle = '#23272D'; g.fillRect(w * 0.38, 0, w * 0.24, h * 0.06);                      // tee neckline
    g.fillStyle = '#2B2F36'; g.fillRect(0, h * 0.93, w, h * 0.07);
  },
  maren_age16_guild(g, w, h) {                       // steel-teal jacket under hi-vis yellow/navy Guild vest
    g.fillStyle = '#2B6777'; g.fillRect(0, 0, w, h); weave(g, w, h);
    for (const x of [0.04, 0.58]) {
      g.fillStyle = '#E9C435'; g.fillRect(w * x, h * 0.04, w * 0.38, h * 0.86);                 // vest panel
      g.fillStyle = '#D7DCE0'; g.fillRect(w * (x + 0.13), h * 0.04, w * 0.08, h * 0.86);        // vertical reflective strap
      g.fillStyle = '#C9A82C'; g.fillRect(w * (x + 0.03), h * 0.3, w * 0.12, h * 0.1); stitch(g, w * (x + 0.03), h * 0.3, w * 0.12, h * 0.14);  // chest pocket
    }
    g.fillStyle = '#1F2E55'; g.fillRect(0, h * 0.82, w, h * 0.08);                              // navy vest hem band
    g.fillStyle = '#D7DCE0'; g.fillRect(0, h * 0.85, w, h * 0.02);
    g.fillStyle = '#1D4C59'; g.fillRect(0, h * 0.93, w, h * 0.07);
  },
  rory_age11_hoodie(g, w, h) {                       // forest-charcoal hoodie: crimson drawstrings + kangaroo pocket
    g.fillStyle = '#222628'; g.fillRect(0, 0, w, h); weave(g, w, h, 0.05);
    g.fillStyle = '#22302C'; g.fillRect(w * 0.3, 0, w * 0.4, h * 0.1);                          // hood neck
    g.fillStyle = '#C1121F'; for (const x of [0.42, 0.56]) { g.fillRect(w * x, h * 0.06, w * 0.025, h * 0.3); g.fillRect(w * (x - 0.008), h * 0.35, w * 0.04, h * 0.04); }
    g.fillStyle = '#24322E'; g.fillRect(w * 0.22, h * 0.56, w * 0.56, h * 0.3);                 // kangaroo pocket
    g.strokeStyle = '#C1121F'; g.lineWidth = 4; g.strokeRect(w * 0.22, h * 0.56, w * 0.56, h * 0.3);
    g.fillStyle = '#C1121F'; g.fillRect(0, h * 0.93, w, h * 0.07);
  },
};
const SLEEVES = {   // V9: [sleeve, cuff, optional stripe] matched to each character's .glb jacket
  kova_age11_rain: ['#D98A16', '#2B303A'], rory_age11_hoodie: ['#222628', '#B81822'], maren_age16_guild: ['#1B2845', '#1B2845', '#D9A928'],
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
    if (STILLPOINT_SHIRTS[name]) { STILLPOINT_SHIRTS[name](g, w, h); return; }
    g.fillStyle = base; g.fillRect(0, 0, w, h);
    if (band) { g.fillStyle = band; g.fillRect(0, h * 0.48, w, h * 0.1); g.fillRect(0, h * 0.66, w, h * 0.04); }
    if (name.includes('knit')) for (let x = 0; x < w; x += 8) { g.fillStyle = 'rgba(0,0,0,0.08)'; g.fillRect(x, 0, 2, h); }
    g.fillStyle = 'rgba(0,0,0,0.18)'; g.fillRect(0, h * 0.94, w, h * 0.06);
  });
  const sl = SLEEVES[name];
  const sleeve = canvasTex(64, 256, (g, w, h) => {
    g.fillStyle = SKIN; g.fillRect(0, 0, w, h);
    if (sl) {                                          // V9 STILLPOINT: jacket-matched sleeve + cuff (+ stripe), skin hand below
      g.fillStyle = sl[0]; g.fillRect(0, 0, w, h * 0.8); weave(g, w, h * 0.8, 0.05);
      g.fillStyle = sl[1]; g.fillRect(0, h * 0.8, w, h * 0.1);
      if (sl[2]) { g.fillStyle = sl[2]; g.fillRect(0, h * 0.74, w, h * 0.035); }
      g.fillStyle = 'rgba(0,0,0,0.22)'; g.fillRect(0, h * 0.895, w, h * 0.012);
      return;
    }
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

const PANTS = {   // V9 per-character legs: [cloth, seam, boot, sole, accent, kind]
  kova_age11_rain: ['#1E2C4E', '#3A4E7A', '#B07A3A', '#5A3A1C', '#2A3C66', 'cuffed'],
  rory_age11_hoodie: ['#3A3D42', '#2C2F33', '#1C1D20', '#0E0E10', '#B81822', 'joggers'],
  maren_age16_guild: ['#1A2238', '#2A3552', '#24201C', '#121010', '#3A4560', 'cargo'],
};
function pantsTex(outfit) {
  const P = PANTS[outfit]; if (!P) return jeansTex();
  const [cloth, seam, boot, sole, acc, kind] = P;
  return canvasTex(128, 256, (g, w, h) => {
    g.fillStyle = cloth; g.fillRect(0, 0, w, h); weave(g, w, h, 0.05);
    g.strokeStyle = seam; g.lineWidth = 2; g.beginPath(); g.moveTo(w * 0.5, 0); g.lineTo(w * 0.5, h * 0.8); g.stroke();
    const bootTop = kind === 'joggers' ? 0.86 : 0.74;
    if (kind === 'cuffed') { g.fillStyle = acc; g.fillRect(0, h * (bootTop - 0.07), w, h * 0.07); }
    if (kind === 'joggers') { g.fillStyle = 'rgba(0,0,0,0.25)'; g.fillRect(0, h * 0.8, w, h * 0.06); for (let x = 0; x < w; x += 4) { g.fillStyle = 'rgba(255,255,255,0.05)'; g.fillRect(x, h * 0.8, 1, h * 0.06); } }
    if (kind === 'cargo') { stitch(g, w * 0.14, h * 0.4, w * 0.72, h * 0.18); g.fillStyle = 'rgba(0,0,0,0.18)'; g.fillRect(w * 0.14, h * 0.4, w * 0.72, h * 0.04); }
    g.fillStyle = boot; g.fillRect(0, h * bootTop, w, h * (1 - bootTop));
    if (kind === 'cuffed') { g.fillStyle = 'rgba(255,255,255,0.12)'; g.fillRect(0, h * bootTop, w, h * 0.02); }
    if (kind === 'joggers') { g.fillStyle = acc; g.fillRect(w * 0.7, h * 0.9, w * 0.3, h * 0.06); }
    if (kind === 'cargo') { g.fillStyle = 'rgba(255,255,255,0.06)'; for (let y = bootTop; y < 0.94; y += 0.04) g.fillRect(0, h * y, w, 2); }
    g.fillStyle = sole; g.fillRect(0, h * 0.94, w, h * 0.06);
  });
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
  const skin = toy({ color: SKIN, roughness: 0.58, clearcoat: 0.03, clearcoatRoughness: 0.65 });
  const weave = fabricBump();
  const fabric = (map) => rimify(new THREE.MeshPhysicalMaterial({ map, roughness: 0.62, clearcoat: 0.0, bumpMap: weave,
    bumpScale: 0.8 }), 0.05);                       // matte cloth vs shiny toy-plastic skin
  const shirt = crossfade(fabric(shirtTex(outfit)));
  const arm = crossfade(toy({ map: armTex(outfit), roughness: 0.64, clearcoat: 0.02, clearcoatRoughness: 0.70 }));
  if (opts.skin) skin.color.set(opts.skin);
  const legs = fabric(pantsTex(outfit));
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
  parts.kit = /rory/i.test(name) ? 'rory/' : '';
  if (faces['face-shading']) parts.shading = layer(faces['face-shading'], 9, 0.002);   // V9 soft nose/cheek/chin shading
  parts.eyes = layer(faces[parts.kit + (style === 'girl' ? 'eyes-anime_normal' : 'eyes-normal')] || faces['eyes-normal'], 10, 0.004);
  parts.decal = layer(faces['decal-blush_heavy'], 11, 0.007); parts.decal.visible = false;
  parts.mouth = layer(faces['mouth-smile'], 12, 0.010);
  parts.shirtMat = shirt; parts.armMat = arm;

  // real Roblox catalog hair (.glb exported from the V7 .blend files), exact V7 head fit + chest clearance
  const hairGlb = opts.glb?.hair && spGlb(opts.glb.hair);   // STILLPOINT custom .glb hair (authored on the head centre)
  if (hairGlb) { hairGlb.position.y = 0.6; head.add(hairGlb); parts.hair = hairGlb; hairGlb.userData.materials = []; parts.hairGlb = true; }
  else if (hairAsset && !opts.hat) parts.hair = mountHair(head, hairAsset, style, opts.hairTint);   // hats replace hair
  if (parts.hair && opts.hairLift && !parts.hairGlb) parts.hair.position.y += opts.hairLift;   // long-bang assets: keep the eyes readable
  if (parts.hair) parts.hair.userData.baseY = parts.hair.position.y;
  root.userData.bodyMeshes = [torso, headMesh, parts.ArmMeshR, parts.ArmMeshL, parts.LegMeshR, parts.LegMeshL];
  stillpointExtras(root, parts, opts);
  if (!opts.monument) articulate(parts);
  if (opts.scale) root.scale.setScalar(opts.scale);

  root.userData.parts = parts;
  root.rightHandSocket = parts.HandR; root.leftHandSocket = parts.HandL;
  root.rotation.order = 'YXZ';                                      // yaw first, then local lean / sway
  root.userData.bodyMeshes = [torso, headMesh, parts.ArmMeshR, parts.ArmMeshL, parts.LegMeshR, parts.LegMeshL];
  return root;
}

// V9 2-segment R6 limbs: ArmMesh/LegMesh stay the plain 1x2x1 QA meshes (material hidden, geometry + OBB intact). Two
// visual halves render instead: upper half on the mesh, lower half on an Elbow/Knee pivot at the mesh centre; every lower
// child (cuffs, Slate, gloves, hand socket) moves onto the pivot so it bends with the forearm / shin.
function halfGeo(w, h, d, r, lower) {
  const g = new RoundedBoxGeometry(w, h, d, 6, r), uv = g.attributes.uv;
  for (let i = 0; i < uv.count; i++) uv.setY(i, lower ? uv.getY(i) * 0.5 : 0.5 + uv.getY(i) * 0.5);
  return g;
}
function articulate(parts) {
  for (const [kind, joint] of [['Arm', 'Elbow'], ['Leg', 'Knee']]) for (const sd of ['R', 'L']) {
    const m = parts[`${kind}Mesh${sd}`], mat = m.material, r = kind === 'Arm' ? 0.12 : 0.1;
    const up = new THREE.Mesh(halfGeo(1, 1.06, 1, r, false), mat); up.position.y = 0.47; up.castShadow = up.receiveShadow = true;
    const pv = new THREE.Group(); pv.name = `${joint}${sd}`;
    const lo = new THREE.Mesh(halfGeo(0.98, 1.06, 0.98, r, true), mat); lo.position.y = -0.47; lo.castShadow = lo.receiveShadow = true;
    for (const c of [...m.children]) if (c.position.y < -0.05) pv.add(c);
    pv.add(lo); m.add(up, pv);
    if (kind === 'Arm') { const hs = parts[`Hand${sd}`]; hs.position.set(0, -1.05, 0); pv.add(hs); }
    m.material = new THREE.MeshBasicMaterial({ visible: false }); m.castShadow = false;
    parts[`${joint}${sd}`] = pv;
  }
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
      if (seen.has(m) || m.userData.shared) return; seen.add(m);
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
  const p = rig.userData.parts; if (eyes && faces[(p.kit || '') + eyes]) eyes = (p.kit || '') + eyes;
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
const SLATE = { color: '#CBE3F5', roughness: 0.24, metalness: 0.12, clearcoat: 0.3, emissive: '#6EB8E8', emissiveIntensity: 0.22 };   // V9 icy blue-silver crystal
const BRASS = { color: '#C9A24A', roughness: 0.32, metalness: 0.85 };
// arm mesh local space: centre y 0, spans -1 (hand end) .. +1 (shoulder)
const SLATE_SEG = { left_hand: ['L', -0.75, 0.5], left_forearm: ['L', -0.5, 1.0], left_arm: ['L', 0, 2.0], right_hand: ['R', -0.75, 0.5], right_forearm: ['R', -0.5, 1.0], knuckles: ['L', -0.9, 0.2], right_knuckles: ['R', -0.79, 0.40] };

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
  // whole beanie lifted +0.10 studs (V3) so Rory's eyes + brows stay fully visible in closeups and thumbnails
  const top = new THREE.Mesh(dome, knit); top.scale.y = 0.8; top.position.y = 1.18;
  const cuffGeo = new THREE.CylinderGeometry(HEAD_R + 0.1, HEAD_R + 0.1, 0.3, 64, 1, true), cp = cuffGeo.attributes.position;
  for (let i = 0; i < cp.count; i++) { const a = Math.atan2(cp.getZ(i), cp.getX(i)), k = 1 + 0.03 * Math.sign(Math.cos(a * 40)); cp.setX(i, cp.getX(i) * k); cp.setZ(i, cp.getZ(i) * k); }
  cuffGeo.computeVertexNormals();
  const cuff = new THREE.Mesh(cuffGeo, new THREE.MeshPhysicalMaterial({ color: '#A80F1A', roughness: 0.9, side: THREE.DoubleSide })); cuff.position.y = 1.1;  // folded ribbed cuff
  const rim = new THREE.Mesh(new THREE.TorusGeometry(HEAD_R + 0.1, 0.05, 8, 64), knit); rim.rotation.x = Math.PI / 2; rim.position.y = 1.25;
  g.add(top, cuff, rim);
  if (bangs) {                                        // sculpted side-swept locks tucked ABOVE the eyebrow line (y >= 1.0)
    const hair = new THREE.MeshPhysicalMaterial({ color: '#1A1718', roughness: 0.92, metalness: 0.0, clearcoat: 0.0 });
    for (const [x, y, w, h, rz] of [[-0.36, 1.01, 0.28, 0.16, 0.22], [-0.08, 1.03, 0.30, 0.14, 0.10], [0.22, 1.02, 0.32, 0.15, -0.18], [0.42, 1.00, 0.22, 0.17, -0.28]]) {
      const lock = box(w, h, 0.12, hair, 0.04); lock.position.set(x, y, HEAD_R + 0.03); lock.rotation.z = rz; g.add(lock);
    }
  }
  g.traverse((o) => { if (o.isMesh) o.castShadow = o.receiveShadow = true; });
  head.add(g); return g;
}

export function stillPin(scale = 1) {
  const g = new THREE.Group(); g.name = 'still_pin';
  const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.03 * scale, 0.012 * scale, 0.36 * scale, 12), toy(BRASS)); shaft.position.y = -0.1 * scale;
  const collar = new THREE.Mesh(new THREE.CylinderGeometry(0.045 * scale, 0.035 * scale, 0.06 * scale, 12), toy(BRASS)); collar.position.y = 0.07 * scale;
  const headC = new THREE.Mesh(new THREE.CylinderGeometry(0.08 * scale, 0.08 * scale, 0.05 * scale, 6), toy(BRASS)); headC.position.y = 0.12 * scale;  // beveled hex head
  const quartz = new THREE.Mesh(new THREE.OctahedronGeometry(0.065 * scale), new THREE.MeshPhysicalMaterial({ color: '#FFD9A0', roughness: 0.05,
    emissive: '#FF9F1C', emissiveIntensity: 0.9 }));
  quartz.scale.y = 1.3; quartz.position.y = 0.21 * scale; g.add(shaft, collar, headC, quartz); return g;
}

// V4: real 3D layered outfits (children of parts.Torso so they twist & breathe; ArmMeshL/R stay plain meshes)
function add3DOutfitLayers(root, parts, outfit) {
  const g = new THREE.Group(); g.name = `outfit3d_${outfit}`;
  if (outfit === 'kova_age11_rain') {                 // open mustard rain jacket over a charcoal tee
    const coat = new THREE.MeshPhysicalMaterial({ color: '#D98A16', roughness: 0.86, clearcoat: 0.0 });
    const trim = new THREE.MeshPhysicalMaterial({ color: '#2B303A', roughness: 0.90, clearcoat: 0.0 });
    for (const sx of [-1, 1]) {
      const panel = box(0.76, 1.96, 0.12, coat, 0.05); panel.position.set(sx * 0.64, 3.0, 0.51); g.add(panel);
      const pocket = box(0.46, 0.44, 0.08, trim, 0.04); pocket.position.set(sx * 0.64, 2.38, 0.56); g.add(pocket);
      const cuff = box(1.08, 0.24, 1.08, trim, 0.05); cuff.position.y = -0.88; parts[`ArmMesh${sx < 0 ? 'R' : 'L'}`].add(cuff);
    }
    const backCoat = box(2.08, 1.96, 0.12, coat, 0.05); backCoat.position.set(0, 3.0, -0.51); g.add(backCoat);
    const hood = box(1.38, 0.42, 0.44, trim, 0.12); hood.position.set(0, 3.92, -0.44); hood.rotation.x = 0.28; g.add(hood);
    for (const sx of [-1, 1]) { const col = box(0.28, 0.34, 0.22, coat, 0.06); col.position.set(sx * 0.46, 3.96, 0.32); g.add(col); }
    for (const y of [2.45, 2.95, 3.45]) {
      const btn = new THREE.Mesh(new THREE.CylinderGeometry(0.055, 0.055, 0.04, 12), toy(BRASS)); btn.rotation.x = Math.PI / 2; btn.position.set(-0.34, y, 0.58); g.add(btn);
    }
  } else if (outfit === 'rory_age11_hoodie') {        // raised kangaroo pocket, folded hood, crimson drawstrings
    const hoodie = new THREE.MeshPhysicalMaterial({ color: '#222628', roughness: 0.90, clearcoat: 0.0 }), red = new THREE.MeshPhysicalMaterial({ color: '#C1121F', roughness: 0.84, clearcoat: 0.0 });
    const pocket = box(1.26, 0.56, 0.14, hoodie, 0.06); pocket.position.set(0, 2.42, 0.53); g.add(pocket);
    const trim = box(1.30, 0.07, 0.15, red, 0.02); trim.position.set(0, 2.70, 0.53); g.add(trim);
    const hood = box(1.42, 0.44, 0.46, hoodie, 0.14); hood.position.set(0, 3.90, -0.44); hood.rotation.x = 0.25; g.add(hood);
    for (const sx of [-1, 1]) { const str = new THREE.Mesh(new THREE.CylinderGeometry(0.026, 0.026, 0.55, 8), red); str.position.set(sx * 0.2, 3.55, 0.54); g.add(str); }
    for (const sd of ['L', 'R']) { const cuff = box(1.06, 0.2, 1.06, red, 0.05); cuff.position.y = -0.88; parts[`ArmMesh${sd}`].add(cuff); }
  } else if (outfit === 'maren_age16_guild') {        // layered navy Guild vest panels with hi-vis stripes over the teal jacket
    const vest = new THREE.MeshPhysicalMaterial({ color: '#1F3A52', roughness: 0.88, clearcoat: 0.0 });
    const hivis = new THREE.MeshPhysicalMaterial({ color: '#D6A428', roughness: 0.80, clearcoat: 0.0 });
    for (const sx of [-1, 1]) {
      const p = box(0.84, 1.94, 0.13, vest, 0.05); p.position.set(sx * 0.60, 3.0, 0.51); g.add(p);
      const stripe = box(0.22, 1.88, 0.15, hivis, 0.03); stripe.position.set(sx * 0.62, 3.0, 0.52); g.add(stripe);
      const strap = box(0.46, 0.14, 1.12, vest, 0.04); strap.position.set(sx * 0.64, 4.02, 0); g.add(strap);
    }
    const backV = box(2.06, 1.94, 0.13, vest, 0.05); backV.position.set(0, 3.0, -0.51); g.add(backV);
    const belt = box(2.12, 0.22, 1.14, hivis, 0.04); belt.position.set(0, 2.22, 0); g.add(belt);
    const clasp = new THREE.Mesh(new THREE.CylinderGeometry(0.09, 0.09, 0.05, 6), toy(BRASS)); clasp.rotation.x = Math.PI / 2; clasp.position.set(0, 2.22, 0.6); g.add(clasp);
  }
  if (g.children.length) { g.position.y = -3.0; g.traverse((m) => { if (m.isMesh) m.castShadow = m.receiveShadow = true; }); parts.Torso.add(g); parts.outfit3d = g; }
}

function stillpointExtras(root, parts, o) {
  const torsoGlb = !o.monument && o.glb?.torso && spGlb(o.glb.torso);            // custom jacket/hoodie shell over the plain Torso
  if (torsoGlb) { parts.Torso.add(torsoGlb); parts.outfit3d = torsoGlb; }
  else if (!o.monument && o.outfit) add3DOutfitLayers(root, parts, o.outfit);
  if (o.slateSegments?.length) {
    const slate = new THREE.MeshPhysicalMaterial({ ...SLATE, bumpMap: crystalFacets(), bumpScale: 1.4 }); // pale crystalline harbour-frost Slate
    for (const seg of o.slateSegments) {
      const [side, y, h] = SLATE_SEG[seg] || []; if (!side) continue;
      const kn = seg === 'right_knuckles' && spGlb('maren_slate_knuckles');      // 1.12 x 0.48 x 1.12: covers 4 sides + palm face (y -1.03)
      if (kn) { kn.position.y = -0.79; parts.ArmMeshR.add(kn); parts[`slate_${seg}`] = kn; continue; }
      parts[`slate_${seg}`] = cap(parts[`ArmMesh${side}`], y, h, slate, seg.includes('knuckles') ? 0.055 : (seg === 'left_arm' ? 0.02 : 0.035));
    }
  }
  if (o.hairStreak && !parts.hairGlb) {
    const lock = box(0.2, 0.5, 0.12, new THREE.MeshPhysicalMaterial({ color: o.hairStreak.color || '#F4A21A', roughness: 0.84, metalness: 0.0, clearcoat: 0.0 }), 0.05);
    lock.position.set(0.24, 1.12, HEAD_R + 0.16); lock.rotation.z = 0.35; lock.name = 'hair_streak';
    parts.HeadPivot.add(lock); parts.hairStreak = lock;
  }
  const hatGlb = o.hat === 'crimson_beanie' && o.glb?.head && spGlb(o.glb.head);   // matte knit beanie + matte bangs
  if (hatGlb) { hatGlb.position.y = 0.90;   // V9: bangs sit above brows/eyes even in low-angle close-ups
    parts.HeadPivot.add(hatGlb); parts.hat = hatGlb; }
  else if (o.hat === 'crimson_beanie') parts.hat = crimsonBeanie(parts.HeadPivot, o.bangs !== false);
  const acc = new Set(o.accessories || []);
  if (acc.has('red_cord_pin') && !torsoGlb) {                 // kova_jacket.glb already carries the Still-Pin on its red cord
    const V = (x, y, z) => new THREE.Vector3(x, y, z);      // curved crimson lanyard loop over the collar down to the pendant
    const loop = new THREE.CatmullRomCurve3([V(-0.42, 4.0, -0.1), V(-0.4, 3.98, 0.38), V(-0.22, 3.62, 0.55), V(0, 3.32, 0.58),
      V(0.22, 3.62, 0.55), V(0.4, 3.98, 0.38), V(0.42, 4.0, -0.1)]);
    const pinGrp = new THREE.Group(); pinGrp.position.y = -3.0;
    const cord = new THREE.Mesh(new THREE.TubeGeometry(loop, 40, 0.035, 8), toy({ color: '#B3141E', roughness: 0.55 })); cord.castShadow = true; pinGrp.add(cord);
    const pin = stillPin(1.7); pin.position.set(0, 3.16, 0.62); pinGrp.add(pin); parts.Torso.add(pinGrp); parts.chestPin = pin;
  }
  if (acc.has('brass_clamp_brace')) parts.brace = cap(parts.ArmMeshL, -0.25, 0.2, toy(BRASS), 0.1);
  if (acc.has('white_gloves')) { const wg = toy({ color: '#F7F7F5', roughness: 0.5 }); parts.gloves = ['L', 'R'].map((sd) => cap(parts[`ArmMesh${sd}`], -0.78, 0.44, wg, 0.04)); }
  if (acc.has('guild_badge')) {
    const b = new THREE.Mesh(new THREE.CylinderGeometry(0.16, 0.16, 0.04, 20), toy({ ...BRASS, color: '#E9C435' }));
    b.rotation.x = Math.PI / 2; b.position.set(-0.5, 0.55, 0.62); parts.Torso.add(b);
  }
  if (o.monument) {
    const stMap = slateTex('#464B52'); const stone = new THREE.MeshPhysicalMaterial({ color: '#ffffff', roughness: 0.96, metalness: 0.02, clearcoat: 0.0, map: stMap, bumpMap: stMap, bumpScale: 0.09 });
    for (const m of root.userData.bodyMeshes) m.material = stone;
    parts.shirtMat = parts.armMat = crossfade(toy({ color: '#4C5158' }));   // setOutfit() targets: off-body, so outfits never repaint the statue
    (parts.hair?.userData.materials || []).forEach((m) => { m.map = null; m.color.set('#4C5158'); m.roughness = 0.95; m.clearcoat = 0; m.needsUpdate = true; });
    parts.eyes.visible = parts.mouth.visible = false; if (parts.shading) parts.shading.visible = false;
    const statue = spGlb('pier9_monument');                                     // sculpted basalt statue, y 0 .. 5.72 (rig space)
    if (statue) {
      root.add(statue); parts.statue = statue;
      for (const m of root.userData.bodyMeshes) m.visible = false;              // kept in bodyMeshes for OBB / framing
      if (parts.hair) parts.hair.visible = false;
    }
    const eyeMask = canvasTex(128, 96, (g, w, h) => { g.fillStyle = '#000'; g.fillRect(0, 0, w, h); g.filter = 'blur(3px)'; g.fillStyle = '#fff';
      g.beginPath(); g.roundRect(8, 8, w - 16, h - 16, 30); g.fill(); }); eyeMask.colorSpace = THREE.NoColorSpace;   // V9 rounded, soft-edged eye glow
    const glow = new THREE.MeshBasicMaterial({ color: '#FF9F1C', transparent: true, opacity: 0, toneMapped: false, depthWrite: false, alphaMap: eyeMask });
    const sockets = statue ? ['EyeSocket_R', 'EyeSocket_L'].map((n) => statue.getObjectByName(n)) : [];
    statue?.traverse((o) => { if (!o.isMesh || [o.material].flat()[0].name !== 'EyeSocketDark') return;   // recess walls: warm basalt, glow-lit
      parts.socketMat = parts.socketMat || Object.assign(o.material.clone(), { name: 'EyeSocketWarm' }); parts.socketMat.color.set('#3A302A'); o.material = parts.socketMat; });
    parts.monumentEyes = [-0.21, 0.21].map((x, i) => { const e = new THREE.Mesh(new THREE.PlaneGeometry(0.17, 0.11), glow);   // two distinct eye slots
      e.position.set(x, 0.66, HEAD_R + 0.014);
      if (sockets[i]) {                                                         // sit the glow just proud of the recessed socket floor
        statue.updateMatrixWorld(true); const b = new THREE.Box3().setFromObject(sockets[i]), c = b.getCenter(new THREE.Vector3()), sz = b.getSize(new THREE.Vector3());
        e.position.set(c.x, c.y - parts.HeadPivot.position.y, b.max.z + 0.044); e.scale.set(Math.max(0.18, sz.x * 0.80) / 0.17, Math.max(0.12, sz.y * 0.80) / 0.11, 1);   // V9: inset to 80% of the socket
      }
      e.renderOrder = 13; parts.HeadPivot.add(e); return e; });
    const socket = toy({ color: '#16181C', roughness: 1, metalness: 0, clearcoat: 0 });              // dark recessed sockets behind the glow
    if (!statue) for (const x of [-0.21, 0.21]) { const s = new THREE.Mesh(new THREE.PlaneGeometry(0.23, 0.16), socket); s.position.set(x, 0.66, HEAD_R + 0.008); parts.HeadPivot.add(s); }
    if (!statue) for (const sx of [-1, 1]) {                                                 // sculpted coat lapels + collar in the same stone
      const lap = box(0.42, 1.0, 0.1, stone, 0.04); lap.position.set(sx * 0.34, 3.45, 0.54); lap.rotation.z = sx * 0.32; root.add(lap);
      const col = box(0.5, 0.3, 0.3, stone, 0.06); col.position.set(sx * 0.5, 4.02, 0.2); root.add(col);
    }
    const moss = toy({ color: '#4E5E3A', roughness: 1, metalness: 0, clearcoat: 0 });                 // weathering moss creeping up the base
    if (!statue) for (const sd of ['L', 'R']) { const m = box(1.04, 0.32, 1.04, moss, 0.05); m.position.y = -0.86; parts[`LegMesh${sd}`].add(m); }
    const big = new THREE.Group(); big.name = 'master_pin';                 // giant brass pin gripped in both blocky hands
    const shaft = new THREE.Mesh(new THREE.CylinderGeometry(0.26, 0.1, 2.9, 16), toy(BRASS)); shaft.position.y = 1.45;    // thick; top at waist/chest, face clear
    const top = new THREE.Mesh(new THREE.CylinderGeometry(0.5, 0.5, 0.26, 6), toy(BRASS)); top.position.y = 2.95;
    big.add(shaft, top); big.position.set(0, -0.7, 1.2);   // V9: lowered 0.7 so the hex top clears s14 close-ups root.add(big); parts.masterPin = big;
  }
}

export function setMonumentEyes(rig, intensity) {
  const e = rig.userData.parts.monumentEyes; if (!e) return;
  const k = Math.max(0, Math.min(1, intensity));
  e[0].material.opacity = Math.min(1, k * 1.6); e[0].material.color.set('#FFB54D').multiplyScalar(1 + 6 * k);   // bold HDR glow -> blooms
  const sock = rig.userData.parts.socketMat;                     // recess walls warm with the glow: no false black frame
  if (sock) { sock.emissive.set('#FF8A1C'); sock.emissiveIntensity = 0.04 + 0.35 * k; }   // V9: dimmer walls, no lit polygon slivers
}
