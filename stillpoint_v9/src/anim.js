// Living cinema animation layer for blocky Roblox R6 rigs (100% closed-form deterministic per frame).
// Uses analytical second-order damped springs (anticipation + overshoot + settle), hierarchical overlapping phase lag
// (Head leads -> Torso twists -> Lead Arm arcs -> Follow Arm counterbalances), asymmetric breathing, skewed-wave gait
// with pelvic roll & volume-preserving squash/stretch, micro head-saccades, and RMS-driven dialogue gestures.
import { clamp01, smooth } from './rig.js';

export const back = (x, s = 1.9) => { x = clamp01(x); return 1 + (s + 1) * Math.pow(x - 1, 3) + s * Math.pow(x - 1, 2); };
export const antic = (x) => { x = clamp01(x); return x < 0.2 ? -0.12 * Math.sin((x / 0.2) * Math.PI) : back((x - 0.2) / 0.8); };

// Pure O(1) closed-form second-order damped harmonic spring: random-access safe for renderFrame(f) & storyQa(step)
export function springStep(dt, x0, x1, { freq = 3.2, zeta = 0.54, antic: ant = 0.0 } = {}) {
  if (dt <= 0) return x0;
  const wn = 2 * Math.PI * freq;
  const y0 = x0 - x1;
  const v0 = -ant * wn * (x1 - x0);
  const decay = Math.exp(-zeta * wn * dt);
  if (zeta < 1) {
    const wd = wn * Math.sqrt(1 - zeta * zeta);
    return x1 + decay * (y0 * Math.cos(wd * dt) + ((v0 + zeta * wn * y0) / wd) * Math.sin(wd * dt));
  }
  if (Math.abs(zeta - 1) < 1e-4) {
    return x1 + decay * (y0 + (v0 + wn * y0) * dt);
  }
  const s = wn * Math.sqrt(zeta * zeta - 1);
  const c1 = (v0 + (zeta * wn + s) * y0) / (2 * s);
  const c2 = y0 - c1;
  return x1 + Math.exp((-zeta * wn + s) * dt) * c1 + Math.exp((-zeta * wn - s) * dt) * c2;
}

const seedOf = (rig) => rig.userData.seed ?? (rig.userData.seed = [...rig.name].reduce((a, c) => a + c.charCodeAt(0) * 7.31, 0) % 10);
const hash1 = (n) => { const s = Math.sin(n * 127.1 + 311.7) * 43758.5453; return s - Math.floor(s); };
const breathCurve = (t, ph) => Math.pow((1 - Math.cos(t * 2.0 + ph)) * 0.5, 1.8);

function weightShift(t, ph) {
  const raw = Math.sin(t * 0.43 + ph * 1.7) * 0.65 + Math.sin(t * 0.21 + ph * 0.9) * 0.35;
  const sign = Math.sign(raw), a = Math.abs(raw);
  return sign * smooth((a - 0.15) / 0.85) * 0.055;
}

function microSaccade(t, sd) {
  const step = 1.9 + (sd % 0.7);
  const idx = Math.floor(t / step), dt = t - idx * step;
  const prev = (hash1(idx - 1 + sd * 13) - 0.5) * 0.12;
  const next = (hash1(idx + sd * 13) - 0.5) * 0.12;
  return springStep(dt, prev, next, { freq: 5.0, zeta: 0.72 });
}

export function gait(t, v, sprint = false) {
  const amp = sprint ? 0.82 : 0.48, step = 2 * 2 * Math.sin(amp) * 0.62;
  const ph = (Math.PI * v / step) * t;
  const sw = Math.sin(ph + 0.22 * Math.sin(2 * ph));
  const bob = -0.055 * (sprint ? 1.5 : 1.0) * Math.cos(2 * ph - 0.35) + 0.055 * (sprint ? 1.5 : 1.0);
  const squash = -0.045 * (sprint ? 1.3 : 0.8) * Math.cos(2 * ph - 0.15);
  return {
    legR: sw * amp, legL: -sw * amp,
    armRx: -sw * amp * (sprint ? 1.15 : 0.82), armLx: sw * amp * (sprint ? 1.15 : 0.82),
    armRz: -0.08 * Math.abs(sw), armLz: 0.08 * Math.abs(sw),
    bob, squash, lean: sprint ? 0.24 : 0.11,
    twist: sw * (sprint ? 0.16 : 0.11),
    roll: -0.042 * sw,
    moving: true,
  };
}

