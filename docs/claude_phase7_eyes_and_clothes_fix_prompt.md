# Phase 7 — Fix Eyes, Replace Torn Photogrammetry Clothes with Clean Roblox-Native 3D Outerwear, & Polish Shot 5 Exposure (`studverse_v9/`)

Visual audit of `studverse_v9_ep01_audit_v6.zip` shows the lighting, framing, captions, and Mixamo animations are working well, **but two things still fail visually**:
1. **The eyes look bad:** `EYE_X = 252` + `EYE_SCALE = 1.6` pushed the eyes out onto the curved side edges of the Roblox head (leaving a wide blank gap in the center and wrapping Niko's left eye off his cheek in Shot 5), the normal eyes look squashed/sleepy with a thick muddy lash block, and `wide` (`open: 1.32`) looks like a giant flat sticker.
2. **The clothes look torn and puffy:** Decimating realistic human-scan jackets (`mint.gg`) and pushing vertices 5 mm outside boxy Roblox limbs caused jagged torn-paper holes on Niko's right shoulder (Shot 1) and Sora's left shoulder (Shot 3), an inflated balloon torso on Sora, and Sora's skin wrist poking straight through her hoodie sleeve.

Fix all of the below in one clean pass and **stop at the proof gate**.

---

## Hard Guardrails (Non-Negotiable)
- **Strict isolation:** Touch ONLY files inside `studverse_v9/`. ZERO edits to `three_v8/`, `stillpoint_v9/`, `V8/`, `stories/`, `CLAUDE.md`, `CORE.md`, or `docs/`.
- **Do NOT** run `--render --approved`, do NOT `git commit` / `git push` / publish, and do NOT schedule a shutdown.
- **Do NOT** alter `voice.mp3`, `words.json`, `speakers.json`, or `checksums.json`.
- **Keep all 7 Mixamo clips** (`relaxed_idle`, `casual_talk`, `hand_over_mug`, `crouch_sneak`, `adult_stride`, `freeze_lookback`, `kid_bounce_walk`) untouched—do not break animation retargeting.

---

## Fix 1 — Overhaul Eye Proportions, Placement & Anime Shading (`engine/face_compositor.js`)
Replace the stretched/wide-set Phase 6 eye layout with crisp, centered, Roblox-native anime proportions:
1. **Bring eyes inward onto the front plane and scale down to natural proportions:**
   - Set `EYE_SCALE = 1.05` (down from `1.6`).
   - Set `EYE_X = 188` (inward from `252` — keeps outer eye edges around `512 ± 285` on the 1024px canvas so eyes sit squarely on the front of the head and **never wrap onto the side cheeks**).
   - Set `EYE_Y = 535` (up slightly from `575` so eyes sit in the balanced middle-lower band of the Roblox head, not down near the chin).
   - Set mouth `cy = 790` (up from `855` so the mouth sits naturally below the eyes instead of on the bottom chin edge).
   - Adjust blush centers to `512 ± 210`, `y = 675`, radius `95` so blush hugs the outer cheek cleanly beneath each eye.
2. **Fix eye shape & lash weight:**
   - Use taller, cleaner almond/oval proportions: `hw = 88 * k`, `hh = 58 * p.open * k` (height-to-width ~`0.66`, eliminating the flat sleepy triangle look).
   - Replace the thick 50px muddy upper lash slab with a **crisp, tapered `#1A120F` upper lash arc** (`~16–22px` max thickness at the outer arch, tapering cleanly to `4px` at the inner corner with a delicate short outer flick of `~22px`), plus a subtle thin lower lash line (`rgba(26,18,15,0.4)`).
   - **Rich anime iris shading:**
     - Size iris cleanly inside the open eye (`ir = 52 * k * p.iris`, centered cleanly on `cy - 2` so it is never chopped off at the bottom).
     - Paint a **3-stop vertical gradient** inside the iris: deep dark upper shadow (`shade(eyeColor, 0.30)`) → rich mid-tone (`eyeColor`) → luminous warm lower crescent highlight (`shade(eyeColor, 1.45)`) at the bottom third of the iris.
     - Crisp dark pupil (`#120B08`) + **two clean white catchlights** (one crisp oval upper-left, one tiny bright dot lower-right).
3. **Calm down the `wide` expression (Shot 5):**
   - Change `wide` in `EXPR` to `{ open: 1.12, tiltIn: 0, topFlat: 0, brow: [-20, 0.06], iris: 0.92, pupil: 0.78, tears: 0 }` (no more giant bug-eyed sticker in Shot 5).
   - Adjust brow `y` to `385 + p.brow[0]` (closer to the eye, proportional to `EYE_Y = 535` and `EYE_SCALE = 1.05`).

---

## Fix 2 — Replace Torn Photogrammetry Jackets with Clean, Quad-Based 3D Layered Outerwear (`blender/build_roblox_cast.py`)
**Retire the decimated `mint.gg` human-scan jackets**—their human-arm topology and per-vertex push-out hack are what caused the jagged holes on Niko's shoulder, Sora's torn shoulder/balloon torso, and Sora's skin wrist poking through her sleeve.

Instead, build **clean, smooth, Roblox-native 3D layered outerwear** directly from each Starter Rig's own quad torso and arm meshes (which already have exact Roblox proportions and clean bone weights):
1. **Base shell technique (zero holes, zero tearing, zero poke-through):**
   - Duplicate the Starter Rig's torso + upper/lower arm sleeve region (stopping cleanly at the wrist cuff so the Roblox skin hands remain completely uncovered and clean).
   - Apply a smooth outward **Solidify / normal offset (`+6 mm` to `+10 mm`)** + **Subdivision Surface (1–2 levels)** + **Bevel** on hems, collars, and cuffs so the outerwear reads as genuine chunky 3D fabric with real thickness, soft folds, and clean silhouettes—**never** jagged triangles.
   - **Transfer bone weights directly from the Starter Rig body** (since it shares the exact same pose and limb axes, arms bend smoothly with **zero wrist/elbow poke-through**).
   - **Remove or recess the hidden underlying torso/sleeve faces** under the jacket/hoodie (keeping only the visible inner tee/neck area) so poke-through is impossible at any animation angle.
2. **Distinct 3D details per character (matte fabric `roughness 0.85`, `metalness 0`, `specular 0.25`):**
   - **Niko (`Starter_Boy_Rig`):**
     - Open-front 3D **rust-orange work/bomber jacket (`#C4572D`)** with a sculpted 3D collar, clean ribbed hem and wrist cuffs (`#8E3A1C`), front zipper trim + subtle pocket seams, layered over a visible **warm-cream inner crewneck tee (`#EDE3D2`)** down the open front center.
   - **Sora (`Starter_Girl_Rig`):**
     - Clean 3D **deep-teal pullover hoodie (`#236B70`)** with a sculpted **3D resting hood** neatly draped around the back/sides of her neck (smooth quad curves, zero clipping), a real raised **front kangaroo pouch pocket**, two clean curved **3D cream drawstrings (`#EDE3D2`)**, and cream/dark-teal ribbed cuffs and waist hem.
   - **Hale (`Starter_Man_Rig`):**
     - Clean 3D **charcoal-navy field coat (`#252D3A`)** with a slightly longer coat hem, sculpted folded lapel collar, 3D shoulder tabs, subtle **matte brass buttons (`#B8934A`, roughness `0.45`)**, and a clean waist belt/buckle band.
3. **Clean up Sora's & Niko's hair fit:**
   - **Sora:** In Shot 3 (`hair (5).glb`), a single long stiff spike drops down the middle of her cheek/collar. Replace Sora's hair with a cleaner candidate from `custom_parts/hair/` (test `hair (3).glb`, `hair (4).glb`, or `hair (1).glb` with no long center cheek spike) **or** tuck/remove that stray center spike cleanly so her face and hoodie collar are completely unobstructed.
   - **Niko:** Keep `hair (2).glb` (it looks great overall), just remove the single thin floating hair loop above the crown and smooth the lower-right sideburn edge so it doesn't show jagged clipping against the jaw in Shot 5.

---

## Fix 3 — Tame Shot 5 Overexposure (`configs/atmospheres.json` or `story.json`)
In Phase 6 `proof_shot5.png`, Niko's cheek, chin, and orange jacket collar are blown out to bright yellow-white by the outdoor sun/key light.
- Reduce the Shot 5 direct key light intensity / sun highlight on Niko by **`~25–30%`** (or rotate the key light angle slightly so it rim-lights his hair instead of blasting his front cheek) so his skin tone and rust-orange jacket stay rich and readable while keeping Shot 5 mean brightness healthy (`~0.38–0.44`).

---

## Mandatory 2-Pass Audit, Self-Check & Audit Zip (`< 35 MB`)
1. Rebuild the cast in Blender 4.2:
   ```
   "C:\Program Files\Blender Foundation\Blender 4.2\blender.exe" --background --python studverse_v9/blender/build_roblox_cast.py
   ```
2. Run `node --check` on all `.js`/`.mjs` files and verify `git status` shows no edits outside `studverse_v9/` (except existing `docs/`).
3. Run dry-run and `--proof --watch` on the real GLBs and confirm:
   - `0 schema, 0 lint, 0 collision, 0 framing`, `gpu_memory_leak: false`, `0 missing audio/SFX`
   - Lip-sync **PASS** (13 lines, >= 30 mouth changes, 0 frozen)
   - `16×16` black/NaN check **PASS** on all 4 stills
   - Shot 8 brightness inside `0.25–0.32`
4. **Visually inspect `quick_sheet.png` and `proof_shot{1,3,5,8}.png` before packaging:**
   - Verify eyes are centered, crisp, proportional (not wide-set, not squashed, not bug-eyed in Shot 5).
   - Verify zero torn polygons, zero shoulder holes, zero wrist/sleeve poke-through, and clean 3D hoodie/jacket silhouettes in Shots 1, 3, and 5.
   - Verify Shot 5 face/jacket are no longer blown out.
   - If any of these fail, adjust and re-run proof before stopping.
5. Package `studverse_v9_ep01_audit_v7.zip` (`< 35 MB`, same file set as v6) and **stop at the proof gate**.
