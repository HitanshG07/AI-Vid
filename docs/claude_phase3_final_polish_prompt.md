# PHASE 3 FINAL POLISH & AUDIO-READY PROMPT FOR CLAUDE (ANTIGRAVITY EXTENSION) — `studverse_v9/`

Phase 2 proved the `studverse_v9/` engine (`0/0/0/0`, `gpu_memory_leak: false`, `N8AOPass`, Poly Haven HDRI, VFX, kinetic captions). Now execute **Stages 1, 2, and 3 together** so Episode 1 hits real `@dorlphin1`-tier visual polish, smooth skinned motion, active word-accurate lip-sync, and full audio/SFX—ready for final proof approval and 60 fps render.

---

## 1. STRICT ISOLATION & RAW-ASSET-ONLY EXCEPTION
- **ZERO LEGACY CODE REUSE:** Never read, import, or copy a single line of JS/Python code, shaders, or configs from `three_v8/`, `stillpoint_v9/`, `V8/`, `stories/`, `CLAUDE.md`, or `CORE.md`. Do NOT modify any file outside `studverse_v9/`.
- **RAW ASSET PARTS ONLY (Explicitly Approved by Owner):** You ARE allowed to scan the local workspace (`three_v8/assets_glb/`, `stillpoint_v9/assets_glb/`, `assets/sfx/`, and local `assets/v8_cache/` if present on disk) **strictly to copy raw `.glb` hair/clothing/prop meshes and `.wav`/`.mp3` SFX/BGM files** into `studverse_v9/assets/`. At runtime, `studverse_v9/` MUST only load from its own `studverse_v9/assets/` folder—zero cross-folder runtime references.
- **Keep All Existing Gates:** Exact `1440×2560` canvas buffer (CSS-scaled to `450×800` in `--watch`), single ACES in `OutputPass`, NO `BrightnessContrastEffect`, `16×16` black/NaN frame check, `gpu_memory_leak: false`, NO Google Colab, NO auto-commit/push/publish, and **STOP at `--proof --watch` (`quick_sheet.png`)** before `--render --approved`.

---

## 2. STAGE 1 — REAL WORKSPACE ASSET IMPORT & ENVIRONMENT UPGRADE

1. **Inventory & Copy Raw Assets Into `studverse_v9/assets/`:**
   - **Sculpted Hair `.glb`s** (from `three_v8/assets_glb/hair/` or `stillpoint_v9/assets_glb/hair/` -> `studverse_v9/assets/raw_parts/hair/`):
     - `messy_brown.glb` → **Niko (age 11)**
     - `ponytail_black.glb` → **Sora (age 20)**
     - `short_wavy_brown.glb` (recolored salt-and-pepper in Blender) → **Captain Hale (age 40s)**
   - **Layered Outerwear `.glb`s** (from `stillpoint_v9/assets_glb/` or `three_v8/assets_glb/stillpoint/` -> `studverse_v9/assets/raw_parts/clothes/`):
     - Copy `kova_jacket.glb`, `maren_jacket.glb`, and `rory_hoodie.glb` and **re-texture them in Blender** with fresh Studverse PBR fabric materials (Niko: worn rust-orange work jacket; Sora: deep-teal shop apron/knit; Hale: charcoal-navy border-guard field coat)—completely replacing the flat glued-on rectangles from Phase 2.
   - **Workspace Prop & Cache Scan:** Scan `assets/v8_cache/` (if present locally) and `stillpoint_v9/assets_glb/` for clean streetlamps (`harbor_streetlamp.glb`), crates (`cargo_crate_400lb.glb`), shop shelving, trees, or props; copy only clean usable `.glb`s into `studverse_v9/assets/raw_parts/props/`.
   - **Real Poly Haven CC0 Cliff Rocks:** Extend `scripts/fetch_polyhaven_hdri.mjs` (or add `scripts/fetch_polyhaven_rocks.mjs`) to pull 1–2 real CC0 rock/cliff `.glb`s from `api.polyhaven.com` into `studverse_v9/assets/raw_parts/rocks/` to replace the noisy procedural red canyon wall in `parcel_canyon.glb`.
   - **Real SFX & BGM Stems:** Copy matching `.wav`/`.mp3` files from repo `assets/sfx/` into `studverse_v9/assets/sfx/` (`bell.wav`, `glass_clink.wav`, `footsteps_wood.wav`, `stone_thud.wav`, `thud.wav`, `whoosh.wav`, `whoosh_hit.wav`, `rope_creak.wav`, `music_soft.wav`, `music_swell.wav`, `roblox-story-bg.mp3`, `heartbeat.wav`, `bass_hit.wav`, `chime_soft.wav`) and map every Shot 1–8 `sfx[]` entry in `story.json` to real existing files in `studverse_v9/assets/sfx/`.

