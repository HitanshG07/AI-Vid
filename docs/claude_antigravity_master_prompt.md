# MASTER BUILD PROMPT FOR CLAUDE (ANTIGRAVITY EXTENSION) — `studverse_v9/` ENGINE & EPISODE 1

You are acting as **Lead Three.js Graphics Engineer & Automated 3D Pipeline Architect** inside Antigravity. Your job is to build the new, clean-slate **`studverse_v9/`** Three.js YouTube Shorts rendering engine for **`@studversetales`**, wired end-to-end for **Season 1, Episode 1 (*"The Fence at the End of the Street"*)** using the accompanying handoff package (`studverse_v9_handoff/`).

Read EVERY rule below before writing a single file. Follow them literally—zero shortcuts, zero unrequested deviations, zero silent guesses.

---

## 1. HARD BOUNDARIES & NON-NEGOTIABLE RULES

1. **Strict Engine Isolation:**
   - **NEVER touch, edit, rename, or break `three_v8/` or `stories/019_100_hearts_infinite/`.**
   - Build EVERYTHING inside a brand-new root folder: **`studverse_v9/`**.
2. **Platform & Compute Constraints:**
   - **YouTube Shorts ONLY:** `9:16` vertical, `1440x2560` capture resolution, `60 fps`, deterministic stepping (`delta = 1 / 60`).
   - **Three.js ONLY:** Local Playwright/Chromium WebGL2 capture piped to FFmpeg (`-pix_fmt yuv420p -crf 16`).
   - **NO Google Colab.** Do not write Colab notebooks or external GPU dependencies.
   - **NO Roblox Studio exports.** All 3D assets use Blender 4.2 -> glTF 2.0 Binary (`.glb`, Y-up, Front `+Z`, PBR Metallic-Roughness) with Poly Haven CC0 / ambientCG CC0 / Fab Quixel Megascans 1K–2K PBR textures.
3. **Banned Rendering Traps (Learned from Production):**
   - **PERMANENTLY BAN `BrightnessContrastEffect`** (causes negative linear-space pixels -> `NaN` pure-white streaks). Use a clamped linear grading pass (`max(vec3(0.0), color)`) + `THREE.ACESFilmicToneMapping` + loader PBR sanitization (`roughness` in `[0.04, 1.0]`, `metalness` in `[0.0, 1.0]`, NaN normal/vertex repair).
   - **Black-Frame Detector:** MUST use a **`16x16` full-frame uniform grid average** (NEVER a 5-pixel sampler).
   - **GPU Memory:** Enforce **`gpu_memory_leak: false`**. Register and dispose every geometry, material, texture, and render target on cleanup; assert `renderer.info.memory` returns to baseline.
   - **Pose Framing:** Raised arms must angle outward with bent elbows so flat cuff ends never point straight into the camera lens. Close-ups use DoF (`bokehScale` `3.8–4.4`) locked to the speaker's `Head`.
4. **Live Agent Visibility (`--watch`):**
   - Running with `--watch` MUST open a visible Chromium preview window (`450x800` visible window while capturing full `1440x2560` frames) AND print clear `[STEP X/Y]` progress lines to stdout so the user can watch every stage live.
5. **Proof-First & Git/Publish Safety:**
   - **NEVER** auto-commit, push to Git, or run `publish_episode.py`.
   - **NEVER** run a full 60 fps render until:
     1. `--dry-run` passes with **`0 schema, 0 lint, 0 collision, 0 framing`** errors.
     2. `--proof --watch` renders Shots `[1, 3, 5, 8]` + a `2x2` `quick_sheet.png` and **STOPS** for explicit user approval.
6. **Audio & Copyright Lock:**
   - Because YouTube globally blocks any Short `>60s` with ANY copyright claim, enforce `copyright_safe_confirmed: true` in `story.json` (YouTube Audio Library / CC0 SFX / original stems only) and verify MD5 checksums of `voice.mp3`, `words.json`, `speakers.json`, and BGM stay unchanged during visual/render passes.

---

## 2. EXACT FILES TO BUILD IN `studverse_v9/`

