// V8 production engine (page side). ONE renderer / composer / camera; set plugins pre-built and toggled; each story.json
// is compiled to a per-frame runtime, rendered, captured in-page (WebCodecs) and QA-gated.
//   window.engineReady -> info   window.mountJson(story, audio) -> info   window.renderFrame(f)   window.storyQa(step)
//   window.captureStory(id)   window.snap(name, f, opts)   window.renderMarks(set, zone)   window.captionBoxes()
//   window.unmountStory()   window.mem()
import * as THREE from 'three';
import { makeRenderer, W, H } from './renderer.js';
import { makeComposer } from './postfx.js';
import { loadFaces, loadHairAssets, makeRig, setFace, setDecal, setOutfit, headWorld, disposeRig, easeOutBack, clamp01, smooth, setMonumentEyes } from './rig.js';
import { loadStillpointGlbs, glbMaterials } from './glb.js';
import { createAuraGlow, createHeartOrb, createHeldProp, createChimeRing } from './vfx.js';
import { buildMoods } from './moods.js';
import { buildWeather } from './weather.js';
import { makeCounter } from './hud.js';
import { penetration, obbFromMesh, obbFromBox3 } from './qa_bench.js';
import { pose, gait, PRESETS, blend, blinking, antic, back, springStep } from './anim.js';
import { shoot, focalToVerticalFov } from './camera.js';
import { framingErrors, rigRect } from './qa_framing.js';
import { checkHair, HAIR_OK } from './hair_catalog.js';
import { compileStory } from './story_compiler.js';
import { makeLipsync } from './lipsync.js';
import { captureRange, blackProbe } from './capture_bridge.js';
import { buildPhone } from '../props/phone.js';
import townStreet from '../sets/town_street.js';
import schoolCampus from '../sets/school_campus.js';
import pinecrestPark from '../sets/pinecrest_park.js';
import oakhavenMarketPier from '../sets/oakhaven_market_pier.js';
import { MARKS, SCHOOL_ZONES } from '../sets/marks.js';

const PLUGINS = [townStreet, schoolCampus, pinecrestPark, oakhavenMarketPier];
const T0 = performance.now();
const canvas = document.getElementById('c');
const renderer = makeRenderer(canvas);
const scene = new THREE.Scene();
const camera = new THREE.PerspectiveCamera(40, W / H, 0.1, 900);
const V = (x, y, z) => new THREE.Vector3(x, y, z);

let E = null, story = null, switches = 0, activeKey = null, owned = [], huds = [], curSet = null;
const rim = new THREE.SpotLight(0xfff0dc, 0, 16, 0.55, 0.85, 1.4);      // auto close-up rim: behind the speaker, no shadow
rim.castShadow = false; scene.add(rim, rim.target);

async function init() {
  const [faces, hairs, glbS, built] = await Promise.all([loadFaces(), loadHairAssets(HAIR_OK), loadStillpointGlbs(), Promise.all(PLUGINS.map((p) => p.build()))]);
  const sets = Object.fromEntries(built.map((s) => [s.name, s]));
  Object.values(sets).forEach((s) => { s.root.visible = false; scene.add(s.root); });
  const daySky = sets.town_street.world.daySky, sunsetSky = sets.town_street.world.sunsetSky, nightSky = sets.pinecrest_park.nightSky;
  scene.add(daySky, sunsetSky, nightSky);                                         // global skies, toggled by mood
  const moods = buildMoods(renderer, scene), weather = buildWeather(scene), post = makeComposer(renderer, scene, camera);
  E = { faces, hairs, sets, moods, weather, post, daySky, sunsetSky, nightSky };
  for (const [s, m, z] of [['town_street', 'sunny_vibrant'], ['school_campus', 'indoor_school', 'hallway'], ['school_campus', 'indoor_school', 'classroom'],
    ['school_campus', 'sunny_vibrant', 'rooftop'], ['school_campus', 'golden_sunset', 'rooftop'], ['pinecrest_park', 'magical_night'], ['town_street', 'rainy_grey'], ['town_street', 'magical_night'],
    ['oakhaven_market_pier', 'harbor_overcast'], ['oakhaven_market_pier', 'harbor_golden']]) {
    useSet(s, m, z, 'none'); shoot(camera, V(0, 4, 16).add(V(...(z ? SCHOOL_ZONES[z].center : [0, 0, 0]))), V(0, 3, 0), 40, 0, {});
    renderer.compile(scene, camera); post.composer.render();
  }
  for (const w of E.weather.presets) { E.weather.set(w); renderer.compile(scene, camera); post.composer.render(); }
  E.weather.set('none');
  post.overlay.draw([{ type: 'gold_flash', k: 0.5 }], {}, 0, 0); post.composer.render(); post.overlay.draw([], {}, 0, 0);
  const warm = Object.values(hairs).map((h, i) => { const r = makeRig('warm' + i, 'boy', faces, h); r.position.set(i * 3 - 15, 0.3, 0); scene.add(r); return r; });
  useSet('town_street', 'sunny_vibrant'); post.composer.render();
  warm.forEach(disposeRig); post.composer.render();
  switches = 0;
  return { gpu: gpuInfo(), loadMs: performance.now() - T0, hairLoaded: Object.keys(hairs).length, glb: glbS, glbMats: glbMaterials, baseline: mem(), sets: Object.keys(sets) };
}

