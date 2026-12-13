# PHASE 5 RIG-SWAP & HIGH-POLY DROP-IN PROMPT FOR CLAUDE (ANTIGRAVITY EXTENSION) — `studverse_v9/`

Phase 4 proved that the old `three_v8` hair & jacket `.glb`s (`ponytail_black.glb`, `messy_brown.glb`, `kova_jacket.glb`, `rory_hoodie.glb`) are too low-poly/broken (Sora's back-right skull is still missing even uncut) and that Python-coded cylinder bodies do not match authentic Roblox proportions.

Now switch **`studverse_v9/`** onto the **authentic Roblox Starter Rigs Blender 4.2 add-on** already installed on this machine (from `V7.4`), retire the broken `three_v8` hair/jacket `.glb`s, and wire a 1-command **VRoid Studio / Sketchfab CC0 / Mixamo drop-in pipeline** inside `studverse_v9/`.

---

## 1. HARD RULES & ISOLATION (UNCHANGED)
- **Keep ALL edits strictly inside `studverse_v9/`.** Do NOT modify `three_v8/`, `stillpoint_v9/`, `V8/`, `stories/`, `CLAUDE.md`, `CORE.md`, or switch Git branches.
- **Zero legacy engine code reuse:** Do NOT copy JS/Python engine code from `blender_v7/` or `three_v8/`. You may ONLY read the installed **Roblox Starter Rigs** `.blend` rig files from Blender 4.2's add-ons directory (`%APPDATA%\Blender Foundation\Blender\4.2\scripts\addons\Roblox Starter Rigs\Rigs\`).
- **Keep all passing gates intact:** `0 schema, 0 lint, 0 collision, 0 framing`, `gpu_memory_leak: false`, `16×16` black/NaN check PASS, active `words.json` lip-sync PASS, locked `checksums.json`, `1440×2560` canvas buffer (`450×800` CSS preview in `--watch`), single ACES in `OutputPass`, NO `BrightnessContrastEffect`, NO auto-commit/push/publish, and **STOP at `--proof --watch` (`quick_sheet.png`)**.

---

## 2. SWITCH TO AUTHENTIC ROBLOX STARTER RIGS (`studverse_v9/blender/build_roblox_cast.py`)

1. **Locate & Append the Authentic Roblox Starter Rigs in Blender 4.2:**
   - Locate `Roblox Starter Rigs/Rigs/` in Blender 4.2's addons folder (`Starter_Boy_Rig.blend`, `Starter_Girl_Rig.blend`, `Starter_Man_Rig.blend`, `Starter_Blocky_Rig.blend`, `Starter_2.0_Rig.blend`).
   - Build each Episode 1 character from a real Starter Rig (no more Python-coded cylinder bodies!):
     - **Niko (age 11):** `Starter_Boy_Rig.blend` (scaled ~`0.88` for age-11 height)
     - **Sora (age 20):** `Starter_Girl_Rig.blend` (scale `1.00`)
     - **Captain Hale (age 40s):** `Starter_Man_Rig.blend` (scale `1.06`)
   - Enable smooth limb subdivision/bending (`Subdivs`, `Torso Bendiness = 10`), apply matte skin PBR (`roughness = 0.82`, `metalness = 0.0`, `specularIntensity = 0.25`), and map the rig's native `Face` UV mesh cleanly to `FaceArc` so `studverse_v9/engine/face_compositor.js` renders our `@dorlphin1`-style eyes + `words.json` lip-sync directly onto the authentic Roblox head with zero distortion.
   - Normalize exported armature bone names (or provide a clean bone-name mapping table in `rig_controller.js`) so all 3 Roblox Starter Rigs play smoothly from `animations_bank.glb` and work with `retarget_mixamo.py`.

2. **Retire Broken `three_v8` Hair/Jacket `.glb`s & Build `assets/custom_parts/` Drop-In Pipeline:**
   - **STOP using** `ponytail_black.glb`, `messy_brown.glb`, `short_wavy_brown.glb`, `kova_jacket.glb`, `rory_hoodie.glb`, and `maren_jacket.glb`.
   - Create clean drop-in folders inside `studverse_v9/assets/custom_parts/`:
     - `assets/custom_parts/hair/` -> `niko_hair.{glb,vrm}`, `sora_hair.{glb,vrm}`, `hale_hair.{glb,vrm}`
     - `assets/custom_parts/clothes/` -> `niko_outfit.{glb,vrm}`, `sora_outfit.{glb,vrm}`, `hale_outfit.{glb,vrm}`
     - `assets/custom_parts/mixamo/` -> 8 `.fbx` clips matching the Episode 1 clip names
   - Because **VRoid Studio `.vrm` files are standard glTF 2.0 `.glb` containers**, support importing both `.glb` and `.vrm` directly via Blender's glTF importer (`bpy.ops.import_scene.gltf`)—**never deleting or chopping hair triangles**.
   - **Clean Built-In Fallbacks (Until User Drops VRoid/Sketchfab Parts In):**
     - **Clothing:** Paint crisp, high-resolution `2048×2048` PBR Roblox clothing textures (with jacket seams, zipper, collar, pockets, hoodie drawstrings, knit fabric weave, and matching roughness/normal maps) directly onto each Starter Rig's native clothing UV—zero overlapping Z-fighting meshes! (When a user drops a 3D `.glb`/`.vrm` jacket into `assets/custom_parts/clothes/`, `build_roblox_cast.py` automatically equips it on top.)
     - **Hair:** Until the user drops VRoid/Sketchfab `.vrm`/`.glb` hair into `assets/custom_parts/hair/`, generate **smooth, high-resolution Bezier-curve multi-strand hair** covering **100% of the skull** (crown, temples, sides, AND full back of head—zero bald cutouts, zero blocky spikes, smooth normals, natural tapered bangs resting right at brow height).
   - Write a short `studverse_v9/CUSTOM_PARTS_README.md` with exact 3-step instructions for dropping VRoid Studio / Sketchfab CC0 hair/outfits and Mixamo `.fbx` clips into `assets/custom_parts/` and running 1 Blender rebuild command.

---

## 3. MANDATORY 2-PASS AUDIT & STOP GATE

1. **Audit Pass 1:**
   - Run `build_roblox_cast.py` in Blender 4.2 to export fresh `niko_11.glb`, `sora.glb`, `hale.glb` (and re-baked `animations_bank.glb` matched to the Starter Rig armature).
   - Run `node --check` on all JS/MJS files, confirm `git status` shows ONLY `studverse_v9/` changed, confirm `checksums.json` matches, and run `node renderer/capture.mjs --episode ep01_the_fence --dry-run` -> **`0 schema, 0 lint, 0 collision, 0 framing`**, **`gpu_memory_leak: false`**, **0 missing audio/SFX**, **lip-sync PASS**.
2. **Audit Pass 2:**
   - Run `node renderer/capture.mjs --episode ep01_the_fence --proof --watch` and inspect all 4 proof stills + `quick_sheet.png` yourself, explicitly confirming:
     - Authentic Roblox Starter Rig body/head proportions with smooth limb bending.
     - 100% full-skull hair coverage on Niko and Sora (zero bald back-of-head, zero blocky low-poly mops).
     - Zero clothing clipping/Z-fighting, soft matte skin, crisp `@dorlphin1` almond eyes + blush + active lip-sync, clean Shot 1 headroom, Shot 3 two-shot with mug, Shot 5 wire fence & canyon, and Shot 8 brightness (`0.25–0.32`).
3. **STOP & REPORT:**
   - Package `studverse_v9/episodes/ep01_the_fence/studverse_v9_ep01_audit_v5.zip` (**under 35 MB**—code, configs, `story.json`, `words.json`, `CUSTOM_PARTS_README.md`, rebuilt character/hub/prop/anim `.glb`s, `quick_sheet.png`, and 4 proof stills; omit `node_modules/`, `raw_parts/`, large `.wav`s, canyon, and HDRI).
   - Report whether the `Roblox Starter Rigs` add-on was found and used, all QA metrics, and **STOP** without running `--render --approved`, committing, or publishing.
