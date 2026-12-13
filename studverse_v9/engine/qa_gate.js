// QA gate. Pure functions, usable from Node (schema/lint, frame pixels) and the browser (scene checks).
import * as THREE from 'three';
import { MOTIONS, NEEDS_END_ANCHOR } from './camera_director.js';
import { EXPRESSIONS } from './face_compositor.js';
import { VFX_TYPES } from './vfx_manager.js';

const EPS = 1e-6;
const isNum = (x) => typeof x === 'number' && Number.isFinite(x);

/** Schema + lint over story.json. `files.exists(relPath)` is injected so this stays platform-free. */
export function validateStory(story, { atmospheres, rules, exists, mock, requireAudio = false }) {
  const schema = [], lint = [], warn = [];
  const req = (cond, msg) => { if (!cond) schema.push(msg); };
  for (const k of ['episode_id', 'title', 'duration_seconds', 'fps', 'resolution', 'hub_glb', 'animations_bank_glb', 'atmosphere', 'audio', 'cast', 'shots', 'proof_still_shots']) req(story[k] !== undefined, `missing top-level "${k}"`);
  if (schema.length) return { schema, lint, warn };
  const fmt = rules.format;
  req(story.fps === fmt.fps, `fps must be ${fmt.fps}`);
  req(story.resolution[0] === fmt.capture_resolution[0] && story.resolution[1] === fmt.capture_resolution[1], `resolution must be ${fmt.capture_resolution.join('x')}`);
  req(story.audio.copyright_safe_confirmed === true, 'audio.copyright_safe_confirmed must be true');
  req(!!atmospheres[story.atmosphere], `unknown atmosphere "${story.atmosphere}"`);
  const cast = new Set(story.cast.map((c) => c.id));
  req(cast.size === story.cast.length, 'duplicate cast ids');

  // Timeline: shots numbered 1..n, continuous from 0.0 to duration_seconds.
  let t = 0;
  story.shots.forEach((s, i) => {
    const id = `shot ${s.shot ?? i + 1}`;
    req(s.shot === i + 1, `${id}: shots must be numbered 1..n in order`);
    req(isNum(s.start_s) && isNum(s.end_s) && s.end_s > s.start_s, `${id}: bad start_s/end_s`);
    req(Math.abs(s.start_s - t) < EPS, `${id}: gap/overlap, starts at ${s.start_s} but previous ended at ${t}`);
    t = s.end_s;
    req(typeof s.camera_anchor === 'string', `${id}: missing camera_anchor`);
    req(MOTIONS.includes(s.camera_motion), `${id}: unknown camera_motion "${s.camera_motion}"`);
    if (NEEDS_END_ANCHOR.has(s.camera_motion)) req(typeof s.camera_end_anchor === 'string', `${id}: ${s.camera_motion} needs camera_end_anchor`);
    req(Array.isArray(s.actions) && Array.isArray(s.dialogue) && Array.isArray(s.sfx), `${id}: actions/dialogue/sfx must be arrays`);
    const dur = s.end_s - s.start_s;
    for (const a of s.actions || []) {
      req(cast.has(a.actor), `${id}: unknown actor "${a.actor}"`);
      req(typeof a.clip === 'string', `${id}: action without clip`);
      req(EXPRESSIONS.includes(a.expression), `${id}: ${a.actor} unknown expression "${a.expression}"`);
      if (a.start_offset_s !== undefined && !(a.start_offset_s >= 0 && a.start_offset_s < dur)) lint.push(`${id}: ${a.actor} start_offset_s outside shot`);
      if (!(a.crossfade_s >= 0 && a.crossfade_s <= 1)) lint.push(`${id}: ${a.actor} crossfade_s should be within 0..1`);
      if (a.look_at && !/^(prop|node):\w+$|^\w+\.Head$/.test(a.look_at)) lint.push(`${id}: bad look_at "${a.look_at}"`);
      if (a.look_at && /\.Head$/.test(a.look_at) && !cast.has(a.look_at.split('.')[0])) lint.push(`${id}: look_at unknown actor "${a.look_at}"`);
    }
    for (const v of s.vfx || []) {
      if (!VFX_TYPES.includes(v.type)) lint.push(`${id}: unknown vfx type "${v.type}"`);
      if (!((v.start_offset_s ?? 0) >= 0 && (v.start_offset_s ?? 0) < dur)) lint.push(`${id}: vfx ${v.type} start_offset_s outside shot`);
    }
    const dofActor = (s.dof_target || '').split('.')[0];
    if (!cast.has(dofActor)) lint.push(`${id}: dof_target "${s.dof_target}" is not a cast member's Head`);
    if (!(s.dof_bokeh_scale >= 0 && s.dof_bokeh_scale <= 6)) lint.push(`${id}: dof_bokeh_scale out of 0..6`);
    for (const d of s.dialogue || []) {
      if (!cast.has(d.speaker)) lint.push(`${id}: unknown speaker "${d.speaker}"`);
      if (!['VO', 'on_screen'].includes(d.mode)) lint.push(`${id}: dialogue mode must be VO|on_screen`);
      if (d.mode === 'on_screen' && !(s.actions || []).some((a) => a.actor === d.speaker)) lint.push(`${id}: on_screen speaker ${d.speaker} is not in the shot`);
    }
  });
  req(Math.abs(t - story.duration_seconds) < EPS, `timeline ends at ${t}, duration_seconds is ${story.duration_seconds}`);
  if (story.caption_emphasis !== undefined && !Array.isArray(story.caption_emphasis)) lint.push('caption_emphasis must be an array of words');
  for (const p of story.proof_still_shots) if (!story.shots.some((s) => s.shot === p)) lint.push(`proof_still_shots: no shot ${p}`);

  // Files. Mock mode may run without assets/audio; real mode may not.
  const fileList = [story.hub_glb, story.animations_bank_glb, story.parcel_backdrop_glb, ...story.cast.map((c) => c.glb), ...(story.hero_props || [])].filter(Boolean);
  const audio = ['voice_file', 'words_json', 'speakers_json', 'bgm_file'].map((k) => story.audio[k]).filter(Boolean);
  // Mock mode may run without assets; audio is only mandatory for the final render.
  for (const f of fileList) if (!exists(f)) (mock ? warn : schema).push(`missing file ${f}`);
  for (const f of audio) if (!exists(f)) (requireAudio ? schema : warn).push(`missing audio ${f}`);
  return { schema, lint, warn };
}