function useSet(name, mood, zone, weather = 'none') {
  const key = `${name}|${mood}|${zone}|${weather}`;
  if (key === activeKey) return curSet;
  const set = E.sets[name];
  Object.values(E.sets).forEach((s) => { s.root.visible = s === set; });
  const zs = zone ? SCHOOL_ZONES[zone] : null;
  E.moods.apply(mood, zs ? { ...set, shadowBox: zs.shadowBox } : set);
  const night = mood === 'magical_night';
  E.daySky.visible = mood === 'sunny_vibrant'; E.sunsetSky.visible = mood === 'golden_sunset' || mood === 'harbor_golden'; E.nightSky.visible = night;
  if (name === 'town_street') { set.setNight(night); set.setWet(weather === 'rain'); set.world.leaves.visible = mood === 'sunny_vibrant'; }
  if (name === 'oakhaven_market_pier') set.setMood?.(mood);
  if (name === 'school_campus') { set.setZone?.(zone); set.rooftopSky?.userData.setNight(mood === 'golden_sunset' || night); }
  E.weather.set(weather, V(...(zs ? zs.center : [0, 0, 0])));
  if (activeKey && activeKey.split('|')[0] + activeKey.split('|')[2] !== name + zone) switches++;
  activeKey = key; curSet = set;
  return set;
}

function mem() { const m = renderer.info.memory; return { geometries: m.geometries, textures: m.textures, programs: renderer.info.programs?.length ?? 0 }; }
function gpuInfo() { const gl = renderer.getContext(), ext = gl.getExtension('WEBGL_debug_renderer_info');
  return { renderer: ext ? gl.getParameter(ext.UNMASKED_RENDERER_WEBGL) : gl.getParameter(gl.RENDERER) }; }