function phaseSprings(dt, cfg = {}) {
  const f = cfg.freq ?? 3.1, z = cfg.zeta ?? 0.52, a = cfg.antic ?? 0.35;
  return {
    h: springStep(dt, 0, 1, { freq: f * 1.2, zeta: Math.min(0.85, z + 0.08), antic: a * 0.4 }),
    t: springStep(dt - 0.05, 0, 1, { freq: f * 0.85, zeta: Math.min(0.9, z + 0.12), antic: a * 0.7 }),
    r: springStep(dt - 0.08, 0, 1, { freq: f * 1.08, zeta: z, antic: a }),
    l: springStep(dt - 0.13, 0, 1, { freq: f * 0.94, zeta: Math.max(0.38, z - 0.05), antic: a * 0.85 }),
    arc: 4 * clamp01(dt / 0.38) * (1 - clamp01(dt / 0.38)),
  };
}

export const PRESETS = {
  idle: (k, t, ph = 0) => ({
    twist: 0.05 * Math.sin(t * 0.48 + ph),
    armRx: -0.06 - 0.04 * Math.sin(t * 0.9 + ph),
    armLx: -0.04 + 0.03 * Math.sin(t * 0.8 + ph + 1.1),
  }),
  talk_expressive: (k, t, ph = 0, dt = 1, rms = 0) => {
    const s = phaseSprings(dt, { freq: 3.0, zeta: 0.58, antic: 0.2 });
    const e = clamp01(rms * 1.35);
    const pulse = 0.22 + 0.55 * e;
    const wave = Math.sin(t * 2.4 + ph);
    return {
      twist: s.t * (0.11 * wave + 0.08 * e) * k,
      lean: s.t * (0.04 + 0.05 * e) * k,
      armRx: s.r * (-0.38 - 0.48 * pulse * (0.6 + 0.4 * Math.sin(t * 3.1 + ph))) * k,
      armRy: s.r * (0.12 + 0.12 * e) * k,
      armRz: s.r * (-0.12 - 0.10 * pulse) * k,
      armLx: s.l * (-0.18 - 0.24 * pulse * (0.5 + 0.5 * Math.sin(t * 2.1 + ph + 1.6))) * k,
      armLz: s.l * (0.09 + 0.06 * e) * k,
      shrug: s.t * (0.045 * e) * k,
      nod: s.h * (0.04 * Math.sin(t * 4.5 + ph) + 0.07 * e) * k,
      tilt: s.h * (0.06 * Math.sin(t * 1.15 + ph)) * k,
    };
  },
  shock_recoil: (k, t = 0, ph = 0, dt = 1) => {
    const s = phaseSprings(dt, { freq: 3.8, zeta: 0.46, antic: 0.5 });
    const trem = Math.sin(t * 16 + ph) * 0.015 * Math.exp(-Math.max(0, dt - 0.35) * 1.2);
    return {
      lean: -0.17 * s.t, twist: -0.14 * s.t, crouch: -0.08 * s.t, squash: -0.05 * s.t * Math.exp(-dt * 2.5),
      armRx: -0.92 * s.r + trem, armRy: 0.28 * s.r, armRz: -0.14 * s.r - 0.24 * s.arc,
      armLx: -0.78 * s.l - trem, armLy: -0.22 * s.l, armLz: 0.14 * s.l + 0.20 * s.arc,
      nod: -0.18 * s.h, tilt: 0.07 * s.h, shrug: 0.09 * s.t,
    };
  },
  rescue_lunge: (k, t = 0, ph = 0, dt = 1) => {
    const s = phaseSprings(dt, { freq: 3.6, zeta: 0.48, antic: 0.55 });
    const settle = Math.sin(t * 2.8 + ph) * 0.025;
    return {
      lean: 0.36 * s.t + settle * 0.5, twist: 0.24 * s.t, crouch: -0.26 * s.t, squash: -0.07 * s.t * Math.exp(-dt * 2.2),
      armRx: -1.48 * s.r + settle, armRy: 0.18 * s.r, armRz: -0.18 * s.r - 0.30 * s.arc,
      armLx: -0.68 * s.l, armLy: -0.14 * s.l, armLz: 0.22 * s.l,
      legR: -0.58 * s.t, legL: 0.48 * s.t, nod: 0.10 * s.h, tilt: -0.06 * s.h,
    };
  },
  offer_heart: (k, t = 0, ph = 0, dt = 1) => {
    const s = phaseSprings(dt, { freq: 2.8, zeta: 0.78, antic: 0.25 });   // 0.78: no reach overshoot into a partner
    const breathe = Math.sin(t * 1.9 + ph) * 0.025;
    return {
      lean: 0.10 * s.t, twist: 0.18 * s.t,
      armRx: -1.06 * s.r + breathe, armRy: 0.20 * s.r, armRz: -0.02 * s.r,       // no outward arc swing (019 s12/s13 OBB)
      armLx: -0.18 * s.l, armLz: 0.08 * s.l,
      nod: 0.06 * s.h, tilt: 0.07 * s.h,
    };
  },
  panic_chest: (k, t = 0, ph = 0, dt = 1) => {
    const s = phaseSprings(dt, { freq: 3.6, zeta: 0.45, antic: 0.4 });
    return {
      lean: -0.11 * s.t, twist: -0.10 * s.t,
      armRx: -1.02 * s.r, armRy: 0.48 * s.r, armRz: -0.10 * s.r - 0.25 * s.arc,
      armLx: -0.88 * s.l, armLy: -0.42 * s.l, armLz: 0.10 * s.l + 0.22 * s.arc,
      shrug: 0.07 * s.t, nod: -0.07 * s.h,
    };
  },
  hero_confident: (k, t = 0, ph = 0, dt = 1) => {
    const s = phaseSprings(dt, { freq: 2.6, zeta: 0.65, antic: 0.15 });
    return {
      lean: -0.04 * s.t, twist: 0.10 * s.t,
      armRx: -0.22 * s.r, armRy: 0.08 * s.r, armRz: -0.12 * s.r,
      armLx: -0.14 * s.l, armLy: -0.06 * s.l, armLz: 0.12 * s.l,
      nod: -0.05 * s.h,
    };
  },
  warm_embrace: (k, t, side = 1, dt = 1) => {
    const s = phaseSprings(dt, { freq: 2.5, zeta: 0.66, antic: 0.15 });
    return {
      lean: 0.22 * s.t, twist: side * 0.08 * s.t,
      armRx: -1.22 * s.r, armRy: 0.58 * s.r, armLx: -1.12 * s.l, armLy: -0.58 * s.l,
      tilt: side * 0.18 * s.h, nod: 0.10 * s.h,
    };
  },
  hero_powerup: (k, t = 0, ph = 0, dt = 1) => {
    const s = phaseSprings(dt, { freq: 3.4, zeta: 0.46, antic: 0.45 });
    return {
      armRx: -0.54 * s.r, armRy: 0.34 * s.r, armLx: -0.46 * s.l, armLy: -0.30 * s.l,
      nod: -0.18 * s.h, lean: -0.06 * s.t, twist: 0.10 * s.t,
      legRz: -0.12 * s.t, legLz: 0.12 * s.t, crouch: -0.08 * s.t,
    };
  },
  cheer: (k, t, ph = 0, dt = 1) => {
    const s = phaseSprings(dt, { freq: 3.5, zeta: 0.44, antic: 0.35 });
    return {
      armRx: -2.45 * s.r + 0.16 * Math.sin(t * 8.5 + ph), armRz: 0.12 * s.r,
      armLx: -2.25 * s.l + 0.16 * Math.sin(t * 8.5 + ph + 1.1), armLz: -0.12 * s.l,
      crouch: 0.07 * s.t * Math.abs(Math.sin(t * 4.5 + ph)), nod: -0.12 * s.h, twist: 0.08 * Math.sin(t * 3 + ph),
    };
  },
  point: (k, t, ph = 0, dt = 1) => {
    const s = phaseSprings(dt, { freq: 3.4, zeta: 0.50, antic: 0.4 });
    return {
      twist: 0.22 * s.t, lean: 0,                       // no forward lean: keeps the head (and its HUD counter) on its mark
      armRx: -1.42 * s.r + 0.03 * Math.sin(t * 4 + ph), armRz: -0.14 * s.r - 0.24 * s.arc,
      armLx: -0.16 * s.l, armLz: 0.10 * s.l,
      nod: 0.05 * Math.sin(t * 6 + ph) * s.h,
    };
  },
  sad: (k, t = 0, ph = 0, dt = 1) => {
    const s = phaseSprings(dt, { freq: 2.2, zeta: 0.72, antic: 0.1 });
    return {
      nod: (0.22 + 0.03 * Math.sin(t * 1.4 + ph)) * s.h, tilt: -0.08 * s.h,
      lean: 0.08 * s.t, twist: -0.07 * s.t, shrug: -0.04 * s.t,
      armRx: 0.08 * s.r, armRz: 0.05 * s.r, armLx: 0.08 * s.l, armLz: -0.05 * s.l,
    };
  },
};

