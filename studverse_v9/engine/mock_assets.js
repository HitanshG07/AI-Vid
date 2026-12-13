// --mock-assets ONLY: in-memory beveled stand-ins that match the real asset contract
// (named hub nodes + CAM_* anchors + MARK_* marks, rig_studverse_master bones + FaceArc, the 8 bank clips, 4 hero props).
// ponytail: blocky rigid-part rigs (meshes parented to bones), swapped for the skinned Blender .glb cast once delivered.
import * as THREE from 'three';
import { RoundedBoxGeometry } from 'three/examples/jsm/geometries/RoundedBoxGeometry.js';
import { rng } from './face_compositor.js';

const V = (x, y, z) => new THREE.Vector3(x, y, z);
const BANK_HIP_Y = 0.80;

// ---------- materials / textures ----------
function canvasTex(size, draw, repeat = [1, 1], srgb = true) {
  const c = document.createElement('canvas'); c.width = c.height = size;
  draw(c.getContext('2d'), size);
  const t = new THREE.CanvasTexture(c);
  t.wrapS = t.wrapT = THREE.RepeatWrapping; t.repeat.set(...repeat); t.anisotropy = 8;
  if (srgb) t.colorSpace = THREE.SRGBColorSpace;
  return t;
}
function noiseTex(base, spread, seed, repeat, streaks = false) {
  const r = rng(seed);
  return canvasTex(256, (c, s) => {
    c.fillStyle = base; c.fillRect(0, 0, s, s);
    for (let i = 0; i < 2600; i++) {
      const v = (r() - 0.5) * spread;
      c.fillStyle = v > 0 ? `rgba(255,255,255,${v})` : `rgba(0,0,0,${-v})`;
      if (streaks) c.fillRect(0, r() * s, s, 1 + r() * 3); else c.fillRect(r() * s, r() * s, 1 + r() * 3, 1 + r() * 3);
    }
  }, repeat);
}
const mat = (color, rough = 0.7, metal = 0, extra = {}) => new THREE.MeshStandardMaterial({ color, roughness: rough, metalness: metal, ...extra });
function box(w, h, d, m, r = 0.02) {
  const mesh = new THREE.Mesh(new RoundedBoxGeometry(w, h, d, 2, Math.min(r, w / 2.1, h / 2.1, d / 2.1)), m);
  mesh.castShadow = mesh.receiveShadow = true;
  return mesh;
}
const at = (o, x, y, z, name) => { o.position.set(x, y, z); if (name) o.name = name; return o; };
const collider = (o, name) => { o.name = name; o.userData.collider = true; return o; };
function textTex(lines, { bg = '#00000000', fg = '#111', font = 'bold 64px Arial', size = 512, align = 'center' } = {}) {
  return canvasTex(size, (c, s) => {
    c.fillStyle = bg; c.fillRect(0, 0, s, s);
    c.fillStyle = fg; c.font = font; c.textAlign = align; c.textBaseline = 'middle';
    lines.forEach((l, i) => c.fillText(l.text, l.x ?? s / 2, l.y ?? (s / (lines.length + 1)) * (i + 1)));
  });
}

// ---------- anchors ----------
function anchor(group, name, eye, target, fov) {
  const o = new THREE.Object3D();
  o.name = name; o.position.copy(eye);
  o.quaternion.setFromRotationMatrix(new THREE.Matrix4().lookAt(eye, target, V(0, 1, 0)));
  o.userData.fov = fov;
  group.add(o);
}
function mark(group, name, x, z, yaw) {
  const o = new THREE.Object3D(); o.name = name; o.position.set(x, 0, z); o.rotation.y = yaw; group.add(o);
}

