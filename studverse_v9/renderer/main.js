// Browser entry. Builds the episode scene and exposes window.sv for capture.mjs.
// Time is ALWAYS frame / fps; seeking re-simulates from the shot start so any frame is reproducible.
import * as THREE from 'three';
import { createLoader, sanitize, DisposalRegistry } from '../engine/glb_loader.js';
import { Actor, LOCOMOTION_SPEED } from '../engine/rig_controller.js';
import { ProceduralLife } from '../engine/procedural_life.js';
import { FaceCompositor, preloadSprites } from '../engine/face_compositor.js';
import { applyAtmosphere } from '../engine/atmosphere_manager.js';
import { CameraDirector, resolveAnchor } from '../engine/camera_director.js';
import { createPost } from '../engine/post_grading.js';
import { collisionChecks, framingChecks } from '../engine/qa_gate.js';
import { CaptionOverlay, buildWordTimeline } from '../engine/caption_overlay.js';
import { VfxManager } from '../engine/vfx_manager.js';

const STATIC_MOTIONS = new Set(['slow_push_in', 'handheld_subtle', 'follow_dolly', 'rack_focus_to_hale']);
const log = (...a) => console.log(...a);
const getJSON = async (url) => { const r = await fetch(url); if (!r.ok) throw new Error(`fetch ${url}: ${r.status}`); return r.json(); };
const tryJSON = async (url) => { try { const r = await fetch(url); return r.ok && !(r.headers.get('content-type') || '').includes('text/html') ? r.json() : null; } catch { return null; } };
const yawOf = (o) => new THREE.Euler().setFromQuaternion(o.getWorldQuaternion(new THREE.Quaternion()), 'YXZ').y;
const lerpAngle = (a, b, k) => a + Math.atan2(Math.sin(b - a), Math.cos(b - a)) * k;

const W = { };

