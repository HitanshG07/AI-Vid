# V10 BUILD_STATE

Branch `v10` (from `studversev9` @ 626a5eb, already pushed = archive). Plan: ~/.claude/plans/pasted-content-id-c653-you-are-hashed-hejlsberg.md

## Phase 0 — progress
| Item | Status |
|---|---|
| .gitignore tools/ venvs/ | DONE (0e5883d) |
| Blender 5.2.5 LTS | DONE `tools/blender-5.2.5/blender.exe`, sha256 verified |
| Python 3.12 | DONE `%LocalAppData%\Programs\Python\Python312` |
| venvs/audio_cpu | DONE (kokoro 0.9.4, faster-whisper, cv2, jsonschema...) |
| venvs/qwen3_tts | DONE (torch cu124, faster-qwen3-tts 0.5.4, transformers 5.15.1) |
| Rhubarb 1.14.0 | DONE `tools/rhubarb/rhubarb.exe` |
| sox | winget user install reported success; PATH TBD |
| espeak-ng | DONE (Program Files/eSpeak NG/espeak-ng.exe) |
| HAGS / TDR | SKIPPED by owner (never change; gaming laptop) |
| Delete three_v8/ stillpoint*/ studverse_v9/, new CLAUDE.md | DONE (4f9f5e3) |
| Port V7.4 engine -> engine/, audio/lipsync_dsp.py, pipeline/finish_video.py, upload_queue.py | DONE (4f9f5e3): 30fps, BLENDER_EEVEE, --gpu-backend opengl, 300f chunks, wake-lock, mtime gate skip removed; self-check `python -m engine.test_core` |
| PROJECT_RULES.md | DONE |
| config.yaml, schemas, finish_video 2-pass loudnorm/LRA7/MarginV, rig_helpers rebuild, qa_gate rebuild | TODO (Phase 2-4) |
| Old Blender/Python cleanup | DONE 2026-12-13: Blender 4.2 LTS uninstalled (winget), AppData 4.2 config removed (backup: tools/blender_4x_config_backup/, 77 MB), Python 3.14 uninstalled + PATH cleaned. KEPT Python 3.11 (global packages: streamlit, spacy, playwright, pdfplumber, google-api, torch -> outside dependents). LEFT (needs admin): `C:\Program Files\Blender Foundation\Blender 4.2` + `Blender 4.5` leftover data folders. 4.x addons found: Roblox Starter Rigs, RobloxRigVault, MCP. RBXMonkey / RBX Toolbox are NOT installed anywhere. |

## Phase 1
| Gate | Result |
|---|---|
| Smoke 1 (Qwen3-TTS 1.7B CustomVoice bf16 + Whisper small.en int8) | **PASS** 2026-12-13. WER l01 .042, l02 0, l03 0, l04 .062, l05 0 (<=0.12). VRAM before 2545 / after 2395 MB (worker fully released). Model load 39 s, peak alloc 4467 MB, 5 lines 66 s wall. Speakers: ryan (rant), aiden (side). Note: delivered 146-217 WPM, brief targets ~240. Whisper hears "Robux" as "roebucks" (counted as error). Files: audio/worker_qwen3.py, audio/smoke1.py, audio/wer.py, audio/smoke/s1/smoke1_result.json |
| Smoke 2 (Blender 5.2.5 OpenGL, 300 f, 32 spp, mblur 0.5/3) | **PASS** 2026-12-13 (GPU free; first run failed while PUBG was running). 0.785 s/f (<=1.3), device VRAM peak 1956 MB (<=5.8 GB). Rain under awning: 0 of 441,690 drop-frames (`engine/smoke2_checks.py`; fixed by Realize Instances before Raycast). Puddle shimmer: 0.000 levels with rain hidden (`engine/smoke2_shimmer.py`). Rain visible at 390 px (`tools/smoke2/phone_390.png`). Elbow: no gap at 120 deg (close-up). |
| WER slang map | DONE `audio/wer.py` SLANG (roebucks->robux, ...), owner-approved |