// ---------------------------------------------------------------- compiler API (everything a story may touch)
function makeApi() {
  owned = []; huds = [];
  return {
    V, THREE, camera, aspect: W / H, PRESETS, pose, gait, blend, antic, back, springStep, focalToVerticalFov, headWorld, easeOutBack,
    groundY: (set, x, z) => E.sets[set].groundY(x, z),
    useSet, car: E.sets.town_street.car,
    makeCast(defs) {
      const out = {};
      for (const [name, d] of Object.entries(defs)) {
        checkHair(d.hair);
        const tint = typeof d.hairTint === 'string' ? parseInt(d.hairTint.replace('#', ''), 16) : d.hairTint;
        const r = makeRig(name, d.style, E.faces, E.hairs[d.hair], { ...d, hairTint: tint });
        setOutfit(r, d.outfit);
        r.userData.def = Object.freeze({ ...d }); scene.add(r); owned.push({ rig: r }); out[name] = r;
      }
      return Object.freeze(out);
    },
    counter(owner, unit = 'none') { const c = makeCounter(0, { unit }); c.owner = owner; scene.add(c.sprite, c.burst); huds.push(c); owned.push({ dispose: c.dispose }); return c; },
    aura(rig) { const a = createAuraGlow(rig); return { set: (k, t) => a.set(k, t, camera) }; },
    heartOrb() { const o = createHeartOrb(); scene.add(o.group); owned.push({ dispose: o.dispose }); return o; },
    heldProp(kind, rim) { const h = createHeldProp(kind, rim); scene.add(h.group); owned.push({ obj: h.group }); return h; },
    chimeRing() { const c = createChimeRing(); scene.add(c.group); owned.push({ obj: c.group }); return c; },
    monumentEyes: (r, k) => setMonumentEyes(r, k),
    phone() { const p = buildPhone(); owned.push({ obj: p }); return p; },
    hold(rig, hand, obj, pos, rot) { const s = hand === 'R' ? rig.rightHandSocket : rig.leftHandSocket; if (obj.parent !== s) s.add(obj);
      obj.position.set(...pos); obj.rotation.set(...rot); },
    setFace: (r, eyes, mouth) => setFace(r, E.faces, eyes, mouth),
    setDecal: (r, decal) => setDecal(r, E.faces, decal),
    shoot: (pos, look, fov, o, t) => shoot(camera, pos, look, fov, t, o),
    dof: (target, bokeh, range = 2.2) => { E.post.dof.bokehScale = target ? bokeh : 0; E.post.dof.worldFocusRange = range; if (target) E.post.dof.target.copy(target); },
    grade: (sh, hi, vig) => E.post.grade?.setGrade(sh, hi, vig),
  };
}
function disposeOwned() {
  owned.forEach((o) => {
    if (o.rig) disposeRig(o.rig);
    if (o.dispose) o.dispose();
    if (o.obj) { o.obj.traverse((x) => { if (!x.geometry?.userData.shared) x.geometry?.dispose(); [].concat(x.material || []).forEach((m) => { if (m.userData.shared) return; if (!m.map?.userData.shared) m.map?.dispose(); m.dispose(); }); }); o.obj.removeFromParent(); }
  });
  owned = []; huds = [];
}

// ---------------------------------------------------------------- one frame
const tmpV = new THREE.Vector3();
function headsPx() {
  const out = {};
  for (const r of story.cast) { if (!r.visible) continue;
    const h = headWorld(r), p = h.clone().project(camera), e = h.clone().add(tmpV.set(0, 0.6 * r.scale.x, 0)).project(camera);
    if (p.z < 1) out[r.name] = { x: (p.x + 1) / 2 * W, y: (1 - p.y) / 2 * H, r: Math.abs(e.y - p.y) / 2 * H }; }
  return out;
}
let lastAct = null;
function stepFrame(f, draw, o = {}) {
  const fps = story.fps, t = f / fps;
  E.post.dof.bokehScale = 0;
  const a = story.act(f);
  lastAct = a;
  for (const r of story.cast) {                                         // staggered natural blinks
    const m = r.userData.parts.eyes.material.map;
    if (r.visible && blinking(r, t) && m !== E.faces['eyes-anime_closed']) setFace(r, E.faces, 'eyes-blink', null);
  }
  camera.updateProjectionMatrix(); camera.updateMatrixWorld();
  if (!draw) return a;
  // auto rim backlight on close-ups / OTS: behind the speaker's head + shoulders, opposite the camera
  if (a.rim) { const h = headWorld(a.rim), away = h.clone().sub(camera.position).setY(0).normalize();
    away.applyAxisAngle(new THREE.Vector3(0, 1, 0), 0.56);
    rim.position.copy(h).addScaledVector(away, 2.8).add(tmpV.set(0, 1.5, 0)); rim.target.position.copy(h).add(tmpV.set(0, -0.7, 0));
    const harborG = E.moods.current === 'harbor_golden', sunset = E.moods.current === 'golden_sunset';
    rim.intensity = (E.moods.current === 'magical_night' ? 45 : harborG ? 16 : sunset ? 80 : 75) * (o.rimBoost || 1);
    rim.color.set(E.moods.current === 'magical_night' ? 0x9fc4ff : (sunset || harborG) ? 0xffc670 : 0xfff0dc); }
  else rim.intensity = 0;
  if (/nopost=[^&]*rim/.test(location.search)) rim.intensity = 0;   // debug bisect
  if (/nopost=[^&]*env/.test(location.search)) scene.environment = null;
  if (/nopost=[^&]*nosun/.test(location.search)) E.moods.lights.sun.visible = false;
  if (/nopost=[^&]*nofill/.test(location.search)) { E.moods.lights.fill.visible = false; E.moods.lights.hemi.visible = false; }
  if (/nopost=[^&]*nrm/.test(location.search)) scene.overrideMaterial = scene.overrideMaterial || new THREE.MeshNormalMaterial();
  E.moods.update(t);
  curSet.update(t, camera);
  E.weather.update(t);
  E.post.overlay.draw(o.noOverlay ? [] : a.items, headsPx(), f, t);
  if (/nopost=[^&]*direct/.test(location.search)) { renderer.toneMapping = THREE.AgXToneMapping; renderer.setRenderTarget(null); renderer.render(scene, camera); }
  else E.post.composer.render();
  return a;
}

