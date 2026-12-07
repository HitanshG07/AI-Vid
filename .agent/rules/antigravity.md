# Antigravity: V7.4 Pass-1 gates

Engine rules: `blender_v7/PROJECT_RULES.md`. Story rules (the only file): `blender_v7/prompts/v74_story_rules.md`.
Write `story.yaml` + `scripts/01_world.py`, `02_cast.py`, `03_animate.py`; run everything else with
`python -m blender_v7.engine.episode_cli stories/<ID>_<slug> preview | final [--resume] | package` (`publish` only on owner approval).

Episodes 012-017 showed Antigravity fixing problems well when told, but missing these 7 on Pass 1.
Check each one with numbers before showing any render:
1. **Audio:** a multi-voice `00_audio.py` normalized to **-16 LUFS** (measure it); never fall back to single-voice `run_voice()`.
2. **Framing:** close-ups keep `dist_scale >= 1.18` (engine default, never smaller); wides are thigh-up or waist-up;
   no cropped forehead and never more than 40% empty floor on the contact sheet.
3. **Camera shake:** none on close-ups; `camera_helpers.shake_mad(cam, f0, f1) <= 1.5`. Use `add_dolly`, `add_orbit`
   or a 6-frame `add_impact_bump`.
4. **Poses and props:** no inverted-V A-pose (`REST_ARMS`); no character frozen for 2+ s; props are parented with
   `attach_prop`, never vanishing or teleporting.
5. **Lighting:** no giant `size=10-14` washed-out bounce lights; use the `setup_scene()` defaults (EEVEE Next, AgX - Punchy,
   compositor bloom; `--engine CYCLES` is opt-in) and `sunny_vibrant` / `magical_night`; indoors use `add_ceiling_lights`.
6. **Outfits:** no recycled hoodie or `+` cross shirt across the cast or crowd (`spawn_background_crowd` enforces this).
7. **Tears and VFX:** no 3D tear blobs (`Prop_Tear`); use 2D `decal_schedule` + `apply_dialogue_lipsync(..., mood="sad")`.
   VFX are exempt from `qa_gate`, so check that no status window or beam covers a face.

## Story location (owner rule, enforced)
**ALL stories ever made (both Blender V7 and Three.js V8) MUST live in the repo-root `stories/` folder (e.g. `stories/019_100_hearts_infinite/`). Never create stories inside `three_v8/stories/`. Everything related to a story (zips, renders, outputs, thumbnails, audio, scratch files) must be stored in that story's own folder `stories/<ID>_<slug>/`, never in `three_v8/`, `three_v8/output/` or the repo root.**
**Zips (owner rule):** every package/zip of a story (any version: `_ep019_..._v2.zip`, `_v3.zip`, ...) MUST be written directly to `stories/<ID>_<slug>/`, never to `three_v8/`, `three_v8/output/` or the repo root. If one lands elsewhere, move it into the story folder immediately.
