# V7.4 story + production rules (the only story-rules file; v72/v73 are archived pointers)

Set `format:` in story.yaml. The channel's measured winners are Ep 015 (32 s, 76.9 % stayed to watch) and Ep 016 (24 s, 75.9 %), so `short_dense` is the default.

## The 4 Viral Story Laws (both modes)
1. **Rule and price, fast:** state the rule in one sentence in the first 3-4 s, and show what it costs by 10 s.
2. **Kid-sized stakes:** a fear or wish a kid feels (a crush, a pet, getting caught, being picked last), never slow adult grief.
3. **The weakness wins:** the weak hero wins *because of* their weakness, not despite it.
4. **Show the twist:** make the twist visual (prop, VFX, face), and have the last line call back to line 1.

## Mode A: `short_dense` (DEFAULT, 28-38 s)
- **Cuts:** 18-26 cuts, averaging 1.2-1.8 s each. No shot is longer than 2.2 s.
- **Faces:** about 50% of shots are face close-ups (anime faces: `anime_neutral`, `anime_happy`, `anime_scared`, `anime_dread`, `anime_peaceful`).
- **Opening:** a visual hook on frame 0.0 s (physical action, VFX or a prop). The voice starts within 0.33 s.
- **Pauses:** no dead pause longer than 0.25 s. Use `audio_bridge.trim_dead_pauses`, or `run_voice(..., trim_pauses=True)`.
- **Ending:** a punchy twist plus a callback in the last 3 s, with one single-word comment call.

## Mode B: `epic_cinema` (90-150 s, optional Part 1 cliffhanger)
- **Scope:** 65-110 cuts and 4+ locations, using `hide_inactive_zones` per shot.
- **Cinema kit:** anime faces, `god_ray_beam`, `status_window`, at least one 360° `add_orbit`, `aura_glow` / `shockwave_ring` at the climax.
- **Structure:** three acts, each with its own escalating twist, a funny side character, a running gag paid off 3 times, and 1-2 mid-story comment prompts.

## Audio (both modes)
- **Voice:** the hero voice is `voice="fish_manual"` at natural 1.00x; never stretch it with `atempo`. `voice="kokoro_rant"` ($0 Kokoro, pitch 1.36x, speed 1.25x) is for fast batches only.
- **Loudness:** -16 LUFS.
- **SFX:** 1-2 per shot from `assets/sfx/`. `auto_layer_micro_sfx` + `mix_micro_sfx` add whoosh (-18 dB) on fast cuts and ding/chime on reveals.
- **No synthetic noise:** never `rng.normal` noise or `hiss_crack`.

## Look, acting and camera (engine does most of it)
- **Render:** `setup_scene()` and `episode_cli preview|final` default to EEVEE Next with AgX - Punchy and compositor bloom + saturation 1.18. Cycles OptiX is opt-in: `--engine CYCLES` (or `engine="CYCLES"`).
- **Moods:** `sunny_vibrant` (clean white sun, deep camera sky) or `magical_night`. Never muddy brown.
- **Particles:** use `drift_particles_fast` (ONE object), never per-flake objects.
- **Acting:** use the V7.3 presets plus `pose(..., easing="BACK", anticipation=True)` on big beats. Never BACK-ease *into* a contact pose.
- **VFX:** use `vfx_helpers`. The gate ignores VFX, so YOU check the contact sheet: a status window or a beam must never sit on a face.
- **Hair:** `girl_long` and other open-back hairs get a skull cap automatically. Tint with `color_tint` (uniform).
- **Cameras:** all moves clamp to Z >= 0.4. `follow_actor_face` keeps a turning face in frame. Orbit or low-angle around an actor only from a side where nobody stands between the camera and the face.

## Workflow
You write `story.yaml`, then `scripts/01_world.py`, `02_cast.py`, `03_animate.py`. Everything else is:
`python -m blender_v7.engine.episode_cli <ep> preview | final [--resume] | package | publish` (publish only when the owner says so).
