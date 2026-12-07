# Claude Code Master Prompt — Clean Three.js V8 Repo Migration & STILLPOINT Foundation

> **How to use:** Paste this entire document into Claude Code at the root of `AI-Vid` (branch `V7.4`), or into a fresh clone of `HitanshG07/AI-Vid` (`V7.4`) if creating a brand-new repo. Every file path, line number, deletion, and code change below has been audited directly against `HitanshG07/AI-Vid@V7.4`.

---

## Target
Cleanly strip all legacy Roblox Studio (V5/V6) and Blender (V7) dead weight from `AI-Vid@V7.4` into a single, rock-solid **Three.js V8 (`three_v8/`)** production repository that powers **BOTH** channel storylines cleanly without cross-contamination:
1. **STILLPOINT** (flagship serialized original universe — protagonist **Kova Cross**, launching as 60–90 s `9:16` Shorts and expanding into movie-like `16:9` episodes).
2. **Standalone "In This World" Roblox Shorts** (continuing Episodes `020+` on the exact same `three_v8/` engine).

## Why
Audit of `HitanshG07/AI-Vid@V7.4` uncovered 7 critical blockers that will cause mishaps if left untouched:
1. **Hidden `blender_v7` asset dependency:** `three_v8/render_episode.mjs` (line 60) and `three_v8/vite.config.js` (line 9) BOTH mount `/assets_cache/` and `/kits/` from `../blender_v7/assets_cache` (local gitignored folder). Deleting `blender_v7/` without moving `assets_cache/` first will break `three_v8/` immediately.
2. **Contradictory AI governance docs:** `CLAUDE.md` and `AGENTS.md` still instruct agents to use Blender V7.4 (`blender_v7/engine/episode_cli`), while `CORE.md` still enforces Roblox Studio V6.4 Luau rules.
3. **Hardcoded `9:16` resolution:** `three_v8/src/renderer.js` (`export const W = 1440; H = 2560;`), `render_episode.mjs`, `postfx.js`, `vfx_2d.js`, and `scripts/mux_audio.py` hardcode portrait `1440×2560`, blocking `16:9` (`2560×1440`) movie-like STILLPOINT episodes.
4. **Hardcoded Episode 019 logic in engine scripts:** `three_v8/scripts/mux_audio.py` (line 30) hardcodes Episode 019's `GOLD_WORDS` (`100`, `INFINITY`, `CURSE`, etc.), and `three_v8/scripts/publish_ep019.py` is a one-off script that hardcoded `privacyStatus: "public"` instead of scheduling for **7:00 PM IST (`+05:30`)**.
5. **Broken `three_v8/package.json` metadata:** Still named `"three_v8_proto"` with `"render": "node render.mjs"` (non-existent file; real CLI is `render_episode.mjs`).
6. **Blacklisted beanie asset:** `three_v8/src/hair_catalog.js` blacklists `beanie_hat.glb` (`white scribble UVs`), so Rory Cho's crimson knit beanie must be a clean procedural Three.js ribbed mesh in `src/rig.js`.
7. **Massive legacy bloat:** `blender_v7/`, `engines/` (32 legacy `.luau` files), 15 dead V6 scripts in `pipeline/`, dead Roblox Studio skills, and 17 pre-V8 story folders clutter the repo and confuse AI agents.

---

## What to Build & Execute (Exact Order — Do Not Skip Phase 0)

### Phase 0 — CRITICAL ASSET RESCUE (Run BEFORE deleting anything)
On the local machine, `blender_v7/assets_cache/` is gitignored and contains `faces_layered/` (2D curved anime face PNGs) and `v38_pack/kits/` (KayKit/Kenney 3D props).
1. Verify `blender_v7/assets_cache/` exists locally.
2. Move it intact to repo-root `assets/v8_cache/`:
   ```powershell
   Move-Item -Path "blender_v7\assets_cache" -Destination "assets\v8_cache"
   ```
3. Verify `assets/v8_cache/faces_layered/eyes-anime_normal.png` and `assets/v8_cache/v38_pack/kits/` exist before proceeding to Phase 1. **STOP immediately if `assets/v8_cache/faces_layered/` is missing.**

---

### Phase 1 — Exact Deletion Manifest (Delete ONLY these exact paths)

