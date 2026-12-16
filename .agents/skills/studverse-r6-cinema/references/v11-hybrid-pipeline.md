# StudVerse V11.1 glTF-Native Hybrid Cinema Pipeline (Blender 5.2 Authoring -> RTX 4060 Three.js Rendering)

StudVerse V11.1 glTF-Native Hybrid splits production into two clean layers with **1:1 Blender-to-Three.js visual parity**, so every 2-minute 9:16 Roblox R6 Short achieves @SensBloxx-grade acting, props, and lighting while cutting full GPU render time from ~90 minutes down to **~5 minutes** on a local RTX 4060 8 GB laptop (backed by a **5-Second Calibration Gate** before new episodes and a **~25–30 second** Gate-0.5 full-length motion animatic before final render).

---

## 0. The 4 Mandatory V11.1 glTF-Native Rules (Why Three.js Matches Blender 1:1)

Every episode builder, rig, prop, and export MUST enforce these four rules so zero visual regressions slip across the Blender -> glTF -> Three.js bridge:

1. **Dedicated `FaceDecal` Plane (`engine/gltf_r6_rig_v11.py` -> `attach_gltf_face_decal()`):**
   - Attach every character's 48-face `8x6` decal atlas (`assets/r6_decal_faces_v1/r6_decal_atlas_8x6.png`) on a dedicated `FaceDecal` mesh plane parented to the head, shaded with a **single `Principled BSDF`** (`Base Color` + `Alpha` wired directly from the atlas `Image Texture`).
   - **NEVER** use Blender `Mix Shader` node trees for faces — glTF 2.0 does not export arbitrary `Mix Shader` graphs, which causes blank or black faces in Three.js.
2. **Scale-0 Visibility Toggles (`set_gltf_visibility()`):**
   - Animate visibility for rain sheets, fog layers, and prop swaps using `CONSTANT` scale keyframes: `(0, 0, 0)` when hidden and `(1, 1, 1)` when visible.
   - **NEVER** rely on Blender's `hide_render` or `hide_viewport` alone — glTF 2.0 does not export `hide_render` animation channels, causing rain or hidden props to stay permanently visible in Three.js.
3. **Three.js-Owned Calibrated Lighting Rig:**
   - Keep `export_lights=False` as the default in `tools/export_v11_glb.py` so raw Blender point/sun wattages never blow out Three.js exposure.
   - `v11_renderer/src/cinema_engine.js` owns calibrated sun/sky/CSM shadows via Three.js's built-in **`three/addons/csm/CSM.js`** (zero dependency on the broken `three-csm` npm package).
   - Clamp material `emissiveIntensity <= 2.2`, lock subtle `UnrealBloomPass` (`strength = 0.08`, `radius = 0.25`, `threshold = 1.9`), and always write **repo-relative `hdri_path`** strings in `v11_manifest.json` (never machine-specific absolute paths).
4. **Clean Outward Hair Normals, Single Merged Clip & Baked Constraints:**
   - Run **`fix_ugc_hair_normals()`** on every imported UGC hair mesh: creates a local mesh copy (avoiding shared-datablock mutation), recalculates consistent outward-facing normals, and enforces `>= 300` vertices so Three.js backface culling never renders inside-out or hollow hair.
   - Export a **single merged scene animation clip** inside `scene_v11.glb` so Three.js `AnimationMixer` scrubs every rig, prop, and camera in exact lockstep.
   - Bake all world-space camera and rig constraints (`TRACK_TO`, `FOLLOW_PATH`, `CHILD_OF`) into raw transform keyframes before glTF export so camera framing and facing match Blender 1:1.

---

## 1. Layer 1 — Upstream Authoring in Blender 5.2.5 LTS

All story staging, Pure-R6 character acting, camera choreography, and PBR environment dressing live in Blender 5.2.5 LTS (`1 BU = 1 stud, +Y forward`).