// ---------- hub ----------
export function buildHub(layout) {
  const hub = new THREE.Group(); hub.name = 'hub_anchor4_ep01';
  const wood = mat('#ffffff', 0.62, 0, { map: noiseTex('#8A5A36', 0.18, 1, [3, 3], true) });
  const floorWood = mat('#ffffff', 0.55, 0, { map: noiseTex('#6E4A2E', 0.2, 2, [6, 5], true) });
  const wall = mat('#E9D9BE', 0.85);
  const wallExt = mat('#C9B48E', 0.9, 0, { map: noiseTex('#C2A97F', 0.12, 3, [4, 2]) });
  const asphalt = mat('#ffffff', 0.92, 0, { map: noiseTex('#3A3A3D', 0.25, 4, [6, 14]) });
  const concrete = mat('#ffffff', 0.9, 0, { map: noiseTex('#9C968C', 0.15, 5, [8, 2]) });

  // --- Node 2: Sora's 24-hour corner store (x -5..5, z -4..4) ---
  const store = new THREE.Group(); store.name = 'node_corner_store'; hub.add(store);
  store.add(at(box(10, 0.1, 8, floorWood, 0.01), 0, -0.05, 0, 'store_floor'));
  store.add(at(box(10, 0.15, 8.4, mat('#D8CBB4', 0.9), 0.01), 0, 3.3, 0, 'store_ceiling'));
  store.add(collider(at(box(10.4, 3.4, 0.2, wall), 0, 1.65, -4.1), 'COL_wall_back'));
  store.add(collider(at(box(0.2, 3.4, 8.2, wall), -5.1, 1.65, 0), 'COL_wall_left'));
  store.add(collider(at(box(0.2, 3.4, 8.2, wall), 5.1, 1.65, 0), 'COL_wall_right'));
  // Front wall at z=4: window x -3.5..0.5, door x 1.3..2.7.
  const front = (x0, x1, y0, y1, name) => store.add(collider(at(box(x1 - x0, y1 - y0, 0.2, wallExt), (x0 + x1) / 2, (y0 + y1) / 2, 4.1), name));
  front(-5.2, -3.5, 0, 3.4, 'COL_front_a'); front(-3.5, 0.5, 0, 0.9, 'COL_front_sill'); front(-3.5, 0.5, 2.4, 3.4, 'COL_front_head');
  front(0.5, 1.3, 0, 3.4, 'COL_front_b'); front(1.3, 2.7, 2.3, 3.4, 'COL_front_door_head'); front(2.7, 5.2, 0, 3.4, 'COL_front_c');
  const glass = new THREE.MeshPhysicalMaterial({ color: '#CFE6F0', roughness: 0.05, transmission: 0.0, transparent: true, opacity: 0.18, metalness: 0 });
  const pane = at(new THREE.Mesh(new THREE.PlaneGeometry(4, 1.5), glass), -1.5, 1.65, 4.1, 'window_glass');
  pane.userData.noOcclude = true; store.add(pane);
  const door = at(box(1.3, 2.25, 0.05, glass, 0.01), 2.0, 1.14, 4.5, 'glass_door'); door.rotation.y = -1.1; door.position.x = 2.6; door.userData.noOcclude = true; store.add(door);
  const bell = at(new THREE.Mesh(new THREE.SphereGeometry(0.06, 16, 8, 0, Math.PI * 2, 0, Math.PI / 2), mat('#C9A34A', 0.3, 1)), 1.45, 2.22, 3.9, 'door_bell'); bell.rotation.x = Math.PI; store.add(bell);
  const sign = at(new THREE.Mesh(new THREE.PlaneGeometry(3.2, 0.7), mat('#ffffff', 0.5, 0, { map: textTex([{ text: "SORA'S  24H" }], { bg: '#1F5E57', fg: '#FFE7B0', font: 'bold 120px Arial', size: 1024 }), emissive: '#ffffff', emissiveIntensity: 0.15 })), 0.6, 2.85, 4.22, 'store_sign');
  sign.material.map.repeat.set(1, 1); sign.material.emissiveMap = sign.material.map; store.add(sign);

  // Counter (top at 0.8), stools, back shelves with instanced cans.
  store.add(collider(at(box(4.0, 0.76, 0.7, mat('#5A3B26', 0.7)), -1.2, 0.38, -1.0), 'COL_counter'));
  store.add(at(box(4.1, 0.05, 0.78, wood, 0.01), -1.2, 0.785, -1.0, 'counter_top'));
  for (const [x, n] of [[0.55, 'COL_stool_a'], [-3.0, 'COL_stool_b']]) {
    const st = new THREE.Group(); st.name = n; st.userData.collider = true;
    st.add(at(new THREE.Mesh(new THREE.CylinderGeometry(0.2, 0.2, 0.06, 20), wood), 0, 0.66, 0));
    st.add(at(new THREE.Mesh(new THREE.CylinderGeometry(0.04, 0.06, 0.64, 10), mat('#2B2B2B', 0.4, 0.8)), 0, 0.32, 0));
    st.traverse((o) => { o.castShadow = o.receiveShadow = true; });
    store.add(at(st, x, 0, -0.15));
  }
  const shelf = new THREE.Group(); shelf.name = 'COL_shelves'; shelf.userData.collider = true;
  for (let i = 0; i < 4; i++) shelf.add(at(box(3.4, 0.04, 0.45, wood, 0.01), 0, 0.4 + i * 0.55, 0));
  shelf.add(at(box(0.05, 2.2, 0.45, wood, 0.01), -1.7, 1.1, 0)); shelf.add(at(box(0.05, 2.2, 0.45, wood, 0.01), 1.7, 1.1, 0));
  const can = new THREE.CylinderGeometry(0.05, 0.05, 0.14, 14);
  const cols = ['#C0392B', '#E6B422', '#2E86C1', '#27AE60', '#F0F0F0', '#8E44AD'];
  const cans = new THREE.InstancedMesh(can, mat('#ffffff', 0.35, 0.6), 4 * 26);
  const r = rng(9), m4 = new THREE.Matrix4();
  for (let i = 0; i < 4; i++) for (let j = 0; j < 26; j++) {
    m4.makeTranslation(-1.6 + j * 0.125, 0.49 + i * 0.55, (r() - 0.5) * 0.1);
    cans.setMatrixAt(i * 26 + j, m4); cans.setColorAt(i * 26 + j, new THREE.Color(cols[(r() * cols.length) | 0]));
  }
  cans.castShadow = true; shelf.add(cans);
  store.add(at(shelf, 2.7, 0, -3.72));
  // Kitchen doorframe with painted height marks.
  store.add(at(box(1.0, 2.2, 0.05, mat('#1C1612', 0.95), 0.01), -3.6, 1.1, -3.98, 'kitchen_doorway'));
  const markTex = textTex([{ text: '— Niko 11', y: 150 }, { text: '— Niko 10', y: 210 }, { text: '— Niko 9', y: 270 }], { bg: '#F2E6CF', fg: '#3A2A1C', font: 'bold 34px Arial', align: 'left', size: 512 });
  for (const x of [-4.17, -3.03]) store.add(at(box(0.14, 2.3, 0.12, mat('#ffffff', 0.7, 0, { map: x < -4 ? markTex : null, color: '#F2E6CF' }), 0.01), x, 1.15, -3.95));
  // Warm hanging lamps (interior is lit by these + window light).
  for (const x of [-2.0, 1.5]) {
    const shade = at(new THREE.Mesh(new THREE.ConeGeometry(0.28, 0.25, 20, 1, true), mat('#2E2A26', 0.5, 0.6, { side: THREE.DoubleSide })), x, 2.75, -0.8);
    const bulb = at(new THREE.Mesh(new THREE.SphereGeometry(0.07, 12, 8), mat('#FFD49A', 1, 0, { emissive: '#FFC47A', emissiveIntensity: 6 })), x, 2.66, -0.8);
    bulb.userData.noShadow = true; bulb.castShadow = false;
    store.add(shade, bulb);
  }

  // --- Street from the store to the Seam ---
  hub.add(at(box(8, 0.06, 18.6, asphalt, 0.005), 0, -0.03, 13.1, 'town_road_mesh'));
  hub.add(at(box(2.2, 0.16, 18.6, concrete, 0.02), 5.1, 0.0, 13.1, 'sidewalk_r'));
  hub.add(at(box(2.2, 0.16, 18.6, concrete, 0.02), -5.1, 0.0, 13.1, 'sidewalk_l'));
  for (let z = 6; z < 22; z += 3) hub.add(at(box(0.15, 0.005, 1.4, mat('#E8D9A0', 0.6), 0.002), 0, 0.005, z, 'lane_mark'));
  hub.add(at(box(80, 0.04, 30, mat('#ffffff', 0.95, 0, { map: noiseTex('#7C6E4E', 0.2, 6, [20, 8]) }), 0.005), 0, -0.07, 10, 'town_ground'));

  // --- Node 1: the Seam checkpoint ---
  const seam = new THREE.Group(); seam.name = 'node_seam_checkpoint'; hub.add(seam);
  const fence = new THREE.Group(); fence.name = 'seam_fence'; seam.add(fence);
  const linkTex = canvasTex(128, (c, s) => {
    c.clearRect(0, 0, s, s); c.strokeStyle = '#B9BEC2'; c.lineWidth = 5;
    c.beginPath(); c.moveTo(0, 0); c.lineTo(s, s); c.moveTo(s, 0); c.lineTo(0, s); c.stroke();
  }, [64, 10]);
  const mesh = new THREE.Mesh(new THREE.PlaneGeometry(16, 2.4), mat('#ffffff', 0.45, 0.8, { map: linkTex, alphaTest: 0.5, side: THREE.DoubleSide }));
  mesh.name = 'chainlink'; mesh.userData.noOcclude = true; mesh.castShadow = true;
  fence.add(at(mesh, 0, 1.2, 22.0));
  const post = mat('#8D9196', 0.4, 0.9);
  for (let x = -8; x <= 8; x += 2) fence.add(at(new THREE.Mesh(new THREE.CylinderGeometry(0.035, 0.035, 2.5, 10), post), x, 1.25, 22.0));
  fence.add(at(new THREE.Mesh(new THREE.CylinderGeometry(0.02, 0.02, 16, 8), post), 0, 2.45, 22.0)).children.at(-1).rotation.z = Math.PI / 2;
  fence.traverse((o) => { o.castShadow = true; });
  seam.add(collider(at(new THREE.Mesh(new THREE.BoxGeometry(16, 2.4, 0.06), new THREE.MeshBasicMaterial({ visible: false })), 0, 1.2, 22.0), 'COL_fence'));
  // Sheared asphalt edge just before the fence.
  const shear = at(box(8, 0.12, 0.5, mat('#2F2F31', 0.95), 0.01), 0, -0.02, 22.45, 'road_shear'); shear.rotation.z = 0.03; seam.add(shear);
  const booth = new THREE.Group(); booth.name = 'COL_guard_booth'; booth.userData.collider = true;
  booth.add(at(box(2, 2.4, 2, mat('#D7D2C4', 0.8), 0.05), 0, 1.2, 0));
  booth.add(at(box(2.2, 0.15, 2.2, mat('#5B6B4B', 0.7), 0.04), 0, 2.47, 0));
  booth.add(at(new THREE.Mesh(new THREE.PlaneGeometry(1.4, 0.7), mat('#2A3540', 0.1, 0.3)), 0, 1.5, 1.01));
  booth.traverse((o) => { o.castShadow = o.receiveShadow = true; });
  seam.add(at(booth, -5.4, 0, 19.2));
  const lamp = new THREE.Group(); lamp.name = 'COL_sodium_lamp'; lamp.userData.collider = true;
  lamp.add(at(new THREE.Mesh(new THREE.CylinderGeometry(0.06, 0.08, 5, 10), post), 0, 2.5, 0));
  lamp.add(at(box(0.9, 0.08, 0.08, post, 0.01), -0.4, 4.95, 0));
  const head = at(box(0.4, 0.12, 0.25, mat('#FFB45A', 1, 0, { emissive: '#FF9A2E', emissiveIntensity: 4 }), 0.03), -0.8, 4.88, 0); head.castShadow = false;
  lamp.add(head);
  seam.add(at(lamp, 4.2, 0, 20.2));

  // --- Named nodes from the shared layout (same file the Blender builder reads) ---
  for (const [n, [eye, target, fov]] of Object.entries(layout.cams)) anchor(hub, n, V(...eye), V(...target), fov);
  for (const [n, [x, z, yaw]] of Object.entries(layout.marks)) mark(hub, n, x, z, yaw);
  for (const [n, [x, y, z, yaw]] of Object.entries(layout.props)) { const o = new THREE.Object3D(); o.name = n; o.position.set(x, y, z); o.rotation.y = yaw; hub.add(o); }
  for (const [n, p] of Object.entries(layout.nodes)) if (!hub.getObjectByName(n)) { const o = new THREE.Object3D(); o.name = n; o.position.set(...p); hub.add(o); }
  for (const [n, [x, y, z, color, intensity, distance]] of Object.entries(layout.lights)) { const o = new THREE.Object3D(); o.name = n; o.position.set(x, y, z); Object.assign(o.userData, { color, intensity, distance }); hub.add(o); }

  hub.traverse((o) => { if (o.isMesh && o.castShadow === false && !o.userData.noShadow) { o.castShadow = true; o.receiveShadow = true; } });
  return hub;
}

