---
name: studverse-r6-cinema
description: Direct, script, build, animate, render, and QA viral 2-minute Roblox R6 3D story Shorts for @studversetales matching and outperforming @SensBloxx using StudVerse V11.1 glTF-Native Hybrid (Blender 5.2.5 LTS authoring + RTX 4060 Three.js 5-minute renderer with 1:1 FaceDecal, scale-0 visibility, calibrated CSM lighting, and 5-second calibration gate; compatible with Claude Code and Antigravity). Enforces 5-year-old clarity with 20-to-40 emotional depth on every story. Use whenever writing a StudVerse script, planning shots, rigging pure R6 characters and 2D decal faces, building zero-placeholder hero props, lighting/exporting GLB for Three.js, running Gate-0.5 animatics, mixing voiceover/BGM/SFX, or generating 1-word Shorts captions.
---

# StudVerse R6 Cinema (V11.1 glTF-Native Hybrid Standard)

Production blueprint and directing standard for viral 9:16 Roblox R6 3D story Shorts (`1:45` to `2:15`, `~390-430` words) that pair cinematic semi-realistic PBR environments with iconic classic R6 blocky characters, glTF-native 2D decal faces, sculpted zero-placeholder hero props, dynamic spline camera choreography, storyteller narration, dynamic BGM dropouts, and 1-word captions.

**V11.1 glTF-Native Hybrid Architecture (Default on All New Shorts):**
- **Layer 1 (Blender 5.2.5 LTS Upstream Authoring):** Pure-R6 glTF-native rigs (`engine/gltf_r6_rig_v11.py`), acting (`engine/anim_library_v11.py`), sculpted hero props (`engine/hero_props_v11.py`), 25 CC0 Poly Haven PBR/HDRI/glTF assets (`tools/fetch_v11_assets.py`), and reusable Hub `.blend` sets.
- **Mandatory 5-Second Calibration Gate (Before Any Full New Episode):** Run `tools/test_v11_1_calibration.py` to generate `calib_compare.jpg` (top row Three.js, bottom row Blender) + a 5-second Three.js MP4 and confirm 1:1 Blender-to-Three.js parity (exposure, `FaceDecal` snaps, hair normals, scale-0 rain toggle, camera facing) before committing to full episode production.
- **Mandatory Gate 0.5 (~30s Full Motion Animatic):** Export `scene_v11.glb` + `v11_manifest.json` (`tools/export_v11_glb.py`) and render `qa/gate05_animatic.mp4` (`360x640`, 15 fps, full episode with audio + captions) + `qa/gate05_lookdev_quad.jpg` via `v11_renderer/render_v11.mjs --mode animatic` & `--mode gate05` (or `tools/render_gate05_animatic.py`). **ALWAYS STOP for visual sign-off before running `--mode full`.**
- **Layer 2 (5-Minute RTX 4060 Three.js Render):** Stream 1080x1920 @ 30 fps directly via `v11_renderer/render_v11.mjs --mode full` (ANGLE D3D11 GPU -> FFmpeg `image2pipe`, zero temp PNG bloat). Native Blender 5.2 `animation=True` 300-frame chunking remains the automatic fallback when Three.js is unavailable.

See `references/v11-hybrid-pipeline.md` for full CLI flags, export schema, calibration workflow, and fallback commands.

## When to Use

- Scripting a new concrete, high-emotion Roblox 3D story Short for `@studversetales`
- Building or upgrading an episode to V11.1 glTF-Native Hybrid rigs, sculpted props, and Three.js rendering
- Setting up pure R6 blocky characters, outfits, outward-normal UGC hair, and glTF-native 48-face `FaceDecal` planes
- Staging PBR world hubs, calibrated HDRI lighting, and zero-placeholder hero props (`hero_props_v11.py` + `fetch_v11_assets.py`)
- Directing spline cameras, word-locked hard cuts, visual eye-catchers, and snappy R6 animations (`anim_library_v11.py`)
- Running the 5-Second Calibration Gate, Gate-0.5 30-second motion animatics, look-dev quads, and Stage-3 pixel/audio QA audits

