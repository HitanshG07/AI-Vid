---
name: studverse-r6-cinema
description: Direct, script, build, animate, render, and QA viral 2-minute Roblox R6 3D story Shorts for @studversetales matching and outperforming the @SensBloxx cinematic benchmark using the StudVerse V11 Hybrid pipeline (Blender 5.2.5 LTS upstream authoring + RTX 4060 Three.js 5-minute cinema rendering, with native Blender animation=True fallback; compatible with Claude Code and Antigravity; strictly follows only the active supplied episode context). Use whenever the user asks to write a StudVerse story script, plan a shot list, set up pure R6 characters and 2D decal faces, build zero-placeholder hero props, design semi-realistic PBR environments, light or color-grade a Roblox Short, choreograph spline cameras and snappy R6 animations, run Gate-0.5 30-second motion animatics, export GLB for Three.js rendering, mix storyteller voiceover with BGM dropouts and foley SFX, or generate 1-word Shorts captions.
---

# StudVerse R6 Cinema (V11 Hybrid Standard)

Production blueprint and directing standard for viral 9:16 Roblox R6 3D story Shorts (`1:45` to `2:15`, `~390-430` words) that combine cinematic semi-realistic PBR environments with iconic classic R6 blocky characters, crisp 2D decal faces, sculpted zero-placeholder hero props, dynamic spline camera choreography, storyteller narration, dynamic BGM dropouts, and 1-word captions.

**V11 Hybrid Architecture (Default on Ep021 & All Future Shorts):**
- **Layer 1 (Blender 5.2.5 LTS Upstream Authoring):** Pure-R6 acting (`engine/anim_library_v11.py`), sculpted hero props (`engine/hero_props_v11.py`), 25 CC0 Poly Haven PBR/HDRI/glTF assets (`tools/fetch_v11_assets.py`), and reusable Hub `.blend` sets.
- **Mandatory Gate 0.5 (~30s Full Motion Animatic):** Export `scene_v11.glb` + `v11_manifest.json` (`tools/export_v11_glb.py`) and render `qa/gate05_animatic.mp4` (`360x640`, 15 fps, full episode with audio + captions) + `qa/gate05_lookdev_quad.jpg` via `v11_renderer/render_v11.mjs --mode animatic` & `--mode gate05` (or `tools/render_gate05_animatic.py`). **ALWAYS STOP for visual sign-off before running `--mode full`.**
- **Layer 2 (5-Minute RTX 4060 Three.js Render):** Stream 1080x1920 @ 30 fps directly via `v11_renderer/render_v11.mjs --mode full` (ANGLE D3D11 GPU -> FFmpeg `image2pipe`, zero temp PNG bloat). Native Blender 5.2 `animation=True` 300-frame chunking remains the automatic fallback when Three.js is unavailable.

See `references/v11-hybrid-pipeline.md` for full CLI flags, export schema, and fallback commands.

## When to Use

- Scripting a new "In this world..." or high-stakes Roblox 3D story Short for `@studversetales`
- Upgrading an existing episode (e.g., Ep021) to V11 Hybrid acting, sculpted props, and Three.js rendering
- Building or dressing pure R6 blocky characters, outfits, UGC hair, and 48-face 2D decal atlases
- Staging PBR world hubs, HDRI lighting, and zero-placeholder hero props (`hero_props_v11.py` + `fetch_v11_assets.py`)
- Directing spline cameras, word-locked hard cuts, visual eye-catchers, and snappy R6 animations (`anim_library_v11.py`)
- Running Gate-0.5 30-second motion animatics, look-dev quads, and Stage-3 pixel/audio QA audits

## Strict Episode Context Lock (Mandatory First Rule)

When the user invokes this skill after providing an episode context (an episode folder, `story.json`, `words.json`, script, cast Bible, audio stems, or look-dev references), treat that supplied episode context plus this skill as the **sole source of truth**:

