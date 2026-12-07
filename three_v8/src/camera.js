// Cinematic camera: every story camera goes through shoot(); adds organic handheld breathing sway (layered sines,
// deterministic), optional punch-in (FOV snap with BACK overshoot) and a shake impulse for shock beats.
import * as THREE from 'three';
import { back } from './anim.js';

const tmp = new THREE.Vector3();
export function shoot(camera, pos, look, fov, t, o = {}) {
  const hh = o.handheld ?? 1;                           // 0 = locked-off
  const sx = (Math.sin(t * 0.83) * 0.6 + Math.sin(t * 1.91 + 1.3) * 0.4) * 0.045 * hh;
  const sy = (Math.sin(t * 0.67 + 0.7) * 0.6 + Math.sin(t * 2.3) * 0.4) * 0.035 * hh;
  const shake = (o.shake || 0) * Math.exp(-(o.shakeT || 0) * 6);
  camera.fov = fov * (o.punch ? 1 - 0.2 * back(o.punch) : 1);
  camera.position.copy(pos).add(tmp.set(sx + shake * Math.sin(t * 61), sy + shake * Math.cos(t * 53), 0));
  camera.lookAt(look);
  camera.rotateZ((Math.sin(t * 0.51 + 2.1) * 0.004 + shake * 0.02 * Math.sin(t * 47)) * hh);
}