// ---------- parcel backdrop: 40-ft red-rock canyon ----------
export function buildParcel() {
  const g = new THREE.Group(); g.name = 'parcel_canyon';
  const strata = canvasTex(512, (c, s) => {
    const r = rng(77);
    for (let y = 0; y < s; y += 4) { const k = 0.75 + r() * 0.3; c.fillStyle = `rgb(${(178 * k) | 0},${(86 * k) | 0},${(52 * k) | 0})`; c.fillRect(0, y, s, 4 + r() * 6); }
  }, [4, 2]);
  const rock = mat('#ffffff', 0.92, 0, { map: strata });
  g.add(at(box(80, 0.05, 40, mat('#ffffff', 0.96, 0, { map: noiseTex('#A4603A', 0.25, 8, [20, 10]) }), 0.01), 0, -0.04, 20, 'canyon_floor'));
  const cliffGeo = new THREE.PlaneGeometry(90, 18, 90, 18);
  const p = cliffGeo.attributes.position, r = rng(5);
  for (let i = 0; i < p.count; i++) {
    const x = p.getX(i), y = p.getY(i);
    p.setZ(i, Math.sin(x * 0.35) * 1.2 + Math.sin(x * 1.3 + y) * 0.4 + (r() - 0.5) * 0.35);
    if (y > 8.5) p.setY(i, y + Math.sin(x * 0.7) * 1.2 + (r() - 0.5) * 0.8 - 2);
  }
  cliffGeo.computeVertexNormals();
  const cliff = at(new THREE.Mesh(cliffGeo, rock), 0, 9, 12.5, 'canyon_cliff'); cliff.rotation.y = Math.PI; cliff.castShadow = cliff.receiveShadow = true; g.add(cliff);
  for (let i = 0; i < 14; i++) {
    const s = 0.4 + r() * 1.6;
    const b = at(new THREE.Mesh(new THREE.DodecahedronGeometry(s, 0), rock), (r() - 0.5) * 24, s * 0.4, 3 + r() * 8, 'boulder');
    b.rotation.set(r() * 3, r() * 3, r() * 3); b.castShadow = b.receiveShadow = true; g.add(b);
  }
  return g;
}