---

## 3. STAGE 2 — SMOOTH SKINNED RIGS, `@dorlphin1`-SCALE FACES, LIP-SYNC & FRAMING FIXES

1. **Upgrade `studverse_v9/blender/build_starter_kit.py` (No Rigid 1-Bone-Per-Part Blocks):**
   - Build continuous, **smoothly weight-painted skinned R15 arms & legs** (subdivided elbow/knee loops with smooth bone weights across `Arm`/`ForeArm` and `UpLeg`/`Leg`) so joints bend naturally instead of cracking like rigid blocks.
   - Attach and weight-transfer the **real sculpted hair `.glb`s** (`messy_brown`, `ponytail_black`, `short_wavy_brown`) and **real re-textured 3D layered jackets** cleanly onto `niko_11.glb`, `sora.glb`, and `hale.glb`.
   - Fix the **chain-link fence** in `hub_anchor4_ep01.glb`: replace the broken floating-diamond texture with a crisp, continuous **criss-crossed wire-mesh alpha texture** (or thin beveled wire struts) with proper metallic roughness.
   - Replace the procedural red clay wall in `parcel_canyon.glb` with layered **Poly Haven CC0 rock cliff meshes** tinted warm red-sandstone with real PBR normal/roughness maps.
   - Add `studverse_v9/blender/retarget_mixamo.py` so any free Mixamo `.fbx` dropped into `studverse_v9/assets/mixamo_raw/` auto-retargets onto `rig_studverse_master` and bakes straight into `animations_bank.glb` (while upgrading the 8 starter NLA clips to smooth curved interpolation right now).

2. **Upgrade `engine/face_compositor.js` (`@dorlphin1` Proportions + Verified Lip-Sync):**
   - Scale the eyes **~1.6× larger** and position them **lower on `FaceArc`** so the real sculpted 3D hair bangs (`messy_brown.glb`, `ponytail_black.glb`) naturally frame the eyebrows and upper lash line (matching `ref-2.mp4` proportions).
   - Thicken the dark upper lash line with a crisp outer flick, soften the lower lid, keep bright white sclera + dual glossy catchlights + soft radial peach cheek blush + tear layer.
   - **Lip-Sync Verification:** Ensure `face_compositor.js` drives frame-accurate mouth visemes (`closed`, `a`, `e`, `o`, `s`, `smile`, `sad`, `determined`, `wide`) directly from `episodes/ep01_the_fence/audio/words.json`. Add a dry-run/proof assertion verifying that on-screen speaking actors actually change visemes during dialogue timestamps (zero frozen mouths).

3. **Fix Visual Defects Found in Phase 2 Audit:**
   - **Fix Shot 3 (`CAM_STORE_COUNTER_2SHOT`):** Reframe camera and actor marks so **Sora, Niko, AND the chipped blue mug on the wooden counter** are all clearly visible in frame (fixing the Phase 2 regression where Sora and the mug disappeared).
   - **Fix Shot 8 Brightness:** Add a warm low-angle rim/ground bounce light near Niko's sneakers and the dropped pebble so Shot 8 mean brightness lifts from `0.13` to **`0.25–0.32`**—moody twilight yet cleanly readable.
   - **Fix Sky Cloud Banding:** Enable linear floating-point / dithering (`dithering: true` on sky material + `HalfFloatType` composer target) on `belfast_sunset_puresky` so sky gradients are silky-smooth with zero banding.