## NEXT
1. Phase 2 (5 hubs DONE `engine/build_hubs.py` -> assets/hubs/*.blend (0.1 MB each, marks MK_*, rooms w/ ceilings, Col_IndoorExclude); campus art pass + EEVEE raytracing + AgX Punchy fix (look must be assigned directly); VFX lib DONE `engine/vfx_v10.py` -> assets/vfx/lib_vfx_v10.blend, dual-cull self-test 0 leaks; bl52_compat.set_modifier_input (5.x mod.properties.inputs); R6 crowd DONE `engine/build_rig_r6.py` (1128 tris, 4 loops); anim_library DONE 28 clips + schema/acting_clips.json, self-test `blender -b assets/rigs/StudVerse_R15_Blocky_v1.blend --python engine/anim_library.py`, poses checked tools/clips_sheet.png (cross_arms + slam_table fixed); face atlases DONE `engine/build_face_atlases.py` (self-check sizes/alpha/UV clamp/RGB std); bl52_compat DONE; R15 rig DONE `engine/build_rig_r15.py` -> assets/rigs/StudVerse_R15_Blocky_v1.blend, self-test clamps/plugs/decal UV, still tools/rig_pair.png; self-test `blender -b --factory-startup --python engine/bl52_compat.py`): rigs, atlases, anim_library (28 clips), lib_vfx_v10.blend, 5 hubs, audio pipeline.

## Phase 3-4 (in progress)
| Item | Status |
|---|---|
| schema/story_author.schema.json | DONE (bans time_range_sec, lip_sync_character_id) |
| engine/story_compiler.py + pipeline/01_compile_story.py | DONE self-test (J-cut 3f, formats, deadzone 56.1-99.9 reject, >=30 deg yaw, lens map, real max-hold) |
| pipeline/stage0_story_lint.py | DONE self-test (schema, deadzone, hold, multi-voice, Jaccard<=0.42 vs 30) ; ep020 STAGE0_PASS |
| pipeline/stage3_pixel_audio_qa.py | DONE |
| **Synthetic fixtures** | **4/4 CAUGHT + GOOD_CONTROL PASS** (2026-12-13): INVISIBLE_FACE (blackhat 0/canny 0), BLANK_WALL (entropy 0.07, 12/12 empty), FROZEN_MOUTH (mouth r=-0.05<0.25), AUDIO_CLIPPING (TP -0.4>-1.0). Report pipeline/qa_fixtures/fixtures_report.json. Fixture generator fixed for realism only (10 s for valid LRA, detailed set/face, -0.2 dBTP master) - no threshold changed. |
| audio/00_audio.py, rhubarb_sync.py | DONE; ep020 run 1: s04 'Speedrun' failed WER 3x (Whisper writes 'speed run') -> script line changed to 'Speed run.' and rerun |
| engine/scene_builder.py | WRITTEN, untested |
| TODO | stage1_asset_preflight, qa_gate (stage2 + rois), finish_video V10 patches, thumbnail (Cycles), upload_queue receipt, episode_cli |

## Phase 3-5 progress (2026-12-13)
| Item | Status |
|---|---|
| ep020 audio | 21 lines, all WER 0.000, Rhubarb tier 1; s04 reworded 'Speed run'; shot 20 split (close-up max hold) |
| ep020 compile | 46.8 s sprint, 27 shots, 1404 frames |
| Stage 1 | PASS (+ negative test: REPEAT extension and LINEAR face key both caught) |
| Stage 2 | PASS after fixes: post-animation camera solver, NDC interval correction, gate excluded rain particles from BVH |
| Visual fixes from quick sheets | flat face decal (cylinder sank into box head), hair scale bug, warm key light / less sky fill, umbrella overhead pose, body-coverage rays, cross_arms lowered |
| Render | running `pipeline/render_episode.py` (~1.3 s/f steady) |
| Pending | thumbnail -> finish_video -> stage3 -> qa_receipt sign -> Checkpoint (c) |
| config.yaml | v10 block appended (automation/approval sections untouched) |
| schema/story_compiled.schema.json | DONE; ep020 compiled.json validates |
Resume: `venvs/audio_cpu/Scripts/python.exe pipeline/episode_cli.py stories/ep020_campus_chaos --from render`

## STOPPED - Stage 3 rejects ep020 (needs owner decision) 2026-12-13
Render: 1404 frames, 1.38-1.89 s/f per chunk (over the Smoke-2 1.3 s/f target), VRAM peak 1968 MB.
Audio PASSES: -14.7 LUFS, TP -1.0 dBTP, LRA 3.4, silence 0.0 s, WER 0.01, A/V 46.8/46.8 s.
Stage 3 run 1: 48 issues. Fixed (principled, fixtures re-proven 4/4 + control PASS): pixel metrics now at fixed 540x960
analysis res (were resolution-dependent). Real defects fixed in source (need re-render): near-camera rain cull (giant blurred
drop over shot-20 face), shot 24 whip close-up -> medium.
Remaining 29 on the old render:
 A) REAL: dark outdoor faces (shots 17,18,20,24 mean_Y 46-66) -> add face fill light. Mine to fix.
 B) CALIBRATION: clear cartoon close-ups fail face canny >=2.5% (1.8-2.4) and blank-wall canny >=1.5% (0.9-1.49).
 C) METRIC?: mouth/audio r 0.0-0.23 < 0.25 even where lip-sync is visibly working.
B and C need the owner: recalibrate (weakening a gate) or change art style (textured faces/shirts, busier BGs).
Resume after decision: rebuild scene -> stage2 -> render -> `episode_cli.py stories/ep020_campus_chaos --from thumb`.

## Run 2 -> owner-directed fix pass (2026-12-13, evening)
Run 2 (after recalibration): Stage 3 REJECT 13 (blank wall 5,6,16,18,20,24,25; invisible face 16,17,25,26; mouth r 18; thumbnail).
Render 2.78 s/f avg, "VRAM 3.0->5.4 GB climb".
Owner order: fix speed first (30-frame bench <= 1.2 s/f), fix the 9 shots + Stage 2 head-forward check, partial re-render.
Owner decisions (AskUserQuestion): FULL re-render (fixes are global: 55-99% px changed in all 27 shots); owner closes
Roblox for benchmark; outfit detail approved (+ f/8 close-ups).

Speed diagnosis (measured):
- Each chunk = fresh blender.exe OS process (Popen per chunk). VRAM returns to baseline after every chunk (1624->1620 MB).
  Old telemetry `peak` was never reset and nvidia-smi counts all apps -> "climb" was other apps (Roblox/PUBG), not a leak.
- No GeoNodes simulation zones; rain GN eval 3 ms/frame.
- Costs found: PNG zlib 15 (~0.3 s/f) -> compression 1; rain drops CAST SHADOWS (every shadow map re-rendered each frame,
  2.77 -> 1.30 s/f, 0.07-0.17% px) -> SV_Rain.visible_shadow False; sun shadow max res 1 mm -> 4 mm (>= 44 dB PSNR, -25% on
  wides); street point lamps cutoff 8 m (65 dB, 0 px); rain + planar probe keyframed off on tight indoor shots (0 px).
- Rejected (visible): shadow_resolution_scale 0.5 (softer shadow edges), motion_blur_steps 1 (0.3% px), RT 1/4.
- Bench (30 f incl. ~5 s Blender start, Roblox in background): indoor 1.157, outdoor 1.22, wide shot 15 1.887 s/f.
  Wides (~150 frames) stay above 1.2: remaining cost is sun shadow over a large area.

Shot fixes (source, no threshold changes):
- Stage 2: head-forward check (decal normal . dir-to-camera >= 0.5 at start/mid/end, FRAMED shots) - caught shot 26;
  face/mouth ROIs now projected from the face decal quad (mouth = drawn atlas extent) instead of armature guesses.
- Camera solver rejects positions failing the same facing test; actors never share a mark (shot 26 overlap).
- Close-up FRAME_H 0.75 -> 1.0, DOF f/2.8 -> f/8; face fill shadowless, energy ~ distance^2, aimed along face normal.
- Umbrella casts no shadow (dark band over Juno's face); rain near-camera cull 1.8 -> 3.0 m (streak across shot-18 face).
- Campus hub dressing: brick mortar texture, wainscot, posters, cork boards, clock, shelf+books, window frames, door frame
  + sign, wing windows, drainpipes, wall lamps, street houses S/W/E, fence, bus stop, notice board, bin, bike rack,
  leaf clusters, slatted benches; mark yard_bench moved in front of the bench.
- Characters: catalog-style outfit detail (collar, placket, pocket, hem, belt+buckle) - owner approved.
- double_take clip: look/back/snap/front finishes by frame 25 (was whipping through the spoken line to frame 48).
- story.json shot 18 close_up -> medium (shows the point_accuse gesture); 11 viseme cues confirmed.
- thumbnail.py picks the first expressive close-up whose EEVEE frame passes the Stage 3 thumbnail face check.
- render_episode.py: per-chunk VRAM before/peak/after, --shots partial re-render, --range benchmark.
Pre-render check: all 27 mid-frames pass Stage 3 wall/face metrics; Stage 1 + Stage 2 PASS.
Running: full render -> thumb -> finish -> stage3 -> receipt (`episode_cli.py stories/ep020_campus_chaos --from render`).

## Run 3 result (2026-12-13 ~19:55) - CHECKPOINT (c) REACHED, no upload
Full render 1404 f: 1.187 s/f avg (chunks 1.01-1.40), VRAM peak 2166 MB, back to baseline after every chunk
(qa/render_telemetry_full.json; qa/render_telemetry.json = last partial run).
Stage 3 run 3: 1 issue (shot 17 face canny 1.5%: laugh_bend pointed the face at the floor) -> laugh_bend head counter-tilt
-18 deg; full-quality diff vs rendered frames: only shot 17 changed (16/18 <0.15% px) -> `render_episode.py --shots 16,17,18`.
Stage 3 PASS, receipt signed + verified. Audio -14.7 LUFS / TP -1.0 / LRA 3.4, WER 0.01. Close-up mouth r 0.26-0.73;
shot 18 (now medium) r 0.585. Thumbnail: shot 13 (auto-pick passed the face check). Contact sheet qa/contact_sheet.jpg.
Known, not gated: shots 14/15 wide have street-lamp pole close to camera mid-frame; Max shirt reads darker indoors than
outdoors (lighting); scene rebuilds differ in 8-sample noise only (32-sample frames 73 dB identical).

## V10.1 recovery (owner brief 2026-12-13) - ep020 REJECTED (1/10 quality), DO NOT UPLOAD
Target: stop at Gate-0.5 look-dev preview (qa/gate05_*), no full render until owner approves.
- [x] Step 1 assets: assets/rigs/starter_rigs/ (7 Starter rigs), assets/hair/ (11 UGC .glb + manifest, from V7.4),
  assets/outfits/ (27 585x559 PNGs from V7.4 stories 017/018, named <story>_<file>), engine/make_layered_faces.py,
  pipeline/voice_subs.py (V7.4), assets/bgm/roblox-story-bg.mp3. Deleted build_rig_r15.py + R15 blend, V8/,
  threejs-r6-cinema skill, edge-tts req, Fish refs in audio_bridge. (outfit detail / cube hair / synth bgm go with Step 3/4 rewrites)
- [x] Step 2: bl52_compat.find_fcurve; 19 .fcurves sites ported (rig/camera/world/vfx helpers); vfx BLENDED;
  graphic_tee emblem + cross_arms qa_gate.allow removed; compositor FOG_GLOW 2.2/-0.35 + HueSat 1.18/1.02
  (bl52_compat.setup_compositor_nodes, lighting_helpers routes through it); edgewear: Bevel removed, AO multiply, rough +0.08 max.
  Note: world_helpers.py:509 still calls qa_gate.allow for extras (V7 API) - resolve with Step 5 qa_gate port.
- [~] Step 3 scene_builder rebuilt (stud space K=1/0.28 at load via matrix_basis; Starter Blocky leads, real outfits
  (sRGB->linear), pre-aligned UGC hair via manifest head_center, faces_layered pack + blinks + J-cut visemes, NLA
  idle/locomotion/acting/prop, walk XY + ground_pass, listen_nod, 5 extras, mood day_bright + 450 W ceiling grid +
  rig fill/rim, no motion blur, exposure 0, every camera moves). anim_library: R15->Starter reflection (x,y,z)->(-x,-y,z),
  arm wind-up on swing only, deep elbow lag 4. Hub: desk marks into aisles, lamp0 moved, door 1.5 m, bike wheels cylinders.
  engine/clip_check.py = Stage 2 self-collision sweep per clip.
  BLOCKER (owner decision): strict V7.4 SAT OBB flags 13/28 clips (any bent elbow: R6 one-piece arm OBB balloons into
  the torso; V7.4 used qa_gate.allow for this, which the brief removed). Joint-cap exclusion was refused as gate-weakening.
- [ ] Stage 2 rewritten (engine/qa_gate.py): Starter head_frame ROIs (face/mouth/eyeL/eyeR), LOS on all shots,
  camera-motion required, SAT OBB 5 frames/shot incl. furniture + prop-vs-head.
- [ ] Step 4 audio (kokoro worker, 5-bus mix, 96pt subs)
- [ ] Step 5 QA loopholes + gate05_preview.py

## V11 Hybrid upgrade - ep021 (owner brief 2026-12-15) - STOP at Gate 0.5 for owner visual sign-off, NO --mode full
- [x] Step 1: V11 pack installed from V11/studverse_v11_hybrid_upgrade_pack.zip (engine/anim_library_v11.py,
  engine/hero_props_v11.py, tools/fetch_v11_assets.py, tools/export_v11_glb.py, tools/render_gate05_animatic.py,
  v11_renderer/, upgraded studverse-r6-cinema skill x3). NOT installed: the pack's pipeline/stage3_pixel_audio_qa.py
  (relaxes Stage 3 checks = gate weakening). fetch_v11_assets.py user-agent changed from a spoofed Google crawler to
  "StudVerse-asset-fetch/1.0". `npm run setup` OK; 25/25 Poly Haven CC0 assets fetched.
- [~] Step 2: ep021 builder patched (build_world.py + animate_shots.py): V11 cat / bike (+PH lantern ember jar) /
  train car + station canopy (rail bed sunk 1.6 so deck top = z 0) / faceted prisms / organic bonfire; POSE_V11 kneel
  (drop 0.32 measured, lib 0.65 sinks 0.33), cup_chest, give_prop, wave_3q (upperarm -146), anticipation on verbs,
  r6_locomotion_cycle (shot 29 split: flat run-in + tread-locked climb), living idle on held stretches, shot 16
  snap_expression_beats (no narrator mouth flap), Cam29 build_spline_camera + check_camera_los, shot 28 cut 2904->2899
  (start of "every", builder-only override; story.json verbatim), camera cut keys LINEAR (Stage 1).
  Stage 1 remaining = 9 pre-existing V10 asset fails (torch/streak roughness > 0.45, Town5/Town12 hair < 300 verts).
  Stage 2 PASS (152 -> 0). Gate-driven values: kneel drop 0.32, wave upperarm -170 no twist, arms_up +-165, shot 36
  prisms held high (165) w/o torso twist, stair lift 1.5 (steps 0.83 rise / 1.15 deep; real fix = shallower stair),
  Cam29 17-sample spline + Stage 2 face-LOS rays in the pick (check_camera_los clear).
- [x] Step 3 export_v11_glb: v11_export/scene_v11.glb (101 MB, ~30 min bake) + v11_manifest.json (36 cuts, cut 28 = 2899,
  Mom shot-16 face track = 2 CONSTANT snaps).
- [~] Step 4 BLOCKED on the pack's Three.js renderer (not ep021): (1) three-csm 3.x vs three 0.170 GeometricContext shader
  error -> geometry invisible [FIXED: built-in CSM first]; (2) glTF candela (x683) lights [FIXED: /683 on point/spot];
  (3) manifest exposure EV used as linear [FIXED: 2^EV]; (4) STILL OPEN: frames blown to white + characters seen from
  behind in shot 25 (bloom/emissive/env/CSM key-light balance or facing) -> qa/gate05_animatic.mp4 + gate05_lookdev_quad.jpg
  are NOT sign-off quality. Note: render_v11 caption flag is --subs (the brief's --ass is silently ignored).
  Faithful substitute: qa/gate05_blender/ (8 Eevee frames from the gated blend) + qa/gate05_blender_lookdev_sheet.jpg.
  Blender fallback animatic (tools/render_gate05_animatic.py --backend blender) renders 2055 frames in ONE process ->
  needs 300-frame chunking first (VRAM rule). --mode full NOT run (owner sign-off required).

### V11 Route-1 pass (2026-12-15) - Three.js DIVERGES, recommend chunked Blender
- Blender fixes DONE: cat -0.25 on hood; Cam17 reframed (Kova left third, carriage centre-right, lens 22); Cam29 dz 3.4/2.2/4.6 (above parapet);
  Stage 1 cleanup (streak/torch roughness 0.45, Town5/12 linked hair made local + 1-level subdivide 244->910); rain streak 0.025 wide; puddle rough 0.04.
- Gates: Stage 1 PASS (0 fails), Stage 2 PASS. GLB re-exported as ONE scene clip (was 331 per-action clips).
- cinema_engine.js: GLB sun owns key (CSM/fallback off), point/spot /683*0.15 cap 18, emissive<=2.5, bloom 0.10/0.30/2.0,
  hdri_path + bg_strength*0.45, skip lantern_ring VFX when LanternRing in GLB.
- Result qa/dbg/compare.jpg (top Three.js, bottom Blender @ 0/1356/2712/3780): still blown out, no decal faces, broken hair shading,
  rain in act 1, Shot 25 still from behind. Per owner rule: stop Three.js, animatic NOT rendered. Awaiting owner OK for 300-frame chunked Blender animatic.
- 2026-12-15 Blender Gate-0.5 animatic (render_chunks.py animatic): PAUSED by owner at 929/2055 frames in qa/gate05_anim_frames. Resume = rerun same command; existing frames are skipped.

## 2026-12-15 Workspace cleanup (owner option A) -> clean StudVerse V11.1 glTF-Native Hybrid workspace
- Permanently deleted (~11.0 GB): V8/, V10/, V11/ep021_v11_audit_2026-12-15/, V11/studverse_v11_hybrid_upgrade_pack.zip,
  V10_CINEMA_UPGRADE_PROMPT.md, V10_DROPIN_INSTALL.md, assets/v8_cache/, stories/018_kindness_zero_gold/, stories/019_100_hearts_infinite/,
  stories/ep020_campus_chaos/, stories/ep021_never_let_the_ring_go_dark/ (incl. paused Blender animatic - abandoned), tools/blender_4x_config_backup/,
  tools/smoke2/, tools/fetch_cinema_assets.py, engine/smoke2_*.py, audio/smoke/, audio/smoke1.py, audits/, packages/, audio-sample/.
- All PROTECTED paths verified present. Remaining stories: stillpoint_ep01_pier9, _inbox. V11/ holds only studverse_v11_1_hybrid_pack.zip.
- Earlier V11 (ep021) notes above are historical. NEXT: extract studverse_v11_1_hybrid_pack.zip -> Prompt 2 (npm install, asset verify,
  tools/test_v11_1_calibration.py 5-second calibration gate) -> HARD STOP for owner sign-off before any new episode.

## 2026-12-15 V11.1 pack installed + 5-second calibration run
- tools/ clutter removed (clips/, 22 debug PNG/JPG). Pack extracted over repo (pre-V11.1 copies backed up in session scratchpad).
- npm install + playwright chromium OK; fetch_v11_assets --verify: 25/25 OK.
- Fix: tools/export_v11_glb.py dropped `export_merge_animation: True` (enum in Blender 5.2 -> TypeError). Export now OK (1 merged clip).
- calib_out/: bl_*.jpg, v11_export/calib_v11.glb, qa/gate05_frame_*.jpg, qa/gate05_animatic.mp4 (360x640 15 fps 5.0 s, 0.7 s render), calib_compare.jpg.
- Result: exposure/rain/hair OK; character seen from BEHIND in both Blender and Three.js (no face decal visible) -> facing + FaceDecal FAIL. HARD STOP for owner.
- Calibration re-run (owner fixes): root causes fixed in tools/test_v11_1_calibration.py (bone-parented R6 parts pinned via matrix_world ->
  body assembled + head frame world-aligned so FaceDecal faces -Y; hair cap cleared off the face; camera pulled back lens 35) and
  cinema_engine.js (HDRI backdrop applied at init + per track, backgroundBlurriness 0.05, sky dome hidden). tools/clips_sheet.png deleted.
  calib_compare.jpg: all 5 checks PASS (4 face snaps match at 0/38/75/112). 5 s animatic 2.5 s. HARD STOP for owner sign-off.

## 2026-12-15 V11.1 real-rig calibration + docs sync
- tools/test_v11_1_calibration.py now uses a REAL Starter Blocky rig (facing -Y), outfit 018_extra04 jacket_open, UGC messy_brown.glb hair
  (local copy + fix_ugc_hair_normals: 1342 verts), real atlas assets/r6_decal_faces_v1 (6 cols x 8 rows): neutral_idle / happy_wide_smile /
  shocked_round_o / angry_open_mid at f0/38/75/112 (decal built on a world-aligned head proxy, re-parented to the bone-rotated head).
  Rain: alpha 0.25, thinner streaks, no shadows (Blender visible_shadow False; Three.js castShadow off for names matching /rain/).
- calib_compare.jpg: faces, hair, rain, facing, exposure match. OPEN: in Three.js hands + shoe soles render black and clothes look glossier
  (Blender mixes skin under transparent outfit-template pixels; that mix does not survive glTF export).
- Root docs (CLAUDE, AGENTS, CORE, GEMINI, PROJECT_RULES, START_HERE, README) rewritten for V11.1 with SKILL.md as single source of truth;
  Three.js/Playwright removed from PROJECT_RULES hard bans (owner-directed V11.1). reference/V11_1_CALIBRATION_BENCHMARK.jpg added.
- HARD STOP: owner sign-off on real-rig calib_compare.jpg before the new Ep021.
- 2026-12-15 outfit parity fix (owner option 2): engine/gltf_r6_rig_v11.py + bake_outfit_with_skin() (Pillow alpha_composite, numpy fallback - Pillow
  not installed in Blender/system Python) + apply_gltf_outfit() (opaque skin-baked template on ONE Principled BSDF, Roughness 0.55,
  Specular IOR Level 0.25, no Mix nodes, single RobloxTemplate UV layer, plain skin head). attach_gltf_face_decal(): defaults cols=6 rows=8,
  front-aware world-aligned quad (Starter rotated heads handled inside). tools/export_v11_glb.py: export_apply=True (Starter parts carry
  Subdivision + WeightedNormal; without it Three.js got the raw cage -> streaky shading, lumpy cuffs). cinema_engine.js: CSM normalBias 0.04.
- calib_compare.jpg: all 6 checks PASS; reference/V11_1_CALIBRATION_BENCHMARK.jpg updated. HARD STOP for owner sign-off before new Ep021.
- 2026-12-15 polish: cinema_engine.js keeps raw 2K EXR (sharp background, blurriness 0) + PMREM (environment) per HDRI.
  Calibration hero -> short_wavy_brown.glb hair (3169 verts) + 018_Eli navy hoodie / olive pants. Benchmark updated. Awaiting owner hero lock.
- 2026-12-16 OWNER SIGN-OFF: V11.1 calibration LOCKED (6/6 parity, benchmark reference/V11_1_CALIBRATION_BENCHMARK.jpg, 3.4 s 5-s animatic).
  Cast looks NOT locked yet (finalize with the new Ep021 story). HOLD: waiting for the new Ep021 production pack.

## 2026-12-16 New Ep021 "The Yellow Umbrella" pack received
- Extracted to stories/ep021_the_yellow_umbrella/ (story.json 12 shots / 2257 f / 75.24 s, words.json, VO, BGM, master mix, ASS, 8 lookdev refs, build prompt).
- Blocked on owner decisions before build (duration band, HDRIs, missing outfits, face-name mapping, originality). See session report.
- 2026-12-16 Ep021 decisions (owner): feature band 56.1-80 s added (engine/story_compiler.py FORMATS/DEADZONE 80.1-99.9, schemas, PROJECT_RULES);
  HDRIs = existing assets/hdri/storm_overcast.exr (overcast_soil_puresky) + morning_sunrise.exr (spruit_sunrise); 7 new painted templates
  assets/outfits/021_* (Victor suit, Clara raincoat + blazer, Leo navy pants) via stories/.../blender/paint_outfits.py; ledger row (owner-supplied, no web check).
- Built stories/ep021_the_yellow_umbrella/blender/build_ep021_v11.py -> renders/ep021.blend, v11_export/ep021_v11.glb (21 MB) + v11_manifest.json
  (12 cuts, 4 face tracks, 2 world acts). Renderer fix: per-material face texture clone (shared atlas made characters overwrite each other).
- Gate 0.5: qa/gate05_animatic.mp4 (360x640 15 fps 75.24 s, mix + ASS, 45.6 s render), qa/gate05_contact_sheet.jpg, qa/blender_sheet.jpg,
  qa/gate05_compare_threejs_vs_blender.jpg, qa/gate05_lookdev_quad.jpg. HARD STOP: owner sign-off before --mode full.
- Gates NOT runnable as-is for V11.1 stories: Stage 0 (V10 author schema + jsonschema missing in system Python), Stage 1 (needs V10 'head_lo'
  lead tag + head-material face keys; V11.1 faces are decals). Need owner-approved V11.1 adaptations (not loosened).
