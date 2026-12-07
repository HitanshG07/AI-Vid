# Three.js V8 Realism Gate — Fix All Prototype Flaws to Match/Beat Blender V7.4.4

## Context & Goal
`three_v8_proto/` already proved **~13× faster rendering** (`8.38 s` for 90 frames at `1440×2560 @ 30 fps` on the RTX 4060) and a **471 ms** OBB collision benchmark, but visual inspection of `_smoke_three_v8.zip` scored **8.3/10** due to 4 specific prototype flaws (procedural capsule hair, occluded Shot 2 hearts, AgX-desaturated pale aura, subtle Shot 1 god-ray) plus two benchmark gaps (Vite dev-server load time `1.82 s > 1.0 s`, and synthetic-only QA poses).

Your mission is to upgrade `three_v8_proto/` in-place so the 3-second 2K clip hits **9.5/10+ visual parity with Blender V7.4.4**, while keeping render speed under ~10 s and load time under 1.0 s.

## Hard Rules (Non-Negotiable)
- **Zero edits** to `blender_v7/`, `pipeline/`, `stories/`, or any rulebook files. Everything stays strictly inside `three_v8_proto/`.
- **Read-only** access to `blender_v7/assets_cache/` (including `.blend` hair files). Export converted `.glb` files into `three_v8_proto/assets_glb/` (gitignored).
- **No `git commit`, no `git push`.**
- **Refuse CPU / SwiftShader fallback:** `gpu_renderer` in `benchmark.json` must contain `NVIDIA`.
- **Keep JPEG-95 pipe to FFmpeg** (`crf 16`) for video frames and lossless PNG for the 3 mid stills + contact sheet.

---

## Task 1 — Batch-Export Real Roblox Hair Meshes (`.blend` → `.glb`)
- **Target:** `three_v8_proto/scripts/export_hair_glb.py` + `three_v8_proto/assets_glb/hair/*.glb`
- **Why:** The procedural capsule/sphere hair in `shot01_mid.png` and `shot02_mid.png` looks like smooth floating sausages and is the #1 visual gap versus Blender V7.4.4. Real Roblox hair `.blend` files already exist in `blender_v7/assets_cache/hair/`.
- **What to Build:**
  1. Locate the local Blender 4.2 LTS binary (check `PATH`, `C:\Program Files\Blender Foundation\Blender 4.2\blender.exe`, or whatever path `pipeline/` uses).
  2. Write a self-contained headless Blender Python script `three_v8_proto/scripts/export_hair_glb.py` that:
     - Iterates over `.blend` hair files in `blender_v7/assets_cache/hair/` (prioritizing the boy and girl hair assets used in V7.4 episodes, e.g., styled brown boy hair and `girl_long` / dark-brown long hair, or exporting all `.blend` hairs in that folder).
     - Opens each `.blend` read-only, selects all mesh objects, applies scale/rotation transforms cleanly, strips any hidden helper empties/cameras/lights, ensures materials use Principled BSDF compatible with glTF 2.0 (preserving base color & texture maps), and exports to `three_v8_proto/assets_glb/hair/<name>.glb` with `export_yup=True`, `export_apply=True`, `export_texcoords=True`, `export_normals=True`, `export_materials='EXPORT'`.
     - Writes a small `manifest.json` in `three_v8_proto/assets_glb/hair/` recording each `.glb`'s filename, bounding box (`min`, `max`, `size`, `center` in Three.js Y-up units), and vertex count.
  3. Add `assets_glb/` to `three_v8_proto/.gitignore`.
- **Done When:**
  - At least 2 real Roblox hair `.glb` files (1 boy, 1 girl) exist in `three_v8_proto/assets_glb/hair/` with non-zero geometry and valid textures/colors, and `blender_v7/` is completely untouched.

## Task 2 — Mount Real `.glb` Hair on R6 Rigs with Exact V7.4 Fit & Chest Clearance
- **Target:** `three_v8_proto/src/rig.js`
- **Why:** Real Roblox hair `.glb` meshes often have different origins/scales from Three.js R6 heads, and long hair drapes can clip into the torso or cover the stacked `faces_layered` anime PNGs if not anchored and cleared properly.
- **What to Build:**
  1. Load the exported boy and girl `.glb` hairs via `GLTFLoader` during `sceneReady` (preloaded and cached before frame 0).
  2. Auto-fit each hair mesh to the R6 head pivot using its bounding box:
     - Normalize width to ~`1.06–1.12×` head width so it hugs the skull cleanly with zero floating gap and zero forehead clipping.
     - Align the skull cap center to the head top/back so the front face plane (`renderOrder 10/11/12`) stays 100% unobstructed.
  3. Add a JS port of V7.4's vertex-level `hair_chest_clear()` pass on the loaded girl's `.glb` hair geometry:
     - For any vertex below the head bottom (`y < headBottomY`) that falls inside the torso front/side bounding volume (with a `+0.04` stud margin), gently push the vertex outward along `+Z` (front) or `±X` (sides) so long locks drape cleanly *in front of* or *beside* the shoulders/chest without piercing the shirt or floating awkwardly far away.
  4. Apply the V7.4 toy-plastic hair sheen (`roughness: 0.42`, `clearcoat: 0.12`, subtle Fresnel rim via `onBeforeCompile`) and verify `SRGBColorSpace` on any embedded diffuse textures so colors stay rich and never look washed out.
  5. Record `hair_glb_loaded: <count>` in `benchmark.json`.