async function load({ episode, mock, strictFaces }) {
  const story = await getJSON(`/episodes/${episode}/story.json`);
  const rules = await getJSON('/configs/engine_rules.json');
  const atmospheres = await getJSON('/configs/atmospheres.json');
  const [width, height] = story.resolution;
  const fps = story.fps;

  // Exact integer backing buffer; CSS scales it down for the visible preview.
  const canvas = document.getElementById('stage');
  const renderer = new THREE.WebGLRenderer({ canvas, antialias: false, preserveDrawingBuffer: true, powerPreference: 'high-performance' });
  renderer.setPixelRatio(1);
  renderer.setSize(width, height, false);
  renderer.outputColorSpace = THREE.SRGBColorSpace;
  const registry = new DisposalRegistry(renderer);
  const scene = new THREE.Scene();
  const camera = new THREE.PerspectiveCamera(42, width / height, 0.03, 1000);
  const loader = createLoader(renderer);
  log(`[gl] ${renderer.getContext().getParameter(renderer.getContext().VERSION)} | ${gpuName(renderer)}`);

  // Assets: real .glb files, or in-memory stand-ins with the same contract.
  let hub, parcel, bank, bankHipY, chars = {}, props = {};
  const propName = (p) => p.split('/').pop().replace(/\.glb$/, '');
  if (mock) {
    const M = await import('../engine/mock_assets.js');
    hub = M.buildHub(await getJSON('/blender/hub_layout_ep01.json')); parcel = M.buildParcel();
    ({ clips: bank, bankHipY } = M.buildBank());
    for (const c of story.cast) chars[c.id] = M.buildCharacter(c.id);
    for (const p of story.hero_props || []) props[propName(p)] = M.buildProp(propName(p));
    [hub, parcel, ...Object.values(chars), ...Object.values(props)].forEach(sanitize);
    log('[mock] using in-memory stand-in assets');
  } else {
    const L = (p) => loader.load(`/${p}`);
    hub = (await L(story.hub_glb)).scene;
    parcel = story.parcel_backdrop_glb ? (await L(story.parcel_backdrop_glb)).scene : null;
    const bankG = await L(story.animations_bank_glb);
    bank = bankG.animations;
    bankG.scene.updateMatrixWorld(true);
    bankHipY = bankG.scene.getObjectByName('Hips').getWorldPosition(new THREE.Vector3()).y;
    registry.disposeObject(bankG.scene);
    for (const c of story.cast) chars[c.id] = (await L(c.glb)).scene;
    for (const p of story.hero_props || []) props[propName(p)] = (await L(p)).scene;
  }
  scene.add(hub);
  hub.updateMatrixWorld(true);
  // Practical lights: LIGHT_* hub nodes carry {color, intensity, distance} as glTF extras.
  hub.traverse((o) => {
    if (!/^LIGHT_/.test(o.name) || o.userData.color === undefined) return;
    o.add(new THREE.PointLight(o.userData.color, o.userData.intensity ?? 5, o.userData.distance ?? 0, 1.6));
  });
  if (parcel) {
    const slot = hub.getObjectByName('PARCEL_ANCHOR');
    if (slot) { slot.getWorldPosition(parcel.position); parcel.quaternion.copy(slot.getWorldQuaternion(new THREE.Quaternion())); }
    scene.add(parcel);
  }
  for (const [n, p] of Object.entries(props)) {
    const s = hub.getObjectByName(`PROP_${n}`);
    if (s) { s.getWorldPosition(p.position); p.quaternion.copy(s.getWorldQuaternion(new THREE.Quaternion())); }
    p.userData.collider = true; p.name = n;
    scene.add(p);
  }

  // Actors.
  const actors = {};
  await preloadSprites('/assets/faces', { strict: !!strictFaces, log });
  for (const c of story.cast) {
    const root = chars[c.id];
    scene.add(root);
    const actor = new Actor(c.id, root, bank, bankHipY);
    const faceMesh = root.getObjectByName('FaceArc');
    let skin = '#D9A07A', eye, faceY;
    root.traverse((o) => { if (o.userData.skin) skin = o.userData.skin; if (o.userData.eye) eye = o.userData.eye; if (o.userData.face_y) faceY = o.userData.face_y; });
    const face = new FaceCompositor(c.id, skin, story.duration_seconds, eye);
    if (faceMesh) setupFace(faceMesh, face);
    const height = new THREE.Box3().setFromObject(root).getSize(new THREE.Vector3()).y;
    actors[c.id] = { id: c.id, actor, face, life: new ProceduralLife(actor, c.spring_bones), root, height, faceY, cfg: c };
  }

  // Per-actor timeline of clip entries (absolute times).
  for (const a of Object.values(actors)) a.timeline = [];
  story.shots.forEach((s, si) => s.actions.forEach((ac) => actors[ac.actor].timeline.push({
    si, start: s.start_s + (ac.start_offset_s || 0), clip: ac.clip, fade: ac.crossfade_s ?? 0.25,
    look: ac.look_at, expression: ac.expression, layer: ac.layer || 'full',
  })));
  for (const a of Object.values(actors)) a.timeline.sort((x, y) => x.start - y.start);

  const overlay = new CaptionOverlay(width, height, { emphasis: story.caption_emphasis || [] });
  await loadWords(story, actors, overlay);
  const vfx = new VfxManager(scene, story, { props, hub, atmosphereKey: story.atmosphere });

  const atmo = await applyAtmosphere({ renderer, scene, registry, key: story.atmosphere, preset: atmospheres[story.atmosphere], log });
  const post = createPost(renderer, scene, camera, { width, height, bloom: atmo.bloom, overlay: overlay.texture });
  registry.track(post); registry.track(loader); registry.track(overlay); registry.track(vfx);
  const director = new CameraDirector(camera, hub);

  // Static obstacles for QA (hub colliders + props).
  scene.updateMatrixWorld(true);
  const obstacles = [];
  scene.traverse((o) => {
    if ((o.userData.collider || /^COL_/.test(o.name)) && !(o.parent && (o.parent.userData.collider || /^COL_/.test(o.parent.name)))) {
      obstacles.push({ name: o.name, box: new THREE.Box3().setFromObject(o, true), obj: o });
    }
  });

  Object.assign(W, { story, rules, atmospheres, renderer, scene, camera, registry, loader, hub, parcel, actors, props, atmo, post, director, obstacles, overlay, vfx, fps, width, height, simFrame: -1, curShot: -1 });
  return { frames: Math.round(story.duration_seconds * fps), shots: story.shots.length, mock: !!mock };
}