/**
 * 16x16 uniform full-frame grid check on RGBA/RGB pixel data.
 * Fails on black frames and on blown-white NaN streaks.
 */
export function frameCheck(data, width, height, channels = 4) {
  const G = 16, cells = new Float64Array(G * G), counts = new Float64Array(G * G);
  let white = 0, total = 0;
  for (let y = 0; y < height; y++) {
    const gy = Math.min(G - 1, (y * G / height) | 0);
    for (let x = 0; x < width; x++) {
      const i = (y * width + x) * channels;
      const r = data[i], g = data[i + 1], b = data[i + 2];
      const l = (0.2126 * r + 0.7152 * g + 0.0722 * b) / 255;
      const c = gy * G + Math.min(G - 1, (x * G / width) | 0);
      cells[c] += l; counts[c]++;
      if (r === 255 && g === 255 && b === 255) white++;
      total++;
    }
  }
  let sum = 0, dark = 0;
  for (let c = 0; c < G * G; c++) { cells[c] /= counts[c]; sum += cells[c]; if (cells[c] < 6 / 255) dark++; }
  const mean = sum / (G * G), whiteFrac = white / total;
  const errors = [];
  if (mean < 8 / 255 || dark / (G * G) >= 0.9) errors.push(`black frame (mean luma ${mean.toFixed(4)}, ${dark}/256 dark cells)`);
  if (whiteFrac > 0.005) errors.push(`white streak / NaN pixels (${(whiteFrac * 100).toFixed(2)}% pure white)`);
  return { ok: errors.length === 0, mean, darkCells: dark, whiteFrac, errors };
}

/** Summary line required by the gate. */
export const summaryLine = (c) => `${c.schema} schema, ${c.lint} lint, ${c.collision} collision, ${c.framing} framing`;

