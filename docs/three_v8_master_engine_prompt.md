# Three.js V8 Master Production Engine Blueprint (`three_v8/`) — 2K @ 60 fps, Expanded World, Multi-AI `story.json` Contract & Full Audio/Caption Pipeline

## Context & Goal
`three_v8_proto/` proved pure Three.js can hit **~7.8/10** visuals with `0` memory leaks, `0` OBB collisions, and `0` framing errors on RTX 4060. Now build the clean, standalone **`three_v8/`** production engine (leaving `blender_v7/`, `pipeline/`, `stories/`, and `three_v8_proto/` completely untouched) that:
1. Unlocks **2K (`1440×2560`) @ 60 fps** rendering in **under 2.5 minutes per 40 s episode** by replacing Playwright's slow screenshot IPC.
2. Expands sets into a **bigger, connected, skyline-backed StudVerse Town** across modular `sets/` plugins.
3. Enforces a strict **declarative `story.json` contract** so **Claude, Codex, and Antigravity** all deliver identical 9/10+ visual quality without writing raw 3D coordinates or camera math.
4. Connects your existing **Python TTS (`words.json`), frame-exact micro-SFX, BGM, captions, and auto-thumbnail** into a single end-to-end CLI (`node render_episode.mjs <story.json>`).
5. **Every feature is benchmark-gated:** if any upgrade degrades visual quality or misses the speed/QA target, fix or disable it before shipping.

> **Deferred TODO (Reserve Clean Hook Only):** Custom **Signature StudVerse Fan Character** design (name, outfit, hair, twist-glint cameo) will be designed in the next phase — reserve a clean optional `cameo_slot` field in `story.schema.json` so it plugs in seamlessly later.

## Hard Rules (Non-Negotiable)
- **Zero edits** to `blender_v7/`, `pipeline/`, `stories/`, or existing rulebooks. Read existing audio/hair/kit assets **read-only**.
- Build everything cleanly inside `three_v8/` (add `three_v8/.gitignore` for `node_modules/`, `output/`, `dist/`, `.chrome_profile/`).
- **No `git commit`, no `git push`, no YouTube upload.**
- **Refuse CPU / SwiftShader fallback:** `gpu_renderer` must contain `NVIDIA`.
- **Pass/Fail Benchmark Gates:** `<= 60 ms/frame` at `1440×2560 @ 60 fps`, `0` OBB collisions (including zero torso-to-torso overlap), `0` framing errors, `0` black frames, `0` GPU memory leaks across 3 steady-state cycles.

---

## Task 1 — 60 fps Fast Capture Pipeline (`three_v8/render_episode.mjs`)
- **Target:** `three_v8/render_episode.mjs` + `three_v8/src/capture_bridge.js`
- **Why:** In V2, GPU rendering was only `10–13 ms/frame`, while Playwright's `page.screenshot()` IPC wasted `~170 ms/frame` (making 60 fps too slow).
- **What to Build:**
  1. Replace Playwright per-frame screenshots with a **direct binary WebSocket (or local binary HTTP POST) stream**: after `renderFrame(f)`, the page exports `canvas.toBlob(..., 'image/jpeg', 0.95)` (or `OffscreenCanvas` / `WebCodecs VideoEncoder` `avc1` if even faster and stable on D3D11) and streams raw bytes directly to Node → FFmpeg stdin (`-framerate 60`, `crf 20`, `pix_fmt yuv420p`).
  2. Support CLI flags: `--fps 60` (default production), `--fps 30` (fast preview), `--dry-run` (schema + QA gates only, zero MP4 render), `--quick` (contact sheet + key stills only).
  3. Benchmark and verify `ms_per_frame <= 60 ms` at `1440×2560 @ 60 fps` (projecting a 40 s / 2,400-frame episode to **<= 2.5 minutes**).
- **Done When:**
  - 60 fps capture runs cleanly on RTX 4060 at `<= 60 ms/frame` with zero dropped/black frames and zero steady-state memory leaks.