Copy the provided `configs/engine_rules.json`, `configs/atmospheres.json`, and `episodes/ep01_the_fence/story.json` into `studverse_v9/`, then build the following modules cleanly in ES Modules (Node 20+ / Three.js r168+ / GSAP / Playwright):

1. **`studverse_v9/engine/glb_loader.js`**
   - Loads `.glb` with `GLTFLoader` + `DRACOLoader` + `KTX2Loader`.
   - Runs **zero-NaN PBR sanitization** (clamps `roughness` `[0.04, 1.0]`, `metalness` `[0.0, 1.0]`, checks for `NaN` positions/normals, computes vertex normals if missing, sets `castShadow`/`receiveShadow`).
   - Maintains a disposal registry and exposes `disposeAll(renderer)` that verifies `gpu_memory_leak: false`.
2. **`studverse_v9/engine/rig_controller.js`**
   - Binds any character `.glb` sharing `rig_studverse_master` bone names (`Hips`, `Spine`, `Spine1`, `Spine2`, `Neck`, `Head`, `Left/RightShoulder..Hand`, `Left/RightUpLeg..ToeBase`) to the single shared `animations_bank.glb`.
   - Manages one `THREE.AnimationMixer` per character with smooth **`action.crossFadeTo(nextAction, 0.25, true)`** transitions (no hard cuts) and supports **upper/lower body track masking** so dialogue gestures layer cleanly over walks.
3. **`studverse_v9/engine/procedural_life.js`**
   - Executes **every frame AFTER `mixer.update(delta)`** so no character ever looks static or rigid:
     - **Breathing:** Subtle `0.25 Hz` sine wave on `Spine1` X-rot and shoulder Z-rot.
     - **Damped Look-At IK:** Slerps `Neck` (30%) and `Head` (70%) toward the shot's `look_at` target (`actor.Head`, `prop:<name>`, or `node:<name>`), clamped to `±45°` yaw / `±25°` pitch, leading torso turns by `0.15s`.
     - **Spring Physics:** Lightweight damped spring solver (`k`, `d`) driving `CoatHem` and `BagStrap` bones from `Hips`/`Spine2` velocity.
4. **`studverse_v9/engine/face_compositor.js`**
   - Drives each character's `FaceArc` mesh with a `1024x1024` `THREE.CanvasTexture` compositing the approved `assets/faces/` PNGs (8 expressions: `normal`, `determined`, `worried`, `wide`, `angry`, `happy`, `sad`, `blink` × 9 mouth visemes: `closed`, `a`, `e`, `o`, `s`, `smile`, `sad`, `determined`, `wide`).
   - Deterministic randomized blinking (`2.5–5.5s` seeded by actor ID) + `wordToViseme()` synced to `words.json` timestamps.
5. **`studverse_v9/engine/atmosphere_manager.js`**
   - Loads preset from `configs/atmospheres.json` (`golden_dust`, `noon_clear`, `sodium_night`, `rain_overcast`, `replot_static`).
   - Applies Poly Haven HDRI via `PMREMGenerator`, directional sun with `PCFSoftShadowMap` (`2048x2048`), `THREE.FogExp2`, `UnrealBloomPass`, and lightweight GPU particle emitters (`dust_motes`, `rain`, `static_sparks`).
   - Graceful fallback: if an HDRI file is missing during initial engine smoke-test, generate a clean procedural gradient `RoomEnvironment`/sky dome and log a clear `[WARN]` without crashing.
6. **`studverse_v9/engine/camera_director.js`**
   - Resolves named Blender camera anchors (`CAM_STORE_POT_MACRO`, `CAM_STORE_DOOR`, `CAM_STORE_OTS_A`, `CAM_STORE_COUNTER_2SHOT`, `CAM_STORE_DOOR_EXT`, `CAM_SEAM_LOW`, `CAM_SEAM_OTS_HALE`, `CAM_SEAM_CLOSE_HALE`, `CAM_SEAM_SHOE_MACRO`, `CAM_SEAM_TILT_UP`) directly from `hub_anchor4_ep01.glb`.
   - Drives transitions (`whip_pan`, `slow_push_in`, `handheld_subtle`, `follow_dolly`, `vertical_tilt_up`, `rack_focus_to_hale`, `macro_to_vertical_tilt`) deterministically via normalized shot progress `t ∈ [0, 1]` (or GSAP scrubbed to exact frame time) + low-frequency deterministic handheld noise (`±0.008 rad`) + DoF locked to `dof_target`.
