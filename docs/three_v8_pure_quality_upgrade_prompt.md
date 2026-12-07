# Three.js V8 Pure-JS Quality Overhaul — Cinematic Lighting, Living Animation, Clean Assets & Framing QA (No Blender Baking)

## Context & Goal
The 3-story stress test (`_stress_test_v8.zip`) proved Three.js is **~15× faster** (`~92 s` projected per 40 s 2K episode, `0` memory leaks, `0` OBB collisions), **but visually scored only 4.8–5.5/10** because of bald skull poke-through, broken hair/beanie assets, sterile shadowless hallways, 2005 cone trees, mutating sweater colors, dead robotic animations, missing rescue action (no oncoming car), and badly cropped/blocked camera framing.

Before making a final decision on Three.js vs. Blender, push **pure Three.js** (zero Blender lightmap baking, zero Blender in the render loop) to its absolute visual and animation ceiling inside `three_v8_proto/` and prove it on two upgraded multi-scene showcases (**Ep 018** daytime street + indoor hallway + car rescue + aura, and **Ep 017** sunlit hallway + winter twilight bonfire + real embrace).

## Hard Rules (Non-Negotiable)
- **Zero edits** to `blender_v7/`, `pipeline/`, `stories/`, or any rulebook files. Everything stays strictly inside `three_v8_proto/`.
- **Pure Three.js only** — do not use Blender for lightmap baking or rendering (existing exported `.glb` hairs in `three_v8_proto/assets_glb/` are fine to reuse, minus corrupted ones).
- **No `git commit`, no `git push`.**
- **Refuse CPU / SwiftShader fallback:** `gpu_renderer` must contain `NVIDIA`.
- **Silent renders only** (`1440×2560 @ 30 fps`, `crf 22`), final `_three_v8_quality_v2.zip` strictly **under 30 MB**.

---

## Task 1 — Fix All Asset, Hair, Outfit & Prop Socket Bugs
- **Target:** `three_v8_proto/src/rig.js`, `three_v8_proto/src/hair_catalog.js`
- **Why:** In the stress test, Eli had giant bald skin holes poking through his hair, black curly hair rendered as jagged metallic wire-sponge, the kid's beanie had corrupted white scribbles, sweaters randomly changed color mid-scene, and held props floated in mid-air.
- **What to Build:**
  1. **Zero Bald Skull Poke-Through (Automatic Scalp Envelope Pass):** When mounting *any* `.glb` hair onto the R6 cylinder head, iterate over all hair vertices and enforce a minimum radial/vertical clearance outside the head cylinder (`headRadius + 0.018`, top cap `+0.015`), smoothly pushing any inward-penetrating vertex outward and recomputing position-keyed smooth normals. Visually verify zero beige skin pokes through the forehead, crown, or back of the skull on every character.
  2. **Clean Verified Hair Catalog (`src/hair_catalog.js`):**
     - Audit the 11 exported `.glb` hairs and **blacklist corrupted/low-poly assets** (`beanie_hat` with white scribble UVs, 244-vert `beautiful_brown`, jagged wire-sponge curly hair). Use only clean, smooth, high-quality `.glb` hairs (`messy_brown`, `girl_long`, `blonde_a`, `spiky_black`, and clean variants with distinct natural hair tints).
     - Force clean matte-plastic hair PBR overrides (`metalness: 0.0`, `roughness: 0.48`, `clearcoat: 0.10`, `side: THREE.DoubleSide`, smooth normals) so no hair ever looks metallic or faceted.
  3. **Immutable Character Outfit State:** Lock each character's `shirtColor`, `stripeColor`, `pantsColor`, `hairId`, and `hairTint` in a per-story cast definition object so outfit colors can **never** accidentally mutate across shots (unless a beat explicitly triggers a wardrobe swap like the December 3rd sweater exchange, which must be 100% consistent before and after the swap!).
  4. **Hand Bone Prop Sockets (`rig.rightHandSocket`, `rig.leftHandSocket`):** Add explicit child socket groups at both wrists/hands so held items (sweaters, gifts, notes) move seamlessly with arm animation and **never** float or vanish.
- **Done When:**
  - Zero bald skull holes, zero wire-sponge hair, zero scribbled beanies, zero accidental outfit color changes, and zero floating props across all frames.