#### 1A. Legacy Engine Folders & Root Scripts
- **DELETE** `blender_v7/` *(entire directory — ONLY after Phase 0 confirms `assets/v8_cache/` is intact)*
- **DELETE** `engines/` *(entire directory: `engines/blender/`, `engines/faces/`, `engines/roblox/`)*
- **DELETE** `setup_v6_scheduler.ps1`
- **DELETE** `three_v8/scripts/publish_ep019.py` *(replaced by generic `three_v8/scripts/publish_episode.py` in Phase 3)*

#### 1B. Dead V6 Roblox Studio Scripts in `pipeline/` (Exact 15 Files to Delete)
- **DELETE** `pipeline/check_set_paths.py`
- **DELETE** `pipeline/compile_story.py`
- **DELETE** `pipeline/daemon.py`
- **DELETE** `pipeline/finish_video.py`
- **DELETE** `pipeline/make_thumbnail.py`
- **DELETE** `pipeline/preflight_lint.py`
- **DELETE** `pipeline/qa_gate.py`
- **DELETE** `pipeline/qa_sheet.py`
- **DELETE** `pipeline/record_take.py`
- **DELETE** `pipeline/run_take.py`
- **DELETE** `pipeline/story_gen.py`
- **DELETE** `pipeline/test_compile_props.py`
- **DELETE** `pipeline/test_v6_suite.py`
- **DELETE** `pipeline/test_voice_subs.py`
- **DELETE** `pipeline/voice_subs.py`

*(Verified: the 6 kept `pipeline/` files below have ZERO imports from any of these 15 deleted files.)*

#### 1C. Obsolete Archive Docs & Scratch Prompts
- **DELETE** `docs/_archive/` *(entire directory)*
- **DELETE** `docs/three_v8_aaa_prototype_prompt.md`
- **DELETE** `docs/three_v8_blender_parity_prompt.md`
- **DELETE** `docs/three_v8_master_engine_prompt.md`
- **DELETE** `docs/three_v8_multiscene_stress_test_prompt.md`
- **DELETE** `docs/three_v8_pure_quality_upgrade_prompt.md`
- **DELETE** `docs/three_v8_realism_gate_prompt.md`

#### 1D. Dead Roblox Studio Skills (Owner-Directed Cleanup)
- **DELETE** `.claude/skills/roblox-luau/`
- **DELETE** `.claude/skills/roblox-studio-workflow/`
- **DELETE** `.agent/skills/roblox-luau/`
- **DELETE** `.agent/skills/roblox-studio-workflow/`
- **DELETE** `.agents/skills/roblox-luau/`
- **DELETE** `.agents/skills/roblox-studio-workflow/`

#### 1E. Legacy Pre-V8 Stories (For Clean New Repo)
- **DELETE** `stories/001_brave-glow/` through `stories/017_dec3_sweater_day/` *(all 17 pre-Three.js V8 Roblox Studio & Blender episodes; they remain safely backed up on GitHub branch `V7.4` if ever needed).*
- **KEEP** `stories/018_kindness_zero_gold/` and `stories/019_100_hearts_infinite/` as the working Three.js V8 regression & standalone Shorts reference episodes!

---

### Phase 2 — Exact Keep Manifest (Do NOT Delete)
- `three_v8/` *(upgraded in Phase 3)*
- `assets/sfx/` *(all `.wav` + `roblox-story-bg.mp3`)*
- `assets/v8_cache/` *(moved from `blender_v7/assets_cache/` in Phase 0)*
- `assets/faces/`, `assets/manifest.json`, `assets/INDEX.md`
- `pipeline/config_loader.py`
- `pipeline/upload_queue.py`
- `pipeline/analytics_sync.py`
- `pipeline/db.py`
- `pipeline/learning_brief.py`
- `pipeline/make_sfx.py`
- `stories/018_kindness_zero_gold/`, `stories/019_100_hearts_infinite/`, `stories/_inbox/`
- `branding/`, `ledger/`, `ideas/`, `audits/`, `reference/`, `templates/`
- `requirements.txt`, `setup.ps1`, `.claudeignore`, `.cursorignore`

---

### Phase 3 — Exact File-by-File Code Changes

#### 1. `three_v8/render_episode.mjs`
- **Line 60 (Asset Cache Path):** Change:
  ```js
  const CACHE = path.resolve(HERE, '..', 'blender_v7', 'assets_cache');
  ```
  to:
  ```js
  const CACHE = path.resolve(HERE, '..', 'assets', 'v8_cache');
  ```
- **Dual Aspect Support (`--aspect 9:16|16:9` or `story.meta.aspect`):**
  - Parse `const aspect = opt('--aspect', story?.meta?.aspect || '9:16');`
  - Compute `const [VW, VH] = aspect === '16:9' ? [2560, 1440] : [1440, 2560];`
  - Pass `viewport: { width: VW, height: VH }` to `chromium.launchPersistentContext(...)`.
  - Pass `aspect` to `episode.html` via query string (`http://localhost:5196/episode.html?aspect=${encodeURIComponent(aspect)}`).
  - Update `quick_sheet.png` and `contact_sheet.png` ffmpeg scale filters: use `scale=640:360` when `aspect === '16:9'` and `scale=360:640` when `aspect === '9:16'`.
  - Write `{ fps, width: VW, height: VH, aspect, frames: info.frames, sfx: info.sfx, shots: boxes }` into `cues.json`.
  - Write `resolution: `${VW}x${VH}`` and `aspect` into `v8_benchmark.json`.
- **Marks CLI (`--render-marks`):** Add `['oakhaven_market_pier']` to the `--render-marks` loop alongside `town_street`, `school_campus`, and `pinecrest_park`.

#### 2. `three_v8/vite.config.js`
- **Line 9:** Change:
  ```js
  const CACHE = path.resolve(HERE, '..', 'blender_v7', 'assets_cache');
  ```
  to:
  ```js
  const CACHE = path.resolve(HERE, '..', 'assets', 'v8_cache');
  ```
- Update the top comment (lines 1–2) to reference `assets/v8_cache/*` instead of `blender_v7/assets_cache/*`.

#### 3. `three_v8/package.json`
- Change `"name": "three_v8_proto"` → `"name": "studverse-three-v8"`.
- Change `"render": "node render.mjs"` → `"render": "node render_episode.mjs"`.

#### 4. `three_v8/scripts/mux_audio.py`
- **Dynamic Resolution & Caption Safe Zones (Lines 8–9, 44–56):**
  - Remove hardcoded `W, H, BAND = 1440, 2560, 240`.
  - Read `W = cues.get('width', 1440)` and `H = cues.get('height', 2560)` inside `main()` and pass them into `build_ass(words, cues, path, story)`.
  - If `W > H` (`16:9` landscape): use `BAND = 160`, `CANDIDATES = [120, 200, 80]`, `FONT_SIZE = 72`, `MarginL = 140`, `MarginR = 140`.
  - If `H >= W` (`9:16` portrait): keep `BAND = 240`, `CANDIDATES = [585, 430, 300, 760, 980]`, `FONT_SIZE = 96`, `MarginL = 90`, `MarginR = 90`.
- **Dynamic Highlight Words (Lines 30–42):**
  - Replace hardcoded Episode 019 `GOLD_WORDS` with `story.get('meta', {}).get('highlight_words', [])` uppercased into a set (falling back to `{'ZERO', 'ONE', 'NO', 'HELP', 'NEVER', 'FOREVER', 'STONE', 'HOLD', 'STILL-PIN', 'SLATE', 'MONUMENT', 'KOVA'}` only if `highlight_words` is omitted).

#### 5. `three_v8/scripts/publish_episode.py` *(NEW — replaces deleted `publish_ep019.py`)*
- Create a reusable CLI uploader for BOTH STILLPOINT and Standalone Shorts:
  ```
  python three_v8/scripts/publish_episode.py <story_dir> [--now] [--date YYYY-MM-DD]
  ```