## Strict Episode Context Lock (Mandatory First Rule)

When the user invokes this skill after providing an episode context (an episode folder, `story.json`, `words.json`, script, cast Bible, audio stems, or look-dev references), treat that supplied episode context plus this skill as the **sole source of truth**:

- **Follow ONLY the Supplied Episode Context:** Build, animate, light, and render strictly what is defined in the active episode folder/prompt and this skill (`SKILL.md`, `references/*`, `scripts/*`, `assets/*`).
- **Zero Legacy or Cross-Episode Bleed:** Never pull characters, scripts, voiceovers, props, camera templates, or old pipeline rules from other episodes, `STILLPOINT`, or legacy V6/V7/V8/V10 repo scripts unless explicitly referenced inside the active episode's `story.json`.
- **Zero Unrequested Rewrites:** Never change the supplied script wording, word timings, shot boundaries, cast outfits, or carved sign text. If a supplied episode already includes `story.json`, `words.json`, mastered audio, or `.ass` captions, skip Steps 1–2 and start directly at Step 3 using those exact files verbatim.
- **Cross-Agent Portability (Claude Code + Antigravity):** Resolve all paths relative to the workspace root and use standard CLI tools (`python`, `node`, `npm`, `blender --background`, `ffmpeg`, `ffprobe`) with zero IDE-specific assumptions. Always visually inspect `calib_compare.jpg` and Gate-0.5 animatic & look-dev quad renders before starting full renders.

## The 4 Mandatory V11.1 glTF-Native Rules (1:1 Blender-to-Three.js Parity)

Every new episode MUST obey all four rules so Three.js matches Blender 1:1 with zero broken faces, blown-out bloom, invisible toggles, or flipped hair:

1. **Dedicated `FaceDecal` Plane (`engine/gltf_r6_rig_v11.py` -> `attach_gltf_face_decal()`):** Mount every character's 48-face `8x6` atlas on a dedicated `FaceDecal` mesh plane parented to the head with a **single `Principled BSDF`** shader (`Alpha` wired directly from the atlas texture). **NEVER** build Blender `Mix Shader` node trees for faces (glTF drops `Mix Shader` graphs on export).
2. **Scale-0 Visibility Toggles (`set_gltf_visibility()`):** Toggle rain, fog layers, and prop swaps using `CONSTANT` scale keyframes `(0, 0, 0)` (hidden) and `(1, 1, 1)` (visible). **NEVER** rely on Blender's `hide_render` or `hide_viewport` alone (glTF does not export `hide_render` tracks).
3. **Three.js-Owned Calibrated Lighting Rig:** Keep `export_lights=False` as the default in `tools/export_v11_glb.py` so raw Blender lamp wattages never overexpose Three.js. Let `v11_renderer` own calibrated shadows via built-in `three/addons/csm/CSM.js` (no external `three-csm` package), clamp material `emissiveIntensity <= 2.2`, lock subtle `UnrealBloomPass` (`strength = 0.08`, `radius = 0.25`, `threshold = 1.9`), and always store repo-relative `hdri_path` values in `v11_manifest.json`.
4. **Clean Hair Normals, Single Merged Clip & Baked Constraints:** Run `fix_ugc_hair_normals()` on every UGC hair mesh (creates a local mesh copy, recalculates consistent outward normals, and enforces `>= 300` vertices so Three.js backface culling never turns hair inside-out or low-poly). Export a **single merged scene animation clip** in `scene_v11.glb` and bake all world-space camera and rig constraints (`TRACK_TO`, `FOLLOW_PATH`) before export.

### V11.1 Hybrid Workspace Integration & Quality Guardrails

