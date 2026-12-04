# AI-Vid V7.0 — Blender Eevee Engine: Project Rules

These rules apply to **any AI or human** working in `blender_v7/`. Every step works the same through
MCP (live Blender) or headless CLI (`blender -b scene.blend --python script.py`).
The V6 rules (`CORE.md`, `config.yaml`, owner approval, publishing-only automation) still apply on top.

## 0. Ground rules
- Read `RIG_FACTS.md` before posing bones, attaching clothes/faces or placing cameras.
- Never touch `pipeline/`, `engines/roblox/`, `assets/`, `templates/`, `secrets/`, `ledger/` from V7 work.
  V7 reuses them read-only (`voice_subs.py`, `compile_story.py`, `finish_video.py`).
- `automation.require_human_approval` stays `true`. Nothing enters `pipeline/upload_queue.py` until the
  owner says **approve** for the finished MP4. No YouTube uploads and no paid API calls during production.
- Blender: 4.2 LTS, pinned in `engine/__init__.py` (`BLENDER_EXE`, env override `AIVID_BLENDER`).
- One-time setup: `blender -b --factory-startup --python blender_v7/install_rig_addon.py`
  (installs every add-on in `addons/`, sets GPU, unpacks faces, rewrites `RIG_FACTS.md`).

## 1. Render targets (RTX 4060 laptop, 16 GB RAM)
| Pass | Engine | Size | Samples | Output |
|---|---|---|---|---|
| Preview | `BLENDER_EEVEE_NEXT` | 25% of 1080x1920 | 2 | preview MP4 (`render_helpers.render_preview`) |
| Shot QA | same | 50% | 8 | 3 stills per shot (start, mid, end) + `qa_stills/contact_sheet.png` |
| Final | same | 100% 1080x1920 | 16 | PNG frames -> FFmpeg finish -> `output/final_<ep>.mp4` |
- 24 fps, scenes start at frame 0. `frame = round(seconds * 24)` (`engine.sec_to_frame`).
- Final composite reuses `pipeline/finish_video.py` (Kokoro voice, ASS captions from Whisper `words.json`,
  BGM, SFX, overlays, progress bar; `medium` preset, `-threads 4`), forced to 24 fps by the wrapper.
- After the final MP4 verifies (1080x1920, 24 fps, audio length within 0.5 s, not black), PNG frames and
  `raw.mp4` are purged automatically. Measured: 2 s 1080x1920 at 16 samples renders in about 20 s.

## 2. Staging and animation
1. Every stage is a reproducible script in `../stories/<ep>/scripts/`:
   `01_world.py`, `02_cast.py`, `03_animate.py` (run inside Blender, they build and save `scene.blend`)
   and `04_render.py` (normal Python: QA stills, preview, final). Never hand-edit `scene.blend` without
   writing the change back into a script.
2. Shot cuts sit on exact word timestamps: `audio/cuts.json` (from `engine.audio_bridge`).
3. Hard cuts = timeline markers bound to shot cameras (`camera_helpers.cut_to`). **Never put a camera
   keyframe on a cut frame**: move a camera inside its shot from cut+1 onward.
   `camera_helpers.assert_no_key_on_cuts()` must pass before rendering.
4. Cameras go on the character's facing side (`facing_side_ok`) unless the shot is scripted `ots`/`reverse_ots`.
   Framing presets: `wide`, `medium`, `closeup`, `ots`, `reverse_ots`, `high_angle`, `low_hero`;
   use `frame_group` for two-shots in the narrow 9:16 frame.
5. Every character gets `lighting_helpers.attach_character_fill_light` (soft warm area light parented to
   the rig) so faces never go dark on mobile.