- Reads `story.json` (`meta.title`, `meta.series`, `meta.publish` or optional `<story_dir>/publish.json` containing `title`, `description`, `tags`, `playlist_name`).
- Uses `pipeline/config_loader.py` and `pipeline/upload_queue.py` (`get_youtube_client`, `set_thumbnail`, `resolve_playlist_id`, `add_to_playlist`).
- **Mandatory Safety Invariant:**
  - Always uploads with `privacyStatus: "private"`, `selfDeclaredMadeForKids: False`, `containsSyntheticMedia: False`.
  - Polls `processingDetails.processingStatus == "succeeded"`.
  - By default (when `--now` is NOT passed), schedules `publishAt` to **7:00 PM IST (`19:00:00+05:30`)** on `--date` (or the next upcoming 7:00 PM IST slot if `--date` is omitted) while keeping `privacyStatus: "private"` (YouTube API standard for scheduled publish).
  - ONLY sets `privacyStatus: "public"` immediately if `--now` is explicitly passed.
  - Selects playlist `"STILLPOINT"` when `meta.series == "stillpoint"`, else `"StudVerse Stories"`.
  - Writes `<story_dir>/youtube_receipt.json` with `id`, `url`, `watch_url`, `privacyStatus`, `publishAt`, `thumbnail_ok`.

#### 6. `three_v8/src/renderer.js`, `src/engine.js`, `src/postfx.js`, `src/vfx_2d.js` (Dual `9:16` / `16:9` Aspect)
- **`src/renderer.js`:** Read `?aspect=` from `window.location.search` (default `'9:16'`). Export `export const ASPECT = ...`, `export const W = ASPECT === '16:9' ? 2560 : 1440;`, `export const H = ASPECT === '16:9' ? 1440 : 2560;`.
- **`src/engine.js`, `src/postfx.js`, `src/vfx_2d.js`:** Already import `W, H` from `./renderer.js` — audit every hardcoded `1440` or `2560` literal across `src/` (if any) and replace with `W` / `H`. In `src/vfx_2d.js`, scale `rule_card` pill width/font-size proportionally (`Math.min(W, H)`) so 2D overlays look crisp in both `9:16` and `16:9`.