// ---------------------------------------------------------------- QA: smart OBB (torso never allowed) + framing
const PARTS = ['Torso', 'Head', 'ArmMeshR', 'ArmMeshL', 'LegMeshR', 'LegMeshL'];
const SELF = [['ArmMeshR', 'Torso'], ['ArmMeshL', 'Torso'], ['LegMeshR', 'LegMeshL'], ['ArmMeshR', 'LegMeshR'], ['ArmMeshL', 'LegMeshL']];
const shrink = (b, s) => ({ ...b, h: b.h.map((v) => v - s) });
function group(list) {
  const g = {};
  for (const m of list) { const f = +m.match(/^f(\d+)/)[1], k = m.replace(/^f\d+ /, '').replace(/\(-?[\d.]+(, -?[\d.]+)?\)/g, '');
    const e = g[k] || (g[k] = [f, f, 0]); e[1] = f; e[2]++; }
  return g;
}
function storyQa(step = 2) {
  const t0 = performance.now(), rigs = story.cast, hits = [], fr = [];
  const piv = rigs.flatMap((r) => ['HeadPivot', 'ArmR', 'ArmL', 'LegR', 'LegL'].map((k) => r.userData.parts[k]));
  const saved = piv.map((p) => p.quaternion.clone());
  piv.forEach((p) => p.quaternion.identity()); scene.updateMatrixWorld(true);
  const base = rigs.map((r) => Object.fromEntries(SELF.map(([a, b]) => [a + b, Math.max(0,
    penetration(shrink(obbFromMesh(r.userData.parts[a], THREE), 0.04), shrink(obbFromMesh(r.userData.parts[b], THREE), 0.04)))])));
  piv.forEach((p, i) => p.quaternion.copy(saved[i]));
  let tests = 0, n = 0;
  for (let f = 0; f < story.frames; f += step) {
    n++;
    const a = stepFrame(f, false), set = curSet;
    scene.updateMatrixWorld(true);
    const live = rigs.filter((r) => r.visible);
    const ob = new Map(live.map((r) => [r, Object.fromEntries(PARTS.map((k) => [k, obbFromMesh(r.userData.parts[k], THREE)]))]));
    live.forEach((r) => SELF.forEach(([x, y]) => { tests++;
      const d = penetration(shrink(ob.get(r)[x], 0.04), shrink(ob.get(r)[y], 0.04));
      if (d > base[rigs.indexOf(r)][x + y] + 0.15) hits.push(`f${f} ${r.name}: ${x} in ${y} (${d.toFixed(2)})`); }));
    for (let i = 0; i < live.length; i++) for (let j = i + 1; j < live.length; j++) {
      const ci = ob.get(live[i]).Torso.c, cj = ob.get(live[j]).Torso.c;
      if (Math.hypot(ci[0] - cj[0], ci[2] - cj[2]) > 14) continue;
      for (const x of PARTS) for (const y of PARTS) { tests++;
        if (penetration(shrink(ob.get(live[i])[x], 0.03), shrink(ob.get(live[j])[y], 0.03)) > 0 && !story.allow(f, live[i].name + '|' + live[j].name, x, y))
          hits.push(`f${f} ${live[i].name}:${x} in ${live[j].name}:${y} -> move one actor to a further mark or add mark_offset`); }
    }
    fr.push(...framingErrors({ f, camera, shot: a.shot, cast: rigs, huds, signs: set.cafeSign && set === E.sets.town_street ? [set.cafeSign] : [] }));
    const props = set.colliders.filter((p) => isShown(p)).map((p) => obbFromBox3(new THREE.Box3().setFromObject(p)));
    live.forEach((r) => props.forEach((pb, pi) => PARTS.forEach((x) => { tests++;
      if (penetration(shrink(ob.get(r)[x], 0.03), pb) > 0) hits.push(`f${f} ${r.name}:${x} in ${set.name}-prop${pi} -> pick another mark (see ${set.name}_marks.png)`); })));
  }
  return { ms: performance.now() - t0, frames_checked: n, step, collisions: hits.length, sample: hits.slice(0, 12), tests,
    framing_errors: fr.length, framing_sample: fr.slice(0, 16), groups: group([...hits, ...fr]) };
}
function isShown(o) { for (let x = o; x; x = x.parent) if (!x.visible) return false; return true; }

