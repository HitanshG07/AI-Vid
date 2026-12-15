---
trigger: always_on
description: StudVerse V11 Hybrid R6 Cinema directing, animation, zero-placeholder hero prop, Gate-0.5 motion animatic, and Three.js RTX 4060 rendering rules for @studversetales.
---

# StudVerse R6 Cinema — V11 Hybrid Workspace Rule (Antigravity + Claude Code)

Whenever building, upgrading, animating, lighting, exporting, or rendering any `@studversetales` Roblox R6 3D Short (including Ep021 and all future episodes), follow `.agent/skills/studverse-r6-cinema/SKILL.md` and `.agent/skills/studverse-r6-cinema/references/v11-hybrid-pipeline.md` strictly:

1. **Strict Episode Context Lock:** Use ONLY the active supplied episode folder (`story.json`, `words.json`, audio stems, captions) plus the `studverse-r6-cinema` skill. Zero legacy V6/V7/V8 or cross-episode bleed.
2. **Pure R6 + 48-Face Decals Only:** Use beveled cylindrical-head Pure-R6 rigs (`1 BU = 1 stud, +Y forward`, `Roughness=0.34`, `Coat Weight=0.20`, `585x559` UV outfits, UGC hair). Never use R15 rigs or cube heads.
3. **Zero-Primitive Hero Props:** Run `python tools/fetch_v11_assets.py` (25 CC0 Poly Haven assets) and build all story hero props via `engine/hero_props_v11.py` (`build_stylized_cat`, `build_delivery_bicycle`, `build_vintage_train_car`, `build_station_canopy`, `build_faceted_prism`, `build_organic_bonfire`). Never ship neon spheres, stick bikes, floating brick trains, flat triangle prisms, or shuttlecock bonfires.
4. **V11 Acting & Cameras (`engine/anim_library_v11.py`):** Use `POSE_V11` (bent-knee kneel `KNEEL_DROP=0.65`, chest-height `cup_chest`, face-clear `wave_3q`), `r6_locomotion_cycle()` (double-frequency bounce + torso twist + stair treads), `r6_cycle_bike()` (bent-knee pedaling + distance-driven wheel/crank rotation), `add_living_idle()`, `pose_with_anticipation()`, and `build_spline_camera()` (`f0 - 1` pre-roll + `check_camera_los()`).
5. **Zero Narrator Lip-Sync Rule:** Use `snap_expression_beats()` (`CONSTANT` 48-face UV snaps) on narrator and narrator-quoted lines. Reserve stepped visemes strictly for direct in-scene dialogue.
6. **Reusable Hub `.blend` Rule:** Save recurring worlds under `assets/hubs/<hub_name>.blend` and link/append them across episodes.
7. **Mandatory Gate-0.5 30-Second Motion Animatic (HARD STOP):** Export `scene_v11.glb` + `v11_manifest.json` (`tools/export_v11_glb.py`) and render `qa/gate05_animatic.mp4` + `qa/gate05_lookdev_quad.jpg` (`v11_renderer/render_v11.mjs --mode animatic` & `--mode gate05`, or `tools/render_gate05_animatic.py`). **STOP and wait for user visual sign-off before running `--mode full`.**
8. **Layer 2 Three.js Render (~5 min RTX 4060):** After Gate-0.5 approval, run `node v11_renderer/render_v11.mjs --mode full` (with native Blender 5.2 `animation=True` 300-frame chunking as fallback) and validate with `pipeline/stage3_pixel_audio_qa.py`.
