// Named hub camera anchors + deterministic motions, all pure functions of shot progress t in [0, 1].
import * as THREE from 'three';
import gsap from 'gsap';

export const MOTIONS = ['whip_pan', 'slow_push_in', 'handheld_subtle', 'follow_dolly', 'vertical_tilt_up', 'rack_focus_to_hale', 'macro_to_vertical_tilt'];
export const NEEDS_END_ANCHOR = new Set(['whip_pan', 'macro_to_vertical_tilt']);
const ease = (name) => gsap.parseEase(name);
const E = { expo: ease('expo.inOut'), sine: ease('sine.inOut'), p2: ease('power2.inOut'), p3: ease('power3.inOut') };
const remap = (t, a, b) => THREE.MathUtils.clamp((t - a) / (b - a), 0, 1);
const DEFAULT_FOV = 42;

/** Read an anchor's pose from the hub. Anchors look down their local -Z (glTF camera convention). */
export function resolveAnchor(hub, name) {
  const o = hub.getObjectByName(name);
  if (!o) return null;
  o.updateWorldMatrix(true, false);
  const cam = o.isCamera ? o : o.children.find((c) => c.isCamera);
  const src = cam || o;
  src.updateWorldMatrix(true, false);
  return {
    pos: src.getWorldPosition(new THREE.Vector3()),
    quat: src.getWorldQuaternion(new THREE.Quaternion()),
    fov: cam?.fov ?? o.userData.fov ?? DEFAULT_FOV,
  };
}

/** Deterministic handheld noise: sum of incommensurate sines, bounded to +/- amp rad. */
function handheld(time, amp, seed) {
  const n = (f, p) => (Math.sin(time * f + p) * 0.6 + Math.sin(time * f * 2.37 + p * 1.7) * 0.4);
  return new THREE.Euler(n(1.1, seed) * amp, n(0.83, seed + 3) * amp, n(0.61, seed + 7) * amp * 0.5, 'YXZ');
}

export class CameraDirector {
  constructor(camera, hub) { this.camera = camera; this.hub = hub; }

  /**
   * Pose the camera for `shot` at progress t.
   * @param ctx { time, travel: Vector3 (dof actor's root displacement since shot start), focusPoint, rackFromPoint }
   * @returns focus distance in metres (view-space depth of the focus target)
   */
  apply(shot, t, ctx) {
    const A = resolveAnchor(this.hub, shot.camera_anchor);
    const B = shot.camera_end_anchor ? resolveAnchor(this.hub, shot.camera_end_anchor) : null;
    const pos = A.pos.clone(), quat = A.quat.clone();
    let fov = A.fov, shake = 0;
    switch (shot.camera_motion) {
      case 'whip_pan': {
        const k = E.expo(remap(t, 0.62, 0.86));
        pos.lerp(B.pos, k); quat.slerp(B.quat, k); fov = THREE.MathUtils.lerp(A.fov, B.fov, k);
        shake = 0.3;
        break;
      }
      case 'slow_push_in': {
        const k = E.sine(t);
        pos.addScaledVector(new THREE.Vector3(0, 0, -1).applyQuaternion(A.quat), 0.45 * k);
        fov = A.fov * (1 - 0.08 * k); shake = 0.25;
        break;
      }
      case 'handheld_subtle': shake = 1; break;
      case 'follow_dolly': pos.add(ctx.travel); shake = 0.8; break;
      case 'vertical_tilt_up': {
        const k = E.p2(t);
        pos.y += 0.6 * k;
        quat.multiply(new THREE.Quaternion().setFromAxisAngle(new THREE.Vector3(1, 0, 0), THREE.MathUtils.degToRad(28) * k));
        shake = 0.4;
        break;
      }
      case 'rack_focus_to_hale': shake = 0.6; break;
      case 'macro_to_vertical_tilt': {
        const k = E.p3(remap(t, 0.25, 0.95));
        pos.lerp(B.pos, k); quat.slerp(B.quat, k); fov = THREE.MathUtils.lerp(A.fov, B.fov, k);
        shake = 0.3;
        break;
      }
    }
    if (shake) quat.multiply(new THREE.Quaternion().setFromEuler(handheld(ctx.time, 0.008 * shake, shot.shot * 11)));
    const cam = this.camera;
    cam.position.copy(pos); cam.quaternion.copy(quat);
    if (cam.fov !== fov) { cam.fov = fov; cam.updateProjectionMatrix(); }
    cam.updateMatrixWorld(true);

    const depth = (p) => Math.max(0.05, -p.clone().applyMatrix4(cam.matrixWorldInverse).z);
    let focus = depth(ctx.focusPoint);
    if (shot.camera_motion === 'rack_focus_to_hale' && ctx.rackFromPoint) {
      focus = THREE.MathUtils.lerp(depth(ctx.rackFromPoint), focus, E.sine(remap(t, 0.1, 0.35)));
    }
    return focus;
  }
}
