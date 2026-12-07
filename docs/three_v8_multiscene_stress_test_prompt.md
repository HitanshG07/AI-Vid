# Three.js V8 Polish + 3-Story Multi-Scene Stress Test (Silent Visual & Architecture Verdict)

## Context & Goal
Run 3 (`_smoke_three_v8_r3.zip`) scored **8.9/10** visually and hit **0.7 s load / 9.0 s render / 27 ms live QA** on the RTX 4060 — proving Three.js can match Blender V7.4.4 on a 3-second single-street clip.

Before making the final **Go / No-Go verdict** on migrating to Three.js V8, we need to:
1. **Fix the 4 remaining minor visual flaws** from Run 3 so the baseline hits **9.5/10**.
2. **Stress-test Three.js on 3 real, feature-dense, multi-scene stories** from `stories/` (rendered **silent — no TTS, no BGM, no captions**) to see how cleanly it handles real production complexity: multi-set switching, indoor vs. outdoor lighting, night/bonfire moods, crowds, dynamic hair color shifts, overhead HUD counters, snow/particles, close-up character blocking, and sustained 1,500+ frame GPU rendering with zero memory leaks.

## Hard Rules (Non-Negotiable)
- **Zero edits** to `blender_v7/`, `pipeline/`, `stories/`, or any rulebook files. Read `stories/` **read-only**; build everything strictly inside `three_v8_proto/`.
- **No `git commit`, no `git push`.**
- **Refuse CPU / SwiftShader fallback:** `gpu_renderer` in `stress_benchmark.json` must contain `NVIDIA`.
- **Silent renders only:** No voice synthesis, no captions, no audio mixing. Pure 2K `1440×2560 @ 30 fps` video + contact sheets + telemetry.
- **Zip size cap:** Final `_stress_test_v8.zip` must be **under 35 MB** (target 15–30 MB).

---

