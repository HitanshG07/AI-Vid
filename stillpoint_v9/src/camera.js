// Cinematic camera: every story camera goes through shoot(); supports physical 35mm focal lengths,
// subtle organic handheld sway, motivated Dutch roll, punch-in zoom, and critically damped shock impulses.
import * as THREE from 'three';
import { back } from './anim.js';

export function focalToVerticalFov(mm, aspect = 9 / 16) {
  const sensorH = aspect < 1 ? 36.0 : 20.25;
  return (2 * Math.atan(sensorH / (2 * mm)) * 180) / Math.PI;
}

const tmp = new THREE.Vector3();
export function shoot(camera, pos, look, fov, t, o = {}) {
  const hh = o.handheld ?? 0.75;
  const sx = (Math.sin(t * 0.71) * 0.6 + Math.sin(t * 1.63 + 1.3) * 0.4) * 0.036 * hh;
  const sy = (Math.sin(t * 0.59 + 0.7) * 0.6 + Math.sin(t * 1.97) * 0.4) * 0.028 * hh;
  const shake = (o.shake || 0) * Math.exp(-(o.shakeT || 0) * 6.5);
  camera.fov = fov * (o.punch ? 1 - 0.18 * back(o.punch) : 1);
  camera.position.copy(pos).add(tmp.set(sx + shake * Math.sin(t * 61), sy + shake * Math.cos(t * 53), 0));
  camera.lookAt(look);
  const dutch = o.dutch || 0;
  camera.rotateZ(dutch + (Math.sin(t * 0.47 + 2.1) * 0.0035 + shake * 0.018 * Math.sin(t * 47)) * hh);
}