- **Follow ONLY the Supplied Episode Context:** Build, animate, light, and render strictly what is defined in the active episode folder/prompt and this skill (`SKILL.md`, `references/*`, `scripts/*`, `assets/*`).
- **Zero Legacy or Cross-Episode Bleed:** Never pull characters, scripts, voiceovers, props, camera templates, or old pipeline rules from other episodes, `STILLPOINT`, or legacy V6/V7/V8 repo scripts unless explicitly referenced inside the active episode's `story.json`.
- **Zero Unrequested Rewrites:** Never change the supplied script wording, word timings, shot boundaries, cast outfits, or carved sign text. If a supplied episode already includes `story.json`, `words.json`, mastered audio, or `.ass` captions, skip Steps 1–2 and start directly at Step 3 using those exact files verbatim.
- **Cross-Agent Portability (Claude Code + Antigravity):** Resolve all paths relative to the workspace root and use standard CLI tools (`python`, `node`, `npm`, `blender --background`, `ffmpeg`, `ffprobe`) with zero IDE-specific assumptions. Always visually inspect Gate-0.5 animatic & look-dev quad renders before starting full renders.

### V11 Hybrid Workspace Integration & Quality Guardrails

When running inside a StudVerse V10/V11 workspace (`engine/`, `pipeline/`, `tools/`, `v11_renderer/`, `stories/`):
- **USE V11 HYBRID MODULES BY DEFAULT:** `engine/anim_library_v11.py`, `engine/hero_props_v11.py`, `engine/pbr_cinema_lib.py`, `engine/bl52_compat.py`, `tools/fetch_v11_assets.py`, `tools/export_v11_glb.py`, `tools/render_gate05_animatic.py`, `v11_renderer/render_v11.mjs`, `engine/qa_gate.py`, and `pipeline/stage3_pixel_audio_qa.py`.
- **STRICTLY OVERRIDE (Never Downgrade Quality):** NEVER use `assets/rigs/StudVerse_R15_Blocky_v1.blend` (R15) and NEVER use `assets/rigs/R6_Crowd_v1.blend` (`Roughness=0.6`, flat random color ramp, no face UV) for named heroes or foreground characters. Always build beveled cylindrical-head **Hero Pure-R6 rigs** (`Roughness=0.34`, `Coat Weight=0.20`, real `585x559` UV clothes, UGC hair) driven by `assets/r6_decal_faces_v1/r6_decal_atlas_8x6.png` (`CONSTANT` UV snaps). `R6_Crowd_v1.blend` may only be used for distant background crowd silhouettes.
- **ZERO-PRIMITIVE HERO PROP RULE:** Never leave primitive placeholders (neon spheres, stick bikes, floating brick trains, flat triangle prisms, symmetrical cylinder bonfires) in any shot. Always use Poly Haven CC0 glTF props or `engine/hero_props_v11.py`.
- **REUSABLE HUB `.blend` RULE:** Save recurring town/world sets under `assets/hubs/<hub_name>.blend` and link/append them across episodes instead of rebuilding environments from scratch.

## Core Visual Identity (Why This Style Wins)

The viral hook is high-contrast juxtaposition: hyper-clean, iconic, chunky **R6 blocky Roblox characters** standing inside **cinematic, rich PBR 3D worlds** (wet specular cobbles, golden-hour coastal cliffs, glowing volumetric reefs, vintage train platforms, warm wood interiors). Never dilute this contrast with skinny R15 noodle rigs, cube heads, primitive placeholder props, or flat untextured toy sets.

### Mandatory Cinema Environment & Asset Standard (V11 PBR + HDRI + CC0 Props)

