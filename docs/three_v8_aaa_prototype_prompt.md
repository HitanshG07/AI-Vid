# Three.js V8 AAA Prototype & Side-by-Side Benchmark Prompt (vs. Blender V7.4.4)

Copy and paste everything inside the code block below directly into **Claude Code** on `C:\AI-Vid`.

```text
=====================================================================
THREE.JS V8 AAA PROTOTYPE & BENCHMARK SPECIFICATION (VS. V7.4.4)
=====================================================================
Repo:       C:\AI-Vid (branch: v7, current baseline: V7.4.4 commit fe222bb)
Hardware:   Windows 11, NVIDIA RTX 4060 (8 GB VRAM), Node.js + FFmpeg
Baseline:   V7.4.4 EEVEE Next (Ep 018 = 9.5/10, 40.75s 1080p @ 24fps in ~24 min render + ~5 min CPU collision gate)
Goal:       Build a 100% isolated, 3-second 2K (1440x2560) @ 30fps Three.js AAA prototype inside `C:\AI-Vid\three_v8_proto\` so we can compare visual quality, render speed, and collision-gate speed side-by-side against Blender V7.4.4.

HARD GUARDRAILS:
- Do NOT modify ANY file inside `blender_v7/`, `pipeline/`, `stories/`, `CLAUDE.md`, `AGENTS.md`, or `.agent/`.
- Do NOT commit, git push, or upload anything (keep `three_v8_proto/` completely untracked until we review).
- Fail loudly if headless Chromium falls back to SwiftShader CPU — it MUST render on the RTX 4060 GPU.

=====================================================================
PART 1 — PROJECT SETUP & GUARANTEED RTX 4060 GPU CAPTURE
=====================================================================

### 1.1 Standalone Workspace & Dependencies
- Target: `C:\AI-Vid\three_v8_proto\package.json`, `vite.config.js`
- Why: Keep the prototype 100% isolated from the working V7.4.4 Blender pipeline while serving existing repo assets (`blender_v7/assets_cache/faces_layered/` and `kits/`) cleanly over Vite.
- What to build:
  - Initialize `three_v8_proto/` with `vite`, `three`, `postprocessing` (pmndrs), `n8ao` (for real-time Pixar-style contact AO; fall back to `SSAOEffect` only if `n8ao` has a peer-dep conflict), and `playwright`.
  - Configure Vite `server.fs.allow` so `/assets_cache/...` and `/kits/...` serve your real V7 PNG faces and KayKit `.gltf` models directly without copying gigabytes.
- Done when: `npm install` succeeds cleanly and Vite serves the app locally with zero 404s.

### 1.2 Hardware GPU Verification (No Silent SwiftShader Fallback)
- Target: `three_v8_proto/render.mjs`
- Why: Headless Chromium on Windows sometimes silently falls back to CPU SwiftShader, making Three.js 20x slower and breaking WebGL2 float targets.
- What to build:
  - Launch Playwright Chromium with GPU flags: `--use-gl=angle`, `--use-angle=d3d11`, `--enable-webgl`, `--ignore-gpu-blocklist`, `--enable-unsafe-swiftshader=false`.
  - Read `WEBGL_debug_renderer_info` (`UNMASKED_RENDERER_WEBGL`) inside the page and print it. Raise an error immediately if `"SwiftShader"` or `"Basic Render Driver"` is detected instead of NVIDIA/RTX 4060.
- Done when: `benchmark.json` records `gpu_renderer` containing `NVIDIA` / `RTX 4060`.

=====================================================================
PART 2 — AAA RENDERER, LIGHTING, SHADOWS & POST-PROCESSING STACK
=====================================================================

### 2.1 Renderer, 4K Soft Shadows & Sky Bounce HDRI
- Target: `three_v8_proto/src/renderer.js`
- Why: Raw Three.js looks like a flat browser game without HDRI sky bounce and high-res soft shadows.
- What to build:
  - `THREE.WebGLRenderer({ antialias: false, powerPreference: 'high-performance', preserveDrawingBuffer: true })` at native `1440x2560` (`pixelRatio = 1`).
  - `renderer.shadowMap.enabled = true`, `renderer.shadowMap.type = THREE.PCFSoftShadowMap`.
  - Directional sun light (`#FFF7E8`, intensity `3.2`) with `4096x4096` shadow map (`shadow.bias = -0.0003`, `shadow.normalBias = 0.03`, tight shadow camera frustum around the street so shadows stay razor-clean with zero acne).
  - Generate a bright sunny sky/ground studio environment map via `THREE.PMREMGenerator` (bright sky-blue upper hemisphere `#5EB8FF`, warm neutral ground bounce `#D8D0C5`) assigned to `scene.environment` (`environmentIntensity = 0.75`) + `HemisphereLight('#87CEFF', '#E8D8C8', 0.65)`.