// caption safe-zone data: per shot, the lowest screen-space box bottom (px from frame bottom) of faces + counters
function captionBoxes(step = 6) {
  return story.shots.map((s) => {
    const boxes = [];
    for (let f = s.f0; f <= s.f1; f += step) {
      stepFrame(f, false); scene.updateMatrixWorld(true);
      for (const r of story.cast) if (r.visible) { const rr = rigRect(r, camera, ['Head']); if (rr.front) boxes.push([rr.y0, rr.y1, rr.x0, rr.x1]); }
      for (const h of huds) if (h.sprite.visible) { const c = h.sprite.position.clone().project(camera); boxes.push([c.y - 0.08, c.y + 0.08, c.x - 0.2, c.x + 0.2]); }
    }
    return { id: s.id, f0: s.f0, f1: s.f1, boxes: boxes.filter((b) => b[1] > -1 && b[0] < 1 && b[3] > -1 && b[2] < 1)
      .map(([y0, y1, x0, x1]) => [Math.round((y0 + 1) / 2 * H), Math.round((y1 + 1) / 2 * H), Math.round((x0 + 1) / 2 * W), Math.round((x1 + 1) / 2 * W)]) };
  });
}

// ---------------------------------------------------------------- top-down labelled mark maps
async function renderMarks(setId, zone) {
  const z = zone ? SCHOOL_ZONES[zone].center : [0, 0, 0], marks = Object.entries(MARKS[setId]).filter(([, m]) => !zone || m.zone === zone);
  useSet(setId, zone ? SCHOOL_ZONES[zone].mood : PLUGINS.find((p) => p.id === setId).defaultMood, zone, 'none');
  const span = 30, cam = new THREE.OrthographicCamera(-span * W / H, span * W / H, span, -span, 1, 200);
  cam.near = 0.05; cam.position.set(z[0], 9.2, z[2] + 4); cam.up.set(0, 0, -1); cam.lookAt(z[0], 0, z[2] + 4); cam.updateMatrixWorld(); cam.updateProjectionMatrix();
  const vis = [E.daySky.visible, E.sunsetSky.visible, E.nightSky.visible]; E.daySky.visible = E.sunsetSky.visible = E.nightSky.visible = false;
  renderer.toneMapping = THREE.AgXToneMapping; renderer.render(scene, cam); renderer.toneMapping = THREE.NoToneMapping;
  [E.daySky.visible, E.sunsetSky.visible, E.nightSky.visible] = vis;
  const c2 = document.createElement('canvas'); c2.width = W; c2.height = H; const g = c2.getContext('2d');
  g.drawImage(canvas, 0, 0);
  g.fillStyle = 'rgba(10,12,20,0.78)'; g.fillRect(0, 0, W, 150); g.fillStyle = '#FFD447'; g.font = '900 64px Segoe UI'; g.textAlign = 'center';
  g.fillText(`${setId}${zone ? ' / ' + zone : ''} - stage marks (camera = bottom)`, W / 2, 95);
  for (const [name, m] of marks) {
    const p = new THREE.Vector3(m.x, 0, m.z).project(cam), x = (p.x + 1) / 2 * W, y = (1 - p.y) / 2 * H;
    g.beginPath(); g.arc(x, y, 18, 0, 7); g.fillStyle = '#FF3B5C'; g.fill(); g.lineWidth = 5; g.strokeStyle = '#fff'; g.stroke();
    const f = m.facing ?? 0; g.beginPath(); g.moveTo(x, y); g.lineTo(x + Math.sin(f) * 55, y + Math.cos(f) * 55); g.lineWidth = 7; g.strokeStyle = '#FFD447'; g.stroke();
    g.font = '800 34px Segoe UI'; g.lineWidth = 8; g.strokeStyle = '#111'; g.textAlign = 'left'; g.strokeText(name, x + 24, y - 14); g.fillStyle = '#fff'; g.fillText(name, x + 24, y - 14);
  }
  const blob = await new Promise((r) => c2.toBlob(r, 'image/png'));
  await fetch(`/file/${setId}${zone ? '_' + zone : ''}_marks.png`, { method: 'POST', body: blob });
  return marks.length;
}