- **Done When:**
  - Both characters wear real Roblox `.glb` hair in all 3 shots with zero skull gaps, zero torso clipping, and zero occlusion of eyes/brows/mouths.

## Task 3 — Fix Shot 3 Golden Fresnel Aura Under AgX Tone Mapping
- **Target:** `three_v8_proto/src/vfx.js` & `three_v8_proto/src/postfx.js`
- **Why:** In `shot03_mid.png`, AgX desaturates the current gold Fresnel shell into a faint pale-cream outline, losing the punchy golden anime power-up look from Blender V7.4.4.
- **What to Build:**
  1. Update the aura GLSL fragment shader to output a deeply saturated HDR orange-gold core (`vec3(6.5, 2.6, 0.08)`) blending to warm amber (`vec3(3.2, 1.1, 0.02)`) at the outer grazing edge, so AgX's highlight roll-off lands on vivid gold rather than desaturated white/cream.
  2. Tighten the Fresnel exponent (`pow(1.0 - abs(dot(N, V)), 2.4)`) and add subtle animated upward energy ripples (`sin(vWorldPos.y * 10.0 - uTime * 8.0)`) so the aura feels alive without turning boxy or hiding the shirt inside.
  3. Keep `depthWrite: false`, `blending: THREE.AdditiveBlending`, and ensure the head/face remains crisp and unwashed inside the aura (match V7.4.4's clean-interior Fresnel rule).
  4. Tune `BloomEffect` luminance threshold (`1.35–1.50`) and mipmap blur intensity so the HDR aura and glowing `CAFE` sign bloom warmly without blowing out sunlit white surfaces or clouds.
- **Done When:**
  - In `shot03_mid.png` and `smoke_three_2k.mp4`, Leo's aura reads immediately as a vibrant, glowing golden anime rim with a clean shirt and face inside.

## Task 4 — Fix Shot 2 Floating Hearts Placement & Depth
- **Target:** `three_v8_proto/src/vfx.js` & `three_v8_proto/src/scene.js`
- **Why:** In `shot02_mid.png` (`f45`–`f55`), the floating hearts sit too low and far back, getting half-hidden behind the girl's hair dome.
- **What to Build:**
  1. Raise the hearts' anchor height so they spawn near cheek/temple height and float cleanly above the hair crown, offset slightly toward the Shot 2 camera (`+Z` / camera-side normal) and fanned left/right of the head silhouette.
  2. Set `renderOrder = 25` and `depthTest = true` (with clean forward clearance) so hearts never clip behind hair while still respecting natural framing, and keep every heart safely inside the `1440×2560` safe zone (at least 8% margin from screen edges).
  3. Add a gentle pop-in scale overshoot (`BACK` ease) + bobbing drift so they feel like `@art.byrici` 2D comic accents.
- **Done When:**
  - Every visible heart in Shot 2 (`f30..f59`) is 100% unobstructed by hair and fully inside the frame.

## Task 5 — Boost Shot 1 Volumetric God-Ray Readability
- **Target:** `three_v8_proto/src/vfx.js` & `three_v8_proto/src/world.js`
- **Why:** In `shot01_mid.png`, the god-ray barely registers beyond a faint top-left glow and disappears on mobile screens.
- **What to Build:**
  1. Increase the god-ray shader's core warm-sunlight opacity (`vec3(1.0, 0.93, 0.72)`) and use a dual-layer soft cone (narrow bright inner shaft + wider soft outer haze) angled cleanly from the upper-left sun across the street toward the characters.
  2. Keep smooth radial Fresnel edge fade (`pow(abs(dot(N, V)), 2.2)`) and axial fade at both ends (`smoothstep`) so there is **zero** hard geometric cone rim.
- **Done When:**
  - Shot 1 (`shot01_mid.png`) shows an unmistakably warm, cinematic diagonal sunbeam across the street with zero hard cone edges.

## Task 6 — V7.4.4 Lighting, Face-Fill & Toy-Plastic Shader Parity
- **Target:** `three_v8_proto/src/renderer.js`, `three_v8_proto/src/rig.js`, `three_v8_proto/src/postfx.js`
- **Why:** To truly match or beat Blender V7.4.4 (`sunny_vibrant` mood), character faces need crisp 45° key/fill lighting and lively color saturation without losing crisp shadow grounding.
- **What to Build:**
  1. Add a soft, non-shadow-casting **45° face-fill directional/spot light** calibrated so character faces stay bright and expressive even during Shot 2's orbit and Shot 3's low-angle hero pose (matching V7.4.4's 45° face fill rule).
  2. Match V7.4.4's toy-plastic PBR tuning on character limbs/head (`roughness: 0.34`, `clearcoat: 0.20`, `clearcoatRoughness: 0.25`) and verify `+15–18%` vibrancy via `HueSaturationEffect` (`saturation: 0.16–0.18`) without clipping skin tones.
  3. Keep `N8AO` active and verify `ao_mode: "n8ao"` in `benchmark.json`.
- **Done When:**
  - Faces and shirts look bright, vibrant, and toy-crisp in all 3 shots with grounded `N8AO` contact shadows.

## Task 7 — Production Build Load Speed (`< 1.0 s`) & Real-Pose QA Benchmark
- **Target:** `three_v8_proto/render.mjs` & `three_v8_proto/src/qa_bench.js`
- **Why:** In run 1, `scene_load_ms` was `1821 ms` because Vite ran in dev-transform mode, and `qa_bench.js` only tested synthetic poses rather than real Three.js scene world matrices.
- **What to Build:**
  1. In `render.mjs`, run `vite build` once (or serve `dist/` via `vite preview` / Node static server with `/assets_cache`, `/kits`, and `/assets_glb` mounted read-only) so Chromium loads a bundled production build instead of transforming ES modules on the fly. Measure and record `scene_load_ms`.
  2. In `qa_bench.js`, keep the 9-rig × 978-frame (`1.31M` OBB SAT) stress benchmark **and** add a live-scene pass (`qa_live_scene_ms`, `qa_live_collisions`) that steps through all 90 frames of `renderFrame(f)`, calls `scene.updateMatrixWorld(true)`, extracts real OBBs directly from the animated R6 rig meshes + world props, and runs the exact `qa_gate.py` separating-axis checks.
  3. Record `qa_live_scene_ms`, `qa_live_collisions`, `hair_glb_loaded`, `scene_load_ms`, `render_seconds`, and `projected_40s_2k_30fps_seconds` in `benchmark.json`.
- **Done When:**
  - `scene_load_ms < 1000 ms` (or clearly documented breakdown if shader compile dominates), `qa_live_collisions === 0` on the 90-frame clip, and `benchmark.json` reports both live and 9-rig stress QA times.

---

## Edge-Case Guardrails
1. **Blender Axis & Scale Mismatch on `.glb` Export:** Blender is Z-up; Three.js is Y-up. Always export with `export_yup=True` and compute the bounding box *after* loading in Three.js (`new THREE.Box3().setFromObject(hairRoot)`) before scaling/anchoring to the R6 head—never hardcode magic offsets that break if a hair mesh has an off-center origin.
2. **Face PNG Occlusion by Hair Bangs:** Real Roblox hair bangs can extend slightly in front of the forehead. Ensure the head's stacked face planes (`renderOrder 10/11/12`) sit cleanly on the front face surface and verify visually in `shot01_mid.png` and `shot02_mid.png` that eyebrows and eyes are never sliced or obscured by hair geometry.
3. **GlTF Material Color Space & Double-Sided Hair:** Thin Roblox hair cards/shells often have single-sided normals that look hollow from low angles (Shot 3). Set `mat.side = THREE.DoubleSide` on imported `.glb` hair materials and verify `mat.map.colorSpace = THREE.SRGBColorSpace` when textures exist.
4. **No Head-Aura Washout:** If the Fresnel aura mesh wraps the head, ensure its inner opacity drops to `0.0` at center (`dot(N, V) > 0.55`) so face PNGs remain 100% crisp and readable.
5. **Vite Production Static Mounting:** `vite preview` does not automatically mirror dev-only `server.fs.allow` aliases unless configured via a custom preview middleware plugin or tiny Node `http` server in `render.mjs`. Serve `dist/` plus read-only `/assets_cache`, `/kits`, and `/assets_glb` cleanly with proper MIME types (`.glb` → `model/gltf-binary`, `.gltf` → `model/gltf+json`, `.png` → `image/png`) and verify zero 404 console errors before rendering.
6. **Zero Regression on GPU Assertion & Clean Exit:** Keep the NVIDIA GPU assertion (`gpu_renderer` must include `NVIDIA`), `try/finally` cleanup for server/browser/ffmpeg, and `git status` check confirming only `three_v8_proto/` is untracked.

---

## Verification & Delivery
1. Run the Blender `.blend → .glb` hair export script, build the production bundle, and execute `node render.mjs`.
2. Visually inspect `shot01_mid.png`, `shot02_mid.png`, `shot03_mid.png`, and `contact_sheet.png` yourself and fix any remaining clipping, hair fit, heart framing, god-ray edge, or aura washout issues before zipping.
3. Package `smoke_three_2k.mp4`, `shot01_mid.png`, `shot02_mid.png`, `shot03_mid.png`, `contact_sheet.png`, and `benchmark.json` into `three_v8_proto/_smoke_three_v8_r2.zip` (must be under 15 MB).
4. Print the updated comparison table (`V8 Run 1` vs. `V8 Run 2` vs. `Blender V7.4.4`) and run `git status` to confirm zero tracked files were modified.
