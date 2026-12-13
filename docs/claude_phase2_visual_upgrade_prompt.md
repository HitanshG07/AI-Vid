# PHASE 2 VISUAL-UPGRADE PROMPT FOR CLAUDE (ANTIGRAVITY EXTENSION) — `studverse_v9/`

`studverse_v9/`'s core plumbing (`0/0/0/0`, `1440x2560`, `gpu_memory_leak: false`) is verified. Now upgrade its **visual quality, faces, lighting, VFX, camera grammar, captions, SFX mixing, and real Blender `.glb` asset generation** to match top-tier stylized Roblox Shorts quality (`@dorlphin1` craft tier)—while keeping **100% original Studverse character designs** and keeping **Blender strictly for `.glb` assets/rigs** and **Three.js (`studverse_v9/`) for everything else**.

---

## 1. HARD RULES (UNCHANGED)
- **NEVER touch, read for reuse, or modify** `three_v8/`, `stillpoint_v9/`, `V8/`, `stories/`, `assets/v8_cache/`, `CLAUDE.md`, `CORE.md`, or root configs. Everything stays inside **`studverse_v9/`**.
- **Style YES, Character Copying NO:** Match the *rendering quality, expressive anime-Roblox faces, multi-strand 3D hair, layered clothing folds, soft contact shadows, creamy shallow DoF, punchy 1.5–2.5s editing, kinetic captions, 3D VFX, and layered SFX*—**DO NOT copy any `@dorlphin1` character designs**. Keep 100% original Studverse characters:
  - **Niko (age 11):** Messy dark-chestnut hair with bangs framing the forehead, oversized worn rust-orange work jacket with rolled cuffs, dark utility pants, scuffed white/grey sneakers.
  - **Sora (age 20):** Warm-black low ponytail with loose front framing strands, deep-teal shop apron over cream long-sleeve knit, dark trousers.
  - **Captain Hale (age 40s):** Short salt-and-pepper swept hair, charcoal-navy border-guard field coat with subtle brass shoulder tabs and collar.
- **Keep Existing Fixes:** Exact integer `1440×2560` canvas buffer (`pixelRatio = 1`, CSS-scaled to `450×800` in `--watch`), single `ACESFilmicToneMapping` in `OutputPass`, NO `BrightnessContrastEffect`, `16×16` black/NaN frame check, `gpu_memory_leak: false`, NO auto-commit/push/publish, and **STOP at `--proof --watch` (`quick_sheet.png`)** for user approval.

---

## 2. THREE.JS ENGINE UPGRADES (`studverse_v9/engine/`)

1. **Upgrade `engine/face_compositor.js` (Anime-Roblox `1024×1024` Faces):**
   - Replace the small vertical dot-eyes with expressive, high-detail stylized anime-Roblox faces drawn onto `FaceArc`:
     - Large horizontal/almond eyes with **crisp white sclera**, thick tapered dark upper eyelashes/eyeliner (`#1A120F`), rich dark iris gradient, and crisp upper-left + secondary glossy catchlights.
     - Soft radial **peach cheek blush** (`rgba(235, 130, 120, 0.24)`) beneath the eyes.
     - Optional translucent **tear buildup / tear streak** layer for `sad`/`worried` emotional beats.
     - Clean, thin expressive eyebrows positioned cleanly beneath 3D hair bangs.
     - Polished anime mouths for all 9 visemes (`closed`, `a`, `e`, `o`, `s`, `smile`, `sad`, `determined`, `wide`) with clean upper-lip shading and soft pink tongue on open vowels.

