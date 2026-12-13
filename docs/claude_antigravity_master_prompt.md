# MASTER BUILD PROMPT FOR CLAUDE (ANTIGRAVITY EXTENSION) — CLEAN-SLATE `studverse_v9/` ENGINE & EPISODE 1

You are acting as **Lead Three.js Graphics Engineer & Automated 3D Pipeline Architect** inside Antigravity on **Windows 11 (PowerShell, NVIDIA GPU, Node 20+, FFmpeg)** in the repo `HitanshG07/AI-Vid` (branch `stillpoint`).

Your job is to build a **100% CLEAN-SLATE** Three.js YouTube Shorts rendering engine inside a brand-new root folder **`studverse_v9/`**, wired end-to-end for **Season 1, Episode 1 (*"The Fence at the End of the Street"*)**, using ONLY the accompanying handoff package (`studverse_v9_handoff/`).

Read EVERY rule below before reading or writing any file. Follow them literally—zero shortcuts, zero legacy reuse, zero silent guesses.

---

## 1. CRITICAL WORKSPACE OVERRIDE & ZERO-REUSE RULES (READ FIRST)

1. **OVERRIDE ROOT `CLAUDE.md` AND `CORE.md`:**
   - The repository root contains legacy `CLAUDE.md` and `CORE.md` files that state `"three_v8/ is the ONLY engine"` and `"ALL stories MUST live in repo-root stories/"`.
   - **Those legacy rules DO NOT APPLY to this task.** Do NOT read, follow, or modify `CLAUDE.md`, `CORE.md`, `AGENTS.md`, `GEMINI.md`, `START_HERE.md`, `config.yaml`, or the root `.gitignore`.
2. **ABSOLUTE ZERO-REUSE MANDATE (DO NOT REUSE ANYTHING):**
   - **NEVER touch, read for code-copying, import from, symlink, or reuse a single file, shader, rig, face PNG, texture, prop, script, or config** from ANY existing legacy folder in this repo:
     - `three_v8/`
     - `stillpoint_v9/` (already exists in the repo as a `three_v8` clone—**DO NOT TOUCH OR REUSE IT**)
     - `V8/`
     - `stories/` (including `stories/019_100_hearts_infinite/`)
     - `assets/v8_cache/`
     - `pipeline/`, `templates/`, `docs/`
   - Write **100% brand-new code** inside **`studverse_v9/`** from scratch. Keep `studverse_v9/episodes/ep01_the_fence/` and a local `studverse_v9/.gitignore` strictly inside `studverse_v9/`.
3. **Platform, OS & Compute Constraints:**
   - **Windows 11 PowerShell Safe:** Use `path.join`/`path.resolve`, cross-platform Node `spawn`, and PowerShell-compatible `package.json` scripts (no bash-only syntax).
   - **YouTube Shorts ONLY:** `9:16` vertical, `1440x2560` capture resolution, `60 fps`, deterministic stepping (`delta = 1 / 60`).
   - **Three.js ONLY:** Local Vite + Playwright/Chromium WebGL2 capture piped to FFmpeg (`-pix_fmt yuv420p -crf 16`).
   - **NO Google Colab.** Zero Colab notebooks or cloud GPU dependencies.
   - **NO Roblox Studio exports.** All 3D assets use brand-new Blender 4.2 -> glTF 2.0 Binary (`.glb`, Y-up, Front `+Z`, PBR Metallic-Roughness) with Poly Haven CC0 / ambientCG CC0 / Fab Quixel Megascans 1K–2K PBR textures.
4. **Banned Rendering Traps:**
   - **PERMANENTLY BAN `BrightnessContrastEffect`** (pushes near-black linear pixels `< 0` -> `NaN` pure-white streaks). Implement clamped linear grading (`max(vec3(0.0), color)`) + `THREE.ACESFilmicToneMapping` + loader PBR sanitization (`roughness` in `[0.04, 1.0]`, `metalness` in `[0.0, 1.0]`, NaN normal/vertex repair).
   - **Black-Frame Detector:** MUST use a **`16x16` full-frame uniform grid average** (NEVER a 5-pixel sampler).
   - **GPU Memory:** Enforce **`gpu_memory_leak: false`**. Register and dispose every geometry, material, texture, and render target on cleanup; assert `renderer.info.memory` returns to baseline.
   - **Pose Framing:** Raised arms must angle outward with bent elbows so flat cuff ends never point directly into the lens. Close-ups use DoF (`bokehScale` `3.8–4.4`) locked to the speaker's `Head`.
5. **Live Agent Visibility (`--watch`):**
   - Running with `--watch` MUST open a visible Chromium preview window (`450x800` visible window while capturing full `1440x2560` frames) AND print clear `[STEP X/Y]` progress lines to stdout so the user can watch every stage live.
6. **Proof-First & Git/Publish Safety:**
   - **NEVER** auto-commit, push to Git, or run any `publish_episode.py` script.
   - **NEVER** run a full 60 fps render until:
     1. `--dry-run` passes with **`0 schema, 0 lint, 0 collision, 0 framing`** errors.
     2. `--proof --watch` renders Shots `[1, 3, 5, 8]` + a `2x2` `quick_sheet.png` and **STOPS** for explicit user approval.
