// Live camera-framing + HUD QA, run on every checked frame next to the OBB gate. Every message ends with a fix hint.
//  1. featured heads inside the 12 % safe margin (|ndc| <= 0.88); wide frames (> 8 studs across) keep shoulders in frame
//  2. ANY visible character sliced in half by the left/right frame edge (25-75 % of its body width on screen)
//  3. close-ups: the speaker's own arm held IN FRONT of the torso covering > 20 % of screen height in the lower third
//  4. speaker face blocked by another rig's body/hair or the speaker's own arms (own head + hair/bangs excluded)
//  5. walking shots filmed from behind (walker facing > 120 deg away from camera)
//  6. OTS foreground shoulder eating > 25 % of the frame width
//  7. HUD counters overlapping each other, any face, or the CAFE sign
import * as THREE from 'three';

const ray = new THREE.Raycaster(), v = new THREE.Vector3(), dir = new THREE.Vector3();
const ndc = (p, cam) => v.copy(p).project(cam).clone();

function rect(pts) {
  return { x0: Math.min(...pts.map((q) => q.x)), x1: Math.max(...pts.map((q) => q.x)), y0: Math.min(...pts.map((q) => q.y)), y1: Math.max(...pts.map((q) => q.y)),
    front: pts.every((q) => q.z < 1) };
}
function boxPts(mesh) {
  if (!mesh.geometry.boundingBox) mesh.geometry.computeBoundingBox();
  const b = mesh.geometry.boundingBox, pts = [];
  for (const x of [b.min.x, b.max.x]) for (const y of [b.min.y, b.max.y]) for (const z of [b.min.z, b.max.z]) pts.push(new THREE.Vector3(x, y, z).applyMatrix4(mesh.matrixWorld));
  return pts;
}
// screen rect (ndc) of a rig's chosen parts
export function rigRect(rig, cam, parts = ['Torso', 'Head', 'ArmMeshR', 'ArmMeshL', 'LegMeshR', 'LegMeshL']) {
  return rect(parts.flatMap((k) => boxPts(rig.userData.parts[k])).map((p) => ndc(p, cam)));
}
function faceRect(rig, cam) {
  const c = new THREE.Vector3(); rig.userData.parts.Head.getWorldPosition(c);
  const s = rig.scale.x * 0.6, right = new THREE.Vector3(1, 0, 0).applyQuaternion(cam.quaternion), up = new THREE.Vector3(0, 1, 0).applyQuaternion(cam.quaternion);
  return rect([[-1, -1], [1, -1], [-1, 1], [1, 1]].map(([x, y]) => ndc(c.clone().addScaledVector(right, x * s).addScaledVector(up, y * s), cam)));
}
function spriteRect(sp, cam) {
  const c = new THREE.Vector3(); sp.getWorldPosition(c);
  const right = new THREE.Vector3(1, 0, 0).applyQuaternion(cam.quaternion), up = new THREE.Vector3(0, 1, 0).applyQuaternion(cam.quaternion);
  return rect([[-1, -1], [1, -1], [-1, 1], [1, 1]].map(([x, y]) => ndc(c.clone().addScaledVector(right, x * sp.scale.x / 2).addScaledVector(up, y * sp.scale.y / 2), cam)));
}
function meshRect(mesh, cam) {
  mesh.geometry.computeBoundingBox(); const b = mesh.geometry.boundingBox, pts = [];
  for (const x of [b.min.x, b.max.x]) for (const y of [b.min.y, b.max.y]) pts.push(ndc(new THREE.Vector3(x, y, 0).applyMatrix4(mesh.matrixWorld), cam));
  return rect(pts);
}
const overlap = (a, b, pad = 0) => a.front && b.front && a.x0 < b.x1 - pad && b.x0 < a.x1 - pad && a.y0 < b.y1 - pad && b.y0 < a.y1 - pad;
const inView = (r) => r.front && r.x1 > -1 && r.x0 < 1 && r.y1 > -1 && r.y0 < 1;
function isShown(o) { for (let x = o; x; x = x.parent) if (!x.visible) return false; return true; }

