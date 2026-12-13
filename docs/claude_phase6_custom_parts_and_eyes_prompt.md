# Phase 6 — Custom 3D Hair, 3D Layered Outfits, Mixamo Mocap & Eye UV Fix (`studverse_v9/`)

All custom assets have now been dropped into `studverse_v9/assets/custom_parts/` (`hair/`, `clothes/`, `mixamo/`) and audio may include a new cleared BGM. Do **all four upgrades in one clean rebuild pass**, run both audit gates, visually inspect the proof stills, and **stop at the proof gate**.

---

## Hard Guardrails (Non-Negotiable)
- **Strict isolation:** Touch ONLY files inside `studverse_v9/`. ZERO edits to `three_v8/`, `stillpoint_v9/`, `V8/`, `stories/`, `CLAUDE.md`, `CORE.md`, or `docs/`.
- **Do NOT** run `--render --approved`, do NOT `git commit` / `git push` / publish, and do NOT schedule a system shutdown.
- **Do NOT** regenerate or alter `voice.mp3`, `words.json`, or `speakers.json`. Their SHA-256 checksums in `checksums.json` must remain unchanged.
- **Do NOT** add `BrightnessContrastEffect` (stays permanently banned; keep clamped linear `max(vec3(0.0), c)` + single `ACESFilmicToneMapping` in `OutputPass`).

---

## Task 1 — Clean, Optimize, Pick & Fit Custom 3D Hair + 3D Layered Outfits
Inspect `studverse_v9/assets/custom_parts/hair/` and `studverse_v9/assets/custom_parts/clothes/`:

1. **Unzip & inventory:**
   - Extract `studverse_v9/assets/custom_parts/clothes/selected-cc0-models.zip` into `studverse_v9/assets/custom_parts/clothes/unpacked_cc0/` (if present).
   - Inspect all candidate `.glb`/`.vrm` files in `hair/` and `clothes/` (mesh names, bounding boxes, triangle counts, texture sizes).
2. **Select the 3 cleanest hair models and 3 cleanest 3D layered outfits** (prefer clean CC0 models from `unpacked_cc0/` and `cloth_jacket.glb` over 40–56 MB raw photogrammetry scans; **never** ship trademarked brand logos such as Tommy Hilfiger — either skip `tommy_hilfiger_jacket.glb` or completely strip/replace its textures):
   - **Niko (`Starter_Boy_Rig`):** messy short-to-medium dark-chestnut hair (`#3B2820`) + oversized rust-orange jacket (`#C4572D`) over warm cream/off-white inner tee.
   - **Sora (`Starter_Girl_Rig`):** warm-black/dark-espresso hair (`#1E1B1A`, ponytail or soft medium-long cut) + deep-teal (`#236B70`) layered hoodie/jacket with cream trim (`#EDE3D2`).
   - **Hale (`Starter_Man_Rig`):** short salt-and-pepper swept hair (`#5A5C62`) + charcoal-navy collared field coat (`#252D3A`) with subtle matte brass buttons.
   - Save/copy the 3 winning hair assets and 3 winning outfit assets to the canonical drop-in names (`niko_hair.glb`, `sora_hair.glb`, `hale_hair.glb` in `hair/`; `niko_outfit.glb`, `sora_outfit.glb`, `hale_outfit.glb` in `clothes/`).
3. **Auto-cleanup, decimation & weight transfer in `blender/build_roblox_cast.py`:**
   - **Strip helper objects:** Remove any mannequin heads, mannequins, stands, hangers, floor planes, cameras, or lights bundled inside downloaded `.glb`s before fitting.
   - **Never cut hair/outfit geometry** with plane booleans (keep meshes whole so there are no bald skull holes).
   - **Decimate oversized meshes:** Any hair or outfit mesh above `15,000` triangles (or any `.glb` > 5 MB) must be cleanly decimated in Blender (preserving UV/normals and smooth shading) so each final character `.glb` stays **under 4 MB** and renders smoothly at 60 fps.
   - **PBR material pass:** Apply clean matte fabric (`roughness 0.80–0.90`, `metalness 0.0`, `specular 0.25`) to outfits and soft matte-satin hair (`roughness 0.58–0.70`, `metalness 0.0`) tinted to each character's palette above. Keep skin matte (`roughness 0.82`).
   - **Clean fitting & rigging:** Align hair cleanly to the Starter Rig head (bangs just above eyes, zero scalp poke-through, full back/side coverage). Fit outfits around the Starter Rig torso/shoulders/arms with a slight outward shell offset (`+3–6 mm`) so the underlying painted shirt never pokes through, and transfer smooth bone weights from the Starter Rig body (`DATA_TRANSFER` nearest surface) so elbows, shoulders, and torso bend without cracking or clipping.

---