// ---------------------------------------------------------------- window API
window.engineReady = init();
window.mountJson = (json, audio = {}) => {
  const api = makeApi();
  const ls = audio.rms ? makeLipsync({ rms: audio.rms.rms, words: audio.words || [], speakers: audio.speakers || [], fps: json.meta.fps }) : null;
  story = compileStory(json, api, { lipsync: ls, rms: audio.rms?.rms || [] });
  activeKey = null; switches = 0;
  stepFrame(0, true);
  return { id: json.meta.id, frames: story.frames, fps: story.fps, shots: story.shots.map((s) => [s.id, s.f0, s.f1]), cast: story.cast.length,
    contact: story.contact, thumbnail: story.thumbnail, sfx: story.sfx };
};
window.renderFrame = (f) => { if (window.__contextLost) throw new Error('context lost'); stepFrame(f, true); return f; };
window.storyQa = (step) => storyQa(step);
window.captionBoxes = () => captionBoxes();
window.storySwitches = () => switches;
window.captureStory = (id, fps) => {
  const gl = renderer.getContext(), n = Math.round((story.frames * fps) / story.fps);
  return captureRange({ id, canvas, frames: n, fps, renderFrame: (f) => stepFrame((f * story.fps) / fps, true), probe: () => blackProbe(gl) });
};
window.snap = async (name, f, o = {}) => {                              // still: jpg/png POSTed to /file/<name>
  stepFrame(f, true, o);
  const blob = await new Promise((r) => canvas.toBlob(r, name.endsWith('.png') ? 'image/png' : 'image/jpeg', 0.92));
  await fetch(`/file/${name}`, { method: 'POST', body: blob });
  return blob.size;
};
window.renderMarks = (s, z) => renderMarks(s, z);
window.unmountStory = () => { story.dispose(); disposeOwned(); story = null; E.sets.town_street.car.visible = false; E.post.dof.bokehScale = 0; rim.intensity = 0;
  E.post.grade?.setGrade([1, 1, 1], [1, 1, 1], 0); E.post.overlay.draw([], {}, 0, 0); activeKey = null; useSet('town_street', 'sunny_vibrant'); shoot(camera, V(0, 4, 16), V(0, 3, 0), 40, 0, {});
  E.post.composer.render(); return mem(); };
window.mem = mem;
window.__dbg = () => ({ cam: camera.position.toArray().map((v) => +v.toFixed(2)), act: lastAct && lastAct.shot.id,
  cast: story.cast.filter((r) => r.visible).map((r) => [r.name, r.position.toArray().map((v) => +v.toFixed(2)), +r.rotation.y.toFixed(2)]) });