When running inside a StudVerse V11.1 workspace (`engine/`, `pipeline/`, `tools/`, `v11_renderer/`, `stories/`):
- **USE V11.1 HYBRID MODULES BY DEFAULT:** `engine/gltf_r6_rig_v11.py`, `engine/anim_library_v11.py`, `engine/hero_props_v11.py`, `engine/pbr_cinema_lib.py`, `engine/bl52_compat.py`, `tools/fetch_v11_assets.py`, `tools/export_v11_glb.py`, `tools/test_v11_1_calibration.py`, `tools/render_gate05_animatic.py`, `v11_renderer/render_v11.mjs`, `engine/qa_gate.py`, and `pipeline/stage3_pixel_audio_qa.py`.
- **STRICTLY OVERRIDE (Never Downgrade Quality):** NEVER use `assets/rigs/StudVerse_R15_Blocky_v1.blend` (R15) and NEVER use `assets/rigs/R6_Crowd_v1.blend` (`Roughness=0.6`, flat random color ramp, no face UV) for named heroes or foreground characters. Always build beveled cylindrical-head **Hero Pure-R6 rigs** (`Roughness=0.34`, `Coat Weight=0.20`, real `585x559` UV clothes, outward-normal UGC hair via `fix_ugc_hair_normals()`) with `attach_gltf_face_decal()` driving `assets/r6_decal_faces_v1/r6_decal_atlas_8x6.png` (`CONSTANT` UV snaps). `R6_Crowd_v1.blend` may only be used for distant background crowd silhouettes.
- **ZERO-PRIMITIVE HERO PROP RULE:** Never leave primitive placeholders (neon spheres, stick bikes, floating brick trains, flat triangle prisms, symmetrical cylinder bonfires) in any shot. Always use Poly Haven CC0 glTF props or `engine/hero_props_v11.py`.
- **REUSABLE HUB `.blend` RULE:** Save recurring town/world sets under `assets/hubs/<hub_name>.blend` and link/append them across episodes instead of rebuilding environments from scratch.

## Core Visual Identity (Why This Style Wins)

The viral hook is high-contrast juxtaposition: hyper-clean, iconic, chunky **R6 blocky Roblox characters** standing inside **cinematic, rich PBR 3D worlds** (wet specular cobbles, golden-hour coastal cliffs, rainy bus stops, vintage train platforms, warm wood interiors). Never dilute this contrast with skinny R15 noodle rigs, cube heads, primitive placeholder props, or flat untextured toy sets.

### Mandatory Cinema Environment & Asset Standard (V11.1 PBR + HDRI + CC0 Props)

Never ship untextured flat-color Python cubes, pitch-black ground planes, or glowing rectangular fog slabs:
1. **Auto-Fetch Real CC0 Library Once:** If `assets/cinema_library_manifest.json` is missing or incomplete, run `python tools/fetch_v11_assets.py` (downloads 8 Poly Haven 1K PBR texture sets, 5 2K `.exr` HDRIs, and 12 CC0 1K glTF props automatically) and verify with `python tools/fetch_v11_assets.py --verify`.
2. **Real Box-Projected PBR + HDRIs (`engine/pbr_cinema_lib.py`):** Texture all streets, archways, walls, roofs, cliffs, and timber with `make_pbr_material()` (real BaseColor + Roughness + Normal maps + `wet_puddle` specular masks; `export_v11_glb.py` auto-converts BOX projection to clean world-scale UVs for Three.js). Light every act with `set_hdri_world()` (`golden_sunset`, `storm_overcast`, `morning_sunrise`, `clear_day`, `twilight_night`) using repo-relative `hdri_path` entries so cobbles and shadows never crush to pitch black.
3. **Hero Props (`engine/hero_props_v11.py`) & Dressing (`import_polyhaven_prop()`):** Dress streets with Poly Haven 1K glTF props (`street_lamp`, `lantern`, `barrel`, `wooden_crate`, `cliff_rocks`, `plaza_bench`, `oil_lamp`, `fire_pit`, `firewood_log`, `wooden_table`, `wooden_chair`, `small_tree`) and build story-specific hero props via `hero_props_v11.py` (`build_stylized_cat`, `build_delivery_bicycle`, `build_vintage_train_car`, `build_station_canopy`, `build_faceted_prism`, `build_organic_bonfire`).
4. **0-Cost Mist Pass & Scale-0 VFX:** Use `set_gltf_visibility()` for rain/fog/prop swaps and manifest `world_tracks` / `vfx_tracks` in Three.js V11.1 (with `setup_cinema_compositor()` in Blender fallback mode). Never use flat glowing rectangular fog boxes.
5. **Cinematic `qa_gate.py` Flags & Bold Captions:** Use `"type": "sign_only" | "establishing" | "aerial" | "prop_insert"` (or `"allow_no_actor": true`) on non-actor shots, `"type": "macro_closeup"` on tight close-ups, and always pass `:fontsdir=assets/fonts` to FFmpeg `ass=` so `assets/fonts/Montserrat-Bold.ttf` renders cleanly.