// ---------- characters on the master rig ----------
const CAST = {
  niko: { h: 1.3, kid: true, skin: '#E8B48C', top: '#E07B39', bottom: '#3B4A6B', shoes: '#F4F4F4', hair: '#2B1B14', coat: '#C96A2E', bag: '#7A5230' },
  sora: { h: 1.62, skin: '#D9A07A', top: '#2F8F83', bottom: '#2E2E38', shoes: '#4A3B30', hair: '#1A1210', coat: '#26756B', pony: true },
  hale: { h: 1.85, skin: '#B9805C', top: '#5E6B3A', bottom: '#4A3F33', shoes: '#2A221C', hair: '#8C8C8C', coat: '#4F5A30', cap: '#2E3B2E' },
};

export function buildCharacter(id) {
  const c = CAST[id] ?? CAST.sora;
  const s = c.h / 1.6, hs = c.kid ? 1.18 : 1; // kids get a bigger head
  const root = new THREE.Group(); root.name = id;
  const bone = (name, parent, x, y, z) => { const b = new THREE.Bone(); b.name = name; b.position.set(x * s, y * s, z * s); (parent || root).add(b); return b; };
  const B = {};
  B.Hips = bone('Hips', null, 0, BANK_HIP_Y, 0);
  B.Spine = bone('Spine', B.Hips, 0, 0.08, 0); B.Spine1 = bone('Spine1', B.Spine, 0, 0.12, 0); B.Spine2 = bone('Spine2', B.Spine1, 0, 0.12, 0);
  B.Neck = bone('Neck', B.Spine2, 0, 0.16, 0); B.Head = bone('Head', B.Neck, 0, 0.06, 0);
  for (const [S, x] of [['Left', 1], ['Right', -1]]) {
    B[`${S}Shoulder`] = bone(`${S}Shoulder`, B.Spine2, 0.06 * x, 0.11, 0);
    B[`${S}Arm`] = bone(`${S}Arm`, B[`${S}Shoulder`], 0.15 * x, 0, 0);
    B[`${S}ForeArm`] = bone(`${S}ForeArm`, B[`${S}Arm`], 0, -0.27, 0);
    B[`${S}Hand`] = bone(`${S}Hand`, B[`${S}ForeArm`], 0, -0.25, 0);
    B[`${S}UpLeg`] = bone(`${S}UpLeg`, B.Hips, 0.1 * x, -0.04, 0);
    B[`${S}Leg`] = bone(`${S}Leg`, B[`${S}UpLeg`], 0, -0.36, 0);
    B[`${S}Foot`] = bone(`${S}Foot`, B[`${S}Leg`], 0, -0.34, 0);
    B[`${S}ToeBase`] = bone(`${S}ToeBase`, B[`${S}Foot`], 0, -0.04, 0.1);
  }
  B.CoatHem = bone('CoatHem', B.Hips, 0, 0.0, -0.125);
  B.BagStrap = bone('BagStrap', B.Spine2, -0.12, 0.08, -0.13);
  for (const [n, p, y, z] of [['HandSocketR', 'RightHand', -0.06, 0], ['HandSocketL', 'LeftHand', -0.06, 0], ['HeadSocket', 'Head', 0.34, 0], ['BackSocket', 'Spine2', 0, -0.14]]) {
    const o = new THREE.Object3D(); o.name = n; o.position.set(0, y * s, z * s); B[p].add(o);
  }
  const M = { skin: mat(c.skin, 0.55), top: mat(c.top, 0.8), bottom: mat(c.bottom, 0.85), shoes: mat(c.shoes, 0.6), hair: mat(c.hair, 0.7), coat: mat(c.coat, 0.85) };
  const part = (b, w, h, d, m, y, z = 0, x = 0) => { const p = box(w * s, h * s, d * s, m, 0.03 * s); p.position.set(x * s, y * s, z * s); B[b].add(p); return p; };
  part('Hips', 0.38, 0.17, 0.23, M.bottom, -0.02);
  part('Spine1', 0.42, 0.42, 0.25, M.top, 0.1);
  part('Spine2', 0.44, 0.14, 0.26, M.top, 0.06);
  part('Neck', 0.12, 0.1, 0.12, M.skin, 0.03);
  for (const S of ['Left', 'Right']) {
    part(`${S}Arm`, 0.13, 0.3, 0.13, M.top, -0.13);
    part(`${S}ForeArm`, 0.12, 0.26, 0.12, M.top, -0.12);
    part(`${S}Hand`, 0.1, 0.11, 0.1, M.skin, -0.05);
    part(`${S}UpLeg`, 0.17, 0.38, 0.18, M.bottom, -0.18);
    part(`${S}Leg`, 0.155, 0.34, 0.165, M.bottom, -0.17);
    part(`${S}Foot`, 0.17, 0.08, 0.27, M.shoes, -0.025, 0.045);
  }
  // Head (skin) + FaceArc + hair.
  const head = box(0.36 * s * hs, 0.34 * s * hs, 0.33 * s * hs, M.skin, 0.06 * s * hs); head.position.y = 0.15 * s * hs; head.name = `${id}_head`; B.Head.add(head);
  const fw = 0.33 * s * hs, fh = 0.31 * s * hs;
  const faceGeo = new THREE.PlaneGeometry(fw, fh, 16, 8);
  const fp = faceGeo.attributes.position;
  for (let i = 0; i < fp.count; i++) { const x = fp.getX(i) / (fw / 2); fp.setZ(i, -0.035 * s * hs * x * x); }
  faceGeo.computeVertexNormals();
  const face = new THREE.Mesh(faceGeo, new THREE.MeshStandardMaterial({ transparent: true, roughness: 0.55, polygonOffset: true, polygonOffsetFactor: -2 }));
  face.name = 'FaceArc'; face.position.set(0, 0.14 * s * hs, 0.167 * s * hs + 0.002); face.castShadow = false; face.userData.noShadow = true; face.userData.noOcclude = true;
  B.Head.add(face);
  const hair = box(0.38 * s * hs, 0.11 * s * hs, 0.35 * s * hs, M.hair, 0.04 * s); hair.position.set(0, 0.33 * s * hs, -0.005); B.Head.add(hair);
  const back = box(0.38 * s * hs, 0.26 * s * hs, 0.08 * s * hs, M.hair, 0.03 * s); back.position.set(0, 0.2 * s * hs, -0.15 * s * hs); B.Head.add(back);
  if (c.pony) { const p = box(0.1 * s, 0.26 * s, 0.1 * s, M.hair, 0.04 * s); p.position.set(0, 0.16 * s, -0.24 * s); p.rotation.x = 0.35; B.Head.add(p); }
  if (c.cap) { const cap = box(0.4 * s, 0.09 * s, 0.37 * s, mat(c.cap, 0.7), 0.03 * s); cap.position.set(0, 0.37 * s, 0); B.Head.add(cap); const brim = box(0.34 * s, 0.025 * s, 0.14 * s, mat(c.cap, 0.7), 0.01 * s); brim.position.set(0, 0.33 * s, 0.22 * s); B.Head.add(brim); }
  // Spring-driven secondary parts.
  const hem = box(0.4 * s, 0.24 * s, 0.03 * s, M.coat, 0.01 * s); hem.position.y = -0.1 * s; B.CoatHem.add(hem);
  if (c.bag) { const bag = box(0.22 * s, 0.24 * s, 0.08 * s, mat(c.bag, 0.75), 0.03 * s); bag.position.set(0, -0.32 * s, 0); B.BagStrap.add(bag); }
  root.traverse((o) => { if (o.isMesh && !o.userData.noShadow) { o.castShadow = o.receiveShadow = true; } });
  root.userData.skin = c.skin;
  return root;
}