export function blend(...ps) {
  const o = {};
  ps.forEach((p) => p && Object.entries(p).forEach(([k, v]) => { o[k] = typeof v === 'number' ? (o[k] || 0) + v : v; }));
  return o;
}

export function pose(rig, t, o = {}) {
  const p = rig.userData.parts, sd = seedOf(rig), ph = (o.ph ?? 0) + sd;
  const isMonument = !!p.monumentEyes;
  if (isMonument) {
    p.Torso.scale.set(1, 1, 1); p.Torso.rotation.set(0, 0, 0);
    p.HeadPivot.position.y = 4.02; p.HeadPivot.rotation.set(0, 0, 0);
    p.ArmR.position.set(-1.5, 3.9, 0); p.ArmL.position.set(1.5, 3.9, 0);
    p.ArmR.rotation.set(-0.55, 0.35, -0.06); p.ArmL.rotation.set(-0.55, -0.35, 0.06);
    p.LegR.rotation.set(0, 0, 0); p.LegL.rotation.set(0, 0, 0);
    return;
  }
  const breath = breathCurve(t, ph) * 0.028, still = o.moving ? 0.25 : 1;
  const shift = weightShift(t, ph) * still;
  rig.position.y += (o.bob || 0) + (o.crouch || 0);
  rig.position.x += shift * Math.cos(rig.rotation.y);
  rig.position.z -= shift * Math.sin(rig.rotation.y);
  rig.rotation.x = (o.lean || 0) + breath * 0.35;
  rig.rotation.z = (o.roll || 0) + shift * 0.38;

  const sy = 1 + (o.squash || 0) + breath * 0.55;
  const sxz = 1 / Math.sqrt(Math.max(0.82, sy));
  p.Torso.scale.set(sxz, sy, sxz);
  const twist = o.twist || 0;
  p.Torso.rotation.y = twist;

  const sqY = (sy - 1) * 1.0; // Torso top moves with squash so zero neck gap!
  const sh = (o.shrug || 0) + sqY;
  p.HeadPivot.position.y = 4.02 + sqY;
  p.ArmR.position.y = p.ArmL.position.y = 3.9 + sh;

  let yaw = o.headYaw || 0;
  if (o.lookAt) {
    const dx = o.lookAt.x - rig.position.x, dz = o.lookAt.z - rig.position.z;
    let a = Math.atan2(dx, dz) - rig.rotation.y; a = Math.atan2(Math.sin(a), Math.cos(a));
    yaw += Math.max(-0.34, Math.min(0.34, a));
  }
  const sacc = microSaccade(t, sd) * still;
  p.HeadPivot.rotation.set(
    (o.nod || 0) + breath * 0.65,
    yaw + sacc - twist * 0.85,
    (o.tilt || 0) + shift * 0.45
  );

  const sway = (breath - 0.014) * 1.1 * still;
  p.ArmR.rotation.order = p.ArmL.rotation.order = 'YXZ';
  p.ArmR.position.x = -1.5 - 0.30 * Math.abs(o.armRy || 0);
  p.ArmL.position.x = 1.5 + 0.30 * Math.abs(o.armLy || 0);
  p.ArmR.rotation.set((o.armRx || 0) + sway, o.armRy || 0, (o.armRz ?? 0) - 0.06 - breath * 0.7);
  p.ArmL.rotation.set((o.armLx || 0) - sway, o.armLy || 0, (o.armLz ?? 0) + 0.06 + breath * 0.7);
  p.LegR.rotation.set(o.legR || 0, 0, o.legRz || 0);
  p.LegL.rotation.set(o.legL || 0, 0, o.legLz || 0);
  // V9 2-segment limbs: elbows flex forward with arm raise, knees fold back with stride (auto unless a pose sets elbowR/kneeR...)
  if (p.ElbowR) {
    const lim = (x, m) => Math.min(m, Math.max(0, x));
    const elbow = (ax, az) => -(0.14 + 0.5 * lim(Math.max(Math.abs(ax), Math.abs(az)) / 2.6, 1));
    p.ElbowR.rotation.x = o.elbowR ?? elbow(o.armRx || 0, o.armRz || 0);
    p.ElbowL.rotation.x = o.elbowL ?? elbow(o.armLx || 0, o.armLz || 0);
    p.KneeR.rotation.x = o.kneeR ?? lim(0.06 + 0.55 * Math.abs(o.legR || 0) + 1.2 * Math.max(0, -(o.crouch || 0)), 0.9);
    p.KneeL.rotation.x = o.kneeL ?? lim(0.06 + 0.55 * Math.abs(o.legL || 0) + 1.2 * Math.max(0, -(o.crouch || 0)), 0.9);
  }
}

export function blinking(rig, t) {
  if (rig.userData.parts.monumentEyes) return false;
  const sd = seedOf(rig), period = 3.0 + (sd % 1) * 0.8, ph = (t + sd * 0.37) % period;
  return ph < 0.12;
}