- Done when: Shadows are soft and crisp with zero acne/flicker, and shaded character sides have warm/sky bounce instead of black shadows.

### 2.2 Cinema Post-Processing Stack (Matches/Beats Blender V7.4.4)
- Target: `three_v8_proto/src/postfx.js`
- Why: Blender 4.2 looks cinematic because of AgX tone mapping, selective bloom, ambient occlusion, and close-up depth of field.
- What to build using `pmndrs/postprocessing` (`EffectComposer` with `frameBufferType: THREE.HalfFloatType`, `multisampling: 4`):
  - `N8AOPostPass` (half-res or full-res, soft contact darkening in neck creases, arm joints, sidewalk curbs, and shop corners — the #1 upgrade that makes Three.js look like Blender!).
  - `BloomEffect({ mipmapBlur: true, luminanceThreshold: 1.6, luminanceSmoothing: 0.25, intensity: 0.65 })` — ONLY true emissive objects (glowing signs, status window, gold Fresnel aura, sparkles) bloom; sunlit white skin/shirts NEVER glow.
  - `ToneMappingEffect({ mode: ToneMappingMode.AGX })` — exact same AgX filmic color transform as Blender 4.2!
  - `HueSaturationEffect({ saturation: 0.16 })` + `SMAAEffect`.
  - `DepthOfFieldEffect` (subtle cinematic bokeh, toggled ON during Shot 2 close-up and focused cleanly on the girl's face).
- Done when: Emissive elements bloom softly, corners have subtle AO grounding, skin stays warm peach (never glowing white), and Shot 2 has clean background bokeh.

=====================================================================
PART 3 — CUSTOM GLSL SHADERS, CHARACTERS & REUSED V7 ASSETS
=====================================================================

### 3.1 Toy-Plastic Beveled R6 Characters + Real `faces_layered` PNGs
- Target: `three_v8_proto/src/rig.js`
- Why: Prove Three.js can reuse your exact V7.4 anime face art and match your toy-plastic character look with zero hair or z-fighting bugs.
- What to build:
  - Build a clean beveled R6 character rig (`RoundedBoxGeometry` from `three/examples/jsm/geometries/RoundedBoxGeometry.js`) with hierarchical pivot joints (`Root`, `Torso`, `Head`, `LeftArm`, `RightArm`, `LeftLeg`, `RightLeg`).
  - Material: `THREE.MeshPhysicalMaterial({ roughness: 0.32, clearcoat: 0.25, clearcoatRoughness: 0.18 })` with warm peach skin (`#F3C6A5`) + custom `onBeforeCompile` subtle Fresnel rim highlight so characters pop cleanly from backgrounds.
  - Layered 2D anime faces: load your REAL PNGs directly from `blender_v7/assets_cache/faces_layered/` (`eyes-anime_normal.png`, `eyes-anime_happy.png`, `mouth-smile.png`, `mouth-a.png`, `mouth-closed.png`) onto curved/flush head-front planes with `anisotropy = 16`, `transparent: true`, `depthWrite: false`, and ordered `renderOrder` (`10`, `11`, `12`) so there is ZERO z-fighting.
  - 2 characters:
    * Boy (cobalt-blue shirt with collar detail, dark jeans, styled brown hair).
    * Girl (pink striped shirt with clean waist hem, dark jeans, snug rounded dark-brown hair — ZERO bare skull gap, ZERO chest clipping).
- Done when: Both characters look crisp, glossy, warm-skinned, with zero face z-fighting and zero hair gaps.

### 3.2 Custom GLSL Cinema VFX (Fixing V7.4's Remaining 0.3% Weak Spots)
- Target: `three_v8_proto/src/vfx.js`
- Why: Demonstrate how easy custom GLSL makes effects that were slow or had hard edges in Blender.
- What to build:
  - `createAuraGlow(rig, color='#FFD700')`: pure GLSL Fresnel rim shader on slightly inflated body-part shells — 100% transparent center (`alpha = pow(1.0 - abs(dot(N, V)), 2.8)`), glowing HDR gold (`vec3(3.5, 2.6, 0.4)`) ONLY on silhouette edges so the boy's cobalt shirt stays clean blue inside and costs ~0.1 ms/frame!
  - `createGodRay(start, end, radiusTop, radiusBot)`: custom GLSL translucent light cone with BOTH vertical smoothstep alpha fade (`0` at top and bottom!) AND Fresnel edge falloff — completely eliminating the hard circular cylinder rim seen in Blender!
  - `createStatusWindow(title, lines)`: crisp high-DPI HTML Canvas -> `CanvasTexture` (`anisotropy = 16`) glowing holographic panel with bright HDR border (`QUEST UNLOCKED / Find the lost kitten / Reward: 50 Robux`), positioned cleanly clear of the boy's head.
  - `createFloatingHearts()`: crisp 2D outlined pink hearts billboard staying 100% inside the 9:16 close-up frame.
- Done when: God-ray has zero hard circular rim, golden Fresnel aura keeps the shirt clean inside, status window text is razor-sharp, and hearts stay 100% in frame.

=====================================================================
PART 4 — DETAILED STUDVERSE STREET, 3-SHOT ANIMATION & QA BENCHMARK
=====================================================================

### 4.1 Detailed Vibrant Town Street (Apples-to-Apples vs. Ep 018)
- Target: `three_v8_proto/src/world.js`
- Why: Test real episode set density, not empty cubes.
- What to build:
  - Bright sunny sky dome (rich Nintendo-blue zenith `#1A75D2` -> soft sky horizon `#8AD4FF`) + fluffy stylized 3D white cloud clusters.
  - Asphalt road with crisp white crosswalk stripes, raised sidewalk curbs, fire hydrant, and 3 detailed storefronts (procedural brick/plaster canvas normal+color textures, recessed window frames with sills, glossy blue upper glass — ZERO TV-static dithering!, warm glowing interior shelves behind shop glass, glowing HDR `CAFE` sign, vibrant striped awnings).
  - Load 1–2 real KayKit `.gltf` props (tree/bench) from `kits/` via `GLTFLoader` if available (graceful procedural fallback if path differs).
  - 250 GPU-instanced (`THREE.InstancedMesh`) drifting golden autumn leaves with camera-clearance check (zero leaves blocking faces, <0.2 ms GPU cost).
- Done when: Scene matches or exceeds Ep 018's vibrant street detail and loads in `< 1.0s`.

### 4.2 Deterministic 3-Shot Animation + JS OBB Collision Benchmark
- Target: `three_v8_proto/src/scene.js`, `three_v8_proto/src/qa_bench.js`
- Why: Verify smooth 30fps `BACK`-eased acting, deterministic frame stepping, and measure how fast a 9-rig × 978-frame OBB collision gate runs in JS vs. Blender's 5-minute Python gate.
- What to build:
  - Expose `window.renderFrame(frameIdx)` for `f = 0..89` (3.0s @ 30fps, 100% deterministic — no wall-clock `Date.now()` drift):
    * **Shot 1 (f0–29):** Sunny street wide dolly-in — clouds, detailed shops, drifting leaves, soft fading god-ray beside actors, girl performs `BACK`-eased wave.
    * **Shot 2 (f30–59):** Tight close-up orbit on girl with Bokeh DoF — `anime_normal` -> `anime_happy` eyes, mouth lip-sync, and 9:16-safe `floating_hearts`.
    * **Shot 3 (f60–89):** Low-angle hero shot on boy — golden Fresnel `aura_glow` pops in + crisp glowing `status_window` clear of his head.
  - Also run a standalone JS benchmark (`qa_bench.js`) simulating **9 rigs × 978 frames** of 6-part OBB separating-axis overlap math (same math as `blender_v7/engine/qa_gate.py`) and record `qa_9rig_978f_ms` in `benchmark.json`.
- Done when: Every frame renders deterministically, interactive browser preview works at `npm run dev`, and `qa_9rig_978f_ms` is measured.

=====================================================================
PART 5 — 2K (1440x2560) @ 30FPS EXPORT, SELF-AUDIT & LEAN ZIP
=====================================================================
1. Run `node render.mjs`:
   - Captures all 90 frames at **1440x2560** straight into FFmpeg (`-framerate 30 -c:v libx264 -crf 16 -pix_fmt yuv420p`) -> `three_v8_proto/output/smoke_three_2k.mp4`.
   - Saves `shot01_mid.png` (f15), `shot02_mid.png` (f45), `shot03_mid.png` (f75), and a labelled `contact_sheet.png`.
   - Writes `three_v8_proto/output/benchmark.json` with:
     * `gpu_renderer`
     * `resolution` (`"1440x2560"`), `fps` (`30`), `frames` (`90`)
     * `scene_load_ms`
     * `render_seconds` (for 90 frames at 2K), `ms_per_frame`
     * `projected_40s_2k_30fps_seconds` (`ms_per_frame * 1200 / 1000`)
     * `qa_9rig_978f_ms` (JS OBB collision gate benchmark vs. Blender's ~300,000 ms)
2. Visually inspect `contact_sheet.png` and all 3 mid stills yourself (fix any black frames, z-fighting, mirrored text, clipped hearts, or SwiftShader issues before packaging).
3. Package lean `three_v8_proto/_smoke_three_v8.zip` (<15 MB: `smoke_three_2k.mp4`, `shot01_mid.png`, `shot02_mid.png`, `shot03_mid.png`, `contact_sheet.png`, `benchmark.json`).
4. Print the benchmark table comparing Three.js 2K @ 30fps vs. V7.4.4 EEVEE 1080p @ 24fps. Do NOT commit or push.
```

```text
=====================================================================
PART 6 — EDGE-CASE GUARDRAILS (Prevent Common Three.js + Playwright Bugs)
=====================================================================
Address all 8 real-world Windows/WebGL edge cases explicitly in your implementation:

1. Headless Chromium GPU & Context Loss (Windows):
   - Launch Chromium with `--headless=new --use-gl=angle --use-angle=d3d11 --enable-webgl --ignore-gpu-blocklist`.
   - Attach a `webglcontextlost` listener on the canvas that immediately throws an error (never silently render black frames), and assert `UNMASKED_RENDERER_WEBGL` is NVIDIA/RTX 4060 (never SwiftShader).
2. Async Asset & Shader Race (Blank Frame 0):
   - Await a single `window.sceneReady` Promise that resolves ONLY after ALL `faces_layered` PNGs, KayKit `.gltf` assets, `PMREMGenerator` env map, and `renderer.compile(scene, camera)` have finished — never capture frame 0 before `sceneReady`.
3. 2K Frame Readback Speed & RAM (No Base64 OOM):
   - Avoid slow 15 MB/frame base64 `toDataURL` loops if they bottleneck. Stream binary PNG screenshots (`page.screenshot({ type: 'png' })`) or raw RGBA buffers directly into FFmpeg stdin so 90 frames at 1440x2560 stay fast and low-RAM.
4. Transparency & Face Decal Z-Fighting During Orbits:
   - Set `depthWrite: false` and explicit `renderOrder` (`glass: 5`, `eyes/mouth decals: 10/11`, `aura_glow: 15`, `god_ray: 18`, `hearts/status_window: 20`) + `polygonOffset: true, polygonOffsetFactor: -1` on face layers so nothing flickers during Shot 2's orbit.
5. Double-Tonemapping & sRGB Washout (Prevent Yellow/Washed Skin):
   - When using `ToneMappingEffect({ mode: ToneMappingMode.AGX })` in `EffectComposer`, set `renderer.toneMapping = THREE.NoToneMapping` (prevents double-tonemapping!).
   - Set `tex.colorSpace = THREE.SRGBColorSpace` on ALL color/face/canvas textures and keep `renderer.outputColorSpace = THREE.SRGBColorSpace`.
6. `n8ao` / `postprocessing` Peer-Dep Safety:
   - Pin compatible versions (`three`, `postprocessing`, `n8ao`) and if `N8AOPostPass` hits any shader/API incompatibility, fall back cleanly to `postprocessing`'s `SSAOEffect` and log `ao_mode` in `benchmark.json` (never stall or disable AO silently).
7. Pure Determinism & Windows Paths:
   - Never drive motion from `requestAnimationFrame` or `Date.now()` during capture — compute every pose, leaf position, camera orbit, and eye swap deterministically from `t = frameIdx / 30.0` inside `window.renderFrame(frameIdx)`.
   - Normalize Windows paths to POSIX URLs for Vite `/assets_cache/` and `/kits/` serving; gracefully fall back to clean procedural trees/benches if a specific `.gltf` filename isn't found.
8. Clean Teardown (No Zombie Chromium/Vite Processes):
   - Wrap `render.mjs` in `try { ... } finally { await browser.close(); await viteServer.close(); }` so no orphan Chromium or Vite process stays open holding RTX 4060 VRAM.
```