## Step 1: Story & Script — "5-Year-Old Clarity, 20-to-40 Emotional Depth"

### CRITICAL STORY MANDATE (Non-Negotiable Gate Before Any Scripting)

Every `@studversetales` script MUST pass all three tests before a single voice line or scene is built:

1. **Zero-Confusion 5-Year-Old Test:** Any 5-year-old must understand the core situation, who wants what, and what happens in every shot within **3 seconds**. Anchor every episode in **concrete, everyday human stakes** — a broken watch, a stolen lunch, a lost dog, a bully vs. a quiet kid, a rainstorm bus seat, or a promise to a parent.
   - **STRICTLY BANNED:** Abstract, convoluted, or cryptic metaphors (such as "sky lantern rings", "magical crystal prisms reflecting in puddles", or multi-layer fantasy lore that requires narration gymnastics to explain). If a viewer has to rewind to understand what an object means, cut it and replace it with an unmistakable real-world stake.
2. **20-to-40 Adult Hook (Pixar Double-Layer):** Underneath the crystal-clear surface story, embed genuine **human dignity, quiet sacrifice, sharp irony, or earned karma/reversal** so adults aged 20–40 feel a real emotional punch and rewatch or share the Short.
3. **Visual-First Storytelling (Mute Test):** Every beat must read with the **sound completely muted** — unmistakable silhouettes, bold everyday props, clear 2D R6 facial expressions, and 1-sentence-per-beat visual cause-and-effect.

### The 10-Beat Viral Story Formula

Write an original `~390-430` word first-person storyteller script (`1:50` to `2:15` at `175-195` WPM) that locks the 5-Year-Old Clarity / 20-to-40 Emotional Depth mandate onto a tight tension curve:

1. **Hook (`0:00-0:07`):** Open on frame 1 with an immediately readable concrete situation and stakes over the widest, most kinetic moving shot of the video.
2. **Living World Details (`0:07-0:22`):** 2–3 grounded daily-life details and 1 tiny visual joke so viewers immediately bond with the protagonist and setting before trouble hits.
3. **The Clear Rule or Promise (`0:22-0:27`):** State the central rule, boundary, or promise in 4–6 child-simple words and show it simultaneously on a readable physical sign, note, or prop in the 3D scene.
4. **The Early Clue (`0:27-0:33`):** Plant one simple, unmistakable visual detail or omen that stays open for 30–45 seconds before paying off.
5. **The Underdog (`0:33-0:42`):** Introduce our `@studversetales` protagonist and the quiet habit, kindness, or overlooked skill others dismiss or mock.
6. **The Ordinary Gift (`0:42-0:52`):** A parent, grandparent, or friend gives a concrete everyday object or short line of advice before anything goes wrong (must be planted before `0:50`).
7. **Halfway Twist (`0:55-1:15`, at `45-51%` runtime):** The stakes snap into crisis; trigger an immediate Act-2 lighting/weather/color palette flip and apply the Rule of Three (two obvious or selfish attempts fail).
8. **The Low Point (`1:15-1:28`):** One devastating 2–3 second failure or sacrifice beat where the hero looks beaten, paired with a sharp BGM dropout.
9. **The Earned Reversal (`1:28-1:58`):** The overlooked habit/kindness and the ordinary gift pay off in a clear, visually unmistakable climax as music swells back in — delivering the adult emotional punch.
10. **The "Now" Payoff Ending (`1:58-2:15`):** Never end abruptly on the peak action. Show the human aftermath, rewrite or mirror the Beat 3 sign/prop, turn the earlier slight into quiet dignity or earned karma, and echo Beat 1's visual frame.

