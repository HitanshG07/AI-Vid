# Three.js V8 Run 3 — True Blender V7.4.4 Visual Parity (Real R6 Cylinder Head, Smooth Normals, HDRI Shadows & PBR Depth)

## Context & Goal
Run 2 (`_smoke_three_v8_r2.zip`) proved real `.glb` hair loading and zero live OBB collisions, but visually scored **6.5/10** because the scene still reads like a flat WebGL mobile game rather than Blender V7.4.4:
1. The head is a **square cube (`RoundedBoxGeometry`)** instead of a smooth beveled Roblox R6 cylinder head, making the face look blocky and misfit inside the real Roblox hair.
2. `girl_long` hair is **flat-shaded / faceted** (low-poly triangle faces visible on the bangs/crown) and a dark grey hair triangle pokes through the girl's raised right shoulder in Shot 1.
3. Lighting is **flat and washed out** with almost no directional cast shadows grounding the characters on the sidewalk.
4. Storefront windows are **flat solid-blue rectangles** with zero glass reflection or interior depth, and brick/clothing textures look like flat 2D canvas drawings (with diagonal seam lines on the jeans).
5. Shot 3's aura reads like **boxy plastic wrap** around each limb, Shot 1's god-ray is a **vertical white fog bar on the far-left edge**, and the leaves look like flat orange confetti diamonds.

Your mission in Run 3 is to fix every single one of these visual realism gaps inside `three_v8_proto/` so the 2K clip genuinely matches Blender V7.4.4's sunlit, smooth, Pixar/toy-plastic look.

## Hard Rules (Non-Negotiable)
- **Zero edits** to `blender_v7/`, `pipeline/`, `stories/`, or any rulebook files. Everything stays strictly inside `three_v8_proto/`.
- **No `git commit`, no `git push`.**
- **Refuse CPU / SwiftShader fallback:** `gpu_renderer` in `benchmark.json` must contain `NVIDIA`.
- **Keep JPEG-95 pipe to FFmpeg** (`crf 16`) for video frames and lossless PNG for the 3 mid stills + contact sheet.

---

