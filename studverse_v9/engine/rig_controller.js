// Binds any rig_studverse_master character to the shared animations bank.
// One AnimationMixer per actor, an upper and a lower layer, crossFadeTo(next, s, true) transitions.
import * as THREE from 'three';

export const MASTER_BONES = ['Hips', 'Spine', 'Spine1', 'Spine2', 'Neck', 'Head',
  ...['Left', 'Right'].flatMap((s) => [`${s}Shoulder`, `${s}Arm`, `${s}ForeArm`, `${s}Hand`,
    `${s}UpLeg`, `${s}Leg`, `${s}Foot`, `${s}ToeBase`])];
const LOWER = new Set(['Hips', 'Spine', 'CoatHem',
  ...['Left', 'Right'].flatMap((s) => [`${s}UpLeg`, `${s}Leg`, `${s}Foot`, `${s}ToeBase`])]);
const SPRING = new Set(['CoatHem', 'BagStrap']); // driven by procedural_life, never by clips
export const LOCOMOTION_SPEED = { kid_bounce_walk: 1, adult_stride: 1, crouch_sneak: 0.35 };

const boneOf = (trackName) => trackName.split('.')[0];

/** Split a clip into upper/lower subclips by bone. Hips position is scaled to this actor's hip height. */
function splitClip(clip, hipScale) {
  const lower = [], upper = [];
  for (const tr of clip.tracks) {
    // Only rotations + Hips translation are retargetable. Exporters often bake every bone's rest
    // translation/scale into the clip, which would resize the actor to the bank skeleton.
    const [bone, prop] = tr.name.split('.');
    if ((prop !== 'quaternion' && tr.name !== 'Hips.position') || SPRING.has(bone)) continue;
    const t = tr.clone();
    if (t.name === 'Hips.position') for (let i = 0; i < t.values.length; i++) t.values[i] *= hipScale;
    (LOWER.has(boneOf(t.name)) ? lower : upper).push(t);
  }
  return {
    upper: new THREE.AnimationClip(`${clip.name}__upper`, clip.duration, upper),
    lower: new THREE.AnimationClip(`${clip.name}__lower`, clip.duration, lower),
  };
}

export class Actor {
  /** @param root Object3D containing the master bones; @param bank AnimationClip[]; @param bankHipY rest Hips height of the bank skeleton */
  constructor(id, root, bank, bankHipY) {
    this.id = id;
    this.root = root;
    this.bones = {};
    root.traverse((o) => { if (o.isBone || o.name) this.bones[o.name] ??= o; });
    const missing = MASTER_BONES.filter((b) => !this.bones[b]);
    if (missing.length) throw new Error(`[rig] ${id} missing bones: ${missing.join(', ')}`);
    root.updateMatrixWorld(true);
    const hipY = this.bones.Hips.getWorldPosition(new THREE.Vector3()).y - root.position.y;
    this.mixer = new THREE.AnimationMixer(root);
    this.actions = {};
    for (const clip of bank) {
      const { upper, lower } = splitClip(clip, hipY / bankHipY);
      this.actions[clip.name] = { upper: this.mixer.clipAction(upper), lower: this.mixer.clipAction(lower) };
    }
    this.current = { upper: null, lower: null };
  }

  hasClip(name) { return !!this.actions[name]; }

  /** Hard reset (shot start): stop everything and hold `clip` at full weight from time `t0`. */
  reset(clip, t0 = 0) {
    this.mixer.stopAllAction();
    this.current = { upper: null, lower: null };
    this.mixer.setTime(0);
    if (clip) for (const layer of ['upper', 'lower']) {
      const a = this.actions[clip][layer];
      a.reset().setEffectiveWeight(1).play();
      a.time = t0 % a.getClip().duration;
      this.current[layer] = a;
    }
  }

  /** Crossfade to `clip`; layer 'full' switches both halves, 'upper' only layers a gesture over the walk. */
  play(clip, fade = 0.25, layer = 'full') {
    for (const l of layer === 'full' ? ['upper', 'lower'] : [layer]) {
      const next = this.actions[clip][l];
      const prev = this.current[l];
      if (prev === next) continue;
      next.reset().setEffectiveWeight(1).play();
      if (prev && fade > 0) prev.crossFadeTo(next, fade, true);
      else prev?.stop();
      this.current[l] = next;
    }
  }

  update(dt) { this.mixer.update(dt); }

  dispose() { this.mixer.stopAllAction(); this.mixer.uncacheRoot(this.root); }
}