// ---------- animation bank (procedural keyframes on the master bone names) ----------
const ANIM_BONES = ['Hips', 'Spine', 'Spine1', 'Spine2', 'Neck', 'Head',
  ...['Left', 'Right'].flatMap((S) => [`${S}Shoulder`, `${S}Arm`, `${S}ForeArm`, `${S}Hand`, `${S}UpLeg`, `${S}Leg`, `${S}Foot`, `${S}ToeBase`])];
const TAU = Math.PI * 2;

function makeClip(name, duration, fps, fn) {
  const n = Math.round(duration * fps) + 1, times = new Float32Array(n);
  const q = Object.fromEntries(ANIM_BONES.map((b) => [b, new Float32Array(n * 4)]));
  const hip = new Float32Array(n * 3), e = new THREE.Euler(), qq = new THREE.Quaternion();
  for (let i = 0; i < n; i++) {
    const t = (i / (n - 1)) * duration; times[i] = t;
    const pose = fn(t, t / duration);
    for (const b of ANIM_BONES) { const r = pose[b] || [0, 0, 0]; qq.setFromEuler(e.set(r[0], r[1], r[2], 'XYZ')); qq.toArray(q[b], i * 4); }
    hip.set([pose.hipX ?? 0, BANK_HIP_Y + (pose.hipY ?? 0), 0], i * 3);
  }
  const tracks = ANIM_BONES.map((b) => new THREE.QuaternionKeyframeTrack(`${b}.quaternion`, times, q[b]));
  tracks.push(new THREE.VectorKeyframeTrack('Hips.position', times, hip));
  return new THREE.AnimationClip(name, duration, tracks);
}
const relaxedArms = (sw = 0) => ({
  LeftArm: [0.04 + sw, 0, 0.13], RightArm: [0.04 - sw, 0, -0.13],
  LeftForeArm: [-0.28, 0, 0.02], RightForeArm: [-0.28, 0, -0.02],
});
function walk(ph, { stride, knee, arm, bounce, lean = 0.04 }) {
  const a = Math.sin(ph * TAU), b = Math.sin(ph * TAU + Math.PI);
  return {
    hipY: -bounce + Math.abs(Math.cos(ph * TAU)) * bounce,
    Spine: [lean, 0, 0], Spine1: [0, 0.07 * a, 0], Head: [-0.03, -0.05 * a, 0],
    LeftUpLeg: [-stride * a, 0, 0.02], RightUpLeg: [-stride * b, 0, -0.02],
    LeftLeg: [knee * Math.max(0, Math.sin(ph * TAU - 0.9)) + 0.08, 0, 0], RightLeg: [knee * Math.max(0, Math.sin(ph * TAU + Math.PI - 0.9)) + 0.08, 0, 0],
    LeftFoot: [0.15 * a, 0, 0], RightFoot: [0.15 * b, 0, 0],
    LeftArm: [arm * b, 0, 0.16], RightArm: [arm * a, 0, -0.16],
    LeftForeArm: [-0.45 - 0.2 * Math.max(0, b), 0, 0], RightForeArm: [-0.45 - 0.2 * Math.max(0, a), 0, 0],
  };
}

