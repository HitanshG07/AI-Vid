# AI-Vid V7.4 Master Upgrade, GPU Speed & Repo Cleanup Prompt

Copy and paste everything inside the code block below directly into **Claude Code** on `C:\AI-Vid` (branch `v7`).

```text
=====================================================================
AI-VID V7.4 MASTER UPGRADE & REPO CLEANUP SPECIFICATION
=====================================================================
Repo:       C:\AI-Vid (branch: v7, base commit: 80bb891)
Hardware:   Windows 11, NVIDIA RTX 4060 (8 GB VRAM), Blender 4.2 LTS
Channel:    StudVerse Tales (@studversetales)
Hard Rules:
- Do NOT git push or upload anything to YouTube.
- Do NOT touch or delete active stories 017_dec3_sweater_day or 018_kindness_zero_gold.
- Keep 100% backwards compatibility for all existing V7.3 engine helper signatures.
- Commit ONLY the V7.4 engine, rulebook, cleanup, and test changes to branch `v7` once every test and the V7.4 smoke render pass.

---------------------------------------------------------------------
EXECUTIVE CONTEXT — WHY WE ARE DOING V7.4
---------------------------------------------------------------------
Auditing `v73_engine_audit.zip` + Episodes 015–017 + 161 measured viral Roblox Shorts revealed 4 exact bottlenecks we are fixing in one cohesive release:

1. GPU & Render Speed (3h 15m -> ~20–40 min):
   - `lighting_helpers.py` (`use_optix`) leaves Cycles at Blender's default 12 light bounces + caustics + no adaptive sampling, wasting ~50% GPU time on blocky Roblox characters.
   - Multi-object particle loops (e.g., 580 separate snowflake objects in Ep 017) choked Blender's depsgraph for 25 minutes before frame 1 rendered.
   - `_bl_render.py` has no `skip_existing` resume mode, so an interrupted render restarts from frame 0.
2. Visual Vibrancy & Cinema Polish (Dull/Flat -> Pixar/Anime Vibrant):
   - `attach_character_fill_light()` sits dead-front (`0 deg`), flattening Roblox faces.
   - `setup_scene()` has zero Blender Compositor bloom (`Glare FOG_GLOW`) or saturation lift, and character shaders are chalky matte instead of semi-gloss toy plastic.
   - `girl_long` hair needed episode-by-episode hacks (floating back box, two-tone untinted streaks) instead of a permanent fix in `rig_helpers.py`.
3. AI Speed & Token Efficiency (~50% Fewer Tokens Per Episode):
   - Ep 017 required ~1,900 lines of Python across 9 scripts, including ~400+ lines of copy-paste boilerplate (`04_render.py`–`08_go_public.py`) rewritten from scratch every episode.
   - `CLAUDE.md` still contains obsolete V6.4 Roblox Studio instructions (`run_take.py --final`), and story rules are split across `v72_story_rules.md` + `v73_story_rules.md`.
4. Proven Channel & Viral Formula:
   - Ep 015 (32s, 11.6K views, 76.9% Stayed to watch) and Ep 016 (24s, 16.1K views, 75.9% Stayed to watch) proved our winning baseline: tight 28–38s pacing, 1.00x Fish Audio / snappy narrator cadence, instant visual rule, and zero dead pauses (>0.25s).

=====================================================================
PART 0 — REPO CLEANUP & HYGIENE (Safe, Non-Destructive)
=====================================================================

### 0.1 Tighten `.gitignore`
- Target: `.gitignore`
- Why: Untracked `.blend1`, `optix_cache/`, audit zips, and `qa_stills/` pollute `git status` and inflate backups.
- What to do: Ensure `.gitignore` includes `optix_cache/`, `*.blend1`, `*_audit_pack.zip`, `v73_engine_audit.zip`, `_smoke_*.zip`, `**/__pycache__/`, `qa_stills/`.
- Done when: `git status -s` shows zero cache/zip/pycache noise.

### 0.2 Remove Stale Root Clutter
- Target: Repo root & `docs/`
- Why: Old prompt dumps and audit zips confuse agents and waste context reads.
- What to do:
  - Delete untracked root `episodes_015_017_v72_prompts.md` and `v73_engine_audit.zip` (if present; verify nothing imports them).
  - Move any superseded loose prompt docs in `docs/` into `docs/_archive/`. Never touch `CORE.md` or `config.yaml`.
- Done when: Repo root has no stray `.zip` or old prompt `.md` files.

### 0.3 Slim Already-Uploaded Episode 016
- Target: `stories/016_one_word_left_soulmate/`
- Why: Ep 016 is already live (16.1K views) but still holds heavy untracked intermediates (`cast.blend`, `world.blend`, `optix_cache/`, `wardrobe/`, `output/*.mp4`).
- What to do: Delete only those heavy untracked intermediates while KEEPING `story.yaml`, `scripts/`, `audio/`, `output/thumbnail.jpg`, `HANDOFF.md`, and `youtube_receipt.json`. Do NOT touch `017_dec3_sweater_day` or `018_kindness_zero_gold`.
- Done when: `stories/016_one_word_left_soulmate/` is slim and clean while remaining 100% rebuildable from `scripts/`.

### 0.4 Strip Dead V6.4 Rules From `CLAUDE.md`
- Target: `CLAUDE.md`
- Why: Lines 3–8 still instruct Claude to use V6.4 Roblox Studio recording and `run_take.py --final`, wasting tokens and risking wrong-engine tool calls.
- What to do: Replace the dead V6.4 workflow block with a concise V7.4 Blender pointer (`episode_cli.py`, `blender_v7/PROJECT_RULES.md`, `blender_v7/prompts/v74_story_rules.md`) and keep `CLAUDE.md`, `AGENTS.md`, and `.agent/rules/antigravity.md` strictly separated and under ~30 lines each.
- Done when: Zero references to Roblox Studio recording or `run_take.py` remain in `CLAUDE.md`.

=====================================================================
PART 1 — RTX 4060 GPU & RENDER SPEED OVERHAUL (3x–6x Faster)
=====================================================================

### 1.1 Stylized RTX 4060 Cycles Optimization + EEVEE Next Fast Mode
- Target: `blender_v7/engine/lighting_helpers.py` (`use_optix()`, `setup_scene()`)
- Why: Default Cycles runs 12 bounces + caustics + no adaptive sampling, doubling RTX 4060 frame time with zero visual gain on stylized blocky characters.
- What to build:
  - Keep GPU-only OptiX (`d.use = d.type == "OPTIX"`, CPU unchecked), `OPTIX` denoiser, and `use_animated_seed = False`.
  - Set inside `use_optix(sc)`:
    * `sc.render.use_persistent_data = True` (keeps BVH & textures in VRAM across frames)
    * `sc.cycles.use_adaptive_sampling = True`
    * `sc.cycles.adaptive_threshold = 0.05`
    * `sc.cycles.max_bounces = 2`
    * `sc.cycles.diffuse_bounces = 1`
    * `sc.cycles.glossy_bounces = 1`
    * `sc.cycles.transmission_bounces = 0`
    * `sc.cycles.volume_bounces = 0`
    * `sc.cycles.transparent_max_bounces = 4`
    * `sc.cycles.caustics_reflective = False`
    * `sc.cycles.caustics_refractive = False`
    * `sc.cycles.sample_clamp_indirect = 3.0`
  - Support `setup_scene(..., engine="EEVEE")` cleanly (Blender 4.2 EEVEE Next + `AgX - Punchy`, `use_shadows=True`, `taa_render_samples=samples`, Compositor Bloom) for ~12–18 min rush renders.
- Done when: Unit test confirms all Cycles bounce/adaptive/persistent flags in `CYCLES` mode and clean `BLENDER_EEVEE_NEXT` switch in `EEVEE` mode.

### 1.2 Crash-Resumable Rendering & Cut-Frame Ghost Check
- Target: `blender_v7/engine/_bl_render.py`, `blender_v7/engine/render_helpers.py`
- Why: If a long final render stops mid-way, restarting from frame 0 wastes hours; and motion blur across camera cuts can smear frame 1 of a new shot.
- What to build:
  - In `_bl_render.py`: add `skip_existing=True` support in `mode == "anim"` (skip any `f#####.png` already on disk > 1 KB) and honor optional `args.get("engine")` (`"CYCLES"` | `"EEVEE"`). Keep `sc.render.use_motion_blur = False` by default so hard cuts never ghost-smear.
  - In `render_helpers.py`: pass `resume=False` and `engine=None` through `render_final_and_composite()`, and add `check_cut_ghosts(frames_dir, shot_plan)` to flag any black/corrupt cut-start frames before FFmpeg encode.
- Done when: Re-running with `resume=True` skips existing frames cleanly and `check_cut_ghosts` passes on smoke frames.

### 1.3 Instanced Geometry Nodes Particles (Kills 25-Min Scene Load)
- Target: `blender_v7/engine/world_helpers.py`
- Why: Ep 017 spawned 580+ separate animated snowflake objects, causing a 25-minute Blender scene load and giant hexagonal flakes in front of cameras.
- What to build:
  - `drift_particles_fast(name, bounds, count=200, material=None, radius_range=(0.025, 0.048), cam_clearance=3.5, mode="snow", freeze_at_frame=None)`:
    * Builds ONE Geometry Nodes / Collection-instanced mesh object (not `count` separate objects).
    * Supports `mode` in `("snow", "leaves", "embers", "petals")`.
    * Enforces tiny clean radii (`0.025–0.048`) and excludes/offsets particles within `cam_clearance` (default `3.5` studs) of active shot cameras so particles never block character faces.
    * Supports `freeze_at_frame` (freezes particle motion mid-air for anime time-stop shots).
- Done when: Unit test confirms `drift_particles_fast` creates <= 2 scene objects (emitter + prototype), scene load < 15s, and zero particles violate camera clearance.

### 1.4 Per-Shot Zone Hiding
- Target: `blender_v7/engine/world_helpers.py`
- Why: Multi-zone episodes waste GPU rays evaluating hidden indoor/outdoor rooms not visible in the current shot.
- What to build: `hide_inactive_zones(zone_collections: dict[str, bpy.types.Collection], shot_zones: list[tuple[int, int, str]])` — keys `hide_render=True` (CONSTANT interpolation on cut frames) for all zones except the active zone(s) in each shot.
- Done when: Inactive zone collections have `hide_render=True` during off-zone shots.

=====================================================================
PART 2 — VIBRANT PIXAR/ROBLOX COLOR, LIGHTING & SHADERS
=====================================================================

### 2.1 Built-In Blender Compositor (Bloom + Vibrant Saturation)
- Target: `blender_v7/engine/lighting_helpers.py` (`setup_compositor()`, called by `setup_scene()`)
- Why: EEVEE Next removed the old Bloom toggle, and raw AgX renders look dull without soft glow on emissive magic/windows and a slight saturation lift.
- What to build:
  - Wire `Render Layers` -> `CompositorNodeGlare` (`glare_type='FOG_GLOW'`, `quality='MEDIUM'`, `threshold=1.2`, `size=7`, `mix=-0.35`) -> `CompositorNodeHueSat` (`Saturation=1.18`, `Value=1.02`) -> `Composite`.
  - Allow optional `bloom=True, sat=1.18` kwargs in `setup_scene()` so callers can tune or disable per episode.
- Done when: Unit test confirms `sc.use_nodes == True` and both `Glare` and `Hue/Saturation/Value` nodes are linked to `Composite`.

### 2.2 Vibrant Lighting Moods & 45° Sculpted Face Key
- Target: `blender_v7/engine/lighting_helpers.py` (`MOODS`, `attach_character_fill_light()`)
- Why: Viral Roblox channels (`@examvoid`, `Video-64570`, Version Six 61-short audit) use pure white sun + bright blue sky fill for clean pale shadows, and place face lights 45° off-axis (never dead-front 0°, which flattens blocky faces).
- What to build:
  - Add `"sunny_vibrant"` to `MOODS`: pure white sun `(1.0, 1.0, 1.0)` energy `4.2`, bright sky-blue world `(0.38, 0.72, 1.0)` strength `1.15`.
  - Add `"magical_night"` to `MOODS`: deep royal-indigo world `(0.05, 0.06, 0.18)` strength `0.45`, cool moonlight key + warm rim (never muddy dark brown).
  - Update `attach_character_fill_light(rig, energy=60.0, color=(1.0, 0.90, 0.78), size=2.0, side_deg=45.0)`: rotate placement by `side_deg` (default `45.0` deg side + slightly above face, `use_shadow=False`) so faces have soft 3D depth.
- Done when: Both new moods exist in `MOODS` and `attach_character_fill_light` offsets 45° off forward axis.

### 2.3 Tactile Toy-Plastic Shaders & Permanent `girl_long` Hair Fix
- Target: `blender_v7/engine/rig_helpers.py`
- Why: Chalky matte shaders (`Roughness 0.75+`) wash out colors; Ep 017 also hit two recurring hair bugs on `girl_long` (untinted blonde inner streaks and a floating rectangular back-of-head box).
- What to build:
  - Set blocky character skin/outfit Principled BSDF defaults to `Roughness = 0.34`, `Coat Weight = 0.20` (clean vinyl/toy-plastic sheen that catches rim light).
  - In `attach_hair()`:
    * When `color_tint` is provided, override ALL material slots on the hair mesh (no untinted inner strands).
    * For open-back hair meshes (`girl_long`), attach a smooth, snug rounded hair-colored skull-cap dome tightly fitted to the `Head` bone — NEVER a floating cube/box, ZERO white bald gap.
- Done when: Unit test verifies uniform tint across all hair material slots and snug back-of-head coverage on `girl_long` with `qa_gate == 0`.

### 2.4 Living Bright Outdoor Set Helpers
- Target: `blender_v7/engine/world_helpers.py`
- Why: Empty skies and bare walls make outdoor towns look flat compared to vibrant `@examvoid` / `Video-64570` streets.
- What to build:
  - `add_stylized_clouds(bounds, count=8)`: fluffy bright-white stylized 3D cloud clusters floating in outdoor skies.
  - `add_striped_awning(loc, width=5.0, color_a="#2EC4B6", color_b="#FFFFFF")`: crisp two-tone striped shop awnings for bright town streets.
- Done when: Both helpers build clean geometry and appear in `smoke_v74.py`.

=====================================================================
PART 3 — ANIME FACES, SNAPPY ANIMATION, CINEMA VFX & CAMERAS
=====================================================================

### 3.1 Anime-Expressive 2D Face Pack & Dread Shadow Decal
- Target: `blender_v7/tools/make_layered_faces.py` -> regenerates `blender_v7/assets_cache/faces_layered/pack.json`
- Why: Tiny dot-eyes lose emotional punch on mobile screens; top cinema Roblox shorts (`Video-64570`) use ~1.8x larger white-sclera eyes, curved happy arcs, and forehead dread shadows.
- What to build (100% backwards-compatible with all existing face names):
  - New eye layers: `anime_normal` (~1.8x white sclera + glossy dark pupils), `anime_happy` (big curved `^ ^` arcs), `anime_closed` (peaceful closed arcs), `anime_terror` (huge white sclera + tiny contracted pinpoint pupils).
  - New decal layer: `dread_shadow` (dark blue-purple top-forehead shadow gradient + vertical anime dread lines for horror/shock twists).
  - Register corresponding face presets (`anime_neutral`, `anime_happy`, `anime_scared`, `anime_dread`, `anime_peaceful`) in `pack.json` and re-run `make_layered_faces.py`.
- Done when: `pack.json` lists all new eyes/decals/faces and all existing V7.3 face names still resolve identically.

### 3.2 Snappy Cartoon Timing (`BACK` Overshoot + Anticipation)
- Target: `blender_v7/engine/rig_helpers.py` (`pose()`)
- Why: Generic smooth Bezier interpolation makes blocky R6 rigs look floaty/robotic; adding 10–15% overshoot and 3-frame anticipation dips makes acting snap like pro Moon Animator / Pixar rigs.
- What to build:
  - Extend `pose(..., easing="BEZIER", anticipation=False)`:
    * `easing="BACK"` sets Blender `BACK` interpolation (subtle overshoot + settle) on keyed bone curves.
    * `anticipation=True` inserts a small 3-frame counter-dip keyframe before big pose transitions.
- Done when: Unit test confirms `pose(..., easing="BACK")` sets `BACK` F-curve interpolation and passes `qa_gate == 0`.

### 3.3 Reusable Lightweight Cinema VFX Library
- Target: NEW `blender_v7/engine/vfx_helpers.py` (exported in `blender_v7/engine/__init__.py`)
- Why: Top 2026 Shorts (BreezyBEE, `Video-8669`, `Video-64570`, `@art.byrici`) rely on expressive 2D micro-accents and lightweight glowing 3D magic VFX that render fast without heavy volumetrics.
- What to build:
  - 2D camera-facing comic accents (pop-in with BACK scale overshoot, parented cleanly above/beside head):
    * `floating_hearts(arm, f0, f1)`
    * `music_notes(arm, f0, f1)`
    * `shock_marks(arm, f0, f1, kind="!")` (`"!"` or `"?"`)
    * `sparkle_burst(loc, f0, f1, color="#FFD700")`
  - 3D cinema VFX (fast in both Cycles & EEVEE):
    * `god_ray_beam(start, end, radius_top, radius_bot, color="#FFE8A3", strength=0.35)`: soft translucent additive light cone.
    * `status_window(arm, title, lines, color="#4CC9F0", f0=0, f1=48)`: glowing arched holographic UI panel in front of a character with crisp PIL-rendered text + pop-in animation.
    * `shockwave_ring(loc, f0, f1, color="#FFD700", max_radius=8.0)`
    * `aura_glow(arm, f0, f1, color="#FFD700")`
    * `rain_streaks_fast(bounds, count=220, freeze_at_frame=None)`: instanced thin translucent rain streaks via Geometry Nodes + glossy wet-ground material helper (`Roughness=0.18`).
- Done when: All 9 helpers run cleanly in Blender, pass `qa_gate == 0`, and are covered by unit tests.

### 3.4 Cinema Camera Helpers & Global Floor Clamp
- Target: `blender_v7/engine/camera_helpers.py`
- Why: Prevents cameras from clipping under the floor or losing a turning actor's face, and adds pro orbit/topdown/low-angle shots seen in `Video-64570` and `Video-8669`.
- What to build:
  - Enforce global floor clamp (`Z >= 0.4` studs) across `frame_shot`, `frame_group`, `add_dolly`, `add_track`, `add_orbit`, `add_low_angle`.
  - Add `add_orbit(cam, target_loc, f0, f1, radius, height, start_deg=0, end_deg=180)` (keys strictly inside `[f0+1, f1-1]`, zero keys on cut frames).
  - Add `add_topdown(cam, target_loc, f0, f1, height=14.0)` and `add_low_angle(cam, rig, f0, f1)`.
  - Add `follow_actor_face(cam, arm, f0, f1, dist=7.5, side_deg=15)` so cameras smoothly track the front/3/4 face side of moving/turning actors.
- Done when: Unit tests verify floor clamp (`Z >= 0.4`) and `assert_no_key_on_cuts()` passes with `add_orbit`.

=====================================================================
PART 4 — AI TOKEN EFFICIENCY, AUDIO SPEEDUPS & RULEBOOKS
=====================================================================

### 4.1 Universal Episode CLI Runner (Cuts Per-Episode AI Code by ~50%)
- Target: NEW `blender_v7/engine/episode_cli.py`
- Why: Ep 017 rewrote ~400+ lines of boilerplate (`04_render.py`–`08_go_public.py`) from scratch, burning AI tokens and causing avoidable mistakes (deleting previews, oversized zips, forgetting upload ledger registration).
- What to build: `python -m blender_v7.engine.episode_cli <episode_dir> <cmd>` with 5 commands:
  - `scaffold <id> <slug>`: creates `stories/<id>_<slug>/` with minimal `story.yaml` and thin 10-line wrapper stubs.
  - `preview [--engine CYCLES|EEVEE]`: runs `qa_gate`, renders preview MP4 + `qa_stills/contact_sheet.png`, prints mean luma and gate status (keeps previous preview as `preview_prev.mp4` so nothing is lost).
  - `final [--engine CYCLES|EEVEE] [--resume]`: runs `qa_gate` -> 1080p render -> mix -> `check_cut_ghosts` -> verify -> thumbnail check.
  - `package`: builds lean `<episode_dir>/ep<ID>_audit_pack.zip` GUARANTEED under 35 MB (includes preview MP4, `thumbnail.jpg`, `contact_sheet.png`, `qa_gate.json`, `shot_plan.json`, `words.json`, `subs.ass`, key mid stills, `scripts/`; strictly excludes `*.blend`, `*.blend1`, `frames/`).
  - `publish [--now]`: registers episode in upload ledger if missing, runs `pipeline/upload_queue.py --approve <ID>`, checks `thumbnail_ok`, and if `--now` is passed flips privacy to Public immediately (for time-sensitive uploads).
- Done when: AI agents only need to write story-specific `story.yaml`, `01_world.py`, `02_cast.py`, and `03_animate.py`; unit test verifies `package` excludes `.blend` files and enforces `< 35 MB`.

### 4.2 Audio Cadence Trimmer, Auto-Voice & Micro-SFX Layering
- Target: `blender_v7/engine/audio_bridge.py`
- Why: 100-short benchmark proved 77/93 viral Shorts start speaking within `0.33s` with pauses trimmed `<= 0.25s`, and 30–50 subtle whoosh/pop SFX double perceived production quality.
- What to build:
  - `trim_dead_pauses(mp3_path, max_pause_sec=0.25)`: trims leading silence (<0.1s) and internal dead gaps > `0.25s` cleanly without stretching voice speed.
  - Optional `voice="kokoro_rant"` preset: local Kokoro TTS + clean `pitch=1.36x` / `speed=1.25x` FFmpeg filter for instant $0 viral-rant voice batching (keep `voice="fish_manual"` at `1.00x` as the hero default).
  - `auto_layer_micro_sfx(shot_plan, sfx_dir)`: optionally layers subtle `-18 dB` `whoosh.wav` on fast cuts and `ding.wav`/`chime_soft.wav` on reveal beats from existing `assets/sfx/` (ZERO synthetic `rng.normal` noise or `hiss_crack`).
- Done when: Unit tests verify `trim_dead_pauses` trims long silence cleanly and never alters voice sample rate/channels.

### 4.3 Unified Concise V7.4 Story Rules & Per-AI Rulebooks
- Target: NEW `blender_v7/prompts/v74_story_rules.md`, `blender_v7/PROJECT_RULES.md`, `CLAUDE.md`, `AGENTS.md`, `.agent/rules/antigravity.md`
- Why: Splitting rules across `v72_story_rules.md` and `v73_story_rules.md` wastes AI context tokens and causes conflicting defaults.
- What to build:
  - Consolidate into ONE concise `blender_v7/prompts/v74_story_rules.md` (point/archive `v72` and `v73`):
    * **Mode A (`short_dense`, DEFAULT — 28–38s):** StudVerse Tales' proven 76% Stayed-to-watch / 11K–16K breakout sweet spot; 18–26 cuts (1.2–1.8s avg), 50% face close-ups, visual hook at 0.0s, voice starts <0.33s, pauses `<=0.25s`.
    * **Mode B (`epic_cinema`, 90–150s, optional Part 1 cliffhanger):** BreezyBEE / Kenzo format with anime faces, god-rays, status windows, 360° orbit shot, 3-act escalating twists.
    * **The 4 Viral Story Laws:** (1) 1-sentence rule in first 3–4s + price by 10s, (2) kid-sized fear or wish (not slow adult grief), (3) weak hero wins *because* of their weakness, (4) SHOW the twist visually + call back to Line 1 in the ending.
  - Update `blender_v7/PROJECT_RULES.md` to reference `v74_story_rules.md`, `vfx_helpers`, and `episode_cli.py`.
  - Keep `CLAUDE.md`, `AGENTS.md`, and `.agent/rules/antigravity.md` strictly per-AI (no cross-AI bleed), compact (<30 lines each), pointing to `episode_cli.py` and `v74_story_rules.md`.
- Done when: Every AI rulebook is <30 lines, clean, and points to V7.4.

=====================================================================
PART 5 — VERIFICATION, SMOKE RENDER & HANDOFF
=====================================================================
1. Add unit tests in `blender_v7/tests/test_v7_blender.py` for:
   - Cycles RTX 4060 settings (`use_persistent_data`, `use_adaptive_sampling`, `max_bounces=2`) + `EEVEE` mode toggle
   - Compositor `Glare (FOG_GLOW)` + `Hue/Saturation` nodes wired to `Composite`
   - `drift_particles_fast` single-object instancing + camera clearance
   - `vfx_helpers` (`god_ray_beam`, `status_window`, `floating_hearts`, `shockwave_ring`, `rain_streaks_fast`)
   - `camera_helpers` (`add_orbit` with `assert_no_key_on_cuts`, `Z >= 0.4` floor clamp)
   - `rig_helpers` (`girl_long` uniform tint across all slots + snug back cap + `pose(..., easing="BACK")`)
   - `episode_cli` `package` excludes `.blend` files and stays `< 35 MB`.
2. Create `blender_v7/tests/smoke_v74.py` (3s `sunny_vibrant` outdoor street clip):
   - Uses `add_stylized_clouds`, `add_striped_awning`, `drift_particles_fast` (drifting leaves), 2 actors (one female with `girl_long` uniform dark-brown hair + anime eyes, one male), `god_ray_beam`, `status_window`, `floating_hearts`, `add_orbit` + `add_dolly`, `BACK`-eased acting, `apply_dialogue_lipsync`, Cycles 16-sample persistent_data.
   - Print exact scene load time (target `< 15s`) and total render time, verify `qa_gate == 0`, and inspect the rendered stills yourself to confirm bright vibrant colors, zero hair gaps/boxes, clean bloom, and zero particle face-blocks.
3. Run BOTH test suites:
   - `python blender_v7/tests/test_v7_blender.py` (100% pass)
   - `python pipeline/test_v6_suite.py` (100% pass)
4. Commit all V7.4 changes to branch `v7` (do NOT push; leave 017/018 untouched).
5. Build lean `blender_v7/tests/_smoke_v74.zip` (<15 MB, NO `.blend` files) containing the final MP4, thumbnail, contact sheet, `qa_gate.json`, and shot stills, and print the scene load time + render time benchmark so I can visually sign off V7.4.
```