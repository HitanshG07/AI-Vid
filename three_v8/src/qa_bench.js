// JS port of the qa_gate.py OBB separating-axis maths: 9 rigs x 978 frames, 6 parts each, self pairs (shrink 0.04,
// tol 0.15) + rig-to-rig pairs (shrink 0.03, pairs > 14 studs apart skipped). Pure maths: Blender's gate ALSO pays for
// evaluating deformed meshes each frame, so this measures the collision maths, not mesh extraction.
const SELF = [[2, 0], [3, 0], [4, 5], [2, 4], [3, 5]];   // parts: 0 torso 1 head 2 armR 3 armL 4 legR 5 legL
const HALF = [[1, 1, 0.5], [0.6, 0.6, 0.6], [0.5, 1, 0.5], [0.5, 1, 0.5], [0.5, 1, 0.5], [0.5, 1, 0.5]];

function axesFrom(yaw, pitch) {
  const cy = Math.cos(yaw), sy = Math.sin(yaw), cp = Math.cos(pitch), sp = Math.sin(pitch);
  return [[cy, 0, -sy], [sy * sp, cp, cy * sp], [sy * cp, -sp, cy * cp]];
}

// Smart contact rule: a story may only whitelist HAND/ARM contact; torso-torso, torso-head, head-head and leg contact
// can never be allowed (no body-piercing rescues or hugs).
export const contactAllowed = (a, b) => /^Arm/.test(a) || /^Arm/.test(b);

export function penetration(a, b) {
  // min overlap over the 15 SAT axes (<= 0 = separated)
  const axes = [...a.ax, ...b.ax];
  for (const u of a.ax) for (const v of b.ax) {
    const c = [u[1] * v[2] - u[2] * v[1], u[2] * v[0] - u[0] * v[2], u[0] * v[1] - u[1] * v[0]];
    const l = Math.hypot(...c); if (l > 1e-6) axes.push([c[0] / l, c[1] / l, c[2] / l]);
  }
  const d = [b.c[0] - a.c[0], b.c[1] - a.c[1], b.c[2] - a.c[2]];
  let best = Infinity;
  for (const n of axes) {
    const proj = (o) => o.h[0] * Math.abs(o.ax[0][0] * n[0] + o.ax[0][1] * n[1] + o.ax[0][2] * n[2])
      + o.h[1] * Math.abs(o.ax[1][0] * n[0] + o.ax[1][1] * n[1] + o.ax[1][2] * n[2])
      + o.h[2] * Math.abs(o.ax[2][0] * n[0] + o.ax[2][1] * n[1] + o.ax[2][2] * n[2]);
    const o = proj(a) + proj(b) - Math.abs(d[0] * n[0] + d[1] * n[1] + d[2] * n[2]);
    if (o < best) best = o;
    if (best <= 0) return best;
  }
  return best;
}

function rigBoxes(r, f) {
  const t = f / 24, x = (r % 3) * 4.5, z = Math.floor(r / 3) * 4.5, yaw = Math.sin(t * 0.7 + r);
  const swing = Math.sin(t * 6 + r) * 0.6;
  const off = [[0, 3, 0], [0, 4.6, 0], [-1.5, 3, 0], [1.5, 3, 0], [-0.5, 1, 0], [0.5, 1, 0]];
  const pitch = [0, 0.1 * Math.sin(t), swing, -swing, -swing * 0.7, swing * 0.7];
  return off.map((o, i) => ({ c: [x + o[0] * Math.cos(yaw), o[1], z - o[0] * Math.sin(yaw)], h: HALF[i], ax: axesFrom(yaw, pitch[i]) }));
}

const shrink = (b, s) => ({ ...b, h: b.h.map((v) => v - s) });

export function runQaBench(rigs = 9, frames = 978) {
  const t0 = performance.now();
  let tests = 0, hits = 0;
  for (let f = 0; f < frames; f++) {
    const all = Array.from({ length: rigs }, (_, r) => rigBoxes(r, f));
    for (const parts of all) for (const [a, b] of SELF) {
      tests++; if (penetration(shrink(parts[a], 0.04), shrink(parts[b], 0.04)) > 0.15 + 0.18) hits++;
    }
    for (let i = 0; i < rigs; i++) for (let j = i + 1; j < rigs; j++) {
      const ci = all[i][0].c, cj = all[j][0].c;
      if (Math.hypot(ci[0] - cj[0], ci[2] - cj[2]) > 14) continue;
      for (const a of all[i]) for (const b of all[j]) { tests++; if (penetration(shrink(a, 0.03), shrink(b, 0.03)) > 0) hits++; }
    }
  }
  return { ms: performance.now() - t0, tests, hits };
}


