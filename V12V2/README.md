# StudVerse V12V2

V12V2 is a 4-layer cinematic engine for original Roblox R6 story Shorts on @studversetales, in vertical 1080×1920 at 30 fps. It is built fresh, separately from the earlier `V12/` pack.

**Pipeline:** Blender 5.2.5 headless build → one `scene.glb` (≤ 25 MB) + `manifest.json` → three.js WebGL2 in Playwright Chromium (RTX 4060 through ANGLE) → FFmpeg (−14 LUFS master, one-word Montserrat captions).

## Layout
```
V12V2/
  AGENT_MASTER_PLAYBOOK.md   step-by-step procedure for any AI agent (start here)
  SKILL.md                   condensed skill + Gate-0.5 HARD STOP checklist
  PROJECT_RULES.md           non-negotiables
  CINEMA_BENCHMARK_TEARDOWN.md  look specs -> the parameter that implements each
  engine/
    schema_v12.py            word-indexed timeline, bands, mid-word-cut check (pure Python)
    camera_presets.py        35/50/85 mm presets, moves, drift, shake, occlusion ray grid (pure)
    anim_library_v12.py      poses, rest arms, idle, anticipation/overshoot, walk, eyelines (pure)
    faces.py                 semantic emotion -> atlas cell (pure)
    gltf_r6_rig_v12.py       rigid R6 bake, outfits, FaceDecal, UGC hair, scale-0 visibility
    set_dressing_kit.py      PBR materials + street kit (facades, shopfronts, skyline)
    hero_props_v12.py        procedural props (umbrellas, shelter, lamp, bench, ...)
    vfx_presets.py           rain layers, puddles, light cones
    audio_master_v12.py      TTS, word alignment, mix/master, captions
    export_v12_glb.py        GLB + manifest export (UV reset, 25 MB guard)
    build_episode.py         orchestrator (runs inside Blender)
    blender_compat.py        every Blender-version-specific call
    layers/                  layer_timing_camera (L1) | layer_rig_anim (L2) | layer_set_lighting (L3) | layer_vfx_props (L4)
  v12_renderer/              render_v12.mjs (driver) + viewer.html / viewer.js (three.js 0.170)
  qa/                        stage0_lint, stage1_geometry_qa, gate05_audit_sheet, stage3_final_qa, failure_router, lexicon.json
  calibration/               run_calibration.py (Cycles vs WebGL: AgX, MAE/SSIM, rain, occlusion)
  assets/                    faces/emotion_map.json, generated textures, pre-blurred HDRIs
  templates/episode_starter/ copy-ready 3-shot episode + build scripts
  showcase/bus_stop_street/  "One Umbrella" showcase episode
  tests/                     pytest unit tests (arm polarity, UV maths, cuts, occlusion maths, bands)
  verify_all.py              one-command self-check
```
Large source assets (Starter rig, hair, HDRIs, outfits, PBR sets, SFX, fonts) are read from the repo's `assets/` and are not copied.

## Quick start (Windows 11, from the repo root)
```
cd V12V2/v12_renderer && npm run setup && cd ../..     # once: three, playwright, n8ao
python V12V2/verify_all.py                              # full self-check: tests, build, gates, calibration, render
```
To make a new episode, follow `AGENT_MASTER_PLAYBOOK.md`, or copy `templates/episode_starter/` to `stories/<ID>_<slug>/` and run its `build.ps1`.

## Status
See `VERIFICATION.md` for what was actually run, the measured results, and what remains unverified.