#### 7. `three_v8/src/rig.js` + NEW `three_v8/cast/stillpoint_cast.js` (Authentic Blocky R6 STILLPOINT Cast)
- **Preserve 100% backward compatibility** for standalone Shorts (`makeRig(name, style, faces, hairAsset, opts)` works identically when `opts` has no STILLPOINT fields).
- Add these clean optional hooks to `makeRig()` in `three_v8/src/rig.js`:
  1. `opts.slateSegments` (array of `'left_hand' | 'left_forearm' | 'left_arm' | 'right_hand' | 'knuckles'`): applies a matte basalt-grey stone material (`#565B63`, `roughness: 0.92`, `metalness: 0.05`, `clearcoat: 0.0`) to those discrete R6 limb sub-segments (or splits forearm/knuckle cap cleanly on the blocky R6 arm mesh).
  2. `opts.hairStreak` (`{ color: '#F4A21A' }`): adds a sleek sculpted front-left hair lock mesh tinted `#F4A21A` (amber-gold) parented to `HeadPivot` for **Kova Cross**.
  3. `opts.hat === 'crimson_beanie'`: builds a clean procedural ribbed knit crimson beanie (`#C1121F`, `roughness: 0.85`) sitting snugly on top of the R6 cylinder head (with optional black front bangs) for **Rory Cho** — **NEVER** load blacklisted `beanie_hat.glb`.
  4. `opts.accessories` (array of `'red_cord_pin' | 'brass_clamp_brace' | 'white_gloves' | 'guild_badge'`): modular blocky R6-safe attachments (e.g., Kova's red neck-cord + miniature brass-and-quartz Still-Pin on the chest).
  5. `opts.monument` (`boolean`): converts the entire R6 rig into cracked matte basalt-grey stone (`#4C5158`, `roughness: 0.95`) with optional glowing amber eyes (`setMonumentEyes(rig, intensity)` driving `#FF9F1C` emissive eye decals) and a giant master brass pin prop gripped in both blocky hands for **Arthur Cross (Pier 9 Monument)**.
- Add new STILLPOINT outfits to `OUTFITS` in `src/rig.js` and `OUTFIT_NAMES` in `src/vocab.js`:
  - `kova_age11_rain` (mustard-ochre rain jacket `#D98A16` with dark charcoal hood trim & jeans)
  - `rory_age11_hoodie` (forest-charcoal hoodie `#2F3E3A` with crimson trim & dark pants)
  - `maren_age16_guild` (steel-teal jacket `#2C6E7F` + hi-vis yellow/navy Guild vest `#E9C435`)
  - `haldane_suit` (pitch-black formal coat `#14161A` + silver tie)
  - `arthur_flannel` (warm terracotta flannel `#B85334` + hi-vis dock vest)
- Create **`three_v8/cast/stillpoint_cast.js`** exporting preset cast definitions (`STILLPOINT_CAST.kova_age11`, `rory_age11`, `maren_age16`, `pier9_monument`, `dockworker_a`, `dockworker_b`) so any STILLPOINT `story.json` can reference them consistently.

#### 8. `three_v8/src/vfx.js`, `story.schema.json`, `src/vocab.js`, `src/story_linter.js`, `src/story_compiler.js`
- **`story.schema.json`:**
  - In `meta.properties`: add optional `series` (`enum: ["standalone", "stillpoint"]`), `aspect` (`enum: ["9:16", "16:9"]`), `highlight_words` (`array` of `string`), and `publish` (`object`: `description`, `tags`, `playlist_name`).
  - In `cast.additionalProperties.properties`: allow optional `preset` (`string`, e.g., `"kova_age11"`), `slateSegments`, `hairStreak`, `hat`, `accessories`, `monument`, `skin`.
  - In `shots.items.properties`:
    - Add `"oakhaven_market_pier"` to `set.enum`.
    - Add `"harbor_overcast"` and `"harbor_golden"` to `mood.enum` (and `src/moods.js` + `src/vocab.js`).
    - Add optional **`held_props`** array: `[{ id, prop: "cargo_crate_400lb" | "brass_tug_toy" | "still_pin", mark, start_y, drop_at, drop_dur, hold_at, hold_y, wireframe_color? }]` — deterministic `cubicIn` gravity fall that locks dead-still at `hold_at` (`hold_y`) with a crisp **`#FF9F1C` amber `EdgesGeometry` wireframe rim**!
    - Add `"chime_ring"` and `"monument_eyes_glow"` to `vfx_3d.items.properties.type.enum` (3D expanding amber brass-bell shockwave ring at the Pin impact point + Monument eye emissive ramp).
- **Linter (`src/story_linter.js`):** Validate `oakhaven_market_pier` marks, `held_props` fields, and `meta.series` without breaking any existing `018` or `019` standalone `story.json`.

#### 9. NEW Set — `three_v8/sets/oakhaven_market_pier.js` + `three_v8/sets/marks.js` (Hub 1, Zone 1 Only)
- Build **Oakhaven — Zone 1: Market Pier & Pier 9 Monument Plaza** on a flat `Y = 0` dock plane (strictly authentic blocky Roblox aesthetic matching `town_street.js` / `school_campus.js` quality):
  - Weathered wooden pier planks + timber pilings + calm harbor water plane with subtle shoreline edge and distant harbor breakwaters (zero void horizon!).
  - Striped canvas market stalls along the left pier edge (`#C84B31` / `#F3E9D2`).
  - **Red Harbor Crane & Red-Striped Drop Zone** painted on the dock planks (where the 400-lb red-striped cargo crate drops).
  - **Pier 9 Monument Plaza** at the far end of the pier: stone plinth, harbor flower garlands, and a dedicated mark for `pier9_monument` (Arthur Cross statue) so the camera can swing cleanly from the Drop Zone straight to the Monument in Episode 1!
- Register `oakhaven_market_pier` in `three_v8/sets/marks.js`, `three_v8/src/world.js` (or `src/engine.js` set loader), and `three_v8/src/vocab.js`.
- **Vertical Slice Rule:** Do NOT build Oakhaven Zones 2–5 yet! Build Zone 1 cleanly first; Zones 2–5 will be added one zone per episode as Kova visits them.

#### 10. Root Governance Docs + `docs/STILLPOINT_BIBLE.md`
- **Rewrite `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, and `CORE.md`:**
  - Make **Three.js V8 (`three_v8/`)** the **ONLY** engine documented in the repo. Remove every mention of Blender V7, EEVEE, Roblox Studio Luau, `core_engine.luau`, `record_take.py`, and `episode_cli`.
  - Document BOTH active storylines clearly:
    - **STILLPOINT** (`stories/stillpoint_ep01_<slug>/story.json`, `meta.series: "stillpoint"`, governed by `docs/STILLPOINT_BIBLE.md`).
    - **Standalone "In This World" Shorts** (`stories/<ID>_<slug>/story.json`, `meta.series: "standalone"`, `9:16` 35–55 s viral Shorts).
  - Preserve the **Story Location Owner Rule** verbatim: ALL stories and ALL their zips/renders/audio/thumbnails MUST live inside `stories/<ID>_<slug>/` — never in `three_v8/` or repo root.
  - Preserve the **Publishing Owner Rule** verbatim: NEVER upload without explicit owner `"approve"`, and ALWAYS default to **Scheduled 7:00 PM IST (`+05:30`)**, `Made for Kids = No` (`--now` only if explicitly requested).
  - Update `.claude/agents/showrunner.md` to reference `three_v8/story.json` instead of `Blender/Luau scene code`.
- **Update `config.yaml`:**
  - Update `video:` defaults to `width: 1440`, `height: 2560`, `fps: 60`, plus `stillpoint_16x9: { width: 2560, height: 1440, fps: 60 }`.
  - Add `stillpoint: "STILLPOINT"` under `playlists:`.
  - Remove dead `studio_capture_mode` / `studio_mcp_cmd` keys.
- **Update `.gitignore`:**
  - Replace `blender_v7/assets_cache/` with `assets/v8_cache/`.
  - Remove all dead `blender_v7/` and `engines/roblox/` ignore lines; add `three_v8/dist/`, `three_v8/.chrome_profile/`, `three_v8/node_modules/`.
- **Create `docs/STILLPOINT_BIBLE.md`** with the exact locked universe Bible below verbatim.

---

### Phase 4 — Complete Locked STILLPOINT Bible (Write verbatim to `docs/STILLPOINT_BIBLE.md`)

```markdown
# STILLPOINT — Official Universe Bible (LOCKED)

## 1. Series Identity & Release Strategy
- **Banner:** StudVerse Tales (`@studversetales`) — Flagship Serialized Original Universe
- **Engine:** `three_v8/` (2K @ 60 fps WebCodecs, authentic blocky Roblox R6, declarative `story.json`)
- **Release Strategy (Model B — Shorts-First → Movie-Like 16:9):**
  - Launch as **60–90 s serialized `9:16` Shorts** (`1440×2560 @ 60 fps`) to prove YouTube push, retention, and audience attachment.
  - Expand/compile into **movie-like `16:9` long-form episodes** (`2560×1440 @ 60 fps`) with deeper quiet scenes (*ma*) using the exact same `three_v8/` hubs and dual-aspect pipeline.
- **Publishing Default:** Always schedule uploads for **7:00 PM IST (`+05:30`)**, `Made for Kids = No`, `containsSyntheticMedia = False`. Never publish immediately unless explicitly instructed (`--now`).

## 2. The 5 Sealed World Rules (Zero Loopholes)
1. **Still-Pin & Hold:** Driving a brass-and-quartz **Still-Pin** locks **1 discrete, unanchored solid assembly** dead-still in mid-air with a crisp amber wireframe rim (`#FF9F1C`).
   - *Signature Audio Stamp:* Crisp brass-bell **CHIME** + deep bass air-lock thump.
2. **Planetary Bedrock Frame:** Holds lock to Earth's bedrock, NOT moving vehicles (Pinning a crate on a moving barge rips cleanly through the hull).
3. **80 m Vertical Gravity-Battery Shafts:** Oakhaven's power economy winches 40-ton cast-steel blocks up on tidal surges and Pins them at the top (`31.4 MJ` per drop) or catches them mid-fall for peak turbine blasts.
4. **Slate Scaling & Irreducible Downgrades:**
   - Formula: `Slate Debt = (Load × Duration) - Safe Threshold`.
   - Exceeding threshold calcifies discrete R6 limb segments into heavy matte basalt-grey stone (**Slate**).
   - *Irreducible losses:* Slate sinks like granite in water (fails drowning rescues), zero touch/warmth in Slate limbs, brass clamp-braces shatter under lateral shock.
5. **Pin Ownership & Monument Erosion:**
   - Only the driving Pinner or a Master Guild Breaker-Key can pull a Pin; non-Monument Holds drop immediately on death.
   - Hitting 100% Slate creates a conscious **Monument** that locks its Hold until eroding into chalk-dust over **8–15 years** (drives covert Syndicate debt-recruitment).

## 3. Authentic Blocky Roblox R6 Cast Bible (LOCKED)
- **Strict Visual Law:** Classic blocky Roblox R6 proportions ONLY (straight rectangular torso/arms/legs, flat blocky arm ends with ZERO LEGO claws or fingers, smooth beveled cylinder heads, 2D curved anime face decals).
- **Rig Budget:** Only **Kova Cross** and **Rory Cho** use 4-stage `ageStage` rigs (`Age 11 → 15 → 19 → 25`). Maren, Haldane, and Arthur each use 1 adult base R6 rig with outfit/material swaps.
- **1. Kova Cross (Protagonist — Option A "Reckless Harbor Spark"):**
  - Messy dark-brown hair with bright **amber-gold front streak**; mustard-ochre color anchor; father's brass Still-Pin keepsake on a red neck-cord.
  - Evolution: `Age 11` mustard rain jacket + red-cord pin → `Age 15` navy vest + basalt left forearm & brass clamp-brace → `Age 19` charcoal coat + full Slate left arm + twin brass relay pack → `Age 25` weathered ochre trench coat + brass/stone chest harness with glowing amber sternum crack.
  - Early Slate Creep: Ep 1 visually 100% normal hand (subtle cold tremble only) → Ep 8 grey knuckles → Ep 16 locked 15° wrist → Ep 24 full left forearm → Phase 3–4 `<90°` shoulder cap + limp.
- **2. Rory Cho (`Age 11 → 15 → 19 → 25`):**
  - Bright **crimson knit beanie** (procedural ribbed mesh, NEVER `beanie_hat.glb`) + black bangs.
  - Best friend → Unpinned rebel tactician using reckless Hold-bombs.
- **3. Maren Cross (`Age 16 → 20 → 24 → 30`):**
  - Kova's older sister; high dark-brown ponytail, **steel-teal & hi-vis yellow/navy** Guild palette, proud light-grey "harbor frost" knuckle Slate. Enforces harsh Guild rules due to Ward 4 collapse trauma.
- **4. Director Victor Haldane (`Age 42 → 56`):**
  - Pitch-black suit/coat + **spotless white blocky gloved hands** hiding shameful "clean hands" (zero Slate); silver temples; operates on cold triage math. (Hold until Ep 3–4.)
- **5. Arthur Cross:**
  - Warm terracotta flannel & hi-vis vest (flashbacks) ↔ cracked, eroding matte basalt-grey R6 **Monument** statue at Pier 9 gripping a giant master brass pin with faint glowing amber eyes (`#FF9F1C`). Missing ~9 years before Ep 42 reveal.

## 4. Hub 1: Oakhaven (5 Connected `Y = 0` Zones — Build 1 Zone Per Episode)
1. **Market Pier & Pier 9 Monument Plaza** *(Episode 1 — Build First)*: wooden dock, striped awnings, red harbor crane Drop Zone, flower-draped Monument statue.
2. **Cross Hardware & Home** *(Ep 2+)*: warm brick corner workshop, Arthur's untouched brass pins & blueprints, harbor window.
3. **Commuter Viaduct & Cobble Alley**: elevated rail viaduct with passing train, bakery street, Held-plank stepping-stone stunts.
4. **Municipal Still-Yard**: fenced Guild yard, `SLATE` booth, brass winches, suspended amber-rimmed steel containers.
5. **Pier 9 Culvert & Outer Breakwater**: golden-hour seaside stone steps, concrete culvert arch with eerie amber echo.

## 5. Episode 1 Locked Blueprint & Long-Term Arcs
- **Episode 1 Title:** `Every Time You Freeze Something, You Turn to Stone (STILLPOINT Ep. 1)`
- **Format:** ~70–75 s serialized `9:16` Short (~170 words) set solely in Zone 1 (`oakhaven_market_pier`).
- **Voice Structure (LOCKED — Option A Hybrid):** 2 punchy lines of Kova 1st-person VO right after the crate freezes (`0:09–0:18`), then 100% pure character dialogue for the rest of the episode.
- **Episode 1 Beat Sheet:**
  1. `0:00–0:09` **Cold Open:** Rory chases his brass harbor-tug toy into the red-striped crane Drop Zone; 400-lb red-striped crate snaps loose; Kova slides and drives his father's brass Still-Pin into it — **CHIME + deep bass air-lock thump** — freezing it 6 in above Rory's crimson beanie with an amber wireframe rim (`#FF9F1C`).
  2. `0:09–0:20` **World Rule (2-line Kova VO):** 1 s dead silence over lapping water; Kova explains Still-Pins lock anything dead-still, but every Hold takes a piece of you.
  3. `0:20–0:44` **Maren Intervenes (Slate Reveal):** Maren sprints in, terrified and furious, flashes her pale basalt-grey "harbor frost" knuckles (*"Every Hold turns you to stone, Kova. You think Dad disappeared for nothing?"*).
  4. `0:44–0:58` **Quiet Beat (*Ma*):** Kova flexes his still-normal hand (subtle cold tremble), glances across the plaza at the flower-draped Pier 9 Monument. Maren says Monuments are dead rock—nothing inside them has moved in nine years.
  5. `0:58–0:72` **Cliffhanger:** Kova's brass pin swings against his chest; the Pier 9 Monument's cracked stone eyes flicker faint amber (`#FF9F1C`) and a deep answering brass **CHIME** rolls across the harbor. Cut to black: `STILLPOINT — EPISODE 1`.
- **Season 1–4 tentpoles:**
  - **Ep 42 Twist:** Arthur Cross is conscious inside the Pier 9 Monument.
  - **Ep 68 Twist:** A car-sized basalt boulder retaining pre-cataclysm velocity smashes the breakwater, flickering the high-altitude amber-refraction veil (`skyShelfVeilShader`) to expose the 4 km Sky-Shelf; Eps 69–100 = 4-phase dismantling arc.
```

---

## Done When (Verification Gates — All Must Pass Before Stopping)
1. `assets/v8_cache/faces_layered/` and `assets/v8_cache/v38_pack/kits/` exist and contain all face PNGs and 3D kits.
2. Zero references to `blender_v7` or `engines/roblox` remain anywhere in `three_v8/`, `CLAUDE.md`, `AGENTS.md`, `GEMINI.md`, `CORE.md`, or `config.yaml` (verify with `grep`).
3. **Standalone Shorts Regression Check (Zero Breakage):**
   ```powershell
   cd three_v8
   node render_episode.mjs ../stories/019_100_hearts_infinite/story.json --dry-run
   ```
   Must pass with `0` schema errors, `0` lint errors, `0` collisions, `0` framing errors, and `0` 404s.
4. **STILLPOINT Zone 1 Marks & Cast Check:**
   ```powershell
   node render_episode.mjs --render-marks
   ```
   Must cleanly render `oakhaven_market_pier` marks with `0` page errors and `0` 404s.
5. `python -c "import sys; sys.path.insert(0, 'pipeline'); import config_loader, upload_queue, analytics_sync, db, learning_brief, make_sfx; print('OK')"` exits `0`.
6. **Do NOT run `git commit`, `git push`, or `publish_episode.py`** until the owner reviews the diff and approves.

## Edge-Case Guardrails
- **NEVER delete `blender_v7/` before confirming `assets/v8_cache/faces_layered/` is moved and non-empty.**
- **NEVER use `beanie_hat.glb`** (blacklisted for corrupted UVs) — Rory's crimson beanie MUST be procedural geometry.
- **NEVER break `stories/018_kindness_zero_gold/` or `stories/019_100_hearts_infinite/`** — all STILLPOINT schema/rig additions MUST be strictly optional so standalone "In This World" Shorts continue working identically.
- **NEVER hardcode `privacyStatus: "public"`** in `publish_episode.py` — default MUST be `private` + `publishAt` at **7:00 PM IST (`+05:30`)**.
- **NEVER place story folders, outputs, or zips outside `stories/<ID>_<slug>/`**.
