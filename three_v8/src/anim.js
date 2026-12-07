// Living animation layer for R6 rigs. Every visible rig runs an always-on idle (breathing, weight shift, micro head
// motion, staggered blinks); gaits add hip bob / lean / twist with stride matched to ground speed (no foot sliding);
// acting presets use anticipation + BACK overshoot and blend in with a 0..1 weight.
import { clamp01, smooth } from './rig.js';

export const back = (x, s = 1.9) => { x = clamp01(x); return 1 + (s + 1) * Math.pow(x - 1, 3) + s * Math.pow(x - 1, 2); };
// small wind-up dip (first 20 %), then BACK overshoot into the pose
export const antic = (x) => { x = clamp01(x); return x < 0.2 ? -0.12 * Math.sin((x / 0.2) * Math.PI) : back((x - 0.2) / 0.8); };

const seedOf = (rig) => rig.userData.seed ?? (rig.userData.seed = [...rig.name].reduce((a, c) => a + c.charCodeAt(0) * 7.31, 0) % 10);

// stride-matched gait: v = ground speed (studs/s). R6 leg 2 studs; one step per half cycle.
export function gait(t, v, sprint = false) {
  const amp = sprint ? 0.8 : 0.48, step = 2 * 2 * Math.sin(amp) * 0.62;   // 0.62: planted-foot fraction of the arc
  const ph = (Math.PI * v / step) * t, s = Math.sin(ph);
  return { legR: s * amp, legL: -s * amp, armRx: -s * amp * (sprint ? 1.1 : 0.8), armLx: s * amp * (sprint ? 1.1 : 0.8),
    bob: Math.abs(Math.sin(ph)) * 0.08, lean: sprint ? 0.22 : 0.10, twist: s * 0.08, moving: true };
}

// ---------------------------------------------------------------- acting presets (k = 0..1 blend weight)
export const PRESETS = {
  talk_expressive: (k, t, ph = 0) => ({ armRx: k * (-0.55 - 0.35 * Math.sin(t * 3.1 + ph)), armRz: k * (-0.14 - 0.08 * Math.sin(t * 2.2 + ph)),
    armLx: k * (-0.25 - 0.18 * Math.sin(t * 2.3 + ph + 1.7)), shrug: k * 0.06 * Math.max(0, Math.sin(t * 1.7 + ph)),
    nod: k * 0.07 * Math.sin(t * 6.2 + ph), tilt: k * 0.05 * Math.sin(t * 1.1 + ph) }),
  shock_recoil: (k) => { const b = back(k); return { lean: -0.16 * b, armRx: -0.95 * b, armRy: 0.3 * b, armLx: -0.95 * b, armLy: -0.3 * b,
    nod: -0.16 * b, shrug: 0.08 * b }; },
  rescue_lunge: (k) => { const b = smooth(k); return { lean: 0.38 * b, armRx: -1.55 * b, armRy: 0.12 * b, armLx: -1.25 * b, armLy: -0.1 * b,
    crouch: -0.28 * b, legR: -0.55 * b, legL: 0.45 * b, nod: 0.12 * b }; },
  offer_heart: (k) => { const b = smooth(k); return { lean: 0.14 * b, armRx: -1.15 * b, armRy: 0.22 * b, armLx: -0.22 * b, nod: 0.06 * b }; },
  panic_chest: (k) => { const b = back(k); return { lean: -0.10 * b, armRx: -1.05 * b, armRy: 0.52 * b, armLx: -1.05 * b, armLy: -0.52 * b, shrug: 0.06 * b, nod: -0.06 * b }; },
  hero_confident: (k) => { const b = smooth(k); return { lean: -0.03 * b, armRx: -0.18 * b, armRy: 0.08 * b, armRz: -0.10 * b, armLx: -0.18 * b, armLy: -0.08 * b, armLz: 0.10 * b, nod: -0.04 * b }; },
  // embrace toward a partner: inward lean ~13 deg, arms wrap around the partner's shoulders/back, gentle head tilt
  warm_embrace: (k, t, side = 1) => { const b = smooth(k); return { lean: 0.23 * b, armRx: -1.25 * b, armRy: 0.62 * b, armLx: -1.15 * b,
    armLy: -0.62 * b, tilt: side * 0.2 * b, nod: 0.1 * b }; },
  // grounded hero stance: planted feet, fists clenched near the chest, chest puffed, chin up (never T-pose arms)
  hero_powerup: (k) => { const b = back(k); return { armRx: -0.5 * b, armRy: 0.36 * b, armLx: -0.5 * b, armLy: -0.36 * b,
    nod: -0.2 * b, lean: -0.06 * b, legRz: -0.12 * b, legLz: 0.12 * b, crouch: -0.08 * b }; },
  // crowd cheer: arms forward-up (no sideways clash, no T-pose), bounce
  cheer: (k, t, ph = 0) => { const b = back(k); return { armRx: -2.55 * b + 0.15 * Math.sin(t * 9 + ph), armRz: 0.12 * b, armLx: -2.55 * b + 0.15 * Math.sin(t * 9 + ph + 1),
    armLz: -0.12 * b, crouch: 0.07 * b * Math.abs(Math.sin(t * 4.5 + ph)), nod: -0.12 * b }; },
  point: (k, t, ph = 0) => ({ armRx: -1.45 * back(k), armRz: 0.12 * back(k), nod: 0.05 * Math.sin(t * 8 + ph) * k }),
  sad: (k) => ({ nod: 0.2 * smooth(k), lean: 0.05 * smooth(k), armRz: 0.06 * k, armLz: -0.06 * k }),
};

