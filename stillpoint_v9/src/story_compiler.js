// story.json -> per-frame runtime. Stories never contain coordinates or code: actors stand on named marks, cameras are
// SOLVED from shot_type + speaker/featured, and every effect is a declarative event (`at` = seconds into the shot).
import { EXPRESSIONS, SHOT_TYPES_WITH_RIM, WALK_SPEED, RUN_SPEED, SET_DEFAULT_MOOD } from './vocab.js';
import { MARKS, SCHOOL_ZONES } from '../sets/marks.js';
import { contactAllowed } from './qa_bench.js';
import { resolveCast } from '../cast/stillpoint_cast.js';

const clamp01 = (x) => Math.min(1, Math.max(0, x));
const smooth = (x) => { x = clamp01(x); return x * x * (3 - 2 * x); };
const lerpAng = (a, b, k) => { let d = ((b - a + Math.PI) % (Math.PI * 2) + Math.PI * 2) % (Math.PI * 2) - Math.PI; return a + d * k; };
const scaleP = (p, w) => Object.fromEntries(Object.entries(p).map(([k, v]) => [k, typeof v === 'number' ? v * w : v]));
const cubicIn = (x) => { x = clamp01(x); return x * x * x; };
const DEFAULT_DUR = { rule_card: 2.2, impact_lines: 0.5, comic_accent: 1.3, vignette_pulse: 1.6, gold_flash: 0.7 };
const HUD_DEFAULT = { wide: 'all', two_shot: 'all', low_angle: 'all', tracking: 'featured', medium: 'featured', closeup: 'featured', ots_left: 'speaker', ots_right: 'speaker' };