// ---------- Browser-side scene checks (collision + framing) ----------
const BODY_BONES = ['Hips', 'Spine2', 'Head', 'LeftUpLeg', 'RightUpLeg', 'LeftFoot', 'RightFoot'];
const _p = new THREE.Vector3(), _a = new THREE.Vector3(), _b = new THREE.Vector3();

export function actorBox(actor) {
  const box = new THREE.Box3();
  for (const n of BODY_BONES) box.expandByPoint(actor.bones[n].getWorldPosition(_p));
  box.expandByScalar(0.1);
  box.max.y += 0.12; // head volume above the Head bone
  return box;
}

/** Collision checks for one sampled moment. `world` = { actors: [{id, actor}], obstacles: [{name, box}] } */
export function collisionChecks(world, tag) {
  const errs = [];
  const boxes = world.actors.map((a) => ({ id: a.id, box: actorBox(a.actor) }));
  for (let i = 0; i < boxes.length; i++) {
    for (let j = i + 1; j < boxes.length; j++) if (boxes[i].box.intersectsBox(boxes[j].box)) errs.push(`${tag}: ${boxes[i].id} overlaps ${boxes[j].id}`);
    const shrunk = boxes[i].box.clone().expandByScalar(-0.04);
    for (const o of world.obstacles) if (shrunk.intersectsBox(o.box)) errs.push(`${tag}: ${boxes[i].id} inside ${o.name}`);
  }
  return errs;
}

/**
 * Framing checks for one sampled moment.
 * world = { camera, actors, obstacles, occluders: Object3D[], focusPoint, focusActorId, requireSubject }
 */
export function framingChecks(world, tag) {
  const errs = [];
  const cam = world.camera;
  cam.updateMatrixWorld(true);
  const camPos = cam.getWorldPosition(new THREE.Vector3());
  for (const o of world.obstacles) if (o.box.containsPoint(camPos)) errs.push(`${tag}: camera inside ${o.name}`);
  for (const { id, actor } of world.actors) if (actorBox(actor).expandByScalar(0.12).containsPoint(camPos)) errs.push(`${tag}: camera inside/too close to ${id}`);
  const focusId = world.focusActorId.split('.')[0];
  const occluders = [...world.occluders, ...world.actors.filter((a) => a.id !== focusId).map((a) => a.actor.root)];
  const inFrame = (p, mx = 0.9, my = 0.92) => {
    const v = p.clone().project(cam);
    return v.z > -1 && v.z < 1 && Math.abs(v.x) < mx && Math.abs(v.y) < my;
  };
  const subjectVisible = inFrame(world.focusPoint);
  if (subjectVisible) {
    const dir = world.focusPoint.clone().sub(camPos), dist = dir.length();
    const hit = new THREE.Raycaster(camPos, dir.normalize(), 0.05, dist - 0.3).intersectObjects(occluders, true)
      .find((h) => h.object.visible && h.object.material?.visible !== false && !h.object.userData.noOcclude && !h.object.isPoints);
    if (hit) errs.push(`${tag}: ${world.focusActorId} face occluded by ${hit.object.name || hit.object.parent?.name || 'mesh'}`);
  } else if (world.requireSubject) errs.push(`${tag}: ${world.focusActorId} head out of frame`);
  for (const { id, actor } of world.actors) {
    let flatArms = 0;
    for (const s of ['Left', 'Right']) {
      const fore = actor.bones[`${s}ForeArm`].getWorldPosition(new THREE.Vector3());
      const hand = actor.bones[`${s}Hand`].getWorldPosition(new THREE.Vector3());
      const arm = actor.bones[`${s}Arm`].getWorldPosition(new THREE.Vector3());
      const foreDir = _a.copy(hand).sub(fore).normalize();
      const toCam = _b.copy(camPos).sub(hand);
      if (toCam.length() < 5 && inFrame(hand, 1, 1) && foreDir.dot(toCam.normalize()) > 0.88) errs.push(`${tag}: ${id} ${s} cuff points into the lens`);
      if (Math.abs(fore.clone().sub(arm).normalize().y) < 0.2) flatArms++;
    }
    if (flatArms === 2) errs.push(`${tag}: ${id} is in a T-pose`);
  }
  return { errs, subjectVisible };
}
