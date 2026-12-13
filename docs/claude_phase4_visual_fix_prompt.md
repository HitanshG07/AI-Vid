# PHASE 4 SURGICAL VISUAL-FIX PROMPT FOR CLAUDE (ANTIGRAVITY EXTENSION) — `studverse_v9/`

Phase 3's engine, lip-sync (`13 lines, 34 mouth changes, 0 frozen`), audio ducking (`sfx_mixer.js`), crossed-wire fence, Poly Haven canyon, Shot 3 staging, and Shot 8 brightness (`0.302`) all passed. Now apply these **6 exact visual fixes** spotted in `quick_sheet.png`, `proof_shot3.png`, and `proof_shot5.png` so Episode 1 is ready for final approval and full 60 fps render.

---

## 1. HARD RULES (UNCHANGED)
- Keep all edits strictly inside **`studverse_v9/`**. Zero edits to `three_v8/`, `stillpoint_v9/`, `V8/`, `stories/`, `CLAUDE.md`, or `CORE.md`.
- Keep all passing gates intact: `0 schema, 0 lint, 0 collision, 0 framing`, `gpu_memory_leak: false`, `16×16` black/NaN frame check PASS, active `words.json` lip-sync PASS, exact `1440×2560` canvas buffer (`450×800` CSS preview in `--watch`), single ACES in `OutputPass`, NO `BrightnessContrastEffect`, NO auto-commit/push/publish, and **STOP at `--proof --watch` (`quick_sheet.png`)** before `--render --approved`.

---

## 2. THE 6 SURGICAL FIXES TO APPLY

1. **Fix Hair Fit & Switch to True Roblox Cylinder Head (`blender/build_starter_kit.py`):**
   - **STOP deleting/chopping triangles** out of `messy_brown.glb`, `ponytail_black.glb`, and `short_wavy_brown.glb`. Restore 100% untouched hair geometry (this completely fixes the bald back-right half of Sora's head visible in `proof_shot3.png` and Niko's blunt chopped bangs in `proof_shot5.png`).
   - Replace the chunky rounded-box head with an **authentic smooth Roblox R15 rounded cylinder head** (smooth vertical cylinder with softly domed top/bottom caps—matching the exact curvature those hair `.glb`s were sculpted for).
   - Seat each untouched hair `.glb` **lower and slightly forward** on the cylinder head so the sculpted bangs drape naturally down to the **eyebrow line** (covering the upper forehead and temples cleanly—no floating wig perched high on a bare forehead, no bald skull gaps from any angle).

2. **Eliminate Sora's Hoodie/Apron Z-Fighting + Smooth Clothing Shading + Neck Collar (`blender/build_starter_kit.py`):**
   - **Sora:** Remove the overlapping separate apron mesh that Z-fought with `rory_hoodie.glb` in `proof_shot3.png`. Re-texture `rory_hoodie.glb` cleanly as a single cohesive deep-teal & cream shop knit/hoodie (zero overlapping geometry, zero jagged grey/white clipping triangles).
   - **Smooth Normals on All Outerwear:** Enable **Shade Smooth + Auto Smooth / Weighted Normals** on Niko's `kova_jacket.glb`, Sora's `rory_hoodie.glb`, and Hale's `maren_jacket.glb` so all faceted flat-shaded pocket/lapel triangles disappear.
   - **Add Shirt Collar / Neckband:** Add a clean rounded collar ring at the base of the neck on Niko, Sora, and Hale so the bare skin neck peg never sticks out awkwardly (as seen in `proof_shot5.png`).

3. **Fix Greasy Plastic Skin Sheen (`blender/build_starter_kit.py` + `engine/glb_loader.js`):**
   - Set all character skin PBR materials to soft matte: **`roughness = 0.82`**, **`metalness = 0.0`**, **`specularIntensity = 0.25`** (eliminating the bright wet-plastic specular hotspot on Niko's cheek and chin in `proof_shot5.png`).

4. **Fix Eye Proportions & Cheek Blush (`engine/face_compositor.js`):**
   - Reshape the eyes into **wider horizontal almonds** (slightly less vertical height so they never read as startled round bug-eyes).
   - **Thicken the bold `#1A120F` upper lash line** (with a crisp outer flick) and **enlarge the dark rich iris to fill ~65% of the eye height** (eliminating the small-brown-donut-in-big-white-oval look from `proof_shot5.png`).
   - Keep bright crisp white sclera, dual glossy catchlights, thin brows tucked cleanly under the untouched 3D bangs, and raise the soft peach cheek blush opacity (`rgba(235, 125, 115, 0.34)`) so it reads warmly on mobile.

5. **Fix Shot 1 Tight Crop (`blender/build_starter_kit.py` + `episodes/ep01_the_fence/story.json`):**
   - Pull `CAM_STORE_POT_MACRO` back **~15%** and raise pitch slightly so Niko's hair has comfortable headroom and his **mouth/chin stay visible above the steaming stew pot** (so his opening lip-sync actually reads on camera).

6. **Keep Audit Zip Under 35 MB + BGM Reminder:**
   - Rebuild the GLBs with Blender 4.2, verify `episodes/ep01_the_fence/audio/checksums.json` stays locked, and package `studverse_v9_ep01_audit_v4.zip` **under 35 MB** (include `engine/`, `renderer/`, `blender/`, `configs/`, `story.json`, `words.json`, `quick_sheet.png`, and the 4 proof PNGs—exclude `node_modules/`, `raw_parts/`, and large uncompressed `.wav`s so it uploads cleanly in 1 file).
   - Note in your final report that `bgm_royalty_free.mp3` should be swapped for a verified YouTube Audio Library / CC0 track before `--render --approved` (since 80s Shorts are blocked globally on any copyright claim).

---

## 3. MANDATORY 2-PASS AUDIT & STOP GATE

1. **Audit Pass 1:** `node --check` on all JS/MJS files, isolation check (`git status` = ONLY `studverse_v9/` changed), `node renderer/capture.mjs --episode ep01_the_fence --dry-run` -> **`0 schema, 0 lint, 0 collision, 0 framing`**, **`gpu_memory_leak: false`**, **0 missing audio/SFX**, **lip-sync PASS**.
2. **Audit Pass 2:** Run `node renderer/capture.mjs --episode ep01_the_fence --proof --watch` and inspect all 4 proof stills + `quick_sheet.png` yourself, explicitly confirming:
   - Sora's back-of-head is 100% covered (zero bald cutout) and zero hoodie/apron Z-fighting on her chest.
   - Niko's untouched `messy_brown` bangs sit naturally at brow level on a smooth cylinder head (zero floating wig gap), matte skin (zero plastic hotspot), smooth jacket shading, and clean neck collar.
   - `@dorlphin1`-proportioned horizontal almond eyes with bold upper lashes and ~65%-height dark irises.
   - Shot 1 has clean headroom and Niko's mouth is visible above the pot.
3. **STOP & REPORT:** Save `studverse_v9/episodes/ep01_the_fence/studverse_v9_ep01_audit_v4.zip` (<35 MB), report the metrics and visual confirmation, and **STOP** without running `--render --approved`, committing, or publishing.