/** FaceArc: transparent decal layer over the head. Picks the texture V direction from the mesh's own UVs. */
function setupFace(mesh, face) {
  const pos = mesh.geometry.attributes.position, uv = mesh.geometry.attributes.uv;
  let top = 0;
  for (let i = 1; i < pos.count; i++) if (pos.getY(i) > pos.getY(top)) top = i;
  face.texture.flipY = uv.getY(top) > 0.5; // Blender/glTF UVs put v=0 at the top
  const m = mesh.material;
  m.map = face.texture;
  m.color?.set('#ffffff');
  Object.assign(m, { transparent: true, alphaTest: 0.02, depthWrite: false, polygonOffset: true, polygonOffsetFactor: -2, polygonOffsetUnits: -2 });
  mesh.castShadow = false; mesh.renderOrder = 2; mesh.userData.noOcclude = true;
  m.needsUpdate = true;
}

function gpuName(renderer) {
  const gl = renderer.getContext();
  const ext = gl.getExtension('WEBGL_debug_renderer_info');
  return ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : 'unknown GPU';
}

/** One word timeline drives both lip-sync (on-screen speaker only) and the kinetic captions (every line, VO too). */
async function loadWords(story, actors, overlay) {
  const words = await tryJSON(`/${story.audio.words_json}`);
  const speakers = await tryJSON(`/${story.audio.speakers_json}`);
  if (!words || !speakers) console.log('[WARN] words.json/speakers.json not found, captions + lip-sync timed from story dialogue text');
  const timeline = buildWordTimeline(story, words, speakers);
  overlay.setWords(timeline);
  for (const [id, a] of Object.entries(actors)) a.face.setWords(timeline.filter((w) => w.speaker === id && w.mode === 'on_screen'));
}

// ---------- deterministic simulation ----------
function targetPoint(spec) {
  if (!spec) return null;
  const [a, b] = spec.split(/[.:]/);
  if (spec.startsWith('prop:')) { const p = W.props[b]; return p ? p.getWorldPosition(new THREE.Vector3()).add(new THREE.Vector3(0, 0.08, 0)) : null; }
  if (spec.startsWith('node:')) { const n = W.hub.getObjectByName(b) || W.scene.getObjectByName(b); return n ? n.getWorldPosition(new THREE.Vector3()) : null; }
  const act = W.actors[a];
  if (!act) return null;
  // Aim at the face centre, a little above the Head bone.
  return act.actor.bones.Head.getWorldPosition(new THREE.Vector3()).add(new THREE.Vector3(0, act.faceY ?? act.height * 0.085, 0)); // face_y: exported face-centre height above the Head joint
}

function travelPlan(a, si) {
  const shot = W.story.shots[si];
  const startMark = W.hub.getObjectByName(`MARK_${a.id}_S${shot.shot}`);
  const endMark = W.hub.getObjectByName(`MARK_${a.id}_S${shot.shot}_END`);
  const entries = a.timeline.filter((e) => e.si === si);
  const segs = entries.map((e, i) => ({ start: e.start, end: entries[i + 1]?.start ?? shot.end_s, w: LOCOMOTION_SPEED[e.clip] ?? 0 }));
  const total = segs.reduce((s, g) => s + (g.end - g.start) * g.w, 0);
  return { startMark, endMark, segs, total };
}

function placeActor(a, t, dt, reset) {
  const p = a.plan;
  if (!p.startMark) return;
  const P0 = p.startMark.getWorldPosition(new THREE.Vector3());
  let k = 0, moving = false;
  if (p.endMark && p.total > 0) {
    let d = 0;
    for (const g of p.segs) { d += Math.max(0, Math.min(t, g.end) - g.start) * g.w; if (t >= g.start && t < g.end && g.w > 0) moving = true; }
    k = Math.min(1, d / p.total);
    if (k >= 1) moving = false;
  }
  const P1 = p.endMark ? p.endMark.getWorldPosition(new THREE.Vector3()) : P0;
  a.root.position.lerpVectors(P0, P1, k);
  const dir = P1.clone().sub(P0);
  const target = moving ? Math.atan2(dir.x, dir.z) : (k >= 1 && p.endMark ? yawOf(p.endMark) : yawOf(p.startMark));
  a.yaw = reset ? target : lerpAngle(a.yaw, target, 1 - Math.exp(-dt / 0.25));
  a.root.rotation.set(0, a.yaw, 0);
}