export function compileStory(story, api, audio = {}) {
  const { V, PRESETS: P, pose, gait, blend, antic, back, springStep, focalToVerticalFov, headWorld } = api;
  const isStillpoint = story.meta.series === 'stillpoint';
  const rmsArr = audio.rms || [];
  const rmsAt = (f) => rmsArr[Math.max(0, Math.min(rmsArr.length - 1, Math.round(f)))] || 0;
  const lerpP = (a, b, w) => {
    const out = {}; const keys = new Set([...Object.keys(a || {}), ...Object.keys(b || {})]);
    for (const k of keys) {
      const va = a?.[k], vb = b?.[k];
      if (typeof va === 'number' || typeof vb === 'number') out[k] = (va || 0) * (1 - w) + (vb || 0) * w;
      else out[k] = w >= 0.5 ? vb : va;
    }
    return out;
  };
  const fps = story.meta.fps;
  // ---------------------------------------------------------------- timeline
  let f0 = 0;
  const shots = story.shots.map((s, i) => {
    const n = Math.round(s.dur * fps), out = { ...s, idx: i, f0, f1: f0 + n - 1, t0: f0 / fps, featured: s.featured || (s.speaker ? [s.speaker] : []),
      mood: s.mood || (s.zone ? SCHOOL_ZONES[s.zone].mood : SET_DEFAULT_MOOD[s.set]), weather: s.weather || 'none',
      move: s.camera?.move || (['closeup', 'ots_left', 'ots_right'].includes(s.shot_type) ? 'static' : 'push_in'),
      hud: s.camera?.hud || HUD_DEFAULT[s.shot_type] };
    f0 += n; return out;
  });
  const frames = f0;
  const castDefs = Object.fromEntries(Object.entries(story.cast).map(([n, d]) => [n, resolveCast(d)]));
  const rigs = api.makeCast(castDefs), cast = Object.values(rigs);
  const ls = audio.lipsync;
  // ---------------------------------------------------------------- persistent state: counters + aura (absolute time)
  const cEvents = {}, auraEv = [];
  shots.forEach((s) => {
    (s.counters || []).forEach((c) => (cEvents[c.owner] ||= []).push({ ...c, T: s.t0 + c.at }));
    (s.vfx_3d || []).forEach((v) => auraEv.push({ ...v, T: s.t0 + v.at }));
  });
  const unit = story.meta.counter_unit || 'none';
  const counters = Object.fromEntries(Object.entries(castDefs).filter(([n, d]) => d.counter !== undefined || cEvents[n])
    .map(([n, d]) => [n, { c: api.counter(rigs[n], unit), init: d.counter ?? 0, ev: (cEvents[n] || []).sort((a, b) => a.T - b.T) }]));
  const auras = {}, orbEv = [];
  for (const v of auraEv) {
    if (v.type === 'aura' && !auras[v.target]) auras[v.target] = api.aura(rigs[v.target]);
    else if (v.type === 'heart_transfer') orbEv.push(v);
  }
  const heartOrb = orbEv.length ? api.heartOrb() : null;
  // STILLPOINT: held props (one instance per id, shared across shots), chime rings, monument eye ramps
  const held = {};
  shots.forEach((s) => (s.held_props || []).forEach((h) => { held[h.id] ||= api.heldProp(h.prop, h.wireframe_color); }));
  const chimeEv = auraEv.filter((v) => v.type === 'chime_ring'), eyeEv = auraEv.filter((v) => v.type === 'monument_eyes_glow');
  const chime = chimeEv.length ? api.chimeRing() : null;
  function heldY(h, lt) {
    const fall = (t) => h.start_y * (1 - cubicIn((t - h.drop_at) / (h.drop_dur || 0.6)));   // lands on the deck (y 0)
    if (h.hold_at !== undefined && lt >= h.hold_at) return { y: h.hold_y ?? fall(h.hold_at), held: true };
    return { y: lt < h.drop_at ? h.start_y : fall(lt), held: false };
  }
  const phones = {};
  const sfx = shots.flatMap((s) => (s.sfx || []).map((x) => ({ file: x.file, frame: s.f0 + Math.round(x.at * fps), gain: x.gain ?? 1 })));

  function counterState(name, T) {
    const st = counters[name]; let val = st.init, style = 'auto', crack = 0, shake = 0, burst = -1, prev = st.init;
    for (const e of st.ev) {
      if (e.T > T) break;
      if (e.style) style = e.style;
      if (e.crack !== undefined) crack = e.crack ? Math.min(1, (T - e.T) / 0.25) : 0;
      if (e.shake && T < e.T + e.shake) shake = 1;
      if (e.to !== undefined) {
        const u = e.dur ? clamp01((T - e.T) / e.dur) : 1;
        const numPrev = typeof prev === 'number' ? prev : 0;
        if (e.to === 'infinity') {
          if (u >= 1) { val = 'infinity'; prev = 'infinity'; }
          else val = Math.round(numPrev + (999 - numPrev) * Math.pow(u, 1.6));
        } else {
          val = Math.round(numPrev + (e.to - numPrev) * (e.to > numPrev ? Math.pow(u, 1.6) : smooth(u)));
          if (u >= 1) prev = e.to;
        }
        if (e.burst) burst = (T - e.T - (e.dur || 0)) / 0.45;
      }
    }
    return { val, style, crack, shake, burst };
  }

  // ---------------------------------------------------------------- actor kinematics within a shot
  const markOf = (s, name) => MARKS[s.set][name];
  function place(s, a, lt) {
    const m0 = markOf(s, a.mark), off = a.mark_offset || [0, 0];
    let x = m0.x + off[0], z = m0.z + off[1], moving = null, travelYaw = null, endT = -1;
    for (const mv of a.moves || []) {                  // moving.t = time since this move began: gait phase starts neutral
      const m = markOf(s, mv.to), d = Math.hypot(m.x - x, m.z - z), dur = mv.dur || d / (mv.run ? RUN_SPEED : WALK_SPEED);
      if (lt < mv.at) break;
      const u = clamp01((lt - mv.at) / dur), k = mv.run ? u : smooth(u);
      const yaw = Math.atan2(m.x - x, m.z - z);
      if (u < 1) { moving = { v: d / dur, run: !!mv.run, backwards: !!mv.backwards, t: lt - mv.at }; travelYaw = mv.backwards ? yaw + Math.PI : yaw; }
      x += (m.x - x) * k; z += (m.z - z) * k; endT = mv.at + dur;
      if (u < 1) break;
      travelYaw = mv.backwards ? yaw + Math.PI : yaw;
    }
    return { x, z, y: api.groundY(s.set, x, z), moving, travelYaw, endT };
  }
  function faceYaw(s, a, p, posOf) {
    const f = a.facing ?? markOf(s, a.mark).facing ?? 0;
    if (typeof f === 'number') return (f * Math.PI) / 180;
    if (f === 'camera') return 0;
    if (f === 'travel') return p.travelYaw ?? 0;
    const tg = posOf[f] || markOf(s, f);
    return 0.7 * Math.atan2(tg.x - p.x, tg.z - p.z);           // cheated 3/4 toward camera: R6 faces are front decals
  }
  const at = (spec, lt) => { if (spec === undefined) return [null, null, 0]; if (typeof spec === 'string') return [spec, null, 0];
    let cur = null, prev = null, t0 = 0; for (const e of spec) { if (e.at > lt) break; prev = cur; cur = e.pose ?? e.face; t0 = e.at; } return [cur, prev, t0]; };
  function presetPose(name, k, t, ph, dt = 1, rms = 0) {
    switch (name) {
      case 'talk': return P.talk_expressive(1, t, ph, dt, rms);
      case 'idle': return P.idle ? P.idle(1, t, ph) : {};
      case 'shock_recoil': case 'stunned': return P.shock_recoil(k, t, ph, dt);
      case 'rescue_lunge': return P.rescue_lunge(k, t, ph, dt);
      case 'offer_heart': return P.offer_heart(k, t, ph, dt);
      case 'panic_chest': return P.panic_chest(k, t, ph, dt);
      case 'hero_confident': return P.hero_confident(k, t, ph, dt);
      case 'pull_back': { const b = springStep(dt, 0, 1, { freq: 3.0, zeta: 0.56 }); return { lean: -0.15 * b, twist: -0.10 * b, armRx: -0.72 * b, armLx: -0.58 * b, armRy: 0.12 * b, armLy: -0.12 * b, nod: 0.08 * b }; }
      case 'hero_powerup': return P.hero_powerup(k, t, ph, dt);
      case 'cheer': return P.cheer(k, t, ph, dt);
      case 'point': return P.point(k, t, ph, dt);
      case 'sad': return P.sad(k, t, ph, dt);
      case 'warm_embrace': return P.warm_embrace(k, t, 1, dt);
      case 'film_phone': { const b = back(k); return { armRx: -1.5 * b, armRy: 0.28 * b, nod: 0.04 * b, armLx: -0.15 * b }; }
      case 'stumble': { const b = smooth(k); return { lean: 0.32 * b, armRx: -1.3 * b, armLx: -1.1 * b, crouch: -0.25 * b, legR: -0.4 * b, legL: 0.3 * b }; }
      default: return {};
    }
  }

  // ---------------------------------------------------------------- camera solver
  const HF = (fov) => Math.tan((fov * Math.PI) / 360) * (api.aspect || 9 / 16);   // tan(horizontal half-FOV) for the render aspect
  function solveCamera(s, lt, u) {
    const o = s.camera || {}, act = s.actors.map((a) => rigs[a.id]);
    const subj = rigs[s.speaker] || rigs[s.featured[0]] || act[0];
    const mv = s.move === 'push_in' ? 1 - 0.12 * smooth(u) : s.move === 'pull_out' ? 0.9 + 0.12 * smooth(u) : 1;
    const drift = s.move === 'drift_left' ? -1.6 * smooth(u) : s.move === 'drift_right' ? 1.6 * smooth(u) : 0;
    const dm = (o.dist || 1) * mv, dh = o.height || 0, yo = o.yaw || 0;
    let pos, look, fov, dof = null;
    const lensFov = o.lens ? focalToVerticalFov(o.lens, api.aspect || 9 / 16) : null;
    const front = (r, dist, y, a = 0) => { const h = headWorld(r), ang = r.rotation.y * 0.55 + a + yo;
      return V(h.x + Math.sin(ang) * dist + drift * Math.cos(ang), y, h.z + Math.cos(ang) * dist - drift * Math.sin(ang)); };
    if (s.shot_type === 'wide' || s.shot_type === 'two_shot') {
      // a Monument statue is scenery: it only steers the wide framing when the shot features it
      const grp = s.shot_type === 'two_shot' ? s.featured.map((n) => rigs[n])
        : (act.filter((r) => !r.userData.parts.monumentEyes || s.featured.includes(r.name)).length ? act.filter((r) => !r.userData.parts.monumentEyes || s.featured.includes(r.name)) : act);
      const xs = grp.map((r) => r.position.x), zs = grp.map((r) => r.position.z);
      fov = lensFov || o.fov || (s.shot_type === 'wide' ? 42 : 44);
      const w = Math.max(...xs) - Math.min(...xs) + (s.shot_type === 'wide' ? 4.5 : 6);
      const cx = (Math.max(...xs) + Math.min(...xs)) / 2, cz = (Math.max(...zs) + Math.min(...zs)) / 2;
      const dist = Math.max(s.shot_type === 'wide' ? 15 : 13, w / 2 / HF(fov)) * dm, wide = s.shot_type === 'wide';
      const a = yo; pos = V(cx + Math.sin(a) * dist + drift, (wide ? 6.5 : 3.5) + dh, cz + Math.cos(a) * dist); look = V(cx + drift, (wide ? 2.6 : 4.1) + dh * 0.3, cz);
    } else if (s.shot_type === 'medium') {
      fov = lensFov || o.fov || 38; const h = headWorld(subj); pos = front(subj, 12.5 * dm, h.y - 0.3 + dh); look = V(h.x, h.y - 1.0, h.z);
    } else if (s.shot_type === 'closeup') {
      fov = lensFov || o.fov || 30; const h = headWorld(subj), withHud = s.hud !== 'none' && counters[subj.name];
      pos = front(subj, 10.0 * dm, h.y + (withHud ? 0.35 : 0) + dh, 0.12); look = V(h.x, h.y + (withHud ? 0.2 : -0.45), h.z); dof = [h, 3.0];
    } else if (s.shot_type === 'ots_left' || s.shot_type === 'ots_right') {
      const sp = subj, li = rigs[s.featured.find((n) => n !== s.speaker)], hs = headWorld(sp), hl = headWorld(li);
      const axis = hs.clone().sub(hl).setY(0).normalize(), side = s.shot_type === 'ots_left' ? -1 : 1, sv = V(-axis.z, 0, axis.x).multiplyScalar(side);
      fov = lensFov || o.fov || 30;
      pos = hl.clone().addScaledVector(axis, -10.5 * dm).addScaledVector(sv, 10.5 * dm).add(V(0, 0.9 + dh, 0));       // shoulder sliver only (<= 25 %)
      look = hs.clone().add(V(0, -0.6, 0)).addScaledVector(sv, -0.4 * dm);          // speaker centred dof = [hs, 2.2];
    } else if (s.shot_type === 'low_angle') {
      fov = lensFov || o.fov || 48;
      if (s.featured.length > 1) {
        const grp = s.featured.map((n) => rigs[n]), xs = grp.map((r) => r.position.x), zs = grp.map((r) => r.position.z);
        const w = Math.max(...xs) - Math.min(...xs) + 5.2, cx = (Math.max(...xs) + Math.min(...xs)) / 2, cz = (Math.max(...zs) + Math.min(...zs)) / 2;
        const dist = Math.max(13.5, w / 2 / HF(fov)) * dm, a = yo;
        pos = V(cx + Math.sin(a) * dist + drift, 1.8 + dh, cz + Math.cos(a) * dist); look = V(cx + drift, 3.6 + dh * 0.3, cz);
      } else { const h = headWorld(subj); pos = front(subj, 13.5 * dm, 1.7 + dh); look = V(h.x, h.y + 0.4, h.z); }
    } else {                                                           // tracking: follows the featured group's centroid
      fov = lensFov || o.fov || 46; const grp = s.featured.length ? s.featured.map((n) => rigs[n]) : [subj], a = (o.yaw ?? 0.55);
      const p = grp.reduce((v, r) => v.add(r.position), V(0, 0, 0)).multiplyScalar(1 / grp.length);
      pos = V(p.x + Math.sin(a) * 15 * dm, 5.0 + dh, p.z + Math.cos(a) * 15 * dm); look = V(p.x, p.y + 2.8, p.z);
    }
    // ---------------- camera FX
    let shake = 0, shakeT = 0, fovMul = 1, handheld = s.shot_type === 'closeup' ? 0.6 : 1, freeze = null;
    for (const e of s.camera_fx || []) {
      const d = lt - e.at; if (d < 0) continue;
      if (e.type === 'camera_shake') { shake = Math.max(shake, (e.strength ?? 1) * 0.35); shakeT = d; }
      else if (e.type === 'punch_zoom') fovMul *= 1 - 0.18 * (d < 2 / fps ? d / (2 / fps) : d < 0.6 ? 1 : 1 - smooth((d - 0.6) / 0.3)) * (e.strength ?? 1);
      else if (e.type === 'freeze_frame_zoom' && d < 0.3) { fovMul *= 1 - 0.22 * smooth(d / 0.08); freeze = e.at; }
      else if (e.type === 'handheld') handheld = e.strength ?? 1;
    }
    if (o.dof) dof = [headWorld(subj), o.dof, o.lens >= 75 ? 1.8 : 2.6];
    else if (dof) dof = [dof[0], dof[1], o.lens >= 75 ? 1.8 : 2.2];
    if (isStillpoint && !o.dof && subj) {                // V9 cinema DoF: light roll-off on wides, tack-sharp hero + melted bg on closer shots
      const wideish = s.shot_type === 'wide' || s.shot_type === 'two_shot';
      dof = wideish ? [look.clone(), 0.8, 14] : [headWorld(subj), s.shot_type === 'closeup' ? 3.2 : 2.8, 3.5];
    }
    if (o.rack_to && rigs[o.rack_to]) {
      const rt = o.rack_at ?? 0.5, ru = springStep(lt - rt, 0, 1, { freq: 2.4, zeta: 1.0 });
      const tgt = headWorld(subj).clone().lerp(headWorld(rigs[o.rack_to]), clamp01(ru));
      dof = [tgt, o.dof || 3.4, 2.0];
    }
    return { pos, look, fov: fov * fovMul, dof, opts: { handheld, shake, shakeT, dutch: o.dutch || 0 } };
  }

  // ---------------------------------------------------------------- per frame
  const shotAt = (f) => shots.find((s) => f >= s.f0 && f <= s.f1) || shots[shots.length - 1];
  function act(f) {
    const s = shotAt(f), T = f / fps;
    let lt = (f - s.f0) / fps;
    const fz = (s.camera_fx || []).find((e) => e.type === 'freeze_frame_zoom' && lt >= e.at && lt < e.at + 0.3);
    const ltA = fz ? fz.at : lt, tA = s.t0 + ltA, u = (f - s.f0) / Math.max(1, s.f1 - s.f0);
    api.useSet(s.set, s.mood, s.zone, s.weather);
    const inShot = new Set(s.actors.map((a) => a.id));
    cast.forEach((r) => { r.visible = inShot.has(r.name); });
    Object.values(phones).forEach((p) => { p.visible = false; });
    const lip = null;
    // positions first (facing may reference other actors)
    const P0 = Object.fromEntries(s.actors.map((a) => [a.id, place(s, a, ltA)]));
    s.actors.forEach((a, i) => {
      const r = rigs[a.id], p = P0[a.id];
      r.position.set(p.x, p.y, p.z); r.userData.moving = !!p.moving;
      const fy = faceYaw(s, a, p, P0);
      r.rotation.y = p.moving ? p.travelYaw : p.endT >= 0 ? lerpAng(p.travelYaw, fy, smooth((ltA - p.endT) / 0.35)) : fy;
      // pose (with blend-out of the previous preset)
      const [fc] = at(a.face, ltA), ex = EXPRESSIONS[fc || 'neutral'];
      const actorLip = ls ? ls.sample(f, fc || 'neutral') : null;
      const [cur, prev, pt] = at(a.pose, ltA), isSeq = Array.isArray(a.pose);
      const dt = (isSeq && (prev || pt > 0)) ? Math.max(0.001, ltA - pt) : 1.0;
      const k = clamp01(dt / 0.35), ph = i * 1.7;
      const talking = actorLip && actorLip.speaker === a.id;
      const curRms = talking ? rmsAt(f) : 0;
      const curP = presetPose(cur || (talking ? 'talk' : 'idle'), isSeq || cur ? k : 1, tA, ph, dt, curRms);
      let po = prev ? lerpP(presetPose(prev, 1, tA, ph, 1.0, 0), curP, smooth(k)) : curP;
      if (p.moving) { const g = gait(p.moving.t, p.moving.v, p.moving.run);
        if (p.moving.backwards) { delete g.armRx; delete g.armLx; g.lean = -0.08; }             // tugging backwards: legs only
        po = blend(po, g); }
      if (a.look_at) po.lookAt = rigs[a.look_at].position;
      if (talking) po.nod = (po.nod || 0) + actorLip.nod;
      pose(r, tA, { ph, ...po });
      // face (expression swaps + decals) + lip-sync mouth for the active dialogue speaker
      api.setFace(r, ex[0], talking ? actorLip.mouth : ex[1]);
      api.setDecal(r, ex[2] || null);
      if (a.prop === 'phone') { const ph2 = phones[a.id] ||= api.phone(); ph2.visible = true; api.hold(r, 'R', ph2, [0, -0.25, 0.3], [-1.4, 0, 0]); }
    });
    // vehicles
    api.car.visible = false;
    for (const v of s.vehicles || []) {
      const keys = v.keys.map(([m, t, e]) => ({ m: markOf(s, m), t, e }));
      let i = 0; while (i + 1 < keys.length - 1 && ltA >= keys[i + 1].t) i++;
      const A = keys[i], B = keys[Math.min(i + 1, keys.length - 1)], uu = B === A ? 1 : clamp01((ltA - A.t) / (B.t - A.t));
      const k = B.e === 'brake' ? 1 - (1 - uu) ** 2 : B.e === 'accel' ? uu * uu : uu;
      const x = A.m.x + (B.m.x - A.m.x) * k, z = A.m.z + (B.m.z - A.m.z) * k;
      api.car.visible = true; api.car.userData.drive(x, z, A.m.facing ?? 0, Math.abs(x - keys[0].m.x) + Math.abs(z - keys[0].m.z));
    }
    // counters (HUD hygiene per shot)
    for (const [n, st] of Object.entries(counters)) {
      const r = rigs[n], cs = counterState(n, tA);
      st.c.set(cs.val, cs.burst >= 0 && cs.burst < 1 ? 1 - cs.burst : 0, cs);
      st.c.follow(r, headWorld(r), cs.val === 'infinity' || cs.val >= 1000 ? 1.15 : 1);
      if (cs.shake) st.c.sprite.position.add(V(0.09 * Math.sin(T * 71), 0.07 * Math.sin(T * 53 + 1), 0));
      st.c.burstAt(cs.burst >= 0 ? cs.burst : 0);
      st.c.sprite.visible = r.visible && (s.hud === 'all' || (s.hud === 'featured' && s.featured.includes(n)) || (s.hud === 'speaker' && s.speaker === n));
      st.c.burst.visible = st.c.burst.visible && st.c.sprite.visible;
    }
    // aura + heart transfer (stateful, absolute time)
    for (const [n, a] of Object.entries(auras)) {
      let on = null; for (const e of auraEv) if (e.type === 'aura' && e.target === n && e.T <= tA) on = e;
      const k = on && on.on !== false ? api.easeOutBack(clamp01((tA - on.T) / 0.4)) : 0;
      a.set(rigs[n].visible ? k : 0, tA);
    }
    // held props: visible only in shots that declare them
    Object.values(held).forEach((h) => { h.group.visible = false; });
    for (const h of s.held_props || []) {
      const st = heldY(h, ltA), o = held[h.id], m = markOf(s, h.mark);
      o.group.visible = true; o.group.position.set(m.x, api.groundY(s.set, m.x, m.z) + st.y, m.z); o.setRim(st.held ? 1 : 0, tA);
    }
    if (chime) {
      const ev = chimeEv.find((e) => tA >= e.T && tA <= e.T + (e.dur || 1.2));
      const onProp = ev && (s.held_props || []).some((h) => h.id === ev.target);
      // actor target: subtle ripple at the feet / plinth top (a flat ring at eye height reads as a bar across the face)
      const src = onProp ? held[ev.target].group.position.clone().add(V(0, 1.2, 0))
        : ev && rigs[ev.target]?.visible ? rigs[ev.target].getWorldPosition(V(0, 0, 0)).add(V(0, 0.15, 0)) : null;
      chime.set(!!src, src, ev ? clamp01((tA - ev.T) / (ev.dur || 1.2)) : 0, onProp ? 9 : 6, onProp ? 0.9 : 0.6);
    }
    for (const r of cast) if (r.userData.parts.monumentEyes) {
      let on = null; for (const e of eyeEv) if (e.target === r.name && e.T <= tA) on = e;
      api.monumentEyes(r, on ? (on.on === false ? 0 : (on.intensity ?? 1) * smooth((tA - on.T) / (on.dur || 0.8))) : 0);
    }
    if (heartOrb) {
      const ov = orbEv.find((e) => tA >= e.T && tA <= e.T + (e.dur || 0.7));
      if (ov && rigs[ov.from]?.visible && rigs[ov.target]?.visible) {
        const pA = headWorld(rigs[ov.from]).add(V(0, -1.25, 0.35)), pB = headWorld(rigs[ov.target]).add(V(0, -0.75, 0.35));
        heartOrb.set(true, pA, pB, smooth((tA - ov.T) / (ov.dur || 0.7)));
      } else heartOrb.set(false);
    }
    // camera
    const cam = solveCamera(s, ltA, u);
    api.shoot(cam.pos, cam.look, cam.fov, cam.opts, T);
    api.dof(cam.dof ? cam.dof[0] : null, cam.dof ? cam.dof[1] : 0, cam.dof ? (cam.dof[2] || 2.2) : 2.2);
    if (api.grade) {
      if (isStillpoint) api.grade([0.93, 0.96, 1.07], [1.05, 1.00, 0.93], 0.22);
      else api.grade([1, 1, 1], [1, 1, 1], 0.0);
    }
    // 2D overlay events
    const items = [];
    for (const e of s.vfx_2d || []) {
      const d = lt - e.at, dur = e.dur || DEFAULT_DUR[e.type]; if (d < 0 || d > dur) continue;
      const kin = clamp01(d / (e.type === 'rule_card' ? 0.4 : 0.12)), kout = clamp01((dur - d) / 0.2);
      items.push({ ...e, k: e.type === 'gold_flash' ? 1 - d / dur : Math.min(kin, kout), kOut: kout });
    }
    if (fz) items.push({ type: 'impact_lines', k: 1 });
    return { shot: s, items, rim: SHOT_TYPES_WITH_RIM.includes(s.shot_type) ? rigs[s.speaker] || rigs[s.featured[0]] : null };
  }

  const allow = (f, pair, a, b) => {
    const s = shotAt(f); if (!pair.includes('|')) return false;
    if (!contactAllowed(a, b)) return false;                                // hand/arm contact ONLY, never torso/head
    const [x, y] = pair.split('|'); return (s.contact || []).some(([p, q]) => (p === x && q === y) || (p === y && q === x));
  };
  return {
    title: story.meta.title, fps, frames, shots, cast, act, allow, sfx, rigs,
    contact: shots.map((s) => Math.round((s.f0 + s.f1) / 2)),
    thumbnail: story.meta.thumbnail_frame ?? Math.round(frames * 0.75),
    dispose: () => { Object.values(phones).forEach((p) => p.removeFromParent()); Object.values(held).forEach((h) => h.group.removeFromParent()); chime?.group.removeFromParent(); },
  };
}