7. **Audio & Copyright Lock:**
   - Because YouTube globally blocks any Short `>60s` with ANY copyright claim, enforce `copyright_safe_confirmed: true` in `story.json` (YouTube Audio Library / CC0 SFX / original stems only) and verify MD5 checksums of `voice.mp3`, `words.json`, `speakers.json`, and BGM stay unchanged during visual/render passes.

---

## 2. EXACT CLEAN-SLATE FILES TO BUILD IN `studverse_v9/`

Copy ONLY the provided `configs/engine_rules.json`, `configs/atmospheres.json`, and `episodes/ep01_the_fence/story.json` from `studverse_v9_handoff/` into `studverse_v9/`, then write ALL modules below completely from scratch in ES Modules (Node 20+ / Vite / Three.js r168+ / GSAP / Playwright / Sharp):

1. **`studverse_v9/.gitignore` + `package.json` + `vite.config.js`**
   - Self-contained local `.gitignore` (`node_modules/`, `dist/`, `episodes/*/output/*.mp4`, `episodes/*/output/frames/`).
   - `package.json` with `"type": "module"` and dependencies: `three`, `gsap`, `playwright`, `sharp`, `vite`.
2. **`studverse_v9/engine/glb_loader.js`**
   - Loads `.glb` via `GLTFLoader` + `DRACOLoader` + `KTX2Loader`.
   - Zero-NaN PBR sanitization (`roughness` `[0.04, 1.0]`, `metalness` `[0.0, 1.0]`, NaN position/normal check & repair, shadow flags).
   - Disposal registry exposing `disposeAll(renderer)` verifying `gpu_memory_leak: false`.
3. **`studverse_v9/engine/rig_controller.js`**
   - Binds any character `.glb` sharing `rig_studverse_master` bone names (`Hips`, `Spine`, `Spine1`, `Spine2`, `Neck`, `Head`, `Left/RightShoulder..Hand`, `Left/RightUpLeg..ToeBase`) to the single shared `animations_bank.glb`.
   - Manages one `THREE.AnimationMixer` per character with smooth **`action.crossFadeTo(nextAction, 0.25, true)`** transitions (no hard cuts) and **upper/lower body track masking** so dialogue gestures layer cleanly over walks.
4. **`studverse_v9/engine/procedural_life.js`**
   - Executes **every frame AFTER `mixer.update(delta)`** so characters never look rigid or static:
     - **Breathing:** Subtle `0.25 Hz` sine wave on `Spine1` X-rot and shoulder Z-rot.
     - **Damped Look-At IK:** Slerps `Neck` (30%) and `Head` (70%) toward the shot's `look_at` target (`actor.Head`, `prop:<name>`, or `node:<name>`), clamped to `±45°` yaw / `±25°` pitch, leading torso turns by `0.15s`.
     - **Spring Physics:** Lightweight damped spring solver (`k`, `d`) driving `CoatHem` and `BagStrap` bones from `Hips`/`Spine2` velocity.
5. **`studverse_v9/engine/face_compositor.js`**
   - **100% brand-new procedural `1024x1024` Canvas2D vector face/viseme renderer** (DO NOT copy any PNGs from `assets/v8_cache/` or `stillpoint_v9/`).
   - Draws crisp stylized faces directly onto `THREE.CanvasTexture` mapped to `FaceArc`: solid dark-ink `#1A120F` vertical oval eyes with one crisp upper-left white catchlight, no sclera ring, no anime iris, bold tapered eyebrows below hair, 8 expression states (`normal`, `determined`, `worried`, `wide`, `angry`, `happy`, `sad`, `blink`) × 9 mouth visemes (`closed`, `a`, `e`, `o`, `s`, `smile`, `sad`, `determined`, `wide`).
   - Deterministic seeded blinking (`2.5–5.5s`) + `wordToViseme()` synced to `words.json` timestamps.
6. **`studverse_v9/engine/atmosphere_manager.js`**
   - Loads preset from `configs/atmospheres.json` (`golden_dust`, `noon_clear`, `sodium_night`, `rain_overcast`, `shift_static`).
   - Applies Poly Haven HDRI via `PMREMGenerator`, directional sun (`PCFSoftShadowMap`, `2048x2048`), `THREE.FogExp2`, `UnrealBloomPass`, and GPU particles (`dust_motes`, `rain`, `static_sparks`).
   - Clean fallback: if an HDRI file is not yet in `assets/hdris/`, synthesize a clean procedural gradient sky dome + `RoomEnvironment` and log `[WARN]` without crashing.