// sum several partial poses
export function blend(...ps) {
  const o = {};
  ps.forEach((p) => p && Object.entries(p).forEach(([k, v]) => { o[k] = typeof v === 'number' ? (o[k] || 0) + v : v; }));
  return o;
}

// ---------------------------------------------------------------- main pose: call AFTER the story places the root
export function pose(rig, t, o = {}) {
  const p = rig.userData.parts, sd = seedOf(rig), ph = (o.ph ?? 0) + sd;
  // always-on idle: breathing (+-0.025), weight shift, micro head motion
  const breath = Math.sin(t * 2.1 + ph) * 0.025, still = o.moving ? 0.3 : 1;
  const shift = Math.sin(t * 0.55 + ph * 1.7) * 0.06 * still;
  rig.position.y += (o.bob || 0) + (o.crouch || 0);
  rig.position.x += shift * Math.cos(rig.rotation.y);
  rig.position.z -= shift * Math.sin(rig.rotation.y);
  rig.rotation.x = (o.lean || 0) + Math.sin(t * 1.1 + ph) * 0.012;
  rig.rotation.z = Math.sin(t * 0.55 + ph * 1.7) * 0.022 * still;
  p.Torso.scale.y = 1 + breath * 0.4;
  p.Torso.rotation.y = o.twist || 0;
  const sh = (o.shrug || 0) + breath;
  p.HeadPivot.position.y = 4.02 + breath;
  p.ArmR.position.y = p.ArmL.position.y = 3.9 + sh;
  let yaw = o.headYaw || 0;
  if (o.lookAt) {                                              // micro head turn toward the active speaker
    const dx = o.lookAt.x - rig.position.x, dz = o.lookAt.z - rig.position.z;
    let a = Math.atan2(dx, dz) - rig.rotation.y; a = Math.atan2(Math.sin(a), Math.cos(a));
    yaw += Math.max(-0.3, Math.min(0.3, a));                    // micro turn only: faces stay readable (R6 faces are front decals)
  }
  p.HeadPivot.rotation.set((o.nod || 0) + Math.sin(t * 0.9 + ph) * 0.025, yaw + Math.sin(t * 0.7 + ph * 2.3) * 0.05 - (o.twist || 0),
    (o.tilt || 0) + Math.sin(t * 1.3 + ph) * 0.03);
  const sway = Math.sin(t * 2.1 + ph) * 0.03 * still;
  p.ArmR.rotation.order = p.ArmL.rotation.order = 'YXZ';
  p.ArmR.position.x = -1.5 - 0.3 * Math.abs(o.armRy || 0);        // shoulder protracts as the arm swings across the chest
  p.ArmL.position.x = 1.5 + 0.3 * Math.abs(o.armLy || 0);          // lift forward first, THEN swing in front of the chest
  p.ArmR.rotation.set((o.armRx || 0) + sway, o.armRy || 0, (o.armRz ?? 0) - 0.06);
  p.ArmL.rotation.set((o.armLx || 0) - sway, o.armLy || 0, (o.armLz ?? 0) + 0.06);
  p.LegR.rotation.set(o.legR || 0, 0, o.legRz || 0); p.LegL.rotation.set(o.legL || 0, 0, o.legLz || 0);
}

// staggered natural blinks: ~3.0-3.8 s cadence per rig, 4 frames closed
export function blinking(rig, t) {
  const sd = seedOf(rig), period = 3.0 + (sd % 1) * 0.8, ph = (t + sd * 0.37) % period;
  return ph < 0.12;
}