### 1.1 CC0 Asset Library (`tools/fetch_v11_assets.py`)
Run once per machine (resume-safe, gzip + 4-retry):
```bash
python tools/fetch_v11_assets.py           # Downloads 25 CC0 Poly Haven assets
python tools/fetch_v11_assets.py --verify  # Live-verifies all 25 API endpoints
```
Provides **8** 1K PBR texture sets (`cobblestone`, `stone_wall`, `plaster_wall`, `roof_tiles`, `cliff_rock`, `wood_planks`, `asphalt`, `bark_log`), **5** 2K `.exr` HDRIs (`golden_sunset`, `morning_sunrise`, `storm_overcast`, `clear_day`, `twilight_night`), and **12** 1K glTF CC0 props (`street_lamp`, `lantern`, `barrel`, `wooden_crate`, `cliff_rocks`, `plaza_bench`, `oil_lamp`, `fire_pit`, `firewood_log`, `wooden_table`, `wooden_chair`, `small_tree`).

### 1.2 glTF-Native Pure-R6 Rig Helpers (`engine/gltf_r6_rig_v11.py`)
Always assemble named heroes and foreground R6 characters with `engine/gltf_r6_rig_v11.py`:
- `attach_gltf_face_decal()`: Creates the dedicated `FaceDecal` mesh plane with a single `Principled BSDF` + `8x6` 48-face atlas UV mapping (zero `Mix Shader` trees).
- `set_gltf_visibility()`: Inserts `CONSTANT` `(0,0,0)` / `(1,1,1)` scale keyframes for rain, fog, and prop swaps.
- `fix_ugc_hair_normals()`: Duplicates UGC hair locally, forces consistent outward normals, and verifies `>= 300` vertices.

### 1.3 Zero-Placeholder Hero Prop Builder (`engine/hero_props_v11.py`)
**Hard Rule — Zero Primitive Hero Props:** Never build story-critical props out of raw primitive shapes (no glowing neon spheres for cats, no cylinder-stick bicycles, no floating red bricks for trains, no flat white triangles for prisms, no symmetrical 14-cylinder shuttlecock bonfires). Use Poly Haven CC0 glTF models or `engine/hero_props_v11.py`:
- `build_stylized_cat(name, location, scale=1.0, fur_hex="#E07A2B")`: Sculpted smooth seated cat with ears, snout, whiskers, tucked paws, curled tail, matte fur PBR (`Emission Strength = 0.0`), and a flat `Z = 0.0` perch-seat anchor so it sits flush on lamp hoods and ledges.
- `build_delivery_bicycle(name, location, color_hex="#2E6B5E")`: Multi-part bicycle with rubber tires, spoked rims, diamond frame, handlebars/grips, leather saddle, front delivery rack, and separate animatable `{name}_WheelFront`, `{name}_WheelRear`, `{name}_Crankset`, and `{name}_LanternHook` pivots.
- `build_vintage_train_car(name, location, color_hex="#9E2A22", with_rails=True, with_station_canopy=False)` + `build_station_canopy(...)`: Arched roof, recessed framed windows with warm interior glow, twin 4-wheel bogies on steel rails & sleepers, end doors, brass handrails, couplers, dual ruby red tail-lights, and grounded station platform canopy.
- `build_faceted_prism(name, location, scale=1.0)`: Beveled equilateral triangular crystal prism with transmissive glass/dispersion shader.
- `build_organic_bonfire(name, location, scale=1.0, seed=42)`: Asymmetric charred logs (Poly Haven `bark_log` PBR), irregular stone ring, glowing coal bed, and layered flame/ember core (`visible_shadow = False`).