---

## 4. STAGE 3 — FULL LOCAL AUDIO, `words.json` LIP-SYNC & SFX MIXING (ZERO COLAB)

1. **Create `studverse_v9/scripts/build_ep01_audio.py` (100% Local, Zero Colab):**
   - Generate clean, natural-paced (1.00x) multi-speaker dialogue tracks for Niko, Sora, and Captain Hale (using local `edge-tts` with distinct voices per speaker + exact word-boundary timestamps, or local Windows TTS fallback if offline) and stitch them to exact `story.json` shot start/end windows into:
     - `episodes/ep01_the_fence/audio/voice.mp3`
     - `episodes/ep01_the_fence/audio/words.json` (exact `{word, start, end, speaker}` timestamps for lip-sync + kinetic captions)
     - `episodes/ep01_the_fence/audio/speakers.json`
     - `episodes/ep01_the_fence/audio/bgm_royalty_free.mp3` (copied from `studverse_v9/assets/sfx/roblox-story-bg.mp3` or `music_soft.wav`)
   - Lock and record MD5 checksums of all 4 audio files in `episodes/ep01_the_fence/audio/checksums.json` so visual passes verify zero audio drift.
2. **Verify `engine/sfx_mixer.js`:**
   - Confirm every `sfx[]` file referenced in `story.json` resolves cleanly inside `studverse_v9/assets/sfx/` with **zero missing-audio warnings**.
   - Test-build the combined audio mix (`episodes/ep01_the_fence/output/audio_mix_preview.wav`) so you can confirm voice normalization (`-14 LUFS`), BGM auto-ducking, and SFX timing before the full video render.

---

## 5. MANDATORY 2-PASS AUDIT & STOP GATE

1. **Audit Pass 1 (Structural, Isolation, Audio & Lip-Sync Check):**
   - `node --check` on all JS/MJS files; zero legacy code imports (`three_v8`, `stillpoint_v9`, `v8_cache`, `BrightnessContrastEffect` = 0 hits in `studverse_v9/engine/` & `renderer/`).
   - `git status` confirms ONLY `studverse_v9/` has changes.
   - `node renderer/capture.mjs --episode ep01_the_fence --dry-run` (REAL `.glb`s, NO `--mock-assets`) passes **`0 schema, 0 lint, 0 collision, 0 framing`**, **`gpu_memory_leak: false`**, **0 missing audio/SFX warnings**, and **lip-sync viseme active check PASS**.
2. **Audit Pass 2 (Visual Proof Inspection):**
   - Run `node renderer/capture.mjs --episode ep01_the_fence --proof --watch` (REAL `.glb`s + REAL `words.json` lip-sync + REAL captions).
   - Inspect all 4 proof stills + `quick_sheet.png` yourself and verify:
     - Real sculpted hair (`messy_brown`, `ponytail_black`, `short_wavy_brown`) + real re-textured 3D jackets (zero Play-Doh spikes or glued rectangles).
     - Larger `@dorlphin1`-scale eyes framed naturally beneath 3D bangs, with active lip-sync mouth shape visible on dialogue shots.
     - Shot 3 shows Sora, Niko, AND the chipped blue mug cleanly.
     - Shot 5 shows Niko's 3/4 `wide` face, real wire-mesh fence, and real Poly Haven rock canyon.
     - Shot 8 is cleanly readable (`mean brightness 0.25–0.32`) with pebble debris + warm rim light, and zero sky banding.
3. **STOP & REPORT:**
   - Package `studverse_v9/episodes/ep01_the_fence/studverse_v9_ep01_audit_v3.zip` (source, `.glb`s, HDRI, `quick_sheet.png`, proof stills, `audio_mix_preview.wav`, `words.json`; no `node_modules`).
   - Print the QA metrics, lip-sync & audio verification summary, and `quick_sheet.png` path.
   - **STOP HERE.** Do NOT run `--render --approved`, do NOT commit, and do NOT publish until the user approves `quick_sheet.png`.
