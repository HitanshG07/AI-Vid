# StudVerse V8 story.json contract (Claude / Codex / Antigravity)
A story is ONE JSON file validated by `story.schema.json`. No coordinates, no code. Run:
`node render_episode.mjs <story.json> --dry-run` (schema + lint + OBB + framing, ~1 s) -> fix every hint -> `--quick` -> full render.
- **Location (owner rule):** **ALL stories ever made (both Blender V7 and Three.js V8) MUST live in the repo-root `stories/` folder (e.g. `stories/019_100_hearts_infinite/`). Never create stories inside `three_v8/stories/`. Everything related to a story (zips, renders, outputs, thumbnails, audio, scratch files) must be stored in that story's own folder `stories/<ID>_<slug>/`, never in `three_v8/`, `three_v8/output/` or the repo root.** Render with `node render_episode.mjs ../stories/<ID>_<slug>/story.json` (or `stories/...`); finals land in that story's `output/`.
- **Zips (owner rule):** every package/zip of a story (any version: `_ep019_..._v2.zip`, `_v3.zip`, ...) MUST be written directly to `stories/<ID>_<slug>/`, never to `three_v8/`, `three_v8/output/` or the repo root. If one lands elsewhere, move it into the story folder immediately.

- **meta**: `id`, `title`, `fps` (60 prod / 30 preview), `rule_card`, `thumbnail_frame`, `cameo_slot` (reserved, keep `null`).
- **cast**: `{Name: {style boy|girl, outfit, hair, hairTint?, scale?, counter?}}`. Locked for the whole story. Hairs: verified catalog only.
- **audio**: `voice`, `words` (words.json), `speakers` (dialogue spans -> lip-sync; narration never moves a mouth), `bgm`, `bgm_gain`. Paths relative to the story file.
- **shots[]**: `id`, `dur` (s), `set` (town_street | school_campus + `zone` | pinecrest_park), `mood`, `weather` (mood-gated),
  `shot_type` (wide, medium, two_shot, closeup, ots_left, ots_right, low_angle, tracking), `speaker`, `featured[]`.
  - `camera`: small multipliers only: `move`, `dist` 0.6-1.8, `height` -2..3, `yaw` +-0.9, `fov`, `hud` (all|featured|speaker|none), `dof` (opt-in depth of field focus range; closeups have it built in).
  - `actors[]`: `{id, mark, mark_offset? (+-0.5), facing (mark|actor|camera|travel|deg), pose | [{at,pose}], face | [{at,face}], look_at, prop: phone, moves:[{to, at, dur?, run?, backwards?}]}`.
    Actors not listed are hidden in that shot. Marks: see `output/*_marks.png` / `sets/marks.js`.
  - `vehicles`: `[{prop: car, keys: [[mark, at, brake|accel|linear]]}]` (town_street).
  - `counters`: `[{owner, at, to?, dur?, style auto|grey|gold, crack?, shake?(s), burst?}]` - state persists across shots.
  - `vfx_3d`: `[{type: aura, target, at, on?}]` (persists). `vfx_2d`: rule_card, impact_lines, comic_accent (`symbol` ! ? sweat anger sparkles hearts heartbreak + `target`), vignette_pulse, gold_flash.
  - `camera_fx`: camera_shake, punch_zoom, freeze_frame_zoom, handheld. `sfx`: `[{file (assets/sfx name), at, gain}]` (hiss_crack banned).
  - `contact`: `[[A, B]]` deliberate HAND/ARM contact only. Torso/head/leg contact is never allowed.
- All `at` values are seconds from the start of the shot. Sum of `dur` must cover the voice length.
- Poses: idle talk shock_recoil stunned rescue_lunge pull_back warm_embrace hero_powerup cheer point sad film_phone stumble.
- Faces: neutral happy laugh sad angry smug sneer shock terror determined awe cheer closed_smile worried.
- Gates that must be 0 before a full render: OBB collisions, framing errors (edges, sliced extras, own-arm lower third, face occlusion, walking away from camera, OTS shoulder > 25 %, HUD overlaps). Pacing warnings (> 2.5 s static hold) should be fixed.

## STILLPOINT + dual-aspect additions (all optional; standalone stories are unchanged)
- **meta**: `series` (standalone | stillpoint), `aspect` (9:16 default | 16:9 -> 2560x1440), `highlight_words` (gold caption words), `publish` {description, tags, playlist_name}.
- **cast**: `preset` (kova_age11, rory_age11, maren_age16, pier9_monument, dockworker_a, dockworker_b) fills missing fields; extras `slateSegments`
  (left_hand, left_forearm, left_arm, right_hand, right_forearm, knuckles), `hairStreak` {color}, `hat: crimson_beanie` (replaces hair), `bangs`, `accessories`
  (red_cord_pin, brass_clamp_brace, white_gloves, guild_badge), `monument` (cracked basalt statue + master pin), `skin`.
- **shots**: set `oakhaven_market_pier` (moods `harbor_overcast` default, `harbor_golden`); `held_props`: `[{id, prop cargo_crate_400lb|brass_tug_toy|still_pin,
  mark, start_y, drop_at, drop_dur?, hold_at?, hold_y?, wireframe_color?}]` (cubicIn fall to the deck, locks with an amber rim at `hold_at`);
  `vfx_3d` `chime_ring` (`target` = held_prop id or actor) and `monument_eyes_glow` (`target` monument rig, `intensity` 0-1, `on: false` to dim).
