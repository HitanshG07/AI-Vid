# Phase 8 (FINAL Polish Before Render) — Illustrated Eye PNG Sprites & Collar Tube Cleanup (`studverse_v9/`)

This is the **final, finite visual pass** before `--render --approved`. Keep it surgical: replace Canvas2D procedural eyes with the 4 illustrated transparent PNG sprites dropped into `studverse_v9/assets/faces/`, remove the floating procedural collar tubes/donuts on Niko and Sora, and stop at the proof gate.

---

## Hard Guardrails (Non-Negotiable)
- **Strict isolation:** Touch ONLY files inside `studverse_v9/`. ZERO edits to `three_v8/`, `stillpoint_v9/`, `V8/`, `stories/`, `CLAUDE.md`, `CORE.md`, or `docs/`.
- **Do NOT** run `--render --approved`, do NOT `git commit` / `git push` / publish, and do NOT schedule a shutdown.
- **Do NOT** rebuild `animations_bank.glb` (keep all 7 Mixamo clips untouched).
- **Do NOT** alter `voice.mp3`, `words.json`, or `speakers.json`. If `bgm_royalty_free.mp3` has a new MD5 hash (user swapped in a cleared track), update **ONLY** its MD5 entry in `checksums.json`.

---

## Fix 1 — Swap Canvas2D Procedural Eyes for Illustrated Transparent PNG Sprites (`engine/face_compositor.js` + `renderer/main.js`)
The user unzipped `studverse_v9_eyes_pack.zip` into `studverse_v9/assets/faces/`, containing 4 aligned `1024×512` true-alpha transparent PNGs:
- `eyes_normal.png`
- `eyes_wide.png`
- `eyes_determined.png`
- `eyes_worried.png`

*(If `studverse_v9_eyes_pack.zip` was dropped directly into `studverse_v9/assets/faces/` without unzipping, unzip it there first.)*

1. **Preload before frame 0:** Load all 4 PNGs via `Image` / `Promise.all` during scene init in `renderer/main.js` (or `FaceCompositor.preloadSprites()`) and await them **before** the first frame renders or QA runs, so frame 0 never draws blank eyes.
2. **Composite onto the 1024×1024 face canvas in `engine/face_compositor.js`:**
   - Map expressions to sprites:
     - `normal`, `happy` → `eyes_normal.png`
     - `wide` → `eyes_wide.png`
     - `determined`, `angry` → `eyes_determined.png`
     - `worried`, `sad` → `eyes_worried.png`
     - `blink` → draw clean curved closed-eye lash arcs centered at the exact same eye positions as the sprites.
   - Draw the active eye sprite centered on the front plane of the Roblox head:
     - Target rect: `x = 192, y = 340, w = 640, h = 320` (centered at `x = 512`; adjust slightly only if visual proof check shows it needs `±15–25 px` vertical alignment under the bangs).
   - Keep soft cheek blush (`rgba(235, 125, 115, 0.30)`) drawn underneath the eye sprite, and keep all 9 lip-sync mouth shapes (`mouth(c, viseme)` at `cy = 775`) working identically so the lip-sync gate stays **PASS (13 lines, 34 mouth changes, 0 frozen)**.
   - For headless/mock mode (`--mock-assets` without browser asset server if needed), gracefully fall back only if a sprite fails to load—in real render/proof mode, fail loudly if any of the 4 PNGs fail to load.

---

## Fix 2 — Delete Floating Procedural Collar Tubes / Donuts (`blender/build_roblox_cast.py`)
The Phase 7 quad outerwear shells are clean and have zero holes or poke-through, **except** for two awkward floating tube primitives:
1. **Niko:** Remove the floating orange pipe/collar loop sticking up beside his neck (visible in Shot 1 and Shot 5). Keep his clean open-front rust jacket, cream inner tee, zipper trim, and ribbed cuffs.
2. **Sora:** Remove the floating teal torus/donut ring sitting around her neck (visible in Shot 3). Keep her clean smooth teal hoodie shell, kangaroo pocket, cream drawstrings, and cream cuffs.
3. Rebuild only the characters (`niko`, `sora`, `hale`) with Blender 4.2—do **not** rebuild the animation bank.

---

## Mandatory 2-Pass Audit, Visual Self-Check & Final Audit Zip (`< 35 MB`)
1. Run `node --check` on all `.js`/`.mjs` files and verify `git status` shows no edits outside `studverse_v9/` (and existing `docs/`).
2. Run dry-run and `--proof --watch` on the real GLBs and verify:
   - `0 schema, 0 lint, 0 collision, 0 framing`, `gpu_memory_leak: false`, `0 missing audio/SFX`
   - Lip-sync **PASS** (13 lines, 34 mouth changes, 0 frozen)
   - `16×16` black/NaN check **PASS** on all 4 stills
   - Shot 5 brightness `~0.38–0.45`, Shot 8 brightness `0.25–0.32`
3. Visually inspect `quick_sheet.png` and `proof_shot{1,3,5,8}.png`:
   - Confirm the illustrated anime eye PNGs render razor-sharp with clean transparency (zero white box/halo), centered under the bangs, and with zero floating collar tubes on Niko or Sora.
4. Package `studverse_v9_ep01_audit_v8.zip` (`< 35 MB`, same file set as v7) and **stop at the proof gate**.
