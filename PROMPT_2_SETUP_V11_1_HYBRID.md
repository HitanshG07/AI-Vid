# PROMPT 2 — Setup StudVerse V11.1 glTF-Native Hybrid & Run 5-Second Calibration Gate

> **Prerequisite:** Extract `studverse_v11_1_hybrid_pack.zip` into `c:\AI-Vid\` (overwriting when prompted), then copy-paste everything below into **Claude Code** or **Antigravity** opened in `c:\AI-Vid`:

---

`studverse_v11_1_hybrid_pack.zip` has been extracted into `c:\AI-Vid\`. Set up the **StudVerse V11.1 glTF-Native Hybrid** renderer and run the mandatory **5-Second Calibration Gate** so we can verify 1:1 Blender-to-Three.js parity before starting our new Episode 021/022 story.

### STEP 1 — Install V11.1 Renderer Dependencies & Verify CC0 Assets
1. Run a clean dependency install for `v11_renderer` (uses Three.js built-in `three/addons/csm/CSM.js` — no broken `three-csm` package):
   ```powershell
   cd v11_renderer
   npm install
   npx playwright install chromium
   cd ..
   ```
2. Verify all 25 CC0 Poly Haven PBR/HDRI/glTF assets are present and valid:
   ```powershell
   python tools/fetch_v11_assets.py --verify
   ```
   (If any of the 25 assets are missing locally, run `python tools/fetch_v11_assets.py` to download them, then re-verify.)

### STEP 2 — Run the 5-Second V11.1 glTF-Native Calibration Test
Run:
```powershell
python tools/test_v11_1_calibration.py
```
Confirm it completes every stage cleanly:
1. Builds the 150-frame (5-second @ 30 fps) pure R6 calibration scene:
   - Dedicated `FaceDecal` plane (`engine/gltf_r6_rig_v11.py` -> `attach_gltf_face_decal()`) with 4 distinct `CONSTANT` expression snaps.
   - Outward-normal UGC hair (`fix_ugc_hair_normals()`, `>= 300` verts).
   - Scale-0 rain toggle (`set_gltf_visibility()`: hidden in frames `0–74`, visible in frames `75–150`).
   - Smooth spline camera motion with character facing camera (`+Y` face side).
2. Exports `calib_v11.glb` + `v11_manifest.json` via `tools/export_v11_glb.py` (single merged scene animation clip, `export_lights=False` lights stripped, `TRACK_TO`/`FOLLOW_PATH` constraints baked into world-space keyframes, repo-relative `hdri_path`).
3. Renders 4 Blender reference frames + 4 Three.js frames (`--mode gate05`) + 5-second Three.js MP4 (`--mode animatic`), recording the exact Three.js 5-second MP4 render time.
4. Stitches the side-by-side comparison sheet **`calib_compare.jpg`** (top row: Three.js, bottom row: Blender).

If any step errors, diagnose and fix the root cause in place and re-run `python tools/test_v11_1_calibration.py` until it exits `0` with both `calib_compare.jpg` and the 5-second MP4 generated.

### STEP 3 — HARD STOP FOR VISUAL SIGN-OFF
1. Open/display **`calib_compare.jpg`** and report the exact file paths + the **5-second Three.js MP4 render time**.
2. Visually inspect `calib_compare.jpg` and report explicit **PASS / FAIL** status on every V11.1 parity check:
   - [ ] **Exposure & Lighting:** Three.js matches Blender (calibrated `CSM.js` shadows, `emissiveIntensity <= 2.2`, subtle `UnrealBloomPass 0.08/0.25/1.9`, zero blown-out highlights or crushed shadows).
   - [ ] **2D `FaceDecal` Faces:** Crisp, readable, and snapping cleanly across all 4 expressions (zero missing/black/smeared faces).
   - [ ] **UGC Hair Normals:** Clean outward-facing normals (`>= 300` verts, zero inside-out or hollow geometry).
   - [ ] **Scale-0 Rain Visibility:** Completely hidden in frames `0–74` and cleanly visible in frames `75–150`.
   - [ ] **Character Facing & Camera:** Character faces the camera (`+Y` face side) with smooth spline camera framing matching Blender 1:1.
3. **HARD STOP:** Do **NOT** start writing, building, or rendering Episode 021/022 yet. Wait for my visual sign-off on `calib_compare.jpg` and the 5-second MP4 first.