## Task 1 — Fix the 4 Remaining Run 3 Visual Polish Flaws
- **Target:** `three_v8_proto/src/rig.js`, `three_v8_proto/src/world.js`, `three_v8_proto/src/vfx.js`
- **Why:** Lock a clean **9.5/10** visual baseline before testing multi-scene stories.
- **What to Build:**
  1. **Girl's raised-shoulder hair poke-through:** In `hair_chest_clear()`, add an extra `-Z` / outward clearance push for back-hair vertices near the upper-right/left shoulder corners (`y` near collar-to-mid-chest, `|x| > 0.35`) so zero dark grey hair triangles ever poke through a raised arm or shoulder.
  2. **Lavender upper storefront windows:** Replace the violet-leaning reflection tint on upper windows with a crisp, cool sky-blue window glass material (cool cyan-navy base `#103254`, `envMapIntensity: 1.2` with cool sky reflection, plus subtle diagonal white specular glass glints) so windows read as clean sunlit blue glass, never lavender.
  3. **Shot 3 golden aura disc edge & symmetry:** In the aura flame/mote sprite `CanvasTexture`, force radial alpha to hit `0.0` smoothly by `r = 0.72` (never touching the quad edge, eliminating the visible circular disc outline behind Leo's hip). Distribute rising golden flame wisps + spark motes symmetrically on **both** left and right sides of the character silhouette, and boost gold saturation so it reads as a true surrounding anime aura while keeping the shirt and face clean inside.
  4. **Shot 1 god-ray soft edge:** Soften the outer radial Fresnel falloff on the diagonal sunbeam so no curved cone arc appears near the left brick building corner.
- **Done When:**
  - All 4 fixes are verified on the existing street/character setup before running the 3-story stress tests.

## Task 2 — Build Reusable Multi-Scene & Mood Engine Core
- **Target:** `three_v8_proto/src/moods.js`, `three_v8_proto/src/sets.js`, `three_v8_proto/src/hud.js`, `three_v8_proto/src/story_runner.js`
- **Why:** Real episodes switch rapidly between indoor/outdoor sets, day/night moods, crowds, props, and 3D/2D HUD overlays. A clean scene-switching architecture must swap sets instantaneously with **zero WebGL memory leaks**, zero shadow-map artifacts, and zero stale lights.
- **What to Build:**
  1. **`src/moods.js` — Lighting & HDRI Mood Presets:**
     - `sunny_vibrant` (daytime outdoor street: float HDR sky + 38° sun + soft diagonal shadows + N8AO).
     - `indoor_school` (bright interior hallway: neutral ceiling fluorescent strip lights + soft warm bounce + tight indoor shadow frustum + no outdoor sky dome clipping).
     - `magical_night` (sunset-to-night winter bonfire: deep twilight/indigo HDR sky + stars + cool moon rim light `#7FA8FF` + flickering warm orange-gold bonfire point light `#FF8A2B` with real cast shadows + gentle bloom).
  2. **`src/sets.js` — Clean Multi-Set Loader & Disposer:**
     - **Set 1: StudVerse Town Street** (upgraded Run 3 street with fixed blue windows, storefronts, café, bench, tree, crosswalk).
     - **Set 2: School Hallway Interior** (reusable indoor corridor: lockers along walls, tiled floor with subtle specular roughness, ceiling light panels, classroom doors, bulletin board/posters — built cleanly with PBR bump/roughness maps and KayKit props where helpful).
     - **Set 3: Winter Bonfire Clearing** (snowy ground with subtle sparkle roughness, stone ring + glowing animated bonfire with layered additive flames + rising embers, snow-dusted pine trees, wooden log bench, starry twilight sky).
     - Each set must expose clean `mount()` / `unmount()` (or visibility + shadow-frustum re-fit) and track `renderer.info.memory.geometries` / `textures` so scene switches leak **0** GPU resources.
  3. **`src/hud.js` — Dynamic 3D/Screen Overlays:**
     - Floating overhead character badges/counters (e.g., glowing 3-digit Kindness Score `0 → 1,000` with digit-flip/glow overflow burst, anchored cleanly above the character's head and always billboarded toward the active camera without clipping hair).
     - Crisp status/notification panels (`CanvasTexture`, anisotropy 16, un-mirrored).
  4. **Batch-export any additional `.blend` hairs needed** from `blender_v7/assets_cache/hair/` into `three_v8_proto/assets_glb/hair/` (smooth-shaded) so multi-character crowds and casts wear real Roblox `.glb` hairs.
- **Done When:**
  - Switching between all 3 sets and moods mid-render produces zero WebGL errors, zero shadow acne, and zero GPU geometry/texture leaks.

## Task 3 — 3-Story Multi-Scene Silent Stress Test (Complex Real Stories from `stories/`)
- **Target:** `three_v8_proto/stories_test/ep018_test.js`, `ep017_test.js`, `ep015_test.js` + `three_v8_proto/render_stress.mjs`
- **Why:** Testing 3 structurally different, high-complexity episodes from our real catalog exposes every real-world production weakness (multi-set switching, indoor lighting, night bonfire + snow, crowds, intimate blocking, dynamic hair color changes, and sustained 1,500+ frame GPU rendering).
- **What to Build:**
  Inspect `stories/018_kindness_zero_gold/`, `stories/017_dec3_sweater_day/`, and `stories/015*` (read-only) to extract their real cast, beats, sets, moods, and key VFX. Build a **15–20 second dense multi-scene showcase (450–600 frames each, ~1,500–1,800 frames total)** for each story that exercises **every unique scene, mood transition, prop, and climax** in that episode:
  1. **Test 1 — Episode 018 (*Kindness Score 0 → 1,000*, Daytime Multi-Scene + Crowd + Counter + Aura):**
     - **Scenes:** StudVerse Town Street (`sunny_vibrant`) ↔ School Hallway (`indoor_school`) ↔ Town Street Climax (`sunny_vibrant`).
     - **Features tested:** 4+ characters on screen (Leo, Chloe, Vance + background students with real `.glb` hairs), overhead floating Kindness Score counters (`0`, `999`, `1,000` 3-digit overflow flash), OTS dialogue cuts, and golden aura climax.
  2. **Test 2 — Episode 017 (*December 3rd Bonfire Sweater Day*, Night Mood + Snow + Intimate Blocking):**
     - **Scenes:** Twilight School/Street Exterior → Winter Bonfire Clearing (`magical_night`).
     - **Features tested:** Flickering warm bonfire point-light casting live shadows on faces/snow, falling 3D snow particles (no giant hexagon artifacts), sweater handoff/wear swap, and tight close-up romantic embrace/kiss blocking (the hardest test for smooth hair, curved faces, and OBB collision clearance).
  3. **Test 3 — Episode 015 (*Every Lie Turns Your Hair Red*, Dynamic `.glb` Hair Color + Multi-Scene Pacing):**
     - *(If `stories/015*` is single-scene, inspect `stories/001*..016*` and pick the most complex multi-scene story with dynamic character/VFX changes, noting which story was selected.)*
     - **Features tested:** Real-time smooth color/emissive transition on a real `.glb` Roblox hair mesh mid-shot (natural brown → glowing crimson red on a lie), rapid 1.5 s multi-angle cuts across at least 2 sets, expressive anime face swaps (`shocked`, `dread_shadow` forehead gradient, `smirk`), and prop interaction.
- **Done When:**
  - All 3 silent 2K (`1440×2560 @ 30 fps`) stress-test videos render end-to-end on the RTX 4060 with zero black frames, zero NaN bloom blocks, zero WebGL context loss, and full live OBB collision reports.

## Task 4 — Telemetry, Visual Self-Audit & Compact Delivery Archive
- **Target:** `three_v8_proto/output/stress_benchmark.json`, 3 contact sheets, 3 silent 2K MP4s → `three_v8_proto/_stress_test_v8.zip`
- **Why:** We need hard numbers and full visual evidence across all 3 stories to make an objective final verdict on Three.js V8 vs. Blender V7.4.4.
- **What to Build:**
  1. Render all 3 stories in `render_stress.mjs` using the warm persistent `.chrome_profile/` and production `vite build`. Encode MP4s at `1440×2560 @ 30 fps` with `crf 22` (keeps quality razor-sharp while keeping the combined zip comfortably under 35 MB).
  2. For **each** story, build a 3×3 labeled contact sheet (`contact_ep018.png`, `contact_ep017.png`, `contact_ep015.png`) sampling every scene transition, mood, and VFX climax.
  3. Write `stress_benchmark.json` capturing per-story and aggregate metrics:
     - `gpu_renderer`, `frames`, `render_seconds`, `ms_per_frame`, `gpu_render_ms_per_frame`, `projected_40s_2k_30fps_seconds`
     - `scene_switches`, `memory_before` (`geometries`, `textures`), `memory_after` (`geometries`, `textures`), `memory_leaked` (boolean)
     - `qa_live_scene_ms`, `qa_live_collisions`, `hair_glb_loaded`
  4. Visually inspect all 3 contact sheets yourself and fix any glaring clipping, black frames, floating props, broken indoor lighting, or bad framing before zipping.
  5. Package the 3 MP4s, 3 contact sheets, and `stress_benchmark.json` into `three_v8_proto/_stress_test_v8.zip` (strictly `< 35 MB`).
- **Done When:**
  - `_stress_test_v8.zip` is `< 35 MB`, `git status` shows only `three_v8_proto/` untracked, and the summary table compares all 3 stories + Blender V7.4.4 honestly (including any remaining visual/lighting flaws you spot).

---

## Edge-Case Guardrails
1. **Indoor Shadow Frustum & Ceiling Clipping:** When switching from outdoor street (`sunny_vibrant`) to indoor hallway (`indoor_school`), re-fit the directional/spot shadow camera frustum and disable the outdoor sun from shining through walls/ceilings—otherwise outdoor sunlight bleeds through hallway ceilings and creates bizarre striped shadows.
2. **Smooth Normals on Every Exported `.glb` Hair:** Apply `poly.use_smooth = True` in `export_hair_glb.py` and the position-keyed smooth normal helper after `hair_chest_clear()` on *all* loaded `.glb` hairs (not just `girl_long`), so crowd characters never look faceted.
3. **No GPU Memory Leak Across 1,500+ Frames & Set Switches:** Dispose transient geometries/textures cleanly (or pre-build and toggle set root `.visible = true/false` while swapping only the active `scene.environment` / lights) and verify `renderer.info.memory` stays flat across all 3 stories.
4. **Night Mood Exposure & Snow Readability:** Under `magical_night`, do not crush dark faces to black—keep a soft cool moon rim light + warm bonfire bounce on character faces so anime eyes/mouths remain 100% readable on phone screens, and render snow as soft tiny round bokeh sprites (never large hard polygons).
5. **Overhead Counter Readability:** Ensure Ep 018's floating `0 → 1,000` counters never clip into hair or ceilings in the School Hallway, and always face the camera cleanly without horizontal mirroring.
6. **Zip Size Guardrail (`< 35 MB`):** Check `_stress_test_v8.zip` size after creation; if over 32 MB, re-encode the 3 silent MP4s at `crf 24` (keeping full `1440×2560 @ 30 fps`) before finishing.
