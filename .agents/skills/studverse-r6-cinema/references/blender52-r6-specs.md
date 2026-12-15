# Blender 5.2.5 LTS Eevee Next & Pure R6 Technical Spec

## 1. Engine & Output Settings (RTX 4060 8 GB, $0/mo Local)
- **Blender:** `5.2.5 LTS` portable (`tools/blender-5.2.5/blender.exe`), `BLENDER_EEVEE_NEXT`.
- **Resolution & Rate:** `1080x1920` (9:16 vertical), `30 fps` (or `24 fps` cinematic), `16-24` Eevee samples (`use_taa_reprojection = True`), `PNG` compression `15%` (fast I/O).
- **Chunking:** Fresh Blender subprocess per `300` frames (`~2.1 GB` peak VRAM, zero memory creep; never alter Windows HAGS/TDR registry keys).
- **Motion Blur:** **LOCKED OFF** (`scene.render.use_motion_blur = False`) to prevent 12-34% double-exposure ghosts across hard cuts and 2D face UV swaps.
- **Color Management:**
  - `view_transform = 'AgX'`
  - `look = 'AgX - Medium High Contrast'` (never flat `'None'`)
  - `exposure = 0.15` (act-tuned: `+0.20` golden daylight, `-0.10` storm/abyss, never crushed `-0.20` indoors)
  - Compositor (`scene.compositing_node_group` in Blender 5.2): `CompositorNodeHueSat` with `Saturation = 1.16-1.20` + subtle `Glare (FOG_GLOW, threshold=1.8, mix=-0.75)` for sunbeams, fire, lava, and bioluminescent VFX.
- **FFmpeg Export:** Explicitly tag `-colorspace bt709 -color_primaries bt709 -color_trc bt709 -pix_fmt yuv420p -crf 16`.

## 2. Pure R6 Character Rig Standard
- **Scale & Facing:** Unify all scenes to **native `1 BU = 1 stud, +Y` forward** (if importing meter-scale hubs/props built at `0.28 m/stud`, scale by `3.5714x`).
- **Base Asset:** Official **Roblox Starter Blocky R6 Rig** (cylindrical beveled head, `2x1x2` torso, `1x1x2` arms and legs). Strictly ban R15 multi-joint noodle rigs, cube heads, and extruded torso slab overlays.
- **Outfits & Hair:**
  - Map genuine `585x559` Roblox shirt/pants PNG templates directly onto UV slots.
  - Attach real 3D Roblox UGC `.glb` hair meshes parented to `Head` bone (`scale_to_head` calibrated per manifest).
  - Skin & plastic shader: `Roughness = 0.34`, `Coat Weight = 0.20`, `Coat Roughness = 0.15`, `Specular IOR Level = 0.50`. Always convert sRGB hex colors via `srgb_to_linear()` before writing to Principled BSDF `Base Color`.
- **Blender 5.2 API Compatibility:** Always retrieve F-Curves through `bl52_compat.fcurves_of(action, obj)` (Blender 5.2 slotted actions do not expose legacy `action.fcurves`). Set alpha materials via `mat.surface_render_method = "BLENDED"` (legacy `blend_method` removed).

## 3. 48-Face 2D Decal Shader Setup
- **Atlas:** `assets/r6_decal_atlas_8x6.png` (`3072x4096`, 8 rows x 6 cols, `512x512` crisp PyCairo transparent tiles) + `assets/face_manifest.json`.
- **Projection:** Apply onto the front UV face of the cylindrical R6 Head (or a clean curved decal overlay offset `0.004` studs off the front cylinder so it never Z-fights or floats as a flat square card).
- **UV Switch Node:**
  - `UV Map` -> `Mapping (Scale X=1/6, Y=1/8; Location X=u_min, Y=v_min)` -> `Image Texture (r6_decal_atlas_8x6.png, Extension=CLIP, Interpolation=Closest/Linear)` -> `Mix Color` (Factor = Texture `Alpha`, A = Skin Linear Color, B = Texture `Color`) -> `Principled BSDF Base Color`.
  - Keyframe `Mapping.inputs['Location']` with **`CONSTANT` interpolation only**. Never allow Bezier sliding across atlas tiles!
- **Emotion Presets (SensBlox Beat Snaps):**
  - Calm/Wonder: `neutral_idle`, `happy_closed`
  - Bliss/Joy: `happy_idle`, `happy_wide_smile`
  - Suspicion/Smug: `smug_idle`
  - Realization/Awe: `void_awe_idle`, `void_awe_round_o`
  - Shock/Panic: `shocked_round_o`, `shocked_shout_big`
  - Fierce Warning/Anger: `angry_closed`, `angry_shout_big`
  - Heroic Effort/Strain: `strain_idle`
  - Grief/Worry: `sad_idle`, `sad_closed`

## 4. World, Lighting & Shadow Hygiene
- **Environment Assets:** Build rich PBR locations from CC0/CC-BY Poly Haven (HDRIs, PBR terrain/rock/sand/wood materials, trees) + Sketchfab CC-BY architecture (always log attribution in `CREDITS.md`). Scatter foliage/pebbles/shells via Geometry Nodes instances.
- **Lighting Rig (Zero Dark Faces, Zero Mid-Shot Plunges):**
  - World HDRI (`Strength 0.9-1.2` daytime; `0.35-0.55` storm/night/underwater) + crisp directional `SUN` (`Energy 3.5-5.5`, warm golden `(1.0, 0.90, 0.76)` in Act 1/3; cool slate/emerald/ash in Act 2).
  - **Per-Character Face Fill:** Parent a dedicated soft `AREA` light (`Energy 35-65 W`, `Size 2.5 studs`, `use_shadow = False`, positioned `+3.5 studs` in front of each hero's `+Y` face) directly to the character's `root`/`torso` bone. Delete any single global traveling face lamp!
  - **Shadow Speed Rule:** Disable `visible_shadow = False` on rain particles, floating dust/bubbles, and distant decorative street lamps to preserve `~1.1-1.3 s/f` render speed.

## 5. Camera & QA Thresholds
- **Camera Motion:** 100% of shots must have non-zero camera delta (`>= 1.5%` frame flow or deliberate dolly/orbit/tilt/pan). End every camera keyframe 1 frame before the cut.
- **Scale Trick:** For giant structures (waves, cliffs, castles, volcanoes, ships), place an R6 character in the lower third and set camera Z at character eye level (`~4.5 studs`) with `28-35 mm` lens.
- **Hard QA Gates:**
  - Stage 1: Verify R6 mesh vertex count, zero missing UV outfits, `>= 300` verts on UGC hair, non-empty BGM/SFX stems.
  - Stage 2: SAT OBB collision check (zero chair/desk/prop/wall impalement), LOS raycast on **ALL** shot types including wide shots (relocate foreground lamp poles), face yaw `<= 45 deg`.
  - Stage 3: Mean HSV saturation `>= 42%`, max mid-shot luminance swing `<= 18` levels across 5 sampled frames per shot, zero cut-frame ghosting, `face_canny >= 1.5%` + bilateral eye-pair check, `voice_stem.wav` silence check (`<= 0.8s` dead air).
  - Gate-0.5: Mandatory 20-second look-dev quad + 6-frame motion strip + 10-second audio preview approved before full render.