export function framingErrors({ f, camera, shot, cast, huds = [], signs = [] }) {
  const errs = [], byName = Object.fromEntries(cast.map((r) => [r.name, r])), st = shot.shot_type;
  const halfW = (r) => camera.position.distanceTo(r.getWorldPosition(new THREE.Vector3())) * Math.tan(THREE.MathUtils.degToRad(camera.fov / 2)) * camera.aspect;
  const featured = shot.featured || [];
  const ots = /^ots/.test(st) ? byName[featured.find((n) => n !== shot.speaker)] : null;     // the deliberate foreground shoulder
  // 1. featured heads
  for (const n of featured) {
    const r = byName[n]; if (!r || !r.visible || r === ots) continue;
    const h = ndc(r.userData.parts.Head.getWorldPosition(new THREE.Vector3()), camera);
    if (h.z > 1 || Math.abs(h.x) > 0.88 || Math.abs(h.y) > 0.88) errs.push(`f${f} edge: ${n} head at (${h.x.toFixed(2)}, ${h.y.toFixed(2)}) -> camera.yaw / camera.dist or a more central mark`);
    if (halfW(r) > 4) for (const sx of [-1.5, 1.5]) {
      const s = ndc(new THREE.Vector3(sx, 3.9, 0).applyMatrix4(r.matrixWorld), camera);
      if (Math.abs(s.x) > 1.0) errs.push(`f${f} edge: ${n} shoulder cut (${s.x.toFixed(2)}) -> camera.dist > 1 or move ${n} inward`);
    }
  }
  // 2. any visible character sliced in half at the left/right edge
  for (const r of cast) {
    if (!r.visible || r === ots) continue;
    const rr = rigRect(r, camera, ['Torso', 'Head']); if (!rr.front || rr.y1 < -1 || rr.y0 > 1) continue;
    const w = rr.x1 - rr.x0, vis = Math.max(0, Math.min(1, rr.x1) - Math.max(-1, rr.x0)) / w;
    if (w > 0.06 && vis > 0.2 && vis < 0.8) errs.push(`f${f} sliced: ${r.name} cut by the frame edge (${Math.round(vis * 100)}% visible) -> move ${r.name} fully in or fully out of frame`);
  }
  // 3. close-up lower third blocked by the speaker's own arm
  const sp = byName[shot.speaker] || byName[featured[0]];
  if (st === 'closeup' && sp?.visible) {
    const tc = sp.userData.parts.Torso.getWorldPosition(new THREE.Vector3()), tr = rect(boxPts(sp.userData.parts.Torso).map((p) => ndc(p, camera)));
    for (const k of ['ArmMeshR', 'ArmMeshL']) {
      const m = sp.userData.parts[k], a = rect(boxPts(m).map((p) => ndc(p, camera))), ac = m.getWorldPosition(new THREE.Vector3());
      const inFront = camera.position.distanceTo(ac) < camera.position.distanceTo(tc) - 0.35 && (a.x0 + a.x1) / 2 > tr.x0 && (a.x0 + a.x1) / 2 < tr.x1;
      const cover = Math.max(0, Math.min(a.y1, -1 / 3) - Math.max(a.y0, -1));
      if (a.front && inFront && cover > 0.4) errs.push(`f${f} arm: ${sp.name}'s ${k === 'ArmMeshR' ? 'right' : 'left'} arm blocks the lower third -> lower the arm pose or use shot_type medium`);
    }
  }
  // 4. speaker face occlusion
  for (const n of [].concat(shot.speaker || [])) {
    const s = byName[n]; if (!s || !s.visible) continue;
    const face = new THREE.Vector3(0, 0, 0.62).applyMatrix4(s.userData.parts.Head.matrixWorld);
    dir.subVectors(face, camera.position).normalize(); ray.set(camera.position, dir); ray.far = camera.position.distanceTo(face) - 0.05;
    const targets = cast.filter((r) => r !== s && r.visible).flatMap((r) => { const t = [...r.userData.bodyMeshes]; r.userData.parts.hair?.traverse((o) => o.isMesh && t.push(o)); return t; });
    targets.push(s.userData.parts.ArmMeshR, s.userData.parts.ArmMeshL);
    const hit = ray.intersectObjects(targets, false)[0];
    if (hit) { let o = hit.object; while (o.parent && !cast.includes(o)) o = o.parent; errs.push(`f${f} occluded: ${n} face blocked by ${o.name} -> change marks or camera.yaw`); }
  }
  // 5. walking away from camera
  for (const r of cast) {
    if (!r.visible || !r.userData.moving) continue;
    const fwd = new THREE.Vector3(Math.sin(r.rotation.y), 0, Math.cos(r.rotation.y)), toCam = camera.position.clone().sub(r.position).setY(0).normalize();
    if (fwd.dot(toCam) < Math.cos((120 * Math.PI) / 180)) errs.push(`f${f} behind: ${r.name} walks away from camera -> film from the front (camera.yaw) or swap the move direction`);
  }
  // 6. OTS foreground shoulder width
  if (ots?.visible) { const rr = rigRect(ots, camera, ['Torso', 'Head', 'ArmMeshR', 'ArmMeshL']);
    const w = Math.max(0, Math.min(1, rr.x1) - Math.max(-1, rr.x0)) / 2;
    if (rr.front && w > 0.25) errs.push(`f${f} ots: ${ots.name}'s shoulder is ${Math.round(w * 100)}% of the frame width -> camera.yaw toward the speaker side, or the other ots side`); }
  // 7. HUD
  const hr = huds.filter((h) => h.sprite.visible).map((h) => ({ h, r: spriteRect(h.sprite, camera) })).filter((x) => inView(x.r));
  for (let i = 0; i < hr.length; i++) for (let j = i + 1; j < hr.length; j++)
    if (overlap(hr[i].r, hr[j].r)) errs.push(`f${f} hud: ${hr[i].h.owner.name} counter overlaps ${hr[j].h.owner.name} counter -> spread the marks or camera.hud "featured"`);
  const faces = cast.filter((r) => r.visible).map((r) => ({ r, fr: faceRect(r, camera) })).filter((x) => inView(x.fr));
  for (const { h, r } of hr) {
    for (const { r: rig, fr } of faces) if (overlap(r, fr, 0.005)) errs.push(`f${f} hud: ${h.owner.name} counter over ${rig.name}'s face -> camera.height or spread the marks`);
    for (const s of signs) if (isShown(s) && overlap(r, meshRect(s, camera))) errs.push(`f${f} hud: ${h.owner.name} counter over the CAFE sign -> camera.height -1 (lower camera)`);
  }
  return errs;
}