Include 3–5 **vocalized SFX beats** spoken by the narrator (`"BOOM!"`, `"WHOOSH!"`, `"SPLAT!"`, `"CRACK!"`, `"SLAM!"`) as standalone punch lines where they fit the physical action naturally.

## Step 2: Generate Voice and Word Timings First

Audio is the master clock. Never animate before locking final voice timestamps.

1. Generate the narration with a warm, crisp, youthful male storyteller voice (`175-195` WPM, earnest adventure cadence, zero dead air at `0:00`, intentional `0.25-0.45s` breath pauses right before reveals).
2. Run `faster-whisper` word-level alignment to output `words.json` with exact `start` and `end` timestamps for every spoken word.
3. Land every shot cut on an exact word boundary, leading visual punchlines by `0.3-0.5s` so the viewer's eye registers a prop or sign right before the narrator names it.

See `references/audio-caption-spec.md` for local $0/mo voice parameters, BGM dropout envelopes, foley layering, and 1-word ASS caption specs.

## Step 3: Build Pure R6 Characters, Outward-Normal Hair & glTF-Native 48-Face Decals

Strict R6 and glTF-native lock across the entire cast and crowd:

- **Rig:** Use the official **Roblox Starter Blocky R6 Rig** in native `1 BU = 1 stud, +Y forward` scale (cylindrical beveled head, `2x1x2` torso, `1x1x2` arms and legs). Never use R15 rigs, cube heads, or 3D glued chest slabs.
- **Hero Silhouette:** Keep our `@studversetales` protagonist visually unmistakable in `0.2s` cuts and thumbnails with high-contrast signature outerwear and consistent head/hair geometry across every episode.
- **Materials & Hair Normals:** Apply real `585x559` Roblox UV shirt/pants textures and real UGC `.glb` hair meshes processed through **`fix_ugc_hair_normals()`** (local copy + consistent outward normals + `>= 300` verts). Set body plastic PBR to `Roughness 0.34`, `Coat Weight 0.20`, `Specular 0.50`, converting sRGB hex values to linear space so outfits stay rich and saturated.
- **glTF-Native 48-Face 2D Decal System (`engine/gltf_r6_rig_v11.py`):** Attach faces using **`attach_gltf_face_decal()`** — a dedicated `FaceDecal` mesh plane with a single `Principled BSDF` shader reading `assets/r6_decal_faces_v1/r6_decal_atlas_8x6.png` (`8` classic Roblox R6 emotions: `neutral`, `happy`, `angry`, `sad`, `shocked`, `void_awe`, `strain`, `smug` x `6` mouth states: `idle`, `closed`, `open_mid`, `wide_smile`, `round_o`, `shout_big`). Never use Blender `Mix Shader` trees for faces.
- **Zero Narrator Lip-Sync Rule:** Drive facial acting via `anim_library_v11.snap_expression_beats()` using **beat-locked `CONSTANT` expression snaps** (`shocked_round_o`, `void_awe_idle`, `strain_idle`, `happy_idle`). NEVER flap a character's mouth during first-person narrator voiceover or narrator-quoted lines; reserve stepped `CONSTANT` Rhubarb viseme swaps strictly for direct in-scene dialogue.

## Step 4: Stage PBR Worlds, Hero Props, Scale-0 VFX & Calibrated Act-2 Lighting

Build rich 3D locations with horizon enclosure, depth layers, zero-placeholder hero props, and living R6 crowds (8–25 varied extras):