### 1.4 R6 Cinema Animation & Camera Library (`engine/anim_library_v11.py`)
Always use `anim_library_v11.py` instead of hand-coding raw Euler bone angles or linear slides:
- `POSE_V11`: Anatomically valid R6 Starter-rig poses (bent-knee kneel with `KNEEL_DROP = 0.65` instead of 180-deg floor splits; chest-height `cup_chest`; face-clear `wave_3q`; `sit`, `give_prop`, `strain`, `cheer`, `shield`, `shock_recoil`, `idle`).
- `r6_locomotion_cycle()`: Double-frequency stride bounce (`abs(sin(pi * phase)) * bob_amp`), 4-key passing poses, `+-10 deg` `Uppertorso` counter-twist, dynamic `Lowerarm` swing, and tread-locked stair climbing (`stair_steps > 0`).
- `r6_cycle_bike()`: Bent-knee pedaling keeping feet on pedals, hands on handlebars, distance-driven wheel/crank rotation (`-distance / wheel_radius`), and cobblestone seat bounce.
- `add_living_idle()` & `pose_with_anticipation()`: Prevents mannequin freezes (`> 1s` static holds) and adds 4–6 frame anticipation + overshoot + settle on expressive verbs.
- `build_spline_camera()` & `check_camera_los()`: Continuous dolly/orbit/track cameras with `f0 - 1` velocity pre-roll (eliminating 1-frame cut-boundary holds and Bezier flat-spot freezes) plus build-time raycast LOS checks.
- `snap_expression_beats()`: **Zero Narrator Lip-Sync Rule** — drive 48-face 2D decal UV swaps strictly with `CONSTANT` emotional/story beats. Never flap a character's mouth during first-person narrator voiceover or narrator-quoted lines; reserve stepped visemes strictly for direct in-scene dialogue.

### 1.5 Reusable Hub `.blend` Rule
Build recurring town/world sets (e.g., Harbor Plaza, Coastal Cliffs, Rainy Bus Stop, Oakhaven Town Square) once as reusable library `.blend` files under `assets/hubs/<hub_name>.blend` and link/append them into episode builders. Never rebuild identical streets, roofs, and archways from scratch per episode.

---

## 2. Mandatory 5-Second Calibration Gate (Before Starting a Full New Episode)

Before producing a full new episode on a fresh setup or after any engine/renderer update, run the **5-Second V11.1 glTF-Native Calibration Test**:

```bash
python tools/test_v11_1_calibration.py
```

What it verifies automatically in ~30 seconds:
1. Builds a 150-frame (5-second @ 30 fps) pure R6 test scene using `attach_gltf_face_decal()` (4 distinct expression snaps), `fix_ugc_hair_normals()`, `set_gltf_visibility()` scale-0 rain (hidden frames `0–74`, visible frames `75–150`), and a smooth spline camera.
2. Exports `calib_v11.glb` + `v11_manifest.json` via `tools/export_v11_glb.py` (single merged clip, `export_lights=False`, baked `TRACK_TO`/`FOLLOW_PATH` constraints, repo-relative `hdri_path`).
3. Renders 4 Blender reference frames + 4 Three.js frames (`--mode gate05`) + a 5-second Three.js MP4 (`--mode animatic`).
4. Stitches a side-by-side **`calib_compare.jpg`** (top row Three.js, bottom row Blender).

**STOP Gate:** Inspect `calib_compare.jpg` and confirm all checks pass before starting the new episode:
- Exposure, color temperature, and shadows match Blender (no blown-out emissives or dark crush).
- 2D `FaceDecal` expressions are razor-sharp and snap cleanly across all 4 frames.
- UGC hair normals render cleanly outward (`>= 300` verts, no inside-out or dark inverted faces).
- Scale-0 rain is completely absent in frames `0–74` and clearly visible in frames `75–150`.
- Character faces the camera cleanly (`+Y` face side) with smooth spline camera motion.

---

## 3. Mandatory Gate 0.5 — 30-Second Full-Length Motion Animatic + Look-Dev Quad

Static 4-panel quads alone miss locomotion bugs, floating feet, cut-sync errors, and camera stalls. Before ANY full 1080x1920 episode render, **always** run Gate 0.5 and stop for visual sign-off:

1. **Three.js V11.1 Path (~25–30s total):**
   ```bash
   node v11_renderer/render_v11.mjs --export_dir stories/<ep>/v11_export --audio stories/<ep>/audio/mix.wav --ass stories/<ep>/captions.ass --mode animatic
   node v11_renderer/render_v11.mjs --export_dir stories/<ep>/v11_export --mode gate05
   ```
   Outputs `qa/gate05_animatic.mp4` (`360x640`, 15 fps, full episode with audio + captions) and `qa/gate05_lookdev_quad.jpg` (`1080x1920` hero check panels).
2. **Unified CLI Wrapper (auto-detects V11.1 or falls back to Blender `animation=True` in ~45s):**
   ```bash
   python tools/render_gate05_animatic.py stories/<ep>
   ```
3. **STOP Gate:** Inspect `qa/gate05_animatic.mp4` and `qa/gate05_lookdev_quad.jpg` (verify zero primitive placeholders, flush prop contact, spinning bike wheels, bent-knee kneel, crisp `FaceDecal` snaps, outward hair normals, scale-0 rain/prop swaps, zero narrator mouth-flap, smooth spline cameras, exact word-boundary cuts, bold legible captions). Obtain user visual sign-off before launching `--mode full`.

---

## 4. Layer 2 — 5-Minute RTX 4060 Three.js Cinema Render

### 4.1 One-Time Setup (`v11_renderer/`)
```bash
cd v11_renderer && npm install && npx playwright install chromium && cd ..
```
Installs local Three.js (using built-in `three/addons/csm/CSM.js` — no `three-csm`) + Playwright Chromium dependencies (zero paid cloud APIs, `$0/mo` local GPU).

### 4.2 Export `scene_v11.glb` + `v11_manifest.json` (`tools/export_v11_glb.py`)
```bash
blender -b stories/<ep>/scene.blend --python tools/export_v11_glb.py -- \
    --out_dir stories/<ep>/v11_export \
    --compiled stories/<ep>/compiled.json
```
Automatically performs headless `bmesh` box-to-UV projection for Poly Haven PBR materials, strips raw Blender lights (`export_lights=False` default), bakes `TRACK_TO`/`FOLLOW_PATH` camera & rig constraints into world-space keyframes, merges all animations into a **single scene clip** inside `scene_v11.glb`, and writes `v11_manifest.json` (`camera_cuts`, `face_tracks`, `world_tracks` with repo-relative `hdri_path`, `vfx_tracks`).

### 4.3 Full 1080x1920 @ 30fps Render (`v11_renderer/render_v11.mjs`)
```bash
node v11_renderer/render_v11.mjs \
    --export_dir stories/<ep>/v11_export \
    --audio stories/<ep>/audio/mix.wav \
    --ass stories/<ep>/captions.ass \
    --mode full
```
Streams frames directly via Playwright ANGLE D3D11 GPU -> FFmpeg `image2pipe` (`yuv420p`, `bt709`, H.264 CRF 18 + AAC 48 kHz) with zero 10 GB temp PNG folders (~5 minutes for a full 2-minute Short on RTX 4060). Use `--mode preview` for interactive 60 FPS scrubbing during look-dev.

---

## 5. Fallback Mode — Native Blender 5.2.5 LTS (`animation=True`)

If Three.js/Playwright is unavailable or a specific episode requires custom Blender compositor nodes or volumetric shaders:
- Render in `300`-frame subprocess chunks (`engine/render_helpers.py` with `wake_lock`) using native `bpy.ops.render.render(animation=True)` + `use_persistent_data = True` (never per-frame Python loops).
- Keep `scene.render.engine = 'BLENDER_EEVEE'`, `taa_render_samples = 12–16`, `volumetric_samples = 16`, `use_motion_blur = False`, and compositor Mist Pass + Fog Glow.
- Run `python pipeline/stage3_pixel_audio_qa.py` after render to verify saturation, luminance stability, cut sharpness, face visibility, and audio loudness (`-14 LUFS`, `-1.0 dBTP`).
