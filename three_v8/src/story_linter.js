// Node-side story.json gates: (1) schema (subset JSON-Schema validator driven by story.schema.json), (2) semantic lint
// (marks, cast, vocab, mood/weather, sfx files) and (3) pacing lint. Every message carries an exact fix hint so any AI
// (Claude / Codex / Antigravity) can self-correct.  Pure Node: no three.js.
import fs from 'node:fs';
import path from 'node:path';
import { MARKS, SCHOOL_ZONES } from '../sets/marks.js';
import { EXPRESSIONS, POSES, OUTFIT_NAMES, HAIRS, MOOD_WEATHER, SET_DEFAULT_MOOD } from './vocab.js';
import { STILLPOINT_CAST, resolveCast } from '../cast/stillpoint_cast.js';

const typeOf = (v) => (Array.isArray(v) ? 'array' : v === null ? 'null' : Number.isInteger(v) ? 'integer' : typeof v);
const okType = (v, t) => [].concat(t).some((x) => x === typeOf(v) || (x === 'number' && typeof v === 'number'));

export function validateSchema(node, schema, at = '$', errs = []) {
  if (schema.type && !okType(node, schema.type)) { errs.push(`${at}: expected ${[].concat(schema.type).join('|')}, got ${typeOf(node)}`); return errs; }
  if (schema.enum && !schema.enum.includes(node)) errs.push(`${at}: "${node}" not allowed -> use one of ${schema.enum.join(', ')}`);
  if (typeof node === 'number') {
    if (schema.minimum !== undefined && node < schema.minimum) errs.push(`${at}: ${node} < minimum ${schema.minimum}`);
    if (schema.maximum !== undefined && node > schema.maximum) errs.push(`${at}: ${node} > maximum ${schema.maximum}`);
  }
  if (Array.isArray(node)) {
    if (schema.minItems !== undefined && node.length < schema.minItems) errs.push(`${at}: needs >= ${schema.minItems} items`);
    if (schema.maxItems !== undefined && node.length > schema.maxItems) errs.push(`${at}: needs <= ${schema.maxItems} items`);
    if (schema.items) node.forEach((v, i) => validateSchema(v, schema.items, `${at}[${i}]`, errs));
  } else if (node && typeof node === 'object') {
    for (const k of schema.required || []) if (!(k in node)) errs.push(`${at}: missing required "${k}"`);
    for (const [k, v] of Object.entries(node)) {
      if (schema.properties?.[k]) validateSchema(v, schema.properties[k], `${at}.${k}`, errs);
      else if (schema.additionalProperties === false) errs.push(`${at}: unknown field "${k}" -> allowed: ${Object.keys(schema.properties || {}).join(', ')}`);
      else if (typeof schema.additionalProperties === 'object') validateSchema(v, schema.additionalProperties, `${at}.${k}`, errs);
    }
  }
  return errs;
}

function near(word, list) {           // closest name by edit distance, for "did you mean"
  const d = (a, b) => { const m = Array.from({ length: a.length + 1 }, (_, i) => [i]); for (let j = 1; j <= b.length; j++) m[0][j] = j;
    for (let i = 1; i <= a.length; i++) for (let j = 1; j <= b.length; j++) m[i][j] = Math.min(m[i - 1][j] + 1, m[i][j - 1] + 1, m[i - 1][j - 1] + (a[i - 1] === b[j - 1] ? 0 : 1));
    return m[a.length][b.length]; };
  return [...list].sort((a, b) => d(word, a) - d(word, b))[0];
}