- **Eye-Catchers Every 2–4 Seconds:** Plant readable diegetic 3D signs (rewritten or mirrored at the ending), unmistakable everyday Chekhov's props built via `hero_props_v11.py` / `fetch_v11_assets.py`, and clean 3D diegetic VFX (rain sheets, puddle splashes, steam, warm lamplight) toggled via `set_gltf_visibility()` (`CONSTANT` scale `(0,0,0)` / `(1,1,1)`).
- **Calibrated Three.js-Owned Lighting & Act-2 Flip:** Author warm golden-hour or crisp daylight HDRIs (`golden_sunset`, `clear_day`, `morning_sunrise`) for Act 1, then execute a bold **Act-2 color flip** at the 45–51% twist (`storm_overcast`, `twilight_night`, rain), returning to warm golden light in Beat 10. Export with `export_lights=False` default so Three.js owns calibrated `CSM.js` shadows, clamped `emissiveIntensity <= 2.2`, subtle `UnrealBloomPass 0.08/0.25/1.9`, and repo-relative `hdri_path`.
- **Face Fill Rule (Blender Fallback Mode):** When rendering in Blender fallback mode, parent a subtle per-character face fill light to each hero rig (never animate one global lamp across shots with Bezier curves, which causes mid-shot exposure plunges).
- **Render Sharpness:** Lock `scene.render.use_motion_blur = False` globally so hard cuts and 2D face UV swaps are 100% crisp with zero double-exposure ghosting.

See `references/blender52-r6-specs.md` and `references/v11-hybrid-pipeline.md` for exact Blender 5.2.5 LTS & Three.js V11.1 specs.

## Step 5: Direct Spline Cameras, Hard Cuts, and Snappy R6 Motion (`anim_library_v11.py`)

Zero static cameras, zero cheesy wipe transitions, zero frozen mannequins, zero primitive glides:

- **100% Animated Spline Cameras (`build_spline_camera` + `check_camera_los`):** Every shot gets deliberate motion with `f0 - 1` velocity pre-roll (zero 1-frame cut-boundary holds or Bezier flat-spot stalls) and build-time raycast LOS verification. Bake all `TRACK_TO` and `FOLLOW_PATH` constraints into world-space keyframes before GLB export.
- **Hard Cuts Only:** Cut cleanly on exact word boundaries every `1.5-2.5s` in action/setup (`2.5-3.2s` for awe/emotional reveals). Connect shots via physical action continuity.
- **Three Blender Animation Laws:**
  1. Never put a keyframe on the cut frame itself; end every previous keyframe 1 frame early (`CONSTANT` camera/visibility switches).
  2. Place the camera on the `+Y` face side of the speaking/reacting character (face yaw `<= 45 deg`).
  3. Match keyframe interpolation on riders and vehicles/props (use `r6_cycle_bike()` with distance-driven wheel & crank rotation so characters never slide off bikes, buses, ledges, or ladders).
- **Snappy R6 Acting (`POSE_V11`, `r6_locomotion_cycle`, `add_living_idle`, `pose_with_anticipation`):** Drive every beat with a clear physical verb, anatomically valid bent-knee kneels (`KNEEL_DROP = 0.65`), double-frequency sprint bounce, torso counter-twist, anticipation-overshoot-settle, and living breathing idles.

## Step 6: Calibrate, Export GLB, Pass Gate-0.5 Animatic, and Render Full V11.1

1. **Mandatory 5-Second Calibration Gate (First Run / Before Any Full New Episode):**
   - Run `python tools/test_v11_1_calibration.py` to build a 150-frame pure R6 test scene (`FaceDecal` plane, 4 expression snaps, fixed hair normals, scale-0 rain in frames 75–150, spline camera), export `calib_v11.glb`, render 4 Blender + 4 Three.js frames + a 5-second Three.js MP4, and stitch `calib_compare.jpg`.
   - Visually verify `calib_compare.jpg` confirms 1:1 parity before proceeding to full episode production.