Never ship untextured flat-color Python cubes, pitch-black ground planes, or glowing rectangular fog slabs:
1. **Auto-Fetch Real CC0 Library Once:** If `assets/cinema_library_manifest.json` is missing or predates V11, run `python tools/fetch_v11_assets.py` (downloads 8 Poly Haven 1K PBR texture sets, 5 2K `.exr` HDRIs, and 12 CC0 1K glTF props automatically).
2. **Real Box-Projected PBR + HDRIs (`engine/pbr_cinema_lib.py`):** Texture all streets, archways, walls, roofs, cliffs, and timber with `make_pbr_material()` (real BaseColor + Roughness + Normal maps + `wet_puddle` specular masks; `export_v11_glb.py` auto-converts BOX projection to clean world-scale UVs for Three.js). Light every act with `set_hdri_world()` (`golden_sunset`, `storm_overcast`, `morning_sunrise`, `clear_day`, `twilight_night`) so cobbles and shadows never crush to pitch black.
3. **Hero Props (`engine/hero_props_v11.py`) & Dressing (`import_polyhaven_prop()`):** Dress streets with Poly Haven 1K glTF props (`street_lamp`, `lantern`, `barrel`, `wooden_crate`, `cliff_rocks`, `plaza_bench`, `oil_lamp`, `fire_pit`, `firewood_log`, `wooden_table`, `wooden_chair`, `small_tree`) and build story-specific hero props via `hero_props_v11.py` (`build_stylized_cat`, `build_delivery_bicycle`, `build_vintage_train_car`, `build_station_canopy`, `build_faceted_prism`, `build_organic_bonfire`).
4. **0-Cost Mist Pass & Fast Volumetrics:** Use `setup_cinema_compositor()` in Blender fallback mode and manifest `world_tracks` / `vfx_tracks` in Three.js V11. Never use flat glowing rectangular fog boxes.
5. **Cinematic `qa_gate.py` Flags & Bold Captions:** Use `"type": "sign_only" | "establishing" | "aerial" | "prop_insert"` (or `"allow_no_actor": true`) on non-actor shots, `"type": "macro_closeup"` on tight close-ups, and always pass `:fontsdir=assets/fonts` to FFmpeg `ass=` so `assets/fonts/Montserrat-Bold.ttf` renders cleanly.

## Step 1: Lock the 10-Beat Viral Story Formula

Write an original `~390-430` word first-person kid-narrator script (`1:50` to `2:15` at `175-195` WPM). Never copy another channel's plot; copy the structural tension curve:

1. **Hook (`0:00-0:07`):** Open on frame 1 with `"In this world..."` and one immediately visual magical premise over the widest, most kinetic moving shot of the video.
2. **Living World Details (`0:07-0:22`):** `"You see..."` followed by 2-3 playful daily-life details and 1 tiny visual joke (so viewers care about the town before danger hits).
3. **The One Rule (`0:22-0:27`):** `"And there's only one rule..."` stated in 4-6 child-simple words and shown simultaneously on a giant readable physical sign in the 3D scene.
4. **The Omen (`0:27-0:33`):** `"But here's the weird part..."` planting an unanswered visual mystery that stays open for 30-45 seconds.
5. **The Underdog (`0:33-0:42`):** `"My name is..."` introducing our recurring `@studversetales` hero and the "useless" trait or hobby other kids mock.
6. **The Gift (`0:42-0:52`):** A parent or grandparent gives an ordinary object or piece of advice before anything goes wrong (must be planted before `0:50`).
7. **Halfway Twist (`0:55-1:15`, at `45-51%` runtime):** The wonder itself becomes the disaster; trigger an immediate Act-2 lighting/color palette flip and apply the Rule of Three (two strong/obvious solutions fail).
8. **The Low Point (`1:15-1:28`):** One devastating 2-3 second failure beat where the hero tries and fails, paired with a sharp BGM dropout.
9. **The Trait Saves Everyone (`1:28-1:58`):** The mocked trait and gifted saying/object combine in the largest wide-scale spectacle shot of the Short as music swells back in.
10. **The "Now" New-Rule Ending (`1:58-2:15`):** Never end on the explosion. Show how the world changed, rewrite the physical Rule Sign from Beat 3, turn the insult into a badge of honor, and echo Beat 1's visual frame.

Include 3-5 **vocalized SFX beats** spoken by the narrator (`"BOOM!"`, `"WHOOSH!"`, `"SPLAT!"`, `"BWAAAAAAAH!"`, `"TSSSSSSS!"`) as standalone punch lines.

## Step 2: Generate Voice and Word Timings First

Audio is the master clock. Never animate before locking final voice timestamps.

1. Generate the narration with a warm, crisp, youthful male storyteller voice (`175-195` WPM, earnest adventure cadence, zero dead air at `0:00`, intentional `0.25-0.45s` breath pauses right before reveals).
2. Run `faster-whisper` word-level alignment to output `words.json` with exact `start` and `end` timestamps for every spoken word.
3. Land every shot cut on an exact word boundary, leading visual punchlines by `0.3-0.5s` so the viewer's eye registers a prop or sign right before the narrator names it.