2. **Add Ambient Occlusion (`n8ao`) + Real Poly Haven HDRI (`engine/post_grading.js`, `engine/atmosphere_manager.js`, `scripts/fetch_polyhaven_hdri.mjs`):**
   - Install `n8ao` (`npm install n8ao` inside `studverse_v9/`) and insert `N8AOPostPass` right after `RenderPass` in the `EffectComposer` chain:
     `RenderPass → N8AOPostPass → BokehPass → UnrealBloomPass → ClampedGradingShaderPass (max(vec3(0.0), c) only) → OutputPass (ACES + sRGB)`.
   - Tune `N8AOPostPass` for soft, grounded contact shadows (`aoRadius: 1.4`, `intensity: 1.8`, `halfRes: false`) so characters, mugs, pots, and fences never look like they are floating.
   - Write `studverse_v9/scripts/fetch_polyhaven_hdri.mjs` to download a free CC0 2K golden-hour `.hdr` from `api.polyhaven.com` directly into `studverse_v9/assets/hdris/golden_dust.hdr` (with proper User-Agent header) so `atmosphere_manager.js` renders with real HDRI lighting & reflections instead of the procedural fallback sky.
   - Add warm glowing emissive practicals (hanging shop string lights / warm interior pendants) so `BokehPass` + `UnrealBloomPass` produce soft circular background bokeh balls in close-ups.

3. **Create `engine/vfx_manager.js` (3D Visual Effects & Impact Polish):**
   - Deterministic `update(t, shot)` VFX layer synced to `story.json`:
     - **Stew Steam Plume:** Soft rising alpha-faded wisps above `PROP_stew_pot` and `PROP_chipped_mug`.
     - **Golden Sun-Dust & Rim Motes:** Warm bokeh-catching dust floating through sunbeams.
     - **3D Impact Debris / Pebble Dust Puff:** Triggered on Shot 8 when the pebble drops from the canyon rim.
     - **Crisp Glitch / Title Beat (`STUDVERSE // EP 01`):** Optional 0.8s CRT scanline + chromatic micro-shift transition helper for dramatic cliffhangers.

4. **Create `engine/caption_overlay.js` (Kinetic 1-Word Shorts Captions):**
   - Render bold, centered **1-word-at-a-time captions** (clean heavy sans-serif, crisp white fill, thick black stroke + soft drop shadow, subtle `0.92 → 1.05 → 1.0` pop-in easing) in the lower-middle safe zone (`y ≈ 72%` of `2560px` height—guaranteed clear of character faces and YouTube Shorts UI buttons).
   - Driven by `words.json` (or deterministic dialogue-text timing fallback when audio is absent), with optional gold highlight color for key emphasis words.

5. **Create `engine/sfx_mixer.js` (Multi-Layer Audio & SFX Pipeline):**
   - Build a clean FFmpeg filtergraph builder for `--render --approved` that mixes:
     - `voice.mp3` (normalized to `-14 LUFS`, 1.00x natural pace)
     - `bgm_royalty_free.mp3` (auto-ducked `-14 dB` whenever voice is active via `sidechaincompress`)
     - Frame-accurate layered SFX from each shot's `sfx[]` array (`adelay` synced to exact shot timestamps) with clean fades and zero clipping.
   - Log a clear `[WARN]` (never crash) when audio/SFX files are still placeholders during `--proof`.