2. **Audio Mix (Stereo, `-14 LUFS`, `-1.0 dBTP`):** Normalize dialog stem first (`-15 LUFS`), lay one cohesive cinematic piano/orchestral BGM bed (`-22 LUFS` under voice, sharp `2-3s` dropout at the Low Point, triumphant swell at Beat 9), and layer real organic foley SFX per visual action.
3. **1-Word Captions:** Render bold `Montserrat-Bold.ttf` single-word captions (white fill, thick black outline, subtle drop shadow, `MarginV` at `65-70%` height, `80ms` `108% -> 100%` pop-in, gold/red accent on twist/power/SFX words).
4. **Export to V11.1 glTF-Native Hybrid (`tools/export_v11_glb.py`):** Export `scene_v11.glb` (single merged animation clip, `export_lights=False`, baked `TRACK_TO`/`FOLLOW_PATH` constraints) + `v11_manifest.json` (repo-relative `hdri_path`, `camera_cuts`, `face_tracks`, `world_tracks`, `vfx_tracks`).
5. **MANDATORY Gate-0.5 Motion Animatic + Look-Dev Quad (~30s) — STOP FOR SIGN-OFF:**
   - Run `v11_renderer/render_v11.mjs --mode animatic` (360x640, 15 fps full-length moving preview with audio + captions) and `--mode gate05` (1080x1920 look-dev quad) — or `python tools/render_gate05_animatic.py stories/<ep>`.
   - Verify: zero primitive placeholders, flush prop contact, bent-knee kneels & bouncing sprints, zero narrator lip-sync, crisp `FaceDecal` snaps, outward hair normals, clean scale-0 rain/prop toggles, continuous spline camera motion, exact word-boundary cuts, vibrant saturation (`>= 42%` HSV mean), stable luminance (`<= 18` levels swing), and clean stereo audio.
   - **STOP and present `qa/gate05_animatic.mp4` + `qa/gate05_lookdev_quad.jpg` for user visual sign-off before running `--mode full`.**
6. **Full 5-Minute V11.1 Render & Stage-3 QA:** After sign-off, run `node v11_renderer/render_v11.mjs --mode full` (or Blender 5.2 `animation=True` 300-frame chunk fallback) and verify with `pipeline/stage3_pixel_audio_qa.py`.

See `references/sensblox-frame-study.md` for the full frame-by-frame evidence behind every rule.

## Gotchas

- Never start a full new episode without passing the **5-Second Calibration Gate** (`tools/test_v11_1_calibration.py` -> `calib_compare.jpg`) and never launch `--mode full` without passing the **Gate-0.5 30-second motion animatic**.
- Never use Blender `Mix Shader` node trees for R6 faces; always use `engine/gltf_r6_rig_v11.py` `attach_gltf_face_decal()` (`FaceDecal` plane + single `Principled BSDF` + `8x6` atlas).
- Never rely on `hide_render` alone for rain, fog, or prop swaps; always use `set_gltf_visibility()` with `CONSTANT` scale `(0,0,0)` / `(1,1,1)` keyframes.
- Never export raw Blender lights into Three.js (`export_lights=False` default) or leave `emissiveIntensity > 2.2`; keep Three.js `CSM.js` shadows and `UnrealBloomPass 0.08/0.25/1.9` calibrated.
- Never skip `fix_ugc_hair_normals()` on UGC hair meshes or forget to bake `TRACK_TO`/`FOLLOW_PATH` constraints into a single merged glTF animation clip.
- Never write cryptic, abstract, or lore-heavy scripts that fail the **5-Year-Old Test**; every episode must have concrete everyday stakes that read cleanly with the sound muted and hit 20-to-40 adults emotionally.
- Never use primitive spheres, cylinders, or cubes for hero props, never flap character mouths on first-person narrator-quoted lines, never use R15 rigs, never enable motion blur with hard cuts/UV snaps, and never modify Windows GPU registry settings (HAGS/TDR).