7. **`studverse_v9/engine/post_grading.js`**
   - Custom `ShaderPass` clamping `color = max(vec3(0.0), color)` before `ACESFilmicToneMapping` + sRGB output. Explicitly asserts `BrightnessContrastEffect` is NEVER imported or instantiated.
8. **`studverse_v9/engine/qa_gate.js`**
   - `--dry-run`: Validates `story.json` schema, continuous timestamps (`0.0` to `duration_seconds`), every referenced `camera_anchor`, every `clip` in `animations_bank.glb`, every `atmosphere` key, `copyright_safe_confirmed === true`, bounding-box collision checks, and framing/cuff-angle checks. Must output `0 schema, 0 lint, 0 collision, 0 framing`.
   - Frame validator: `16x16` uniform grid luminance & NaN pixel detector + GPU memory leak assertion.
9. **`studverse_v9/renderer/index.html`, `main.js`, and `capture.mjs`**
   - `capture.mjs` CLI flags:
     - `--episode <id>` (e.g., `ep01_the_fence`)
     - `--dry-run` (validation only)
     - `--proof` (renders `proof_still_shots` `[1, 3, 5, 8]` + composites `quick_sheet.png` and stops)
     - `--render` (full `60 fps` deterministic capture piped to FFmpeg -> `output/final_<episode>.mp4`; refuses to run unless `--approved` flag is explicitly passed by user)
     - `--watch` (opens visible `450x800` Chromium window while capturing `1440x2560`, prints `[STEP X/Y]`)
     - `--mock-assets` (optional smoke-test mode that generates clean temporary beveled procedural stand-ins in memory ONLY to verify the engine, rig, animation, camera, and QA pipeline before the final Blender `.glb`s are dropped into `assets/`)

---

## 3. EXECUTION ORDER & MANDATORY 2-PASS AUDIT GATE

Execute in this exact order—do NOT skip steps:

1. **Step 1 — Scaffold & Configs:** Create `studverse_v9/`, install dependencies (`three`, `gsap`, `playwright`, `sharp`), and place `configs/engine_rules.json`, `configs/atmospheres.json`, and `episodes/ep01_the_fence/story.json`.
2. **Step 2 — Build Core Engine Modules:** Implement all 8 modules in `studverse_v9/engine/` + `renderer/index.html`, `main.js`, and `capture.mjs`.
3. **Step 3 — Audit Pass 1 (Structural, Syntax, Schema & Dry-Run Check):**
   - Run ESLint / syntax checks across all `.js`/`.mjs` files.
   - Verify `git status` confirms `three_v8/` and `stories/019_100_hearts_infinite/` have **zero modifications**.
   - Run `node renderer/capture.mjs --episode ep01_the_fence --dry-run --mock-assets` and verify **`0 schema, 0 lint, 0 collision, 0 framing`** and **`gpu_memory_leak: false`**.
4. **Step 4 — Audit Pass 2 (Real PBR-Lit Multi-Angle Visual Proof Inspection):**
   - Run `node renderer/capture.mjs --episode ep01_the_fence --proof --watch --mock-assets` (or with real Blender `.glb`s once placed in `assets/`).
   - Inspect all 4 proof stills + `quick_sheet.png` verifying: zero white-streak NaN artifacts, `16x16` black-frame check passes, readable 9:16 vertical framing, proper DoF focus on speaker's `Head`, clean PBR lighting/shadows, and zero rigid T-pose or lens-pointing cuff ends.
5. **Step 5 — Stop & Report:**
   - Print a concise, brutally honest status report listing: (a) dry-run & QA pass metrics, (b) path to `quick_sheet.png`, and (c) exact list of any remaining Blender `.glb` assets needed in `studverse_v9/assets/` before full 60 fps render.
   - **STOP HERE.** Do NOT run `--render`, do NOT commit to Git, and do NOT publish until the user approves the proof stills.