window.__props = (set) => E.sets[set].colliders.map((p) => { const b = new THREE.Box3().setFromObject(p);
  return [p.name || p.type, b.min.toArray().map((v) => +v.toFixed(1)), b.max.toArray().map((v) => +v.toFixed(1))]; });
// debug: live state of every STILLPOINT .glb mesh (normal health + world-matrix determinant)
window.__glbProbe = (f) => { stepFrame(f, false); scene.updateMatrixWorld(true); const out = [];
  scene.traverse((o) => { if (!o.isMesh || !o.visible || !glbMaterials[[o.material].flat()[0]?.name]) return;
    const n = o.geometry.attributes.normal; let bad = 0, mn = 9;
    for (let i = 0; i < n.count; i++) { const l = Math.hypot(n.getX(i), n.getY(i), n.getZ(i)); if (!(l > 0.5 && l < 1.5)) bad++; mn = Math.min(mn, l); }
    const s = new THREE.Vector3(); o.matrixWorld.decompose(new THREE.Vector3(), new THREE.Quaternion(), s);
    out.push([[o.material].flat()[0].name, n.count, bad, +mn.toFixed(4), n.itemSize, n.normalized, n.array.constructor.name, o.matrixWorld.determinant().toExponential(2), s.toArray().map((v) => +v.toFixed(3))]); });
  return out; };
window.__lightProbe = (f) => { stepFrame(f, true); const out = [];
  scene.traverseVisible((o) => { if (o.isLight) out.push([o.type, o.name, +o.intensity.toFixed(2), o.getWorldPosition(new THREE.Vector3()).toArray().map((v) => +v.toFixed(2)), o.distance, o.decay, o.castShadow, o.parent?.name || o.parent?.type]); });
  return out; };
window.__pix = (f, x, y) => { stepFrame(f, true); const out = {};
  for (const samples of [0, 4]) {
    const rt = new THREE.WebGLRenderTarget(W, H, { type: THREE.FloatType, samples });
    renderer.setRenderTarget(rt); renderer.toneMapping = THREE.NoToneMapping; renderer.render(scene, camera);
    const px = new Float32Array(4 * 25); renderer.readRenderTargetPixels(rt, x - 2, H - 1 - y - 2, 5, 5, px);
    out['s' + samples] = Array.from({ length: 25 }, (_, i) => px.slice(i * 4, i * 4 + 4).map((v) => +v.toFixed(3)).join('/'));
    renderer.setRenderTarget(null); rt.dispose(); }
  const hit = new THREE.Raycaster(); hit.setFromCamera(new THREE.Vector2((x / W) * 2 - 1, -(y / H) * 2 + 1), camera);
  const chain = (o) => { const a = []; for (let p = o; p; p = p.parent) a.push(p.name || p.type + (p.visible ? '' : '(hidden)')); return a.join('<'); };
  out.hits = hit.intersectObjects(scene.children, true).slice(0, 4).map((h) => { const m = [h.object.material].flat()[0];
    return [chain(h.object), m?.type, +h.distance.toFixed(3), { transparent: m.transparent, depthWrite: m.depthWrite, depthTest: m.depthTest, blending: m.blending, colorWrite: m.colorWrite, ro: h.object.renderOrder, side: m.side, uniforms: Object.keys(m.uniforms || {}).join(','), geo: h.object.geometry.type }]; });
  return out; };
window.__passBisect = (f, x, y) => { const P = E.post.composer.passes, out = [], gl = renderer.getContext(), px = new Uint8Array(4);
  const names = P.map((p) => p.name + (p.effects ? '[' + p.effects.map((e) => e.name).join('+') + ']' : ''));
  for (let k = 1; k <= P.length; k++) {
    P.forEach((p, i) => { p.enabled = i < k; p.renderToScreen = i === k - 1; });
    stepFrame(f, true); gl.readPixels(x, H - 1 - y, 1, 1, gl.RGBA, gl.UNSIGNED_BYTE, px); out.push([names[k - 1], Array.from(px).join(',')]); }
  P.forEach((p, i) => { p.enabled = true; p.renderToScreen = i === P.length - 1; });
  return out; };