7. **`studverse_v9/engine/camera_director.js`**
   - Resolves named Blender camera anchors (`CAM_STORE_POT_MACRO`, `CAM_STORE_DOOR`, `CAM_STORE_OTS_A`, `CAM_STORE_COUNTER_2SHOT`, `CAM_STORE_DOOR_EXT`, `CAM_SEAM_LOW`, `CAM_SEAM_OTS_HALE`, `CAM_SEAM_CLOSE_HALE`, `CAM_SEAM_SHOE_MACRO`, `CAM_SEAM_TILT_UP`) directly from `hub_anchor4_ep01.glb`.
   - Drives transitions (`whip_pan`, `slow_push_in`, `handheld_subtle`, `follow_dolly`, `vertical_tilt_up`, `rack_focus_to_hale`, `macro_to_vertical_tilt`) deterministically from shot progress `t ∈ [0, 1]` + deterministic handheld noise (`±0.008 rad`) + DoF locked to `dof_target`.
8. **`studverse_v9/engine/post_grading.js`**
   - Custom `ShaderPass` clamping `color = max(vec3(0.0), color)` before `ACESFilmicToneMapping` + sRGB output. Asserts `BrightnessContrastEffect` is NEVER imported or instantiated.
9. **`studverse_v9/engine/qa_gate.js`**
   - `--dry-run`: Validates `story.json` schema, continuous timestamps (`0.0` to `duration_seconds`), every referenced `camera_anchor`, every `clip` in `animations_bank.glb`, every `atmosphere` key, `copyright_safe_confirmed === true`, bounding-box collision checks, and framing/cuff-angle checks. Must output `0 schema, 0 lint, 0 collision, 0 framing`.
   - Frame validator: `16x16` uniform grid luminance & NaN pixel detector + GPU memory leak assertion.
10. **`studverse_v9/renderer/index.html`, `main.js`, and `capture.mjs`**
    - `capture.mjs` CLI flags (run from `studverse_v9/` in PowerShell):
      - `--episode <id>` (e.g., `ep01_the_fence`)
      - `--dry-run` (validation only)
      - `--proof` (renders `proof_still_shots` `[1, 3, 5, 8]` + composites `quick_sheet.png` and stops)
      - `--render --approved` (full `60 fps` deterministic capture piped to FFmpeg -> `episodes/<id>/output/final_<id>.mp4`; MUST refuse to run without `--approved`)
      - `--watch` (opens visible `450x800` Chromium window while capturing `1440x2560`, prints `[STEP X/Y]`)
      - `--mock-assets` (generates temporary in-memory beveled stand-ins ONLY to smoke-test the engine, rig, animation, camera, and QA pipeline before the final Blender `.glb`s are placed in `studverse_v9/assets/`)

---

## 3. EXECUTION ORDER & MANDATORY 2-PASS AUDIT GATE

Execute in this exact order—do NOT skip steps:

1. **Step 1 — Clean-Slate Scaffold & Configs:** Create `studverse_v9/`, write `studverse_v9/.gitignore`, `package.json`, `vite.config.js`, run `npm install` inside `studverse_v9/`, and place `configs/engine_rules.json`, `configs/atmospheres.json`, and `episodes/ep01_the_fence/story.json`.
2. **Step 2 — Build All Clean-Slate Engine Modules:** Implement all 8 modules in `studverse_v9/engine/` + `renderer/index.html`, `main.js`, and `capture.mjs` with **zero imports or copies** from any legacy repo folder.
3. **Step 3 — Audit Pass 1 (Structural, Syntax, Isolation & Dry-Run Check):**
   - Run syntax/import checks across all `.js`/`.mjs` files and verify **zero references** to `three_v8`, `stillpoint_v9`, `v8_cache`, or `BrightnessContrastEffect`.
   - Run `git status` and confirm ZERO existing tracked files (`three_v8/`, `stillpoint_v9/`, `stories/`, `CLAUDE.md`, `CORE.md`, etc.) were modified.
   - Run `node renderer/capture.mjs --episode ep01_the_fence --dry-run --mock-assets` and verify **`0 schema, 0 lint, 0 collision, 0 framing`** and **`gpu_memory_leak: false`**.
4. **Step 4 — Audit Pass 2 (Real PBR-Lit Multi-Angle Visual Proof Inspection):**
   - Run `node renderer/capture.mjs --episode ep01_the_fence --proof --watch --mock-assets` (or with real Blender `.glb`s once placed in `studverse_v9/assets/`).
   - Inspect all 4 proof stills + `quick_sheet.png` verifying: zero white-streak NaN artifacts, `16x16` black-frame check passes, readable 9:16 vertical framing, proper DoF focus on speaker's `Head`, clean procedural `1024x1024` vector faces, clean PBR lighting/shadows, and zero rigid T-pose or lens-pointing cuff ends.
5. **Step 5 — Stop & Report:**
   - Print a concise, brutally honest status report listing: (a) `git status` isolation check, (b) dry-run & QA pass metrics, (c) path to `quick_sheet.png`, and (d) exact list of remaining Blender `.glb` assets needed in `studverse_v9/assets/` before full 60 fps render.
   - **STOP HERE.** Do NOT run `--render`, do NOT commit to Git, and do NOT publish until the user approves the proof stills.