See `references/audio-caption-spec.md` for local $0/mo voice parameters, BGM dropout envelopes, foley layering, and 1-word ASS caption specs.

## Step 3: Build Pure R6 Characters and 48-Face Decals

Strict R6 lock across the entire cast and crowd:

- **Rig:** Use the official **Roblox Starter Blocky R6 Rig** in native `1 BU = 1 stud, +Y forward` scale (cylindrical beveled head, `2x1x2` torso, `1x1x2` arms and legs). Never use R15 rigs, cube heads, or 3D glued chest slabs.
- **Hero Silhouette:** Keep our `@studversetales` protagonist visually unmistakable in `0.2s` cuts and thumbnails with high-contrast signature outerwear and consistent head/hair geometry across every episode.
- **Materials:** Apply real `585x559` Roblox UV shirt/pants textures and real UGC `.glb` hair meshes. Set body plastic PBR to `Roughness 0.34`, `Coat Weight 0.20`, `Specular 0.50`, converting sRGB hex values to linear space so outfits stay rich and saturated.
- **48-Face 2D Decal System:** Run `scripts/build_r6_decal_faces.py` (or load `assets/r6_decal_atlas_8x6.png` and `assets/face_manifest.json`) for 8 classic Roblox R6 emotions (`neutral`, `happy`, `angry`, `sad`, `shocked`, `void_awe`, `strain`, `smug`) x 6 mouth states (`idle`, `closed`, `open_mid`, `wide_smile`, `round_o`, `shout_big`).
- **Zero Narrator Lip-Sync Rule:** Drive facial acting via `anim_library_v11.snap_expression_beats()` using **beat-locked `CONSTANT` expression snaps** (`shocked_round_o`, `void_awe_idle`, `strain_idle`, `happy_idle`). NEVER flap a character's mouth during first-person narrator voiceover or narrator-quoted lines; reserve stepped `CONSTANT` Rhubarb viseme swaps strictly for direct in-scene dialogue.

## Step 4: Stage PBR Worlds, Hero Props, Eye-Catchers & Act-2 Lighting

Build rich 3D locations with horizon enclosure, depth layers, zero-placeholder hero props, and living R6 crowds (8-25 varied extras):

- **Eye-Catchers Every 2-4 Seconds:** Plant readable diegetic 3D signs (`NEVER LET THE RING GO DARK`, rewritten at the ending), Chekhov's props built via `hero_props_v11.py` / `fetch_v11_assets.py`, and 3D diegetic VFX (expanding golden sound rings, glowing lantern rings, geological cutaways, steam/rain/prism beams).
- **Lighting and Color Grading:** Use warm golden-hour or crisp HDRI sunlight (`Sun` key + sky fill) for Act 1 wonder, then execute a bold **Act-2 color flip** at the 45-51% twist (storm overcast, fog wall, volcanic ash, or abyssal blue), returning to warm golden light in Beat 10.
- **Face Fill Rule:** Parent a subtle per-character face fill light to each hero rig (never animate one global lamp across shots with Bezier curves, which causes mid-shot exposure plunges).
- **Render Sharpness:** Lock `scene.render.use_motion_blur = False` globally so hard cuts and 2D face UV swaps are 100% crisp with zero double-exposure ghosting.

See `references/blender52-r6-specs.md` and `references/v11-hybrid-pipeline.md` for exact Blender 5.2.5 LTS & Three.js V11 specs.

## Step 5: Direct Spline Cameras, Hard Cuts, and Snappy R6 Motion (`anim_library_v11.py`)

Zero static cameras, zero cheesy wipe transitions, zero frozen mannequins, zero primitive glides:

- **100% Animated Spline Cameras (`build_spline_camera` + `check_camera_los`):** Every shot gets deliberate motion with `f0 - 1` velocity pre-roll (zero 1-frame cut-boundary holds or Bezier flat-spot stalls) and build-time raycast LOS verification.
- **Hard Cuts Only:** Cut cleanly on exact word boundaries every `1.5-2.5s` in action/setup (`2.5-3.2s` for awe/mystery reveals). Connect shots via physical action continuity.
- **Three Blender Animation Laws:**
  1. Never put a keyframe on the cut frame itself; end every previous keyframe 1 frame early (`CONSTANT` camera/visibility switches).
  2. Place the camera on the `+Y` face side of the speaking/reacting character (face yaw `<= 45 deg`).
  3. Match keyframe interpolation on riders and vehicles/props (use `r6_cycle_bike()` with distance-driven wheel & crank rotation so characters never slide off bikes, boats, ledges, or ladders).
- **Snappy R6 Acting (`POSE_V11`, `r6_locomotion_cycle`, `add_living_idle`, `pose_with_anticipation`):** Drive every beat with a clear physical verb, anatomically valid bent-knee kneels (`KNEEL_DROP = 0.65`), double-frequency sprint bounce, torso counter-twist, anticipation-overshoot-settle, and living breathing idles.

## Step 6: Export GLB, Pass Mandatory Gate-0.5 Animatic, and Render Full V11

1. **Audio Mix (Stereo, `-14 LUFS`, `-1.0 dBTP`):** Normalize dialog stem first (`-15 LUFS`), lay one cohesive cinematic piano/orchestral BGM bed (`-22 LUFS` under voice, sharp `2-3s` dropout at the Low Point, triumphant swell at Beat 9), and layer real organic foley SFX per visual action.
2. **1-Word Captions:** Render bold `Montserrat-Bold.ttf` single-word captions (white fill, thick black outline, subtle drop shadow, `MarginV` at `65-70%` height, `80ms` `108% -> 100%` pop-in, gold/red accent on twist/power/SFX words).
3. **Export to V11 Hybrid (`tools/export_v11_glb.py`):** Export `scene_v11.glb` + `v11_manifest.json` from the final `.blend`.
4. **MANDATORY Gate-0.5 Motion Animatic + Look-Dev Quad (~30s) — STOP FOR SIGN-OFF:**
   - Run `v11_renderer/render_v11.mjs --mode animatic` (360x640, 15 fps full-length moving preview with audio + captions) and `--mode gate05` (1080x1920 look-dev quad) — or `python tools/render_gate05_animatic.py stories/<ep>`.
   - Verify: zero primitive placeholders, flush prop contact (cat perch, bike tires, train rails), bent-knee kneels & bouncing sprints, zero narrator lip-sync, continuous spline camera motion, exact word-boundary cuts, vibrant saturation (`>= 42%` HSV mean), stable luminance (`<= 18` levels swing), and clean stereo audio.
   - **STOP and present `qa/gate05_animatic.mp4` + `qa/gate05_lookdev_quad.jpg` for user visual sign-off before running `--mode full`.**
5. **Full 5-Minute V11 Render & Stage-3 QA:** After sign-off, run `node v11_renderer/render_v11.mjs --mode full` (or Blender 5.2 `animation=True` 300-frame chunk fallback) and verify with `pipeline/stage3_pixel_audio_qa.py`.

See `references/sensblox-frame-study.md` for the full frame-by-frame evidence behind every rule.

## Gotchas

- Never skip the Gate-0.5 30-second motion animatic before launching a full render; static quads alone miss floating feet, broken kneels, narrator mouth-flap, and camera stalls.
- Never use primitive spheres, cylinders, or cubes for hero props (cats, bicycles, trains, prisms, bonfires); always use `engine/hero_props_v11.py` or Poly Haven CC0 glTF props from `tools/fetch_v11_assets.py`.
- Never flap character mouths on first-person narrator-quoted lines; use `anim_library_v11.snap_expression_beats()` with `CONSTANT` UV snaps.
- Never use R15 rigs or Blender primitive cubes for characters; always use the beveled cylindrical-head R6 Starter Blocky Rig.
- Never turn on motion blur when using hard camera cuts or `CONSTANT` UV face swaps; motion blur smears cut frames and creates double-mouth ghosts.
- Never modify Windows GPU registry settings (HAGS/TDR) on a gaming laptop; use Three.js V11 (`render_v11.mjs`) or Blender 5.2 `300`-frame chunking for stable VRAM usage.