// ---------------------------------------------------------------- live scene pass (real animated rig meshes)
// Same rules as qa_gate.py: self pairs (shrink 0.04) beyond each rig's REST overlap + 0.15 tolerance; rig-to-rig
// and rig-to-prop pairs (shrink 0.03) must not overlap at all.
const LIVE_PARTS = ['Torso', 'Head', 'ArmMeshR', 'ArmMeshL', 'LegMeshR', 'LegMeshL'];
const LIVE_SELF = [['ArmMeshR', 'Torso'], ['ArmMeshL', 'Torso'], ['LegMeshR', 'LegMeshL'], ['ArmMeshR', 'LegMeshR'],
  ['ArmMeshL', 'LegMeshL']];

export function obbFromMesh(mesh, THREE) {
  const g = mesh.geometry;
  if (!g.boundingBox) g.computeBoundingBox();
  const bb = g.boundingBox, m = mesh.matrixWorld.elements;
  const cols = [[m[0], m[1], m[2]], [m[4], m[5], m[6]], [m[8], m[9], m[10]]];
  const lens = cols.map((c) => Math.hypot(...c));
  const c = new THREE.Vector3().addVectors(bb.min, bb.max).multiplyScalar(0.5).applyMatrix4(mesh.matrixWorld);
  return { c: [c.x, c.y, c.z], ax: cols.map((v, i) => v.map((x) => x / lens[i])),
    h: [0, 1, 2].map((i) => ((bb.max.getComponent(i) - bb.min.getComponent(i)) / 2) * lens[i]) };
}

export function obbFromBox3(b) {
  return { c: [(b.min.x + b.max.x) / 2, (b.min.y + b.max.y) / 2, (b.min.z + b.max.z) / 2],
    ax: [[1, 0, 0], [0, 1, 0], [0, 0, 1]], h: [(b.max.x - b.min.x) / 2, (b.max.y - b.min.y) / 2, (b.max.z - b.min.z) / 2] };
}

export function runLiveQa({ THREE, scene, rigs, props, step, frames = 90 }) {
  const t0 = performance.now();
  const parts = (r) => LIVE_PARTS.map((k) => r.userData.parts[k]);
  // rest baseline: all pivots at identity
  const pivots = rigs.flatMap((r) => ['HeadPivot', 'ArmR', 'ArmL', 'LegR', 'LegL'].map((k) => r.userData.parts[k]));
  const saved = pivots.map((p) => p.quaternion.clone());
  pivots.forEach((p) => p.quaternion.identity());
  scene.updateMatrixWorld(true);
  const base = rigs.map((r) => Object.fromEntries(LIVE_SELF.map(([a, b]) => [a + b,
    Math.max(0, penetration(shrink(obbFromMesh(r.userData.parts[a], THREE), 0.04), shrink(obbFromMesh(r.userData.parts[b], THREE), 0.04)))])));
  pivots.forEach((p, i) => p.quaternion.copy(saved[i]));
  const propBoxes = props.map((p) => obbFromBox3(new THREE.Box3().setFromObject(p)));
  const hits = [];
  let tests = 0;
  for (let f = 0; f < frames; f++) {
    step(f);
    scene.updateMatrixWorld(true);
    const obbs = rigs.map((r) => Object.fromEntries(LIVE_PARTS.map((k) => [k, obbFromMesh(r.userData.parts[k], THREE)])));
    rigs.forEach((r, ri) => LIVE_SELF.forEach(([a, b]) => {
      tests++;
      const d = penetration(shrink(obbs[ri][a], 0.04), shrink(obbs[ri][b], 0.04));
      if (d > base[ri][a + b] + 0.15) hits.push(`f${f} ${r.name}: ${a} in ${b} (${d.toFixed(2)})`);
    }));
    for (let i = 0; i < rigs.length; i++) for (let j = i + 1; j < rigs.length; j++) {
      for (const a of LIVE_PARTS) for (const b of LIVE_PARTS) {
        tests++;
        if (penetration(shrink(obbs[i][a], 0.03), shrink(obbs[j][b], 0.03)) > 0) hits.push(`f${f} ${rigs[i].name}:${a} in ${rigs[j].name}:${b}`);
      }
    }
    rigs.forEach((r, ri) => propBoxes.forEach((pb, pi) => LIVE_PARTS.forEach((a) => {
      tests++;
      if (penetration(shrink(obbs[ri][a], 0.03), pb) > 0) hits.push(`f${f} ${r.name}:${a} in prop${pi}`);
    })));
  }
  return { ms: performance.now() - t0, collisions: hits.length, sample: hits.slice(0, 8), tests };
}