export function buildBank() {
  const fps = 30;
  const clips = [
    makeClip('relaxed_idle', 4, fps, (t, ph) => {
      const s = Math.sin(ph * TAU);
      return { hipX: 0.012 * s, Spine: [0.02, 0, 0.015 * s], Spine1: [0.01 * Math.sin(ph * TAU * 2), 0, 0], Head: [0.02 * Math.sin(ph * TAU * 2), 0.04 * s, 0], ...relaxedArms(0.03 * s), LeftUpLeg: [0, 0, 0.03], RightUpLeg: [0, 0, -0.03] };
    }),
    makeClip('casual_talk', 2.4, fps, (t, ph) => {
      const s = Math.sin(ph * TAU), s2 = Math.sin(ph * TAU * 2);
      return {
        Spine1: [0.02, 0.08 * s, 0], Head: [0.05 * s2, 0.06 * s, 0.02 * s],
        // Raised gesture: arm angled outward, elbow bent so the forearm opens up/out, never straight at the lens.
        RightArm: [-0.32 - 0.06 * s, 0, -0.62 - 0.05 * s2], RightForeArm: [-0.45, 0, -1.05 - 0.22 * s2], RightHand: [0, 0, -0.2],
        LeftArm: [0.02, 0, 0.2 + 0.05 * s], LeftForeArm: [-0.4 - 0.15 * Math.max(0, s), 0, 0.15],
        LeftUpLeg: [0, 0, 0.03], RightUpLeg: [0, 0, -0.03],
      };
    }),
    makeClip('stir_pot', 1.6, fps, (t, ph) => {
      const c = Math.cos(ph * TAU), s = Math.sin(ph * TAU);
      return {
        Spine: [0.1, 0, 0], Spine1: [0.04, 0.05 * s, 0], Head: [0.12, 0.03 * s, 0],
        RightArm: [-0.75 + 0.1 * s, 0.1, -0.32 + 0.1 * c], RightForeArm: [-0.55 + 0.12 * c, 0, -0.5], RightHand: [0.2, 0, 0],
        LeftArm: [-0.4, 0, 0.42], LeftForeArm: [-0.75, 0, 0.6],
        LeftUpLeg: [0, 0, 0.03], RightUpLeg: [0, 0, -0.03],
      };
    }),
    makeClip('hand_over_mug', 12, fps, (t) => {
      const k = THREE.MathUtils.smoothstep(t, 0.8, 2.0) * (1 - THREE.MathUtils.smoothstep(t, 4.0, 5.2));
      const s = Math.sin(t * TAU / 2.4);
      return {
        Spine: [0.03 + 0.08 * k, 0, 0], Spine1: [0, 0.06 * s * (1 - k), 0], Head: [0.04 * k, 0.04 * s, 0],
        RightArm: [-1.05 * k, 0, -0.14 - 0.1 * k], RightForeArm: [-0.3 + 0.1 * k, 0, -0.05], RightHand: [-0.2 * k, 0, 0],
        LeftArm: [0.04, 0, 0.14 + 0.04 * s], LeftForeArm: [-0.3, 0, 0],
        LeftUpLeg: [0, 0, 0.03], RightUpLeg: [0, 0, -0.03],
      };
    }),
    makeClip('crouch_sneak', 2.0, fps, (t, ph) => {
      const a = Math.sin(ph * TAU);
      return {
        hipY: -0.28 + 0.015 * Math.abs(a),
        Spine: [0.32, 0, 0], Spine1: [0.12, 0.05 * a, 0], Neck: [-0.2, 0, 0], Head: [-0.25, -0.04 * a, 0],
        LeftUpLeg: [-1.0 - 0.15 * a, 0, 0.12], RightUpLeg: [-1.0 + 0.15 * a, 0, -0.12],
        LeftLeg: [1.65 + 0.1 * a, 0, 0], RightLeg: [1.65 - 0.1 * a, 0, 0],
        LeftFoot: [-0.6, 0, 0], RightFoot: [-0.6, 0, 0],
        // Hands braced near the knees: forearms angle down, never along the lens axis.
        LeftArm: [-0.55, 0, 0.22], RightArm: [-0.55, 0, -0.22],
        LeftForeArm: [-0.25, 0, 0.05], RightForeArm: [-0.25, 0, -0.05],
      };
    }),
    makeClip('kid_bounce_walk', 0.9, fps, (t, ph) => walk(ph, { stride: 0.5, knee: 0.75, arm: 0.45, bounce: 0.035 })),
    makeClip('adult_stride', 1.1, fps, (t, ph) => walk(ph, { stride: 0.42, knee: 0.6, arm: 0.3, bounce: 0.02, lean: 0.02 })),
    makeClip('freeze_lookback', 3, fps, (t) => {
      const tr = Math.sin(t * TAU * 2) * 0.01; // tense tremble
      return {
        Spine: [0.05, -0.12, 0], Spine1: [0, -0.28 + tr, 0], Spine2: [0, -0.22, 0], Neck: [0, -0.1, 0],
        LeftArm: [-0.25, 0, 0.42], RightArm: [-0.15, 0, -0.38], LeftForeArm: [-0.85, 0, 0.5 + tr], RightForeArm: [-0.7, 0, -0.45],
        LeftUpLeg: [-0.1, 0, 0.06], RightUpLeg: [0.12, 0, -0.06], LeftLeg: [0.2, 0, 0], RightLeg: [0.1, 0, 0],
      };
    }),
  ];
  return { clips, bankHipY: BANK_HIP_Y };
}