6. Characters: `rig_helpers.spawn_rig` (Starter Rigs, ~5.1 studs, faces +Y), `apply_outfit`,
   `set_face` / `face_schedule` (382 HD faces in `assets_cache/faces/`), `pose` (FK presets, never keys Z).
   Pose presets are verified on the **Blocky** rig; check the bone table in `RIG_FACTS.md` before using
   them on other kinds (e.g. the 2.0 rig's head bone is `Head0`).
7. Props: 1 Blender unit = 1 stud. Run every imported or modelled prop through
   `world_helpers.normalize_asset(obj, target_height)` so it sits on Z=0 at R6 scale
   (a door is about 7 studs, a table about 3).
8. Stories rotate genres (`comedy`, `horror`, `romance`, `slice_of_life`, `karma_rules`), never reuse a
   mechanic from the previous episode, and are either **Sprint (45-58 s)** or **Storybook / Comic-Book
   (120-160 s)**. The 61-120 s range is a dead zone: never target it.
9. No mid-screen CTA cards that block characters.
10. **Window cutouts & smooth props (`01_world.py`):** Never place a solid exterior siding slab across window openings — segment exterior walls around doors/windows so interior shots see the real exterior. Stage beveled furniture/lamps/art in camera sightlines, and enable `use_smooth = True` on cylindrical props (doorknobs, lamps, poles).
11. **Locomotion, yaw & non-overwriting poses (`03_animate.py`):** Always use `animate_walk(..., auto_face=True)` so characters face their movement vector; use `CONSTANT` interpolation on per-shot `rotation_euler.z` (`_yaw`/`face_target`) so characters never spin mid-shot; pass `preserve_arms=True` to `animate_idle_talk()` when an explicit arm pose (`wave`, `point`, `block`, `menacing_loom`) is active; never use `arms_up`/`cheer` on horror villains.
12. **Hero-prop cutaways & overlays:** When a beat centers on a physical prop (`doorknob`, `curtain`), frame it directly with `frame_prop()`. Never leave handheld props glued to a chest if an overlay (`phone_card`) already shows it, and aim slightly lower on `bubble`/`phone_card` shots so overlays clear hair.
13. **V7.1 Lighting & AgX emission:** Keep `use_shadow = False` on soft character fill/rim lights (`16` samples), keep dark-hair rim lights moderate (~`30–40 W`) to avoid silver specular washout, add dim interior wall-bounce fill so closeups avoid pitch-black voids, and keep AgX glowing-eye emission around `strength=2.0–2.5` with dimmed climax fill so eyes stay saturated red.
14. **Clean thumbnails:** Render `output/thumbnail.jpg` from an un-subtitled Blender frame (never from the captioned/progress-bar MP4).

## 3. Lean storage
- **Link, never pack, shared assets.** Worlds, props and HDRIs in `assets_cache/` are brought in with
  `world_helpers.link_asset` (library link) or by absolute path (`lighting_helpers.load_hdri`).
  Never call `bpy.ops.file.pack_all()`. Keep each `scene.blend` around 5-15 MB.
  `world_helpers.assert_nothing_packed()` must pass before saving. Rigs are the exception: they are
  appended because they get posed, and their vendor textures (~1 MB) come packed.
- **Post-approval cleanup.** Once the owner approves (or the episode is uploaded), set
  `STATUS: APPROVED` (or `STATUS: UPLOADED`) in `HANDOFF.md` and run
  `python -c "from engine.render_helpers import cleanup_episode; print(cleanup_episode('../stories/<ep>'))"`
  from `blender_v7/`. It deletes `output/frames/`, `scene.blend`, `output/raw.mp4` and `output/final_*.mp4`,
  keeping `story.yaml`, `scripts/*.py`, `audio/`, `output/thumbnail.jpg` and `HANDOFF.md`
  (a few MB per episode; the scripts rebuild `scene.blend` any time). It refuses unmarked episodes.
  **Order:** Always complete `pipeline/upload_queue.py --approve <ID> --episode <ID>` **before** running `cleanup_episode()`, and verify the next episode ID against both `stories/` and `ledger/pipeline.db`.

## 4. Episode layout
```
stories/<ID>_<slug>/   (C:\AI-Vid\stories: every story lives here, not blender_v7/episodes)
  story.yaml          same schema as V6 stories (compile_story.py reads it)
  audio/              voice.mp3, words.json, subs.ass, beats.json, cuts.json
  scripts/            01_world.py 02_cast.py 03_animate.py 04_render.py
  qa_stills/          shotNN_{start,mid,end}.png + contact_sheet.png
  scene.blend
  output/             final_<ID>.mp4, thumbnail.jpg (frames/ is temporary)
  HANDOFF.md
```
Start a new episode by copying `blender_v7/episodes/_template/` to `C:\AI-Vid\stories\<ID>_<slug>\`.

## 5. Stages and the AI-to-AI handoff protocol
| # | Stage | Main output |
|---|---|---|
| 1 | Script and shot sheet | `story.yaml` (Gate 1: `pipeline/qa_gate.py --stage pre`) |
| 2 | Kokoro audio + Whisper words | `engine.audio_bridge.run_voice(ep)` -> `audio/*` (Gate 2: `--stage audio`) |
| 3 | World and custom props | `scripts/01_world.py` |
| 4 | Cast and wardrobe | `scripts/02_cast.py` + a cast contact sheet in `qa_stills/` |
| 5 | Shot-by-shot animation | `scripts/03_animate.py` -> `scene.blend` |
| 6 | 3-still visual QA and targeted fixes | `render_qa_stills` -> inspect `contact_sheet.png`, fix, repeat |
| 7 | Final Eevee render + FFmpeg composite | `render_final_and_composite` -> `output/final_<ID>.mp4` + thumbnail |

At the end of **every** stage or QA round, the active AI updates `../stories/<ep>/HANDOFF.md` with:
- **a) Current stage and status**: what passed, and the exact paths created or updated.
- **b) Visual / technical QA findings**: a shot-by-shot list of anything that still needs a fix.
- **c) Ready-to-paste next-step prompt**: a self-contained block the owner can paste into a different AI,
  or trigger in the same AI by replying `continue`.

Whoever picks up an episode reads `PROJECT_RULES.md`, `RIG_FACTS.md` and that episode's `HANDOFF.md` first.

## 6. Verification
- `python pipeline/test_v6_suite.py`: V6 must stay green.
- `python blender_v7/tests/test_v7_blender.py`: Blender 4.2, add-ons, GPU, smoke scene, QA sheet, 2 s
  final, cleanup and frame maths (0 API calls).

## Catalog hair (assets_cache/hair/)
- Roblox fits the hair and we copy that fit exactly; there are no manual offsets anywhere.
  1. Run `tools/export_all_story_hairs.lua` in Studio (Command Bar, or Studio MCP). It loads every story hair and hat ID
     (25 IDs that fit properly; the 6 that didn't are listed at the top of the script) and puts each on an R6 dummy with `Humanoid:AddAccessory`.
     Each result is kept as `<name>_RefHead` + `<name>_Hair` in `Workspace.HairExportFitted`.
  2. Select `Workspace.HairExportFitted`, then File > Export Selection > `assets_cache/hair/hair_fitted.obj`.
  3. Run `python blender_v7/tools/import_fitted_hairs.py`. It maps each reference head onto the Starter Blocky Head and
     writes `<name>.blend` (mesh `Hair_<name>`) plus `hair_catalog.json`.
- Use a hair with `rig.attach_hair(arm, "<name>", color_tint=None)`. It is linked, never packed, parented to the `Head` bone,
  and scaled from the catalog head to this rig's head, so kid-scaled rigs fit too. A name missing from the catalog falls
  back to the box hair. Visual check: `../stories/<ep>/scripts/qa_hair_fit.py` (Front, 3/4, Left and Right views).
- The names and IDs live in the `HAIRS` table at the top of the Lua script, which is the single source of truth.

## V7.2 additions (2026-11-28)
- **Licensing:** only CC0/MIT/OFL third-party assets: `assets_cache/v38_pack/` (KayKit + styloo kits, Kenney vehicles, car.glb MIT, fonts OFL; see its CREDITS.md). The v3.8 code, hairs, outfits, faces, textures and sfx were NOT imported (no licence for us). Our ports are clean-room.
- **Set dressing:** `world_helpers.load_kit_asset("kk-couch_pillows", loc, rot_z, target_height=None)` places real furniture or vehicles as LINKED instances. Each model is imported once into `v38_pack/_blend/` with textures written out (never packed). Its default size is the kit index's real-world height (1 stud = 0.28 m).
- **Lip-sync:**
  - `audio_bridge.run_voice` also writes `audio/mouth.json` (`engine/lipsync_dsp.py`, an audio-band DSP with no AI model).
  - `rig_helpers.layered_face(arm, expression)` builds an eyes + mouth + decal face from `assets_cache/faces_layered/` (our original art; regenerate with `tools/make_layered_faces.py`).
  - Then use `apply_lipsync(arm, "audio/mouth.json", speaking=[(f0, f1), ...])`, `expression_schedule`, `auto_blink`.
  - Don't combine a layered face with `face_schedule` (HD faces) on the same rig.
- **Hair:**
  - `attach_hair(arm, name, inner_fill=True)` adds the x0.965 scalp shell.
  - `attach_glb_hair(arm, path, attach, attach_name, offset, nudge)` places a Roblox `.glb` hair by attachment maths (HEAD_ATT, fringe lift 0.12).
- **Outfits:** `apply_outfit_template(arm, shirt_585x559, pants_585x559)`.
- **Animation:**
  - `animate_walk` is LINEAR root motion with contact/passing poses and a body bob.
  - `animate_wave` swings the forearm.
  - `face_target(..., turn_frames=5)` is a smooth turn. **Do not force CONSTANT interpolation on yaw keys afterwards**: that re-creates snap turns.
- **QA gate (`engine/qa_gate.py`):** `render_final_and_composite` refuses to render while any of these exist:
  - self-collisions (beyond each rig's rest overlap + 0.15)
  - rig-to-rig overlaps
  - a character sunk into or floating above the floor
  - a visible face blocked by another character or a prop
  For deliberate contact, call `qa_gate.allow("Sam_rig: Right Arm in Toby_rig: Torso", frames=(f0, f1))` in the episode script. The report is `qa_stills/qa_gate.json`.
- **Assets on demand:** `python tools/fetch_assets.py polyfork search|get` (CC BY 4.0, auto-credited) and `roblox <id>` (ROBLOX_API_KEY in `.env`).
- **Voice and captions:**
  - `run_voice(ep, voice="fish_manual")` writes `audio/fish_inbox/chunk1.txt` and `chunk2.txt`. Drop `chunk1.mp3` and `chunk2.mp3` there, run it again, and it stitches them and aligns with Whisper.
  - `caption_mode="punchy_2word"` gives 2-word, 0.30 s cards (MarginV stays 560: 450 was tested and covered close-up mouths).
- **Story rules:** superseded by `prompts/v74_story_rules.md`.

## V7.3 additions (2026-12-03)
- **Render defaults:** `lighting_helpers.setup_scene()` defaults to Cycles OptiX (OptiX denoiser, static seed) with AgX - Punchy. It falls back to Eevee Next when no OptiX device exists (`engine="EEVEE"` opts in). `render_helpers` sets `OPTIX_CACHE_PATH=assets_cache/optix_cache`. The render worker keeps whatever engine the scene was saved with.
- **Acting (`rig_helpers`):**
  - Presets: `animate_cross_arms`, `animate_crouch_pickup(prop=)`, `animate_fall_flat`, `animate_crawl`, `animate_sit_floor`, `animate_lie_down`, `animate_lean_shoulder`, `animate_head_on_desk`, `animate_peek_window`, `animate_grab_sleeve`, `animate_drink_prop`, `animate_inspect_prop_flip`, `animate_panic_run`.
  - `look_at_actor(arm, other, f0, ease_frames=6, head_only=False)`.
  - `attach_prop` (Child Of, continuous).
  - Every preset passes the QA gate. Body-pitching presets ground the legs on every frame.
- **Rig facts:**
  - Any Z rotation on a raised arm clips the torso.
  - Head/Uppertorso X - = pitch forward; Lowerarm X 0..125 (+ bends), Lowerleg -125..0; fold arms by rolling Upperarm Y (V7.3.1).
  - Props grip the deformed hand via the PropGrip vertex group (the Hand bones do not sit on the visible hand).
  - Head +X = chin up.
  - The idle rests in `REST_ARMS` and listeners keep breathing.
- **Lip-sync:**
  - `apply_dialogue_lipsync(cast, mouth.json, [(speaker, t0, t1)] | json_path, mood=)` covers the whole episode.
  - Mood pools are set in `MOOD_VISEMES`.
  - 2D emotion decals: `decal_schedule(arm, [(f, "tears_blue" | "blush_heavy" | "sweat_drop" | "angry_vein" | "stitched_grin" | None)])`. The new expressions crying, flustered, nervous, furious and creepy are in `pack.json`.
- **Camera (`camera_helpers`):**
  - Moves: `add_dolly`, `add_track`, `add_impact_bump`, `frame_ots`, `frame_prop_insert`. They key only inside the shot, so `assert_no_key_on_cuts` still holds.
  - `shake_mad()` measures jitter.
  - Close-ups are clamped to `dist_scale >= 1.18`, with f/2.8 depth of field.
- **Sets (`world_helpers`):**
  - Dressing helpers: `add_string_lights`, `add_wall_posters`, `add_bookshelf_row`, `add_locker_bank`, `add_bus_interior`.
  - `add_ceiling_and_floor_safe` sizes from the camera frusta and adds `add_ceiling_lights` panels. `covers_frustum` is the matching check.
  - `spawn_background_crowd`: distinct outfit styles, no `+` tee. Extras' faces may be blocked; the leads' faces stay gated.
  - `hair_chest_clear` nudges long front hair off the chest.
- **Post-grade:** `render_helpers.vibrant_grade(mp4)` is for non-Punchy renders only.
- **Story rules:** superseded by `prompts/v74_story_rules.md`.

## V7.4 additions (2026-12-04)
- **Story rules:** `prompts/v74_story_rules.md` is the ONLY story-rules file (`short_dense` default 28-38 s, `epic_cinema`, the 4 Laws).
- **Episode runner (`engine/episode_cli.py`):** agents write only `story.yaml` + `01_world.py`, `02_cast.py`, `03_animate.py`.
  - `python -m blender_v7.engine.episode_cli scaffold <id> <slug>`
  - `... <ep> preview [--engine EEVEE]`: gate, preview, contact sheet, luma; keeps `preview_prev.mp4`.
  - `... <ep> final [--resume]`: gate, 1080p, `check_cut_ghosts`, mix, verify.
  - `... <ep> package`: `ep<ID>_audit_pack.zip` under 35 MB, never `.blend` or frames. Stills are dropped first, then the preview copy is re-encoded at crf 28.
  - `... <ep> publish [--now]`: ledger row, `upload_queue --approve`, `thumbnail_ok`. Owner command only.
- **Render speed:**
  - `use_optix()` = persistent data, adaptive sampling 0.05, bounces 2/1/1/0/0 (transparent 4), no caustics, indirect clamp 3.
  - Motion blur is off.
  - `_bl_render` takes `skip_existing` (resume) and an `engine` override, wired to `render_final_and_composite(resume=, engine=)`.
  - `check_cut_ghosts(frames, plan)` rejects black, corrupt or collapsed cut-start frames.
- **Look:**
  - `setup_scene(..., bloom=True, sat=1.18)` wires the compositor Glare (FOG_GLOW) -> Hue/Sat.
  - New moods: `sunny_vibrant` and `magical_night`. `CAMERA_SKY` shows camera rays a deeper blue than the fill.
  - The fill light sits 45 deg off-axis (`side_deg`).
  - Toy-plastic shader: roughness 0.34, coat 0.2.
  - `color_tint` recolours every hair slot uniformly. Open-back hairs (`OPEN_BACK`, e.g. `girl_long`) get `add_skull_cap`.
- **Faces:**
  - Eyes: `anime_normal`, `anime_happy`, `anime_closed`, `anime_terror`. Decal: `dread_shadow`.
  - Expressions: `anime_neutral`, `anime_happy`, `anime_scared`, `anime_dread`, `anime_peaceful`. All old names are unchanged.
- **Timing:**
  - `pose(..., easing="BACK", anticipation=True)`. BACK goes on the key BEFORE the pose (a key's interpolation shapes the segment after it).
  - Anticipation is a 3-frame, pitch-only counter-dip.
  - Never BACK-ease into a contact pose.
- **World:**
  - `drift_particles_fast` builds ONE Geometry Nodes object plus a hidden prototype, keeps clear of every camera, and supports `freeze_at_frame`. Build it AFTER the cameras.
  - `hide_inactive_zones` keys object `hide_render`; collection visibility can't be animated.
  - `add_stylized_clouds`, `add_striped_awning`.
- **VFX (`engine/vfx_helpers.py`):**
  - Helpers: `floating_hearts`, `music_notes`, `shock_marks`, `sparkle_burst`, `god_ray_beam`, `status_window` (native FONT text that auto-fits and faces the shot camera), `shockwave_ring`, `aura_glow`, `rain_streaks_fast`, `wet_ground_material`.
  - Everything is tagged `is_vfx`. `qa_gate` sees through it and never counts it as a body part, so check by eye that no VFX covers a face.
- **Cameras:**
  - Every move clamps to Z >= 0.4 (`CAM_MIN_Z`).
  - New moves: `add_orbit`, `add_topdown`, `add_low_angle(side_deg=)`, `follow_actor_face`. All key only inside the shot.
- **Audio:**
  - `trim_dead_pauses` cuts gaps over 0.25 s and keeps sample rate and channels. It runs before alignment; `run_voice(trim_pauses=True)` does that for you.
  - `voice="kokoro_rant"` = `asetrate*1.36, aresample, atempo 0.919`.
  - `auto_layer_micro_sfx` + `mix_micro_sfx`: whoosh.wav at -18 dB on fast cuts, ding/chime on reveals.