## Task 1 — Real Smooth Roblox R6 Cylinder Head + Curved Face Decal Planes
- **Target:** `three_v8_proto/src/rig.js`
- **Why:** A real Roblox R6 head is a **smooth vertical cylinder with rounded top/bottom bevels** (circular XZ cross-section), NOT a square cube. Using `RoundedBoxGeometry` causes blocky cheeks, square forehead corners poking out of real Roblox hair, and an immediate "knockoff" look.
- **What to Build:**
  1. Replace the `RoundedBoxGeometry` head with an authentic Roblox R6 beveled-cylinder head built via `THREE.LatheGeometry` (48 radial segments, smooth circular profile with rounded top/bottom bevels of radius `~0.18`, matching V7 R6 head proportions `diameter ≈ 1.15–1.20`, `height ≈ 1.15–1.20`).
  2. Replace the flat rectangular face planes with **curved cylindrical decal arcs** (`THREE.CylinderGeometry(headRadius + offset, headRadius + offset, faceHeight, 32, 1, true, thetaStart, thetaLength)`) using three tiny radial offsets (`+0.004`, `+0.007`, `+0.010`) for `eyes`, `brows`, and `mouth` (`depthWrite: false`, `transparent: true`, `renderOrder: 10/11/12`, `polygonOffset: true`).
  3. Verify UV orientation so the real V7 `faces_layered` PNGs map cleanly, un-stretched, and un-mirrored across the curved front of the head with zero edge-clipping during Shot 2's orbit.
  4. Slightly increase limb/torso bevel smoothness (higher bevel segments on torso/arms/legs so specular highlights roll smoothly across edges like Blender's Bevel modifier).
- **Done When:**
  - In `shot02_mid.png` and `shot03_mid.png`, both characters have smooth, round Roblox R6 cylinder heads with curved, seamlessly flush anime faces and zero square forehead corners.

## Task 2 — Fix Flat-Shaded Faceted Hair & Shoulder Poke-Through
- **Target:** `three_v8_proto/scripts/export_hair_glb.py` & `three_v8_proto/src/rig.js`
- **Why:** In `shot02_mid.png`, `girl_long` shows harsh flat polygon facets on the bangs and crown (broken smooth normals), and in `shot01_mid.png` a dark grey triangle of back hair pokes through the girl's raised right shoulder/armpit.
- **What to Build:**
  1. In `scripts/export_hair_glb.py`, before exporting each `.blend` hair to `.glb`, explicitly enable smooth shading on every mesh (`for p in mesh.polygons: p.use_smooth = True`) and re-export `girl_long.glb` and `messy_brown.glb` with smooth vertex normals intact.
  2. In `src/rig.js`, fix the normal-recalculation bug after `hair_chest_clear()`:
     - Never call `geometry.computeVertexNormals()` on a non-indexed `BufferGeometry` (that forces flat shading!).
     - Instead, weld duplicate positions using `mergeVertices(geom, 1e-4)` from `three/examples/jsm/utils/BufferGeometryUtils.js` (or recompute averaged smooth normals by quantized vertex position key while preserving UVs) so the hair renders **silky smooth** with soft specular highlights across the bangs and crown.
  3. Expand `hair_chest_clear()` to also clear the **upper torso side/armpit volume** (`+0.06` stud margin on `±X` and `-Z` around the upper chest/shoulders) so back hair strands never pierce the shirt when an arm is raised in Shot 1.
  4. Re-verify hair fit on the new **round cylinder head** (since Roblox hair was modeled for a round head, it will now hug the skull naturally).
- **Done When:**
  - `shot02_mid.png` shows completely smooth-shaded hair with zero low-poly facets, and `shot01_mid.png` has zero dark triangles poking through the girl's shoulder/armpit.

## Task 3 — True Sunlit Contrast, Grounded Cast Shadows & High-Dynamic-Range Sky Reflections
- **Target:** `three_v8_proto/src/renderer.js`, `three_v8_proto/src/world.js`, `three_v8_proto/src/postfx.js`
- **Why:** Run 2 looks flat and milky because over-bright ambient/fill lighting erases sun-vs-shadow modeling and hides cast shadows on the sidewalk.
- **What to Build:**
  1. **Real HDR Environment Map:** Generate a true `THREE.FloatType` equirectangular HDR sky environment texture (bright solar disc at intensity `10.0–12.0`, rich cerulean sky zenith, warm sunlit horizon, warm sidewalk bounce on the lower hemisphere) and bake it via `PMREMGenerator`. This gives real, bright sky specular reflections on glass, plastic limbs, and hair.
  2. **Dial Back Flat Ambient Fill & Establish Real Sun Contrast:**
     - Lower `HemisphereLight` to `0.45–0.55` (sky `#B5D9FF`, warm ground bounce `#D9BE9E`).
     - Keep the 45° face fill light subtle (`intensity: 0.35–0.45`, `#FFF2DC`) so it gently lifts facial shadows without flattening the torso or erasing the shadow side of the head.
     - Position the main sun (`#FFF3D6`, `intensity: 3.6–4.0`) at a cinematic 35°–42° elevation and ~35° horizontal angle so characters, the bench, tree, and storefronts cast **clear, soft-edged diagonal shadows onto the sidewalk, crosswalk, and buildings**.
  3. **Verify Shadow Reception Everywhere:** Explicitly set `castShadow = true` on all rig parts, hair, props, and awnings, and `receiveShadow = true` on the sidewalk, road, crosswalk, curbs, storefront walls, and character torsos. Use a tight shadow camera frustum fitted to the street (`[-9, 9]`), `4096×4096` map, `PCFSoftShadowMap`, `bias = -0.0004`, `normalBias = 0.025`.
  4. **Rich Contact Occlusion (`N8AO`):** Tune `N8AO` (`aoRadius: 0.45`, `intensity: 2.2`, `distanceFalloff: 1.0`) so feet on the sidewalk, neck/collar creases, armpits, and window frames have crisp Blender-like contact shadows.
- **Done When:**
  - `shot01_mid.png` and `shot03_mid.png` show clear, soft diagonal cast shadows on the sidewalk, distinct warm sunlit vs. cool shaded sides on every character, and grounded contact occlusion.

## Task 4 — Real Glossy Glass Windows & PBR Bump/Roughness Depth on Walls and Clothes
- **Target:** `three_v8_proto/src/world.js` & `three_v8_proto/src/rig.js`
- **Why:** Flat matte-blue windows and 2D-painted bricks/jeans scream "procedural WebGL." Real glass reflections and subtle bump/roughness micro-detail are what make Blender scenes look tactile and alive.
- **What to Build:**
  1. **Recessed Glossy Glass Storefront Windows:**
     - Place a recessed dark warm-lit interior backing (`0.25` studs behind the frame) with subtle interior shelf/curtain/warm-lamp depth.
     - Cover it with a glossy `MeshPhysicalMaterial` glass pane (`color: 0x16263a`, `roughness: 0.05`, `metalness: 0.08`, `clearcoat: 1.0`, `clearcoatRoughness: 0.04`, `envMapIntensity: 2.0`, `transparent: true`, `opacity: 0.55`) so the glass reflects the bright sky/sun HDRI while revealing subtle interior depth behind it.
  2. **Procedural PBR Bump + Roughness Maps (`CanvasTexture`):**
     - **Brick walls:** Pair diffuse brick textures with a matching grayscale `bumpMap` (`bumpScale: 0.045`) where mortar grooves are dark/recessed and bricks are raised, plus a `roughnessMap` (matte mortar `0.95`, slightly smoother clay brick `0.72`).
     - **Stucco/plaster & sidewalk concrete:** Add subtle fine plaster/concrete noise in `bumpMap` (`bumpScale: 0.015–0.02`) and subtle warm ambient darkening near the ground curb so walls feel anchored.
     - **Shirts & Jeans:** Add soft woven fabric grain (`bumpMap`, `bumpScale: 0.008`, `roughness: 0.62`, `clearcoat: 0.0`) so clothes read as matte fabric contrasting against the shinier toy-plastic skin (`roughness: 0.35`, `clearcoat: 0.18`).
     - **Fix the jeans diagonal seam artifact:** Ensure clean orthogonal denim stitching/shading with zero diagonal canvas stroke artifacts across the legs.
- **Done When:**
  - Storefront windows show bright sky specular reflections over recessed interior depth, brick mortar shows subtle 3D relief, and clothes read as clean matte fabric with zero diagonal leg seams.

## Task 5 — Organic Anime Gold Aura (Kill the Boxy Plastic Wrap), Proper Diagonal God-Ray & Real Leaf Sprites
- **Target:** `three_v8_proto/src/vfx.js` & `three_v8_proto/src/scene.js`
- **Why:** Run 2's aura looks like glowing plastic-wrap boxes around limbs, the Shot 1 god-ray is a vertical white fog bar on the far-left edge washing out the girl's arm, and the leaves look like flat orange diamonds.
- **What to Build:**
  1. **Organic Shot 3 Golden Aura:**
     - Remove the blocky inflated box-halo meshes around individual limbs.
     - Keep a tight, smooth HDR Fresnel rim on the rig silhouette (`clamp(abs(dot(N, V)), 0.0, 1.0)` — preserve the NaN guard!) so the character edges catch warm gold light while the shirt and face stay 100% clean inside.
     - Add **18–24 soft additive rising energy flame wisps + glowing gold spark motes** around/behind the character silhouette (painted soft vertical teardrop/flame radial `CanvasTexture`, `AdditiveBlending`, `depthWrite: false`, HDR warm gold color `vec3(4.5, 2.0, 0.08)`, rising and flickering smoothly with `t`). This reads as an authentic anime golden aura instead of glowing boxes.
  2. **Shot 1 Diagonal Sunbeam God-Ray:**
     - Reposition and angle the two-layer soft god-ray so it streams **diagonally (~32°–38°) from upper-left across the middle of the street behind/between the characters**, illuminating the café awning and sidewalk without washing out the girl's raised arm on the left edge. Keep smooth axial & radial falloff (correct `smoothstep(low, high, x)` ordering with `low < high`) so there is zero hard cone edge.
  3. **Stylized Leaf Sprites:**
     - Paint a crisp alpha-cutout stylized curved leaf texture (with gentle midrib shading and warm gold/amber/soft-green tint variation) instead of flat orange diamond quads.
- **Done When:**
  - Shot 3 (`shot03_mid.png`) shows a rich, flowing golden anime energy aura with zero rectangular box outlines; Shot 1 (`shot01_mid.png`) shows a warm diagonal sunbeam across the street; leaves read as actual leaves.

---

## Edge-Case Guardrails
1. **Smooth Normals Must Survive `hair_chest_clear()`:** Verify visually in `shot02_mid.png` at full 2K resolution that zero flat triangle facets remain on `girl_long`'s bangs or crown. If `mergeVertices` alters UV seams on textured hair, compute smooth vertex normals in a custom helper by averaging normals across vertices sharing the same quantized `(x, y, z)` position (`1e-4`) without altering index/UV layout.
2. **Curved Face Arc Alignment:** On the new `LatheGeometry` cylinder head, ensure the curved face arcs face `+Z` (character forward) with `side: THREE.FrontSide`, zero z-fighting against the curved head mesh, and proper vertical centering so eyes/mouth sit identically to Blender V7.4.4.
3. **NaN Bloom Protection:** Keep `clamp(abs(dot(N, V)), 0.0, 1.0)` in all Fresnel shaders and keep the pre-bloom NaN/Inf guard so zero black bloom blocks ever appear in Shot 3.
4. **No Washed-Out Highlights Under AgX:** With HDR sky (`intensity 10–12`) + sun (`3.6–4.0`), keep `renderer.toneMappingExposure` / AgX exposure balanced so white crosswalk stripes and skin tones never clip to pure white.
5. **Preserve Benchmark & Clean Repo:** Keep persistent `.chrome_profile/` warm cache, NVIDIA GPU assertion, live-scene + 9-rig OBB QA benchmark, and `git status` check showing only `three_v8_proto/` untracked.

---

## Verification & Delivery
1. Re-run `export_hair_glb.py` with smooth shading enabled, rebuild the production bundle, and run `node render.mjs`.
2. Inspect `shot01_mid.png`, `shot02_mid.png`, `shot03_mid.png`, and `contact_sheet.png` yourself — specifically checking: round cylinder head, silky-smooth hair with zero armpit poke-through, clear diagonal cast shadows on the sidewalk, glossy sky-reflecting windows, organic golden anime aura (zero rectangular boxes), diagonal Shot 1 sunbeam, and crisp leaf sprites. Fix and re-render if any flaw remains.
3. Package `smoke_three_2k.mp4`, `shot01_mid.png`, `shot02_mid.png`, `shot03_mid.png`, `contact_sheet.png`, and `benchmark.json` into `three_v8_proto/_smoke_three_v8_r3.zip` (under 15 MB).
4. Print the updated comparison table (`V8 Run 2` vs. `V8 Run 3` vs. `Blender V7.4.4`) and run `git status` to confirm zero tracked files were modified.