function beginShot(si) {
  const shot = W.story.shots[si];
  W.curShot = si;
  for (const a of Object.values(W.actors)) {
    const present = shot.actions.some((x) => x.actor === a.id);
    a.root.visible = present;
    a.present = present;
    if (!present) continue;
    const prev = [...a.timeline].reverse().find((e) => e.start < shot.start_s);
    const first = a.timeline.find((e) => e.si === si);
    a.actor.reset(prev ? prev.clip : first.clip);
    a.cursor = a.timeline.indexOf(first);
    a.entry = first;
    a.plan = travelPlan(a, si);
    a.life.reset();
    placeActor(a, shot.start_s, 1 / W.fps, true);
  }
}

function step(frame, first) {
  const dt = 1 / W.fps, t = frame / W.fps;
  for (const a of Object.values(W.actors)) {
    if (!a.present) continue;
    while (a.cursor < a.timeline.length && a.timeline[a.cursor].si === W.curShot && a.timeline[a.cursor].start <= t + 1e-9) {
      const e = a.timeline[a.cursor++];
      a.actor.play(e.clip, e.fade, e.layer);
      a.entry = e;
    }
    placeActor(a, t, dt, false);
    a.life.restore();
    a.actor.update(first ? 0 : dt);
  }
  // Life runs after every mixer has updated (look-at targets may be other actors).
  W.scene.updateMatrixWorld(true);
  for (const a of Object.values(W.actors)) {
    if (!a.present) continue;
    a.life.update(dt, t, targetPoint(a.entry.look));
    a.face.update(t, a.entry.expression);
  }
}

function shotIndexAt(frame) {
  const t = frame / W.fps, shots = W.story.shots;
  const i = shots.findIndex((s) => t >= s.start_s - 1e-9 && t < s.end_s - 1e-9);
  return i < 0 ? shots.length - 1 : i;
}

function seek(frame) {
  const si = shotIndexAt(frame);
  if (si !== W.curShot || frame !== W.simFrame + 1) {
    beginShot(si);
    const f0 = Math.round(W.story.shots[si].start_s * W.fps);
    for (let f = f0; f <= frame; f++) step(f, f === f0);
  } else step(frame, false);
  W.simFrame = frame;
  return si;
}

function poseCamera(frame) {
  const si = W.curShot, shot = W.story.shots[si];
  const t = frame / W.fps, k = (t - shot.start_s) / (shot.end_s - shot.start_s);
  const dofActor = W.actors[shot.dof_target.split('.')[0]];
  const travel = dofActor?.plan?.startMark ? dofActor.root.position.clone().sub(dofActor.plan.startMark.getWorldPosition(new THREE.Vector3())) : new THREE.Vector3();
  const focusPoint = targetPoint(shot.dof_target);
  const rackFrom = shot.actions.find((a) => a.actor !== dofActor?.id);
  const focus = W.director.apply(shot, THREE.MathUtils.clamp(k, 0, 1), { time: t, travel, focusPoint, rackFromPoint: rackFrom ? targetPoint(`${rackFrom.actor}.Head`) : null });
  return { shot, focus, focusPoint };
}

function render(frame) {
  seek(frame);
  const { shot, focus, focusPoint } = poseCamera(frame);
  const fwd = new THREE.Vector3(0, 0, -1).applyQuaternion(W.camera.quaternion);
  W.atmo.focus(W.camera.position.clone().addScaledVector(fwd, 4).lerp(focusPoint, 0.5).setY(0), frame / W.fps);
  const sun = W.atmo.sun; sun.userData.base ??= sun.intensity;
  sun.intensity = sun.userData.base * (shot.sun_scale ?? 1); // optional per-shot key trim (story.json)
  W.post.setDof(focus, shot.dof_bokeh_scale);
  const fx = W.vfx.update(frame / W.fps, W.curShot, focusPoint);
  W.post.setFinish(fx.glitch, frame / W.fps);
  W.overlay.setTitle(fx.title);
  W.overlay.update(frame / W.fps);
  W.post.render();
  return { shot: shot.shot, focus };
}