6. **Upgrade Camera Grammar & Fix Shot 5 (`engine/camera_director.js` + `episodes/ep01_the_fence/story.json`):**
   - Tighten dialogue shots (Shots 1, 2, 3, 6, 7) into intimate **shoulder-up / close-up 9:16 framing** (character's head and upper shoulders filling 40–60% of the frame, creamy `BokehPass` blur on background).
   - **Fix Shot 5 (`CAM_SEAM_LOW`):** Reposition camera and Niko's mark (`MARK_niko_S5`) so Niko is framed at a **3/4 front-side angle** looking up toward the towering red-rock canyon—his `wide` expression MUST read clearly while the cliff looms behind him.

---

## 3. BLENDER-ONLY REAL ASSET GENERATOR (`studverse_v9/blender/build_starter_kit.py`)

Blender is used **ONLY** to generate reusable `.glb` assets and rigs; Three.js handles all rendering, animation playback, VFX, lighting, captions, and capture.

1. Write `studverse_v9/blender/build_starter_kit.py` (Blender 4.2 LTS Python script, runnable via `blender --background --python studverse_v9/blender/build_starter_kit.py`) that exports **real, smooth, skinned, non-box `.glb` files** into `studverse_v9/assets/`:
   - **`assets/characters/niko_11.glb`, `sora.glb`, `hale.glb`:**
     - Authentic smooth rounded Roblox-R15 proportioned head + beveled R15 torso/limbs + stylized articulated hands, **properly skinned to the unified `rig_studverse_master` armature** (all required bones + `CoatHem`/`BagStrap` spring bones + `HandSocketR/L`, `HeadSocket`, `BackSocket` + cleanly UV-mapped `FaceArc`).
     - **Sculpted multi-strand 3D anime hair** (distinct original silhouettes for Niko, Sora, and Hale) + **3D layered clothing** (Niko's puffy jacket with collar/lapels/rolled cuffs, Sora's apron + knit sleeves, Hale's collared field coat with brass shoulder tabs) using real PBR roughness/bump maps.
   - **`assets/hubs/hub_anchor4_ep01.glb` + `assets/parcels/parcel_canyon.glb` + 4 hero props (`stew_pot.glb`, `chipped_mug.glb`, `notice_board.glb`, `metal_toy.glb`):**
     - Clean architectural geometry (wood-planked counter, clapboard store exterior, hanging warm fairy/pendant lights, chain-link border fence with posts/concrete curb, layered sculpted red-rock canyon cliff), plus all required `CAM_*` (with `fov`), `MARK_*`, `PROP_*`, `PARCEL_ANCHOR`, and `COL_*` nodes.
   - **`assets/animations/animations_bank.glb`:**
     - Clean, fluid, non-rigid NLA clips (`stir_pot`, `casual_talk`, `hand_over_mug`, `crouch_sneak`, `kid_bounce_walk`, `adult_stride`, `relaxed_idle`, `freeze_lookback`) with natural weight shift, bent elbows (never pointing flat cuffs into the lens), and subtle torso sway—ready to be swapped 1-for-1 with Mixamo-retargeted clips at any time.
2. Check if Blender 4.2 is installed on the machine (`where blender` or standard Windows Program Files path):
   - **If Blender is available:** Run `build_starter_kit.py` to generate the real `.glb` assets into `studverse_v9/assets/`, download `golden_dust.hdr` via `fetch_polyhaven_hdri.mjs`, and run `--dry-run` + `--proof --watch` **against the real `.glb`s (WITHOUT `--mock-assets`)**!
   - **If Blender is NOT installed yet:** Upgrade `mock_assets.js` to use smooth rounded R15 proportions + multi-strand hair + layered jacket geometry so even `--mock-assets` proves the new faces, `n8ao` AO, HDRI, shallow DoF, VFX, and kinetic captions cleanly, and print the exact 1-line Blender command for the user to run.

---

## 4. MANDATORY 2-PASS AUDIT & STOP GATE

1. **Audit Pass 1:** `node --check` on all modules, grep isolation check (`0` hits for `three_v8`, `stillpoint_v9`, `v8_cache`, `BrightnessContrastEffect`), `git status` confirms ONLY `studverse_v9/` changed, and `--dry-run` passes **`0 schema, 0 lint, 0 collision, 0 framing`** + **`gpu_memory_leak: false`**.
2. **Audit Pass 2:** Run `--proof --watch` (using real `.glb`s if Blender ran, else upgraded stand-ins) and inspect all 4 proof stills + `quick_sheet.png` yourself:
   - Verify `@dorlphin1`-tier expressive anime-Roblox faces (sclera, lashes, blush, crisp catchlights), multi-strand 3D hair, layered clothes, soft `n8ao` contact shadows, real HDRI lighting, creamy background bokeh, bold 1-word captions clear of faces, and **Shot 5 clearly showing Niko's `wide` face**.
   - Fix any visual flaw and re-run until crisp.
3. **STOP & REPORT:** Output the updated `studverse_v9_ep01_audit_v2.zip` inside `studverse_v9/episodes/ep01_the_fence/`, report the QA metrics and visual check results, and **STOP** without running `--render`, committing, or publishing.