export function lint(story, { sfxDir, root } = {}) {
  const E = [], W = [], cast = Object.keys(story.cast || {});
  for (const [n, c0] of Object.entries(story.cast || {})) {
    if (c0.preset && !STILLPOINT_CAST[c0.preset]) { E.push(`cast.${n}.preset "${c0.preset}" unknown -> use one of ${Object.keys(STILLPOINT_CAST).join(', ')}`); continue; }
    const c = resolveCast(c0);
    const miss = ['style', 'outfit', 'hair'].filter((k) => !c[k]);
    if (miss.length) { E.push(`cast.${n}: missing ${miss.join(', ')} -> set them or use a "preset"`); continue; }
    if (!HAIRS.includes(c.hair)) E.push(`cast.${n}.hair "${c.hair}" is not in the verified catalog -> use "${near(c.hair, HAIRS)}" (allowed: ${HAIRS.join(', ')})`);
    if (!OUTFIT_NAMES.includes(c.outfit)) E.push(`cast.${n}.outfit "${c.outfit}" unknown -> use "${near(c.outfit, OUTFIT_NAMES)}"`);
  }
  for (const k of ['voice', 'words', 'speakers', 'bgm']) {
    const p = story.audio?.[k]; if (p && root && !fs.existsSync(path.resolve(root, p))) E.push(`audio.${k}: file not found "${p}" (paths are relative to the story.json folder)`);
  }
  let total = 0;
  (story.shots || []).forEach((s, si) => {
    const at = `shots[${si}] (${s.id})`, marks = MARKS[s.set] || {}, mood = s.mood || (s.set === 'school_campus' && s.zone ? SCHOOL_ZONES[s.zone].mood : SET_DEFAULT_MOOD[s.set]);
    const ids = (s.actors || []).map((a) => a.id), dur = s.dur;
    total += dur;
    if (s.set === 'school_campus' && !s.zone) E.push(`${at}: school_campus needs "zone" -> one of hallway, classroom, rooftop`);
    if (s.zone && s.set !== 'school_campus') E.push(`${at}: "zone" is only valid on school_campus -> remove it`);
    const w = s.weather || 'none';
    if (!MOOD_WEATHER[mood]?.includes(w)) E.push(`${at}: weather "${w}" is not allowed in mood "${mood}" -> use one of ${MOOD_WEATHER[mood].join(', ')}`);
    const used = {};
    for (const a of s.actors || []) {
      const aa = `${at} actor "${a.id}"`;
      if (!cast.includes(a.id)) E.push(`${aa}: not in cast -> add it to "cast" or use one of ${cast.join(', ')}`);
      const mk = marks[a.mark];
      if (!mk) E.push(`${aa}: mark "${a.mark}" not in ${s.set} -> did you mean "${near(a.mark, Object.keys(marks))}"? (see output/${s.set}_marks.png)`);
      else if (s.zone && mk.zone && mk.zone !== s.zone) E.push(`${aa}: mark "${a.mark}" is in zone ${mk.zone}, shot zone is ${s.zone}`);
      const key = a.mark + (a.mark_offset || []).join(',');
      if (used[key]) E.push(`${aa}: shares mark "${a.mark}" with ${used[key]} -> give one a different mark`); used[key] = a.id;
      for (const m of a.moves || []) {
        if (!marks[m.to]) E.push(`${aa}: move.to "${m.to}" not in ${s.set} -> did you mean "${near(m.to, Object.keys(marks))}"?`);
        if (m.at > dur) E.push(`${aa}: move at ${m.at}s is after the shot ends (${dur}s)`);
      }
      const poses = typeof a.pose === 'string' ? [{ pose: a.pose, at: 0 }] : a.pose || [];
      poses.forEach((p) => { if (!POSES.includes(p.pose)) E.push(`${aa}: pose "${p.pose}" unknown -> use "${near(p.pose, POSES)}" (poses: ${POSES.join(', ')})`); });
      const faces = typeof a.face === 'string' ? [{ face: a.face, at: 0 }] : a.face || [];
      faces.forEach((p) => { if (!EXPRESSIONS[p.face]) E.push(`${aa}: face "${p.face}" unknown -> use "${near(p.face, Object.keys(EXPRESSIONS))}"`); });
      if (typeof a.facing === 'string' && !['camera', 'travel'].includes(a.facing) && !marks[a.facing] && !ids.includes(a.facing))
        E.push(`${aa}: facing "${a.facing}" must be a mark, an actor in this shot, "camera", "travel" or yaw degrees`);
      if (a.look_at && !ids.includes(a.look_at)) E.push(`${aa}: look_at "${a.look_at}" is not in this shot`);
    }
    for (const n of [].concat(s.speaker || [], s.featured || [])) if (!ids.includes(n)) E.push(`${at}: speaker/featured "${n}" must also be in actors[]`);
    if (/^ots/.test(s.shot_type) && (!s.speaker || !(s.featured || []).some((n) => n !== s.speaker)))
      E.push(`${at}: ${s.shot_type} needs "speaker" + one other "featured" actor (the foreground shoulder)`);
    if (['closeup', 'low_angle', 'medium', 'tracking'].includes(s.shot_type) && !s.speaker && !(s.featured || []).length)
      E.push(`${at}: ${s.shot_type} needs "speaker" or "featured" to know whom to frame`);
    if (s.vehicles && s.set !== 'town_street') E.push(`${at}: vehicles only drive on town_street`);
    for (const v of s.vehicles || []) for (const [m] of v.keys) if (!marks[m]) E.push(`${at}: vehicle key mark "${m}" unknown -> did you mean "${near(m, Object.keys(marks))}"?`);
    for (const x of s.sfx || []) {
      if (/hiss_crack/.test(x.file)) E.push(`${at}: sfx "${x.file}" is banned (rulebook) -> use impact_whoosh or bass_hit`);
      else if (sfxDir && !fs.existsSync(path.join(sfxDir, x.file.endsWith('.wav') || x.file.endsWith('.mp3') ? x.file : x.file + '.wav')))
        E.push(`${at}: sfx "${x.file}" not found in assets/sfx`);
      if (x.at > dur) E.push(`${at}: sfx at ${x.at}s after shot end (${dur}s)`);
    }
    const heldIds = (s.held_props || []).map((h) => h.id);
    for (const h of s.held_props || []) {
      const ha = `${at} held_prop "${h.id}"`;
      if (!marks[h.mark]) E.push(`${ha}: mark "${h.mark}" not in ${s.set} -> did you mean "${near(h.mark, Object.keys(marks))}"?`);
      if (h.drop_at > dur) E.push(`${ha}: drop_at ${h.drop_at}s is after the shot ends (${dur}s)`);
      if (h.hold_at !== undefined && (h.hold_at < h.drop_at || h.hold_at > dur)) E.push(`${ha}: hold_at must be between drop_at (${h.drop_at}s) and the shot end (${dur}s)`);
      if (h.hold_y !== undefined && h.hold_at === undefined) E.push(`${ha}: hold_y needs hold_at`);
    }
    for (const x of [...(s.vfx_2d || []), ...(s.camera_fx || []), ...(s.counters || []), ...(s.vfx_3d || [])]) {
      if (x.at > dur) E.push(`${at}: ${x.type || 'counter'} at ${x.at}s is after the shot ends (${dur}s)`);
      if (x.type === 'chime_ring' && !x.target) E.push(`${at}: chime_ring needs "target" (a held_prop id or an actor)`);
      if (x.type === 'monument_eyes_glow' && x.target && !story.cast?.[x.target]?.monument && STILLPOINT_CAST[story.cast?.[x.target]?.preset]?.monument !== true)
        E.push(`${at}: monument_eyes_glow target "${x.target}" is not a monument rig -> set cast.${x.target}.monument true or preset pier9_monument`);
      if (x.target && !ids.includes(x.target) && !(x.type === 'chime_ring' && heldIds.includes(x.target))) E.push(`${at}: ${x.type} target "${x.target}" is not an actor in this shot`);
      if (x.from && !ids.includes(x.from)) E.push(`${at}: ${x.type} from "${x.from}" is not an actor in this shot`);
      if (x.owner && !cast.includes(x.owner)) E.push(`${at}: counter owner "${x.owner}" is not in cast`);
      if (x.owner && typeof x.to === 'string' && x.to !== 'infinity') E.push(`${at}: counter "to" string "${x.to}" invalid -> use an integer or "infinity"`);
    }
    for (const v of s.vfx_2d || []) if (v.type === 'comic_accent' && (!v.symbol || !v.target)) E.push(`${at}: comic_accent needs "symbol" and "target"`);
    for (const [a, b] of s.contact || []) if (!ids.includes(a) || !ids.includes(b)) E.push(`${at}: contact pair ${a}/${b} must both be actors in the shot`);
    // ---------------- pacing: any hold > 2.5 s with no camera move, pose change or expression swap
    const move = s.camera?.move || (['closeup', 'ots_left', 'ots_right'].includes(s.shot_type) ? 'static' : 'push_in');
    if (move === 'static' && dur > 2.5) {
      const ev = [0, dur];
      for (const a of s.actors || []) {
        if (Array.isArray(a.pose)) a.pose.forEach((p) => ev.push(p.at)); if (Array.isArray(a.face)) a.face.forEach((p) => ev.push(p.at));
        (a.moves || []).forEach((m) => ev.push(m.at, m.at + (m.dur || 1)));
      }
      for (const x of [...(s.vfx_2d || []), ...(s.camera_fx || []), ...(s.counters || [])]) ev.push(x.at);
      if (s.speaker) ev.push(...Array.from({ length: Math.floor(dur / 1.2) }, (_, i) => i * 1.2));   // talking = continuous change
      ev.sort((a, b) => a - b);
      const gap = Math.max(...ev.slice(1).map((v, i) => v - ev[i]));
      if (gap > 2.5) W.push(`${at}: ${gap.toFixed(1)}s hold with no camera move, pose change or expression swap -> add camera.move "push_in", a face swap ` +
        `[{at, face}], or a camera_fx beat inside that gap`);
    }
  });
  return { errors: E, warnings: W, duration: total };
}

// CLI: node src/story_linter.js <story.json>
import { pathToFileURL, fileURLToPath } from 'node:url';
if (process.argv[1] && import.meta.url === pathToFileURL(path.resolve(process.argv[1])).href) {
  const file = process.argv[2], story = JSON.parse(fs.readFileSync(file, 'utf8'));
  const here = path.dirname(fileURLToPath(import.meta.url));
  const schema = JSON.parse(fs.readFileSync(path.join(here, '..', 'story.schema.json'), 'utf8'));
  const se = validateSchema(story, schema), r = lint(story, { root: path.dirname(path.resolve(file)), sfxDir: path.resolve(here, '..', '..', 'assets', 'sfx') });
  [...se, ...r.errors].forEach((e) => console.log('ERROR', e)); r.warnings.forEach((w) => console.log('WARN ', w));
  console.log(`${se.length + r.errors.length} errors, ${r.warnings.length} warnings, ${r.duration.toFixed(2)} s`);
  process.exit(se.length + r.errors.length ? 1 : 0);
}