// ---------- QA inside the scene ----------
function validate() {
  const out = { schema: [], lint: [], collision: [], framing: [] };
  const bankClips = new Set(Object.keys(Object.values(W.actors)[0].actor.actions));
  for (const s of W.story.shots) {
    for (const n of [s.camera_anchor, s.camera_end_anchor].filter(Boolean)) if (!resolveAnchor(W.hub, n)) out.schema.push(`shot ${s.shot}: camera anchor ${n} not in hub`);
    for (const a of s.actions) {
      if (!bankClips.has(a.clip)) out.schema.push(`shot ${s.shot}: clip ${a.clip} not in animations bank`);
      if (a.look_at && !targetPoint(a.look_at)) out.lint.push(`shot ${s.shot}: look_at ${a.look_at} not found`);
      if (!W.hub.getObjectByName(`MARK_${a.actor}_S${s.shot}`)) out.lint.push(`shot ${s.shot}: missing mark MARK_${a.actor}_S${s.shot}`);
    }
    if (!targetPoint(s.dof_target)) out.lint.push(`shot ${s.shot}: dof_target ${s.dof_target} not found`);
  }
  if (!W.atmospheres[W.story.atmosphere]) out.schema.push(`atmosphere ${W.story.atmosphere} missing`);
  if (out.schema.length) return out;

  const occluders = [W.hub, ...Object.values(W.props)];
  for (const s of W.story.shots) {
    let seen = 0;
    const samples = [0.1, 0.3, 0.5, 0.7, 0.9];
    for (const k of samples) {
      const frame = Math.round((s.start_s + k * (s.end_s - s.start_s)) * W.fps);
      seek(frame);
      const { focusPoint } = poseCamera(frame);
      const tag = `shot ${s.shot} @${(frame / W.fps).toFixed(2)}s`;
      const present = Object.values(W.actors).filter((a) => a.present).map((a) => ({ id: a.id, actor: a.actor }));
      out.collision.push(...collisionChecks({ actors: present, obstacles: W.obstacles }, tag));
      // A subject walking out of a locked shot is a deliberate exit, not a framing error.
      const dofA = W.actors[s.dof_target.split('.')[0]];
      const exiting = dofA?.present && LOCOMOTION_SPEED[dofA.entry.clip] && dofA.plan.endMark;
      const fr = framingChecks({ camera: W.camera, actors: present, obstacles: W.obstacles, occluders, focusPoint, focusActorId: s.dof_target, requireSubject: STATIC_MOTIONS.has(s.camera_motion) && !exiting }, tag);
      out.framing.push(...fr.errs);
      if (fr.subjectVisible) seen++;
    }
    if (!seen) out.framing.push(`shot ${s.shot}: ${s.dof_target} never in frame`);
    // Render the shot mid-point once so every GPU resource is really uploaded before the leak check.
    render(Math.round((s.start_s + s.end_s) / 2 * W.fps));
  }
  out.lipsync = lipsyncCheck();
  for (const f of out.lipsync.frozen) out.lint.push(`lip-sync: ${f}`);
  return out;
}

/** Every on-screen line must visibly move its speaker's mouth: sample frames across the line, read the drawn viseme. */
function lipsyncCheck() {
  const res = { lines: 0, frozen: [], changes: 0 };
  for (const a of Object.values(W.actors)) {
    const words = a.face.words;
    const lines = [];
    for (const w of words) {
      const last = lines.at(-1);
      if (last && w.start - last.end < 0.35) { last.end = w.end; last.n++; } else lines.push({ start: w.start, end: w.end, n: 1 });
    }
    for (const L of lines) {
      res.lines++;
      const seen = new Set();
      const f0 = Math.ceil(L.start * W.fps), f1 = Math.floor(L.end * W.fps);
      for (let f = f0; f <= f1; f += 2) {
        seek(f);
        if (!a.present) continue;
        seen.add(a.face.key.split('|')[2]);
      }
      res.changes += Math.max(0, seen.size - 1);
      if (seen.size < 2) res.frozen.push(`${a.id} frozen mouth ${L.start.toFixed(2)}-${L.end.toFixed(2)}s (${[...seen].join(',') || 'not on screen'})`);
    }
  }
  return res;
}

function dispose() {
  for (const a of Object.values(W.actors)) { a.actor.dispose(); a.face.dispose(); }
  return W.registry.disposeAll(W.scene);
}

window.sv = {
  load, seek, render, validate, dispose,
  grab: (type = 'image/png', q = 0.95) => W.renderer.domElement.toDataURL(type, q),
  info: () => ({ frames: Math.round(W.story.duration_seconds * W.fps), memory: { ...W.renderer.info.memory } }),
};
window.svReady = true;
