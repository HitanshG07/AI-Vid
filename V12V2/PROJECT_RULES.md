# V12V2 Project Rules (non-negotiable)

## Characters
1. **Rigs:** only the pure Starter Blocky R6 (`assets/rigs/starter_rigs/Starter_Blocky_Rig.blend`). It is baked once into the rigid 6-joint hierarchy by `gltf_r6_rig_v12.bake_r6_template`. Never use realistic humans, R15 or skinned exports. Never export the Starter armature, alternate heads or widgets.
2. **Faces:** one `FaceDecal_<id>` plane per actor, using the 48-cell atlas (`assets/r6_decal_faces_v1/r6_decal_atlas_8x6.png`, 6 columns × 8 rows). Pick faces by **semantic name**. Decal UVs are reset to cell (0, 0) before export. Each character gets its **own texture object** at runtime (`viewer.js` clones it). Shared texture objects are forbidden.
3. **Outfits:** 585×559 classic templates only. Composite each one onto solid skin with a numpy alpha-over into an opaque PNG, on **one Principled BSDF** (Roughness 0.55, Specular IOR Level 0.25). **No MixRGB or Mix Shader nodes** on characters.
4. **Hair:** at least 300 vertices, passed through `fix_ugc_hair_normals()`.
   - Allowed: `short_wavy_brown`, `brown_bun`, `vintage_50s_brown`, `spiky_blonde`, `blonde_a`, `girl_long`, `ponytail_black`.
   - **Blacklisted:** `messy_brown`, `beanie_hat`, `curly_hair_a`.
5. Every cast entry declares `gender`. Outfits must match it.

## Scene
6. **Visibility:** toggle actors, props and VFX with **scale 0** (`set_gltf_visibility`, CONSTANT keys). Never use `hide_render` for glTF. Actors appear and disappear only at cuts.
7. **Rain** never casts shadows (`visible_shadow = False`, and `castShadow = false` in three.js). Any object named `rain*` must fall (animated).
8. **Sky:** a dual-mode 2K EXR. Camera rays see the sharp map; lighting comes from the pre-blurred copy. The same pairing is used in Blender and three.js.
9. **Sets:** every set mesh is image-textured PBR, unless it is tagged glass, emissive or trim. There are no flat grey boxes and no black voids behind open doors or windows. Signage stays on its own set (`boss_doors` belongs only in the office).
10. **Lights** export with glTF `COMPAT` units. Never switch to `SPEC`; it makes three.js about 683× too bright.

## Timing and output
11. Shots are defined by word index. **Zero mid-word cuts.** Animations settle 1 frame before the next cut.
12. **Duration bands:** 20–30 s, 31–56 s, 56.1–80 s, 100–165 s. Anything else fails Stage 0.
13. **GLB ≤ 25 MB** (export guard plus Stage 1).
14. **Audio master:** −14.0 LUFS integrated and **≤ −1.0 dBTP**. Captions are one word at a time in Montserrat Bold, burned in by FFmpeg after rendering.
15. **Final MP4:** 1080×1920, 30 fps, H.264 yuv420p, BT.709 TV range, AAC 48 kHz.
16. **RTX 4060 targets** (measured on the owner's machine only): 5 s calibration ≤ 4 s; 75 s Gate-0.5 ≤ 50 s; 75 s 1080p master ≤ 5 min.

## Process
17. **Never weaken a QA gate**, a loudness check or a VRAM limit to make something pass. Fix the owning layer.
18. **Never change Windows GPU, HAGS, TDR, registry or driver settings.** This is the owner's gaming laptop.
19. Blender fallback renders run as subprocesses in **300-frame chunks**.
20. **Stories** live in `stories/<ID>_<slug>/` only. Everything for an episode stays in that folder: story, audio, build, renders, QA and zips.
21. **Gate 0.5 is a HARD STOP.** The owner approves the audit sheet and `gate05.mp4` before any full render.
22. **Publishing:** never upload without the owner's explicit "approve". The default schedule is 7:00 PM IST. Made for Kids = No.
23. Every story must be original (premises are web-verified) and complete, with an earned meaning. Never copy another creator's story, characters or shots.
24. Do not change the workflow, assets or ledger, and do not delete or move files, unless the owner directs it.
