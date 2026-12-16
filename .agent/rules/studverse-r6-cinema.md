---
trigger: always_on
description: StudVerse V11.1 glTF-Native Hybrid R6 Cinema story mandate (5-Year-Old Clarity / 20-to-40 Emotional Depth), 4 glTF-native parity rules, 5-Second Calibration Gate, zero-placeholder hero props, Gate-0.5 motion animatic, and Three.js RTX 4060 rendering rules for @studversetales.
---

# StudVerse R6 Cinema — V11.1 glTF-Native Hybrid Workspace Rule (Antigravity + Claude Code)

Whenever scripting, building, upgrading, animating, lighting, exporting, or rendering any `@studversetales` Roblox R6 3D Short, follow `.agent/skills/studverse-r6-cinema/SKILL.md` and `.agent/skills/studverse-r6-cinema/references/v11-hybrid-pipeline.md` strictly:

1. **Strict Episode Context Lock:** Use ONLY the active supplied episode folder (`story.json`, `words.json`, audio stems, captions) plus the `studverse-r6-cinema` skill. Zero legacy V6/V7/V8/V10 or cross-episode bleed.
2. **CRITICAL Story Mandate — "5-Year-Old Clarity, 20-to-40 Emotional Depth":**
   - **Zero-Confusion 5-Year-Old Test:** Any 5-year-old must understand the core situation, who wants what, and what happens in every shot within 3 seconds — concrete everyday stakes (a broken watch, a stolen lunch, a lost dog, a bully vs. a quiet kid, a rainstorm bus seat, a promise to a parent). **BANNED:** abstract, convoluted, or cryptic metaphors (like "sky lantern rings", "magical crystal prisms reflecting in puddles", or multi-layer fantasy lore requiring explanation).
   - **20-to-40 Adult Hook (Pixar Double-Layer):** Underneath the simple visual story, embed genuine human dignity, sacrifice, irony, or earned karma/reversal so adults aged 20–40 feel a real emotional punch and rewatch/share.
   - **Visual-First Storytelling:** Every beat must read cleanly with the sound muted — clear silhouettes, unmistakable props, readable 2D R6 expressions, and 1-sentence-per-beat visual cause-and-effect.
3. **The 4 Mandatory V11.1 glTF-Native Rules (1:1 Blender-to-Three.js Parity):**
   - **FaceDecal Plane (`engine/gltf_r6_rig_v11.py` -> `attach_gltf_face_decal()`):** Dedicated `FaceDecal` mesh plane with a single `Principled BSDF` + `8x6` 48-face atlas (NEVER Blender `Mix Shader` trees for faces).
   - **Scale-0 Visibility (`set_gltf_visibility()`):** `CONSTANT` scale `(0,0,0)` / `(1,1,1)` keyframes for rain, fog, and prop swaps (NEVER rely on `hide_render` alone).
   - **Three.js-Owned Calibrated Lighting:** Keep `export_lights=False` default in `tools/export_v11_glb.py`, use built-in `three/addons/csm/CSM.js` (no `three-csm`), clamp `emissiveIntensity <= 2.2`, lock subtle `UnrealBloomPass 0.08/0.25/1.9`, and store repo-relative `hdri_path`.
   - **Hair Normals + Single Clip + Baked Constraints:** Run `fix_ugc_hair_normals()` (local copy + consistent outward normals + `>= 300` verts), export a single merged scene animation clip, and bake all world-space `TRACK_TO`/`FOLLOW_PATH` constraints before GLB export.
4. **Pure R6 + Zero-Primitive Hero Props:** Use beveled cylindrical-head Pure-R6 rigs (`1 BU = 1 stud, +Y forward`, `Roughness=0.34`, `Coat Weight=0.20`, `585x559` UV outfits, outward-normal UGC hair). Never use R15 rigs or cube heads. Run `python tools/fetch_v11_assets.py` (25 CC0 Poly Haven assets) and build story hero props via `engine/hero_props_v11.py`.
5. **V11 Acting, Cameras & Zero Narrator Lip-Sync (`engine/anim_library_v11.py`):** Use `POSE_V11` (bent-knee kneel `KNEEL_DROP=0.65`, chest-height `cup_chest`, face-clear `wave_3q`), `r6_locomotion_cycle()`, `r6_cycle_bike()`, `add_living_idle()`, `pose_with_anticipation()`, `build_spline_camera()` (`f0 - 1` pre-roll + `check_camera_los()`), and `snap_expression_beats()` (`CONSTANT` UV snaps; zero mouth-flap on narrator/quoted lines).
6. **Reusable Hub `.blend` Rule:** Save recurring worlds under `assets/hubs/<hub_name>.blend` and link/append them across episodes.
7. **Mandatory 5-Second Calibration Gate (Before Any Full New Episode):** Run `python tools/test_v11_1_calibration.py` -> inspect `calib_compare.jpg` (Three.js top row vs. Blender bottom row) + 5-second MP4 and confirm 1:1 parity before starting a new episode.
8. **Mandatory Gate-0.5 30-Second Motion Animatic (HARD STOP) & Layer 2 Render:** Export `scene_v11.glb` + `v11_manifest.json` (`tools/export_v11_glb.py`), render `qa/gate05_animatic.mp4` + `qa/gate05_lookdev_quad.jpg` (`v11_renderer/render_v11.mjs --mode animatic` & `--mode gate05`, or `tools/render_gate05_animatic.py`), **STOP for user visual sign-off**, then run `node v11_renderer/render_v11.mjs --mode full` (~5 min RTX 4060; Blender 5.2 `animation=True` 300-frame chunking fallback) and validate with `pipeline/stage3_pixel_audio_qa.py`.