## Task 2 — Build a Living, Dynamic Animation System (`src/anim.js`)
- **Target:** `three_v8_proto/src/anim.js`, `three_v8_proto/src/camera.js`
- **Why:** The stress test felt stiff and lifeless — frozen hallway statues, wind-up soldier glides with zero hip bob, T-posing cheers, an empty crosswalk "rescue" with no car, and two rigid boxes bumping chests for a kiss.
- **What to Build:**
  1. **Always-On Living Idle Layer:** Every character on screen runs a subtle layered idle: gentle chest/head breathing (`±0.025` studs), soft weight shift, subtle micro-head turns tracking the active speaker, and natural eye blinks (`~3.0–3.8 s` cadence, staggered per character) so nobody ever looks like a frozen mannequin.
  2. **Natural Walk & Run Cycles:** Opposite arm/leg swing with **vertical hip-bob** (`abs(sin(phase)) * 0.08`), forward torso lean (`0.10 rad` walk, `0.22 rad` sprint), slight torso twist (`±0.08 rad`), and clean foot-ground contact (zero foot-sliding or floating).
  3. **Expressive Acting Poses with Anticipation & Spring Overshoot:**
     - `talk_expressive`: asymmetric gesturing hands, slight shoulder shrug, nodding head beats.
     - `shock_recoil`: torso leans back, arms pop defensively near chest, head snaps back slightly with `BACK` overshoot.
     - `rescue_lunge`: **Build a real stylized 3D car prop** (glossy red/blue compact car with headlights, windshield, wheels) rolling toward the crosswalk; Eli sprints/lunges in, leans his torso, grabs the kid cleanly by the shoulders/arm, and pulls him safely back onto the curb as the car brakes/passes!
     - `warm_embrace_kiss`: Both characters lean their torsos and heads gently inward (`~12°–15°`), wrap arms warmly around each other's shoulders/back, close eyes (`anime_happy` + blush), and keep background extras **off to the left/right edges** (never staring dead-center between them!).
     - `hero_powerup`: Grounded athletic stance (feet planted, fists clenched near waist/chest, chest puffed, head looking up proudly — **never** T-posing sideways arms!).
  4. **Cinematic Camera System (`src/camera.js`):** Add subtle organic handheld breathing sway, smooth push-ins during emotional reveals, punch-in zooms on shock beats, and shallow DoF (`bokeh`) on close-ups.
- **Done When:**
  - Motion in `ep018_v2.mp4` and `ep017_v2.mp4` feels lively, fluid, and expressive — zero frozen statues, zero T-pose cheers, real oncoming car rescue, and a natural romantic embrace.