## Task 2 — Bigger Connected World (`three_v8/sets/*.js`) + Visual Stage-Mark Maps
- **Target:** `three_v8/sets/town_street.js`, `three_v8/sets/school_campus.js`, `three_v8/sets/pinecrest_park.js`, `three_v8/props/*.js`
- **Why:** Tiny 3-building strips expose empty void on wide pans, and AIs guess bad coordinates without named stage marks.
- **What to Build:**
  1. **Modular Set Plugin Architecture:** Each file in `three_v8/sets/` exports `{ id, build(), marks, defaultMood, weatherAllowed }`, where `marks` is a dictionary of pre-tested, collision-free stage positions + facing hints (e.g., `cafe_left`, `cafe_right`, `crosswalk_mid`, `curb_safe`, `locker_A`, `rooftop_edge`, `bonfire_west`).
  2. **Expanded `town_street.js` (StudVerse Boulevard):**
     - Multi-block sunlit town street with vibrant sky-blue glass windows (`#1E78D8` + diagonal white glints), café terrace, crosswalk + traffic lights, streetlamps, clustered trees, stylized parked/moving cars, AND **instanced (`InstancedMesh`) multi-story background skyline buildings** behind the street so wide camera pans never see an empty void.
  3. **Expanded `school_campus.js` (StudVerse Academy — 3 Connected Zones):**
     - **Hallway:** Sunlit side windows casting diagonal light shafts & floor pools onto polished reflective tiles (`roughness 0.22`, `clearcoat 0.35`), vibrant lockers with louvers/handles, ceiling beams, posters.
     - **Classroom:** Student desks, teacher desk, chalkboard, tall sunlit windows.
     - **School Rooftop:** Safety railing, roof door, AC units, overlooking the instanced town skyline (ideal for dramatic reveals).
  4. **Expanded `pinecrest_park.js` (Pinecrest Park & Clearing):**
     - **Fix the V2 "zebra-striped" pine trees:** Replace alternating white rings with organic ruffled dark-pine foliage tiers + subtle top-surface snow dusting only (no harsh white stripes).
     - Surround the bonfire clearing with a deep instanced pine treeline, walking path, benches, and distant twilight mountain silhouettes. Keep real flickering shadow-casting bonfire `PointLight` + cool blue moon rim + snow-only weather lock.
  5. **Auto-Generated Mark Cheat Sheets:** Add a `--render-marks` helper that outputs labeled top-down PNG maps (`town_street_marks.png`, `school_campus_marks.png`, `pinecrest_park_marks.png`) so Claude, Codex, and Antigravity can all see every named stage mark visually.
- **Done When:**
  - All 3 expanded sets render cleanly with zero void edges, `< 15 ms` GPU frame time, and generated `*_marks.png` reference maps.

## Task 3 — Permanent Engine Fixes + Cinema & 2D Comic Juice
- **Target:** `three_v8/src/rig.js`, `three_v8/src/hair_catalog.js`, `three_v8/src/vfx.js`, `three_v8/src/vfx_2d.js`, `three_v8/src/camera.js`, `three_v8/src/anim.js`
- **Why:** Lock in the 4 permanent fixes from V2 and add high-retention visual polish that works automatically on every story.
- **What to Build:**
  1. **Hair & Reaction Fixes:**
     - Replace/fix Eli's patchy/faceted `short_wavy_brown` hair so every allow-listed `.glb` hair renders silky-smooth with zero bald scalp poke-through (`headR + 0.018` envelope).
     - Remove the stray circular glow ring over sweat drops; keep `socket.add(prop)` hand sockets and immutable cast outfits.
  2. **Auto Camera-Relative Close-Up Rim Light:** On `closeup`, `ots_left`, and `ots_right` shots, automatically position a subtle rim backlight behind the speaker's head/shoulders so characters always separate crisply from backgrounds.
  3. **Screen-Space 2D Anime/Comic Overlay Layer (`src/vfx_2d.js`):** Callable directly from `story.json` without ever clipping behind 3D hair:
     - `rule_card`: 0.4 s crisp opening **World-Rule Card** (e.g., `"RULE: YOUR KINDNESS SCORE IS PUBLIC"`).
     - `impact_lines`: radial manga speed lines around screen edges on shock/twist beats.
     - `comic_accent`: crisp `!`, `?`, `sweat`, `anger`, `sparkles`, `hearts`, `heartbreak` anchored cleanly beside the target character's projected screen head position.
     - `vignette_pulse` / `gold_flash`: subtle dread vignette on tension beats or warm flash on climaxes.
  4. **Toggleable Weather & Dynamic Camera Juice:**
     - Weather presets (`snow`, `rain` with glossy wet road reflection, `sakura_petals`, `fireflies`, `golden_dust_motes`) strictly gated by mood compatibility.
     - Camera effects callable per shot/beat: `camera_shake` (trauma spring), `punch_zoom` (2-frame snap zoom on twists), `freeze_frame_zoom` (0.3 s dramatic hold + impact lines), handheld sway, and shallow close-up DoF.
- **Done When:**
  - Every effect is declarative in `story.json`, verified visually on stills, and adds `< 2 ms` GPU overhead.