## Task 2 — Retarget All Dropped Mixamo `.fbx` Clips
1. Scan `studverse_v9/assets/custom_parts/mixamo/` for all `.fbx` clips (`relaxed_idle`, `casual_talk`, `crouch_sneak`, `adult_stride`, `child_run`, plus any of `stir_pot`, `hand_over_mug`, `freeze_lookback` that are present).
2. Run `retarget_mixamo.py` / rebuild `animation_bank.glb` so every present `.fbx` replaces its corresponding clip, keeping the curved-interpolation procedural fallback only for clips not present in `mixamo/`.
3. **Mandatory bone-axis & root-motion check:**
   - Lock horizontal root translation (`X`/`Z` in Three.js, `X`/`Y` in Blender) on locomotion clips (`adult_stride`, `child_run`, `crouch_sneak`) so characters never drift off their `story.json` marks or sink through the floor.
   - Verify rest-pose quaternion/roll retargeting between Mixamo's Y-up skeleton and `studverse_v9`'s skeleton so **zero arms, wrists, heads, or legs twist backward or inside-out**.
4. Log every clip in `animation_bank.glb`: source (`mixamo:<filename>` vs. `procedural_fallback`), frame count, and duration.

---

## Task 3 — Fix Horizontal Eye UV Stretch (`engine/face_compositor.js`)
In the Phase 5 proof stills, the eyes stretched too wide horizontally across the Roblox Starter Rigs' curved `Face` UV and sat slightly too close together. Update `studverse_v9/engine/face_compositor.js`:
- Compress horizontal eye width to **`0.78×`** of the Phase 5 width (preserving eye height so the almond shape reads clean and crisp rather than stretched).
- Widen the center spacing between the left and right eyes by **`+12%` to `+15%`** so they sit naturally on the front plane of the Roblox head.
- Deepen and thicken the upper lash line (`#1A120F`) with a subtle outer flick so eyes stay readable at both close-up and medium-shot framing.
- Preserve existing lip-sync mouth shapes, blush (`rgba(235,125,115,0.34)`), tears, and matte skin.

---

## Task 4 — Verify BGM Checksum & Audio Mix
- Check `studverse_v9/episodes/ep01_the_fence/audio/bgm_royalty_free.mp3`.
- If its SHA-256 differs from `checksums.json` (because a new royalty-free track was dropped in), update **ONLY** the `bgm_royalty_free.mp3` entry in `checksums.json` and log its new duration/size.
- Confirm `voice.mp3` and `words.json` SHA-256 checksums are completely unchanged, and confirm `sfx_mixer.js` passes with `0 missing audio/SFX` warnings.

---

## Task 5 — Rebuild, 2-Pass Audit, Visual Self-Check & Audit Zip (`< 35 MB`)
1. Rebuild the cast and animation bank with Blender 4.2:
   ```
   "C:\Program Files\Blender Foundation\Blender 4.2\blender.exe" --background --python studverse_v9/blender/build_roblox_cast.py
   ```
2. Run `node --check` on every `.js`/`.mjs` file in `studverse_v9/`, and verify isolation (`git status` shows no changes outside `studverse_v9/` except existing `docs/`).
3. Run both dry-run and `--proof --watch` on the real GLBs and confirm:
   - `0 schema, 0 lint, 0 collision, 0 framing`
   - `gpu_memory_leak: false`
   - `0 missing audio/SFX`
   - Lip-sync **PASS** (13 on-screen lines, >= 30 mouth changes, 0 frozen)
   - `16×16` black/NaN check **PASS** on all 4 proof stills
   - Shot 8 mean brightness inside `0.25–0.32`
4. **Visually inspect `quick_sheet.png` and `proof_shot{1,3,5,8}.png` before stopping:**
   - Confirm: zero mannequin/stand artifacts, zero bald patches, zero shoulder/torso poke-through, zero twisted Mixamo limbs, and balanced (non-stretched) eyes with clean framing in all 4 shots. If any defect appears, fix it and re-run the proof gate before packaging.
5. Package `studverse_v9_ep01_audit_v6.zip` (**strictly `< 35 MB`** — omit `node_modules/`, `assets/custom_parts/`, raw `.wav`s, canyon scans, and HDRI) containing:
   - `engine/`, `renderer/`, `blender/`, `configs/`, `scripts/`
   - `story.json`, `words.json`, `speakers.json`, `checksums.json`
   - `quick_sheet.png`, `proof_shot1.png`, `proof_shot3.png`, `proof_shot5.png`, `proof_shot8.png`, and the QA report JSON.
6. Report back with:
   - Which source hair/outfit files were chosen, their final triangle counts, and final character `.glb` sizes.
   - Which animation clips came from Mixamo vs. fallback.
   - Dry-run & proof QA results + brightness values + `studverse_v9_ep01_audit_v6.zip` size.
   - **Stop at the proof gate.**
