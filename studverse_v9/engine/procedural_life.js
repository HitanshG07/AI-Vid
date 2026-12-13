// Runs every frame AFTER mixer.update(dt): breathing, damped look-at IK, spring bones.
import * as THREE from 'three';

const D2R = Math.PI / 180;
const MAX_YAW = 45 * D2R, MAX_PITCH = 25 * D2R;
const _v = new THREE.Vector3(), _v2 = new THREE.Vector3(), _q = new THREE.Quaternion(), _q2 = new THREE.Quaternion();
const _qr = new THREE.Quaternion(), _qw = new THREE.Quaternion(), _qi = new THREE.Quaternion(), _e = new THREE.Euler();
const damp = (cur, target, tau, dt) => cur + (target - cur) * (1 - Math.exp(-dt / tau));

/** Rotate `bone` by a world-space rotation `qWorld`, whatever its local axes are (works for any rig). */
function rotateWorld(bone, qWorld) {
  bone.parent.getWorldQuaternion(_q2);
  _q.copy(_q2).invert().multiply(qWorld).multiply(_q2);
  bone.quaternion.premultiply(_q);
  bone.updateMatrixWorld(true);
}

export class ProceduralLife {
  constructor(actor, springBones = []) {
    this.a = actor;
    this.springs = springBones.filter((n) => actor.bones[n]).map((n) => ({
      bone: actor.bones[n], driver: actor.bones[n === 'BagStrap' ? 'Spine2' : 'Hips'],
      k: n === 'BagStrap' ? 70 : 45, d: n === 'BagStrap' ? 9 : 7, x: 0, z: 0, vx: 0, vz: 0, prev: null,
    }));
    // Bones this layer offsets. Three's PropertyMixer only writes a bone when its sampled value changes,
    // so offsets must be undone before the next mixer.update() or they accumulate on held poses.
    this.touched = ['Spine1', 'Spine2', 'Neck', 'Head', 'LeftShoulder', 'RightShoulder'].map((n) => actor.bones[n]);
    this.saved = this.touched.map(() => new THREE.Quaternion());
    this.dirty = false;
    this.reset();
  }

  /** Call BEFORE mixer.update(): put back the pure animation pose. */
  restore() {
    if (!this.dirty) return;
    this.touched.forEach((b, i) => b.quaternion.copy(this.saved[i]));
    this.dirty = false;
  }

  reset() {
    this.dirty = false;
    this.yaw = 0; this.pitch = 0; this.torsoYaw = 0;
    for (const s of this.springs) { s.x = s.z = s.vx = s.vz = 0; s.prev = null; }
  }

  /** @param target THREE.Vector3 world point or null; @param t absolute time (s) */
  update(dt, t, target) {
    const { bones, root } = this.a;
    root.updateMatrixWorld(true);
    this.touched.forEach((b, i) => this.saved[i].copy(b.quaternion));
    this.dirty = true;
    // Breathing: 0.25 Hz on Spine1 X and the shoulders' Z.
    const b = Math.sin(2 * Math.PI * 0.25 * t);
    bones.Spine1.rotateX(0.018 * b);
    bones.LeftShoulder.rotateZ(0.012 * b);
    bones.RightShoulder.rotateZ(-0.012 * b);
    root.updateMatrixWorld(true);

    // Damped look-at, solved in the character's root space (faces +Z).
    let ty = 0, tp = 0;
    root.getWorldQuaternion(_qr);
    if (target) {
      bones.Head.getWorldPosition(_v);
      _v2.copy(target).sub(_v);
      _v2.applyQuaternion(_q.copy(_qr).invert());
      ty = THREE.MathUtils.clamp(Math.atan2(_v2.x, _v2.z), -MAX_YAW, MAX_YAW);
      tp = THREE.MathUtils.clamp(Math.atan2(_v2.y, Math.hypot(_v2.x, _v2.z)), -MAX_PITCH, MAX_PITCH);
    }
    // Head leads; the torso follows 0.15 s later with a small share of the yaw.
    this.yaw = damp(this.yaw, ty, 0.15, dt);
    this.pitch = damp(this.pitch, tp, 0.15, dt);
    this.torsoYaw = damp(this.torsoYaw, ty * 0.15, 0.30, dt);
    const apply = (bone, yaw, pitch) => {
      _qw.setFromEuler(_e.set(-pitch, yaw, 0, "YXZ"));
      rotateWorld(bone, _qw.premultiply(_qr).multiply(_qi.copy(_qr).invert()));
    };
    if (target || Math.abs(this.yaw) > 1e-4) {
      apply(bones.Spine2, this.torsoYaw, 0);
      apply(bones.Neck, (this.yaw - this.torsoYaw) * 0.3, this.pitch * 0.3);
      apply(bones.Head, (this.yaw - this.torsoYaw) * 0.7, this.pitch * 0.7);
    }

    // Spring bones swing against the driver's acceleration (in root space).
    for (const s of this.springs) {
      s.driver.getWorldPosition(_v);
      if (!s.prev) s.prev = { p: _v.clone(), vel: new THREE.Vector3() };
      const vel = _v2.copy(_v).sub(s.prev.p).divideScalar(dt);
      const acc = vel.clone().sub(s.prev.vel).divideScalar(dt).applyQuaternion(_q.copy(_qr).invert());
      s.prev.p.copy(_v); s.prev.vel.copy(vel);
      acc.clampLength(0, 40);
      s.vx += (-s.k * s.x - s.d * s.vx + acc.z * 0.02) * dt; // fore/aft acceleration swings around X
      s.vz += (-s.k * s.z - s.d * s.vz - acc.x * 0.02) * dt;
      s.x = THREE.MathUtils.clamp(s.x + s.vx * dt, -0.6, 0.6);
      s.z = THREE.MathUtils.clamp(s.z + s.vz * dt, -0.4, 0.4);
      s.bone.rotation.set(s.x, 0, s.z);
    }
    root.updateMatrixWorld(true);
  }
}