## Task 3 — Pure Three.js Cinematic Lighting, Color Grading & Set Realism (All 3 Sets)
- **Target:** `three_v8_proto/src/moods.js`, `three_v8_proto/src/sets.js`, `three_v8_proto/src/postfx.js`, `three_v8_proto/src/vfx.js`
- **Why:** The indoor hallway looked like a flat grey hospital, the street had muddy grey-lavender windows and milky contrast, and the night bonfire had 2005 cone trees, a flat dusty-pink sky, and autumn leaves falling in winter snow.
- **What to Build:**
  1. **Filmic Color Grading (`src/postfx.js`):** Add a tuned `BrightnessContrastEffect` (`contrast: 0.08–0.12`) + `HueSaturationEffect` (`saturation: 0.16–0.20`) + balanced `AgX` tone mapping so highlights pop warmly, shadows have rich cool depth, and colors look vibrant like Pixar/Roblox cinema — never dull grey and never washed-out milky white.
  2. **Upgraded Daytime Town Street (`sunny_vibrant`):**
     - Fix upper storefront windows once and for all: deep vibrant **sky-blue glass** (`#1E78D8` vertical gradient texture + crisp diagonal white specular reflection streaks + recessed dark window frame) — **zero violet/lavender tint**.
     - Stronger directional sunlight contrast (`sun 3.8`, `hemisphere 0.42`, crisp diagonal cast shadows on sidewalk/buildings, `N8AO` contact occlusion).
     - Fuller, multi-clustered stylized trees, streetlamp posts, warm café details, and the stylized 3D car for Ep 018.
  3. **Upgraded Indoor School Hallway (`indoor_school` — Kill the Hospital Look):**
     - Add **architectural sunlit depth**: tall side windows casting warm diagonal **sunlight pools + soft volumetric window shafts** across a polished, slightly reflective tiled hallway floor (`roughness: 0.22`, `clearcoat: 0.35`).
     - Replace flat uniform ambient fill with directional ceiling warm key pools + deeper shadows between lockers.
     - Richer locker colors (deep cobalt, teal, warm mustard) with recessed dark louvers, metallic handles (`metalness: 0.65`, `roughness: 0.28`), baseboard trim, ceiling beams, and vivid framed school posters.
  4. **Upgraded Night Winter Bonfire (`magical_night` — Kill the 2005 Cone-Tree Look):**
     - **Sky:** Rich deep twilight-indigo zenith (`#0A1128`) blending smoothly through cobalt (`#1D2F5E`) to a warm amber-magenta dusk horizon (`#6B3A5C` → `#C96A42`) + varied twinkling stars.
     - **Trees:** Replace single cones with **tiered 3–4 layer ruffled pine trees** with snow-dusted branch rims and wooden trunks.
     - **Bonfire & Lighting:** Charred stacked logs, glowing ember bed, multi-layered animated warm flame tongues + rising glowing ember sparks, casting a **real flickering warm orange `PointLight` (`#FF8A2B`, `castShadow: true`)** across the snow and characters' front faces — balanced against a **cool blue moonlight rim light (`#6BA3FF`)** from behind for rich warm-vs-cool cinema contrast!
     - **Strict Weather Isolation:** Only soft varied-size bokeh snowflakes in winter scenes — **zero orange autumn leaves**!
  5. **Full Surrounding Golden Aura (`src/vfx.js`):** Replace the two weak pale side smears with a full 360° surrounding anime energy aura (curved rising golden-amber energy ribbons + bright golden spark motes + warm upward under-glow light on Eli's clothes/hair, zero circular disc edges, keeping face/shirt crisp inside).
- **Done When:**
  - All 3 sets (Daytime Street, Sunlit Hallway, Twilight Bonfire) look rich, colorful, grounded, and cinematic — zero sterile hallways, zero lavender windows, zero 2005 cone trees, and zero autumn leaves in snow.

## Task 4 — Automated Camera Framing & HUD De-Overlap QA (`src/qa_framing.js`)
- **Target:** `three_v8_proto/src/qa_framing.js`, `three_v8_proto/src/hud.js`
- **Why:** The stress test had sliced-in-half characters at screen edges, faces blocked by OTS shoulders/hair, and HUD counters overlapping the `CAFE` sign and characters' chins.
- **What to Build:**
  1. Write `src/qa_framing.js` to run alongside `qa_bench.js` across every rendered frame:
     - Project every featured/speaking character's head center + left/right shoulder edges into NDC (`[-1, 1]`). Flag any frame where a featured character's head is within `12%` of the frame edge (`|ndcX| > 0.88` or `|ndcY| > 0.88`).
     - Raycast/check from the active camera to each speaking character's face center — flag if another character's head, hair, or shoulder occludes the speaker's face.
     - Check screen-space bounding boxes of all active HUD badges (`0`, `742`, `1,000`) to ensure zero overlap with any character's face or with each other.
  2. Fix all camera positions and HUD vertical anchor heights until **`qa_framing_errors === 0`** and **`qa_live_collisions === 0`**.
- **Done When:**
  - `quality_benchmark.json` reports `qa_live_collisions: 0` AND `qa_framing_errors: 0` across all frames of both showcases.

---

## Task 5 — Render, Self-Audit & Package `_three_v8_quality_v2.zip`
- **Target:** `three_v8_proto/_three_v8_quality_v2.zip` (`< 30 MB`)
- **What to Build:**
  1. Render two focused, high-craft multi-scene silent 2K (`1440×2560 @ 30 fps`, `crf 22`) showcases:
     - **`ep018_v2.mp4` (16 s / 480 frames):** Street intro → Sunlit School Hallway confrontation → Street crosswalk **with real oncoming 3D car & Eli's lunge rescue** → Clean `0 → 1,000` counter overflow → Full 360° golden anime aura climax.
     - **`ep017_v2.mp4` (16 s / 480 frames):** Sunlit School Hallway (alive idle/gestures) → Winter twilight walk (snow only, clean front/3-quarter camera angle) → Tiered-pine Twilight Bonfire (flickering warm firelight vs. cool moon rim, clean sweater swap with locked outfit continuity, natural romantic embrace/kiss with clear background).
  2. Generate a 3×3 labeled contact sheet for each (`contact_ep018_v2.png`, `contact_ep017_v2.png`) and `quality_benchmark.json` (render speed, ms/frame, GPU name, memory steady-state, `qa_live_collisions`, `qa_framing_errors`).
  3. **Mandatory Visual Self-Audit:** Inspect both contact sheets AND key close-up frames yourself before zipping. Fix any remaining skull poke-through, color shift, clipping, cropped character, or flat lighting.
  4. Package `ep018_v2.mp4`, `ep017_v2.mp4`, `contact_ep018_v2.png`, `contact_ep017_v2.png`, and `quality_benchmark.json` into `three_v8_proto/_three_v8_quality_v2.zip` (strictly `< 30 MB`).
  5. Print the updated benchmark & visual-fix summary and confirm via `git status` that only `three_v8_proto/` is untracked.