## Task 4 — Strict Declarative `story.json` Contract & Upgraded 1-Second QA Gates (3-AI Parity)
- **Target:** `three_v8/story.schema.json`, `three_v8/STORY_CONTRACT.md`, `three_v8/src/qa_bench.js`, `three_v8/src/qa_framing.js`, `three_v8/src/story_linter.js`
- **Why:** Making Claude, Codex, and Antigravity produce the exact same visual quality requires removing raw 3D coordinates/code from stories and enforcing strict deterministic gates with actionable error messages.
- **What to Build:**
  1. **`story.schema.json` + `STORY_CONTRACT.md` (~40 lines):**
     - Stories are pure JSON: `meta` (`title`, `fps`, `rule_card`, `thumbnail_frame`, optional `cameo_slot`), `cast` (locked `outfit`, `hair`, `hairTint`), `audio` (voice/BGM paths + `words.json`), and `shots[]` (`set`, `mood`, `weather`, `shot_type`, `speaker`, `featured`, `actors[{id, mark, facing, pose, face, prop}]`, `vfx_2d`, `sfx`, `camera_fx`).
     - Zero raw `(x, y, z)` coordinates or JS code required in `story.json` (optional small `mark_offset` clamped to `±0.5` studs max).
  2. **Upgraded Smart OBB Collision Gate (`qa_bench.js`):**
     - Change `allow(A, B)` to **allow hand/arm contact ONLY — NEVER allow torso-to-torso or torso-to-head penetration** (permanently preventing body-piercing rescues or hugs).
  3. **Upgraded Framing & HUD Gate (`qa_framing.js`):**
     - Flag if a featured speaker's head is within `12%` of edges OR if **any visible background character** is sliced in half at the left/right frame edge.
     - Flag if a close-up's lower third is blocked by the character's own arm (`>20%` screen height).
     - Flag if another character blocks the speaker's face (own hair excluded) or if any HUD badge overlaps another badge, a face, or the `CAFE` sign.
     - Enforce rulebook constraints: flag walking shots filmed from behind (`facing away > 120°` from camera) and OTS foreground shoulders eating `> 25%` of frame width.
  4. **Pacing Linter (`story_linter.js`):** Warn if any shot holds `> 2.5 s` with no camera move, pose change, or expression swap. Print exact fix hints on any failure so Codex/Antigravity can self-correct in seconds.
- **Done When:**
  - `node render_episode.mjs --dry-run <story.json>` runs Schema + Linter + Smart OBB + Upgraded Framing QA in **<= 2 seconds** with clear fix hints.

## Task 5 — Audio-Driven 60 fps Lip-Sync, Micro-SFX, Captions & Auto-Thumbnail
- **Target:** `three_v8/src/lipsync.js` + `three_v8/scripts/mux_audio.py`
- **Why:** We must test the complete production pipeline (voice + lip-sync + SFX + BGM + captions + thumbnail) before making the final verdict against Blender V7.4.4.
- **What to Build:**
  1. **Audio-Driven Lip-Sync (`src/lipsync.js`):** Read the episode's `words.json` + pre-extracted 60 fps audio RMS envelope JSON (extracted cleanly in Python via `wave`/`numpy` or `ffmpeg`) so the speaking character's mouth PNG (`closed`, `small_o`, `wide_open`, `smile`) animates in exact 60 fps sync with spoken syllables, with subtle head-nod emphasis on peak syllables.
  2. **Frame-Exact Micro-SFX & BGM Mixer (`scripts/mux_audio.py`):** Read `"sfx"` triggers from `story.json` (mapping to existing local WAVs in `blender_v7/` or `assets_cache/` read-only), mix them at exact frame timestamps `f / fps` alongside voice and ducked BGM, and burn crisp safe-zone captions (never overlapping faces or overhead counters).
  3. **Auto Thumbnail (`thumbnail.jpg`):** Render the tagged `thumbnail_frame` at full `1440×2560` PNG/JPG with boosted rim light and zero captions.
- **Done When:**
  - `render_episode.mjs` outputs a complete, upload-ready `final_60fps.mp4` (with voice, synced lip-sync, micro-SFX, BGM, and captions) plus `thumbnail.jpg`.

## Task 6 — Full-Length 60 fps Proof Episode (`ep018_v8_proof`) & Final Benchmark Package
- **Target:** `three_v8/stories_proof/ep018_full.json` → `three_v8/_v8_proof_ep018.zip` (`< 35 MB`)
- **What to Build:**
  1. Author the **full-length Episode 018 story (~35–42 seconds, 2,100–2,520 frames at `1440×2560 @ 60 fps`)** purely as a declarative `story.json` using the expanded StudVerse Boulevard + Sunlit Academy Hallway, real oncoming car rescue, `0 → 1,000` counter overflow, 2D comic accents, and full golden aura — reusing Episode 018's existing read-only audio/`words.json` from `stories/018_kindness_zero_gold/` (if present locally; otherwise clean silent lip-sync test WAV + captions).
  2. Run `--dry-run` until **`qa_live_collisions === 0` AND `qa_framing_errors === 0`**.
  3. Run `--quick` and visually inspect the contact sheet + close-ups yourself, fixing any visual/blocking flaws before the full 60 fps render.
  4. Render the full `1440×2560 @ 60 fps` proof episode (`crf 22–24` to stay under 35 MB) + `thumbnail.jpg` + `contact_sheet.png` + `*_marks.png` + `v8_benchmark.json`.
  5. Package into `three_v8/_v8_proof_ep018.zip` (`< 35 MB`), print the side-by-side comparison table vs. **Blender V7.4.4** (`24 min @ 1080p/24 fps`), and run `git status` to confirm zero tracked files were modified.