// ---------- hero props ----------
export function buildProp(name) {
  const g = new THREE.Group(); g.name = name;
  const add = (m, x, y, z) => { m.position.set(x, y, z); m.castShadow = m.receiveShadow = true; g.add(m); return m; };
  if (name === 'stew_pot') {
    const metal = mat('#C4C8CE', 0.32, 0.85, { map: noiseTex('#B9BDC3', 0.2, 11, [2, 1]) });
    add(new THREE.Mesh(new THREE.CylinderGeometry(0.17, 0.15, 0.2, 28, 1, true), metal), 0, 0.1, 0).material.side = THREE.DoubleSide;
    add(new THREE.Mesh(new THREE.CylinderGeometry(0.15, 0.15, 0.01, 28), metal), 0, 0.005, 0);
    add(new THREE.Mesh(new THREE.CylinderGeometry(0.165, 0.165, 0.01, 28), mat('#8C4A22', 0.6)), 0, 0.17, 0); // stew surface
    add(new THREE.Mesh(new THREE.TorusGeometry(0.17, 0.012, 8, 32), metal), 0, 0.2, 0).rotation.x = Math.PI / 2;
    const ladle = add(new THREE.Mesh(new THREE.CylinderGeometry(0.008, 0.008, 0.36, 8), mat('#5C3A22', 0.6)), -0.05, 0.3, 0.05); ladle.rotation.z = 0.45; // leans away from the cook's face
  } else if (name === 'chipped_mug') {
    const blue = mat('#2E6FB7', 0.3, 0);
    add(new THREE.Mesh(new THREE.CylinderGeometry(0.045, 0.04, 0.1, 24, 1, false, 0.3, Math.PI * 2 - 0.3), blue), 0, 0.05, 0);
    add(new THREE.Mesh(new THREE.TorusGeometry(0.03, 0.008, 8, 16, Math.PI), blue), 0.05, 0.05, 0).rotation.z = -Math.PI / 2;
    add(new THREE.Mesh(new THREE.CylinderGeometry(0.042, 0.042, 0.004, 24), mat('#3A2216', 0.2)), 0, 0.085, 0);
  } else if (name === 'notice_board') {
    const tex = canvasTex(1024, (c, s) => {
      c.fillStyle = '#B98A55'; c.fillRect(0, 0, s, s);
      const r = rng(3); for (let i = 0; i < 4000; i++) { c.fillStyle = `rgba(80,50,20,${r() * 0.25})`; c.fillRect(r() * s, r() * s, 3, 3); }
      c.fillStyle = '#FBF6EA'; c.fillRect(90, 110, 560, 300);
      c.fillStyle = '#B22222'; c.font = 'bold 74px Arial'; c.fillText('NEXT SHIFT:', 130, 220);
      c.fillStyle = '#1A1A1A'; c.font = 'bold 96px Arial'; c.fillText('11 DAYS', 150, 340);
      c.save(); c.translate(640, 520); c.rotate(0.06);
      c.fillStyle = '#EEE6D2'; c.fillRect(0, 0, 300, 360); c.fillStyle = '#9C8E78'; c.fillRect(20, 20, 260, 250);
      c.fillStyle = '#7C705E'; c.fillRect(20, 190, 260, 80); c.fillStyle = '#6A5F50'; c.fillRect(60, 120, 50, 70); c.fillRect(170, 100, 70, 90);
      c.fillStyle = '#5A4E40'; c.font = 'italic 30px Arial'; c.fillText('our street', 70, 320); c.restore();
      c.fillStyle = '#F2D45C'; c.fillRect(120, 520, 380, 240); c.fillStyle = '#333'; c.font = '40px Arial'; c.fillText('Stay behind', 150, 610); c.fillText('the line.', 150, 670);
      for (const [x, y] of [[370, 120], [790, 525], [310, 530]]) { c.fillStyle = '#C0392B'; c.beginPath(); c.arc(x, y, 14, 0, TAU); c.fill(); }
    });
    tex.repeat.set(1, 1);
    add(box(1.1, 0.8, 0.04, mat('#5A3B26', 0.6), 0.01), 0, 0, 0.02);
    add(new THREE.Mesh(new THREE.PlaneGeometry(1.0, 0.7), mat('#ffffff', 0.8, 0, { map: tex })), 0, 0, 0.045);
  } else if (name === 'metal_toy') {
    const scuff = mat('#ffffff', 0.45, 0.85, { map: noiseTex('#9AA3AA', 0.35, 21, [1, 1]) });
    add(box(0.16, 0.07, 0.09, scuff, 0.015), 0, 0.055, 0);
    add(box(0.08, 0.05, 0.08, mat('#B03A2E', 0.4, 0.7), 0.012), -0.01, 0.11, 0);
    for (const [x, z] of [[-0.05, -0.05], [0.05, -0.05], [-0.05, 0.05], [0.05, 0.05]]) add(new THREE.Mesh(new THREE.CylinderGeometry(0.022, 0.022, 0.015, 14), mat('#222', 0.6)), x, 0.022, z).rotation.x = Math.PI / 2;
  }
  return g;
}
