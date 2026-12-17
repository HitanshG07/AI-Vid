---
name: studverse-v12v2-cinema
description: Write, build, animate, render and QA original Roblox R6 3D story Shorts for @studversetales with StudVerse V12V2. Covers word-synced story.json, Kokoro VO, the 4-layer Blender 5.2.5 build, the three.js WebGL2 renderer, and the Stage 0/1/3 gates. Includes a hard stop at Gate 0.5 for owner approval. Use for any new StudVerse episode, shot planning, rig/face/prop work, renders or QA in V12V2.
---

# StudVerse V12V2 Cinema

**Read first:** `V12V2/AGENT_MASTER_PLAYBOOK.md` (procedure, vocabulary, commands). Non-negotiables are in `V12V2/PROJECT_RULES.md`. Look specs and the parameter that implements each are in `V12V2/CINEMA_BENCHMARK_TEARDOWN.md`.

## Pipeline (one episode = one folder `stories/<ID>_<slug>/`)
1. `story.json`: shots by **word index**, presets, moves, actors (mark/pose/face/gaze), events, props, audio.
2. `audio_master_v12.py all` → `vo.wav`, `words.json`, `master.wav` (−14 LUFS / ≤ −1 dBTP), `captions.ass`.
3. `qa/stage0_lint.py`.
4. Blender `engine/build_episode.py` → `build/scene.glb` (≤ 25 MB) + `manifest.json`.
5. `v12_renderer/render_v12.mjs --mode gate05` → `gate05.mp4` + START/MID/END frames.
6. `qa/stage1_geometry_qa.py`, then `qa/gate05_audit_sheet.py` → `audit.jpg`.
7. **HARD STOP at Gate 0.5.**
8. After the owner approves: `--mode full` → `qa/stage3_final_qa.py` → thumbnail → publish only on "approve".

## Rules that matter most
- Pure Starter Blocky R6, baked rigid (6 joints). Actors face +Y. **+Z swings the right hand inward.** Rest arms sit at 7°.
- Faces are semantic names from `assets/faces/emotion_map.json`, one cloned atlas texture per character.
- Hair comes from the allow-list only (`messy_brown`, `beanie_hat` and `curly_hair_a` are banned). Outfits are 585×559 templates, skin-baked.
- Visibility uses scale 0 (`set_gltf_visibility`). Rain never casts shadows. The sky is a dual-mode 2K EXR.
- Cuts fall only in word gaps. The duration must sit in a band: 20–30, 31–56, 56.1–80 or 100–165 s.
- **Episode targets (Ep022+, measured, `research/STORY_PATTERNS.md`)**: 106–136 s, ~36 shots (2.4–3.9 s each), ~205 WPM, 5–8 word sentences, T1/T2 beats ("In this world…" → "You see…" → mocked-weakness hero ~23 % → plant ≤35 % → reframe twist 50–60 % → 3 escalations → warm ritual ending). The engine showcase stays ~20–30 s for fast iteration.
- **Rule-sign shots**: keep the camera move inside the text-safe margin (sign wording >= 8 % from every frame edge at START, MID and END); pans on signs are small (`move_amount` <= 0.05) or aim at the sign centre (Ep021-showcase S1 END clipped "SHELTER").
- **Kit gates**: street kits are covered by the hard automated calibration gate (6/6). `warm_interior` is "use with visual review": owner Gate-0.5 sign-off on its audit sheet until a per-room probe grid exists (interior parity MAE 0.080 / SSIM 0.836).
- **Camera grammar**: ≤1 `static` shot per episode; `world` shots (no character) for establishing / signs; `pan_*`/`tilt_*`/`handheld` moves; `flash_white/black` 2–6 f only on world shifts; per-shot `grade` presets for flashbacks / other realms; per-act `fog`.
- **Look**: Blender-exact AgX via LUT, baked Cycles light probe, split-tone grade (cool shadows / warm practicals). Benchmark bands: L* 33–53, contrast 55–64, chroma 13–21, cool 17–41 %.
- **Sound**: −14 LUFS / ≤ −1 dBTP (owner rule); twist accents are 10–14 dB partial ducks, never silence; captions on screen 100 % (word holds until the next).
- Fix failures in the **owning layer** (L1 camera, L2 rigs/acting, L3 set/light, L4 VFX/props). **Never weaken a gate.**
- Never change Windows GPU, registry or driver settings. Blender fallback renders use 300-frame chunks.

## Gate-0.5 HARD STOP checklist
- [ ] Stage 0 and Stage 1 pass. `build_report.failures` is empty.
- [ ] In every audit cell the subject's face is unblocked, with the eye near the upper third and no wasted headroom.
- [ ] Faces and gazes match the spoken words. Partners' eyelines meet when they interact.
- [ ] No A-pose, no arm through a body, props in the fist.
- [ ] Rain falls with no giant near-lens streaks. All surfaces are textured. Doorways and windows are lit inside. No foreign signage.
- [ ] Warm practicals against a cool sky or rim. Captions are lower-middle and never on a face.
- [ ] Watched once muted (the story reads) and once with sound (the twist drop lands).
- [ ] **Owner reviewed `audit.jpg` + `gate05.mp4` and approved.** No full render before that.
