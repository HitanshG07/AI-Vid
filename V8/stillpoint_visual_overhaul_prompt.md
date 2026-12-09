# Claude Code Master Prompt — STILLPOINT Cinema Visual Overhaul (V3) + Audit Cleanup

## Target
Upgrade `three_v8/` from flat procedural `BoxGeometry` visuals to a **reusable, movie-grade stylized 3D `.glb` + PBR shader pipeline** for **STILLPOINT**, overhaul **Oakhaven Zone 1 (`oakhaven_market_pier.js`)** and the **4 Episode 1 R6 characters (`src/rig.js`)**, clean up old audit clutter, and re-render **Episode 1 V3 (`_ep01_pier9_v3.zip`)** at `1440×2560 @ 60 fps`.

## Why
Episode 1 V2 proved the mechanics and pacing (`0` collisions, `0` framing errors, `40.3 ms/frame`), but visually it still looked like flat procedural boxes compared to our locked STILLPOINT concept art:
- The harbor background was flat `BoxGeometry` rectangles with painted yellow window squares and a smooth grey dome hill.
- Kova, Rory, and Maren wore flat 2D painted shirts with zero 3D jacket/hoodie/vest geometry, and Rory's black bangs bar covered the top half of his eyes.
- The harbor water was a flat untextured plane with no atmospheric fog, no water reflections, and no Depth-of-Field separation.

Building a reusable **CC0 `.glb` harbor/town kit library + 3D layered R6 clothing + animated water/fog/DoF shaders** fixes Episode 1 *and* automatically upgrades Zones 2–5 and all future STILLPOINT episodes at the same fast 60 fps render speed.

---

## Phase 0 — Safe Cleanup of Old Audit Files (Run First)
1. **DELETE** temporary audit zips & take folders inside `stories/stillpoint_ep01_pier9/`:
   - `_ep01_kova_voice_clone_audit*.zip`
   - `_ep01_kova_f5_audit*.zip`
   - `_ep01_line1_takes_v2.zip`
   - `_ep01_pier9_v1.zip`
   - any `stories/stillpoint_ep01_pier9/audio/line1_takes*` folders
   *(KEEP `story.json`, `scripts/`, `audio/voice.mp3`, `audio/words.json`, `audio/speakers.json`, `audio/fish_inbox/`, `output/`, and `_ep01_pier9_v2.zip` for before/after comparison.)*
2. **DELETE** unused Chatterbox experiments (F5-TTS is locked):
   - `.voice_venv/` *(KEEP `.f5_venv/` and `.kokoro_deps/`!)*
   - `three_v8/scripts/clone_voice.py` *(KEEP `three_v8/scripts/clone_voice_f5.py`!)*
   - `assets/voices/kova_ref_action_12s.wav`, `assets/voices/kova_ref_quiet_12s.wav` *(KEEP `kova_ref_calm_10s`, `kova_ref_calm_5s`, `kova_ref_action`, `kova_ref_quiet` `.wav` + `.txt`!)*
3. **DELETE** old scratch prompt files in `V8/` *(KEEP `docs/STILLPOINT_BIBLE.md` untouched).*

---

## Phase 1 — Reusable CC0 3D `.glb` Harbor & Town Asset Library (`assets/v8_cache/oakhaven_kits/`)
1. First inspect what kits already exist in `assets/v8_cache/v38_pack/kits/` (reusing any clean buildings, crates, barrels, lamps, fences, foliage, benches).
2. Download and unpack **100% CC0 stylized `.glb` kits** from Kenney (`kenney.nl`) into `assets/v8_cache/oakhaven_kits/` (already gitignored under `assets/v8_cache/`):
   - **Kenney Pirate Kit** (wooden docks, pilings, boats/ships, barrels, crates, rope coils, lanterns, palm/coastal props)
   - **Kenney City Kit (Suburban / Commercial)** or **Kenney Fantasy/Retro Town Kit** (real 3D pitched-roof brick/timber buildings with recessed windows, awnings, chimneys, streetlamps — ZERO flat `BoxGeometry` houses!)
   - Mount `/oakhaven_kits/` in both `three_v8/render_episode.mjs` and `three_v8/vite.config.js` pointing to `assets/v8_cache/oakhaven_kits/`.
   - *(Every loaded `.glb` geometry/texture MUST set `userData.shared = true` so `story.dispose()` never breaks across unmount cycles.)*

---

## Phase 2 — Overhaul `three_v8/sets/oakhaven_market_pier.js` (Movie-Grade Harbor Pier)
Replace flat procedural primitives with layered cinematic 3D staging while keeping all **18 existing `OAKHAVEN_MARKET_PIER_MARKS`** at their exact `Y = 0` coordinates (zero broken story marks!):
1. **Real 3D Harbor Town & Breakwater Backdrop:**
   - Replace the flat red box buildings with real multi-story `.glb` coastal buildings (varied heights, pitched terracotta/slate roofs, warm emissive recessed windows, chimneys, harbor silos/lighthouses, and distant rocky headland silhouettes instead of a smooth grey dome).
   - Add 2–3 moored `.glb` wooden fishing boats bobbing gently in the harbor water flanking the pier.
2. **Rich Foreground Pier Props (Non-Colliding Perimeter):**
   - Weathered individual-plank pier deck with real 3D timber pilings, rope bollards, coiled mooring ropes, stacked `.glb` wooden barrels & fish crates, detailed striped market stalls with hanging lanterns, and a proper **open-lattice truss harbor crane** (not solid red boxes!).
   - Keep all walkable actor paths and marks 100% clear (`0` OBB collisions).
3. **Animated Reflective Harbor Water Shader:**
   - Replace the flat untextured water plane with a custom animated normal/ripple water shader (`MeshPhysicalMaterial` or custom `onBeforeCompile` / `ShaderMaterial` with scrolling dual-octave wave normals, golden-hour specular sun glints, Fresnel sky reflection, and subtle foam edge along the pier pilings).
4. **Atmospheric Harbor Depth (`FogExp2` + Volumetric Sun Shafts + Warm Bokeh Lights):**
   - Add warm golden-hour exponential fog (`THREE.FogExp2('#C88C6A', 0.0085)`) inside `harbor_golden` mood so distant buildings naturally recede into cinematic atmospheric haze!
   - Add 2–3 subtle angled golden sunbeams (`createGodRay`) slanting across the Market Pier and Pier 9 Monument Plaza.
   - Upgrade Pier 9 Monument's plinth to stepped, beveled weathered stone with lush multi-layered flower clusters (replacing bare icosahedrons).

---

## Phase 3 — Real 3D Layered R6 Cast Geometry (`three_v8/src/rig.js` + `cast/stillpoint_cast.js`)
Keep **strictly authentic blocky Roblox R6 proportions** (straight rectangular limbs, flat blocky arm ends, smooth beveled cylinder heads, `ArmMeshL`/`ArmMeshR` remaining plain `THREE.Mesh` objects for `qa_framing.js`), and upgrade the 4 Episode 1 characters from flat painted boxes to real 3D layered outfits:
1. **Kova Cross (`kova_age11`):**
   - Add **3D open rain-jacket geometry** parented to `Torso` (left/right mustard front jacket panels slightly proud of an inner charcoal tee, folded 3D rain hood resting behind the neck, bottom hem trim, brass buttons, and 3D sleeve cuffs on `ArmL`/`ArmR`).
   - Keep his red neck-cord + miniature 3D brass-and-quartz Still-Pin cleanly resting over the inner tee.
   - Ensure his **amber-gold hair streak** sits naturally integrated into the front-left locks of `messy_brown.glb` with zero eye occlusion.
2. **Rory Cho (`rory_age11`) — FIX EYE OCCLUSION:**
   - Raise Rory's **crimson ribbed knit beanie** + cuff by **`+0.10` to `+0.14` studs** and replace the solid flat black bangs bar with sculpted wispy black bangs tucked cleanly **ABOVE** his eyebrows so his eyes and terrified expression are **100% visible** in `thumbnail.jpg`, `s03_freeze`, and `s11_rory_statue`!
   - Add **3D hoodie geometry** on `Torso` (folded 3D hoodie collar/hood in back, raised front kangaroo pocket, crimson drawstrings, and cuffed sleeves).
3. **Maren Cross (`maren_age16`):**
   - Add **3D Guild hi-vis vest geometry** over her steel-teal jacket (layered front vest panels with reflective yellow stripes, collar trim, shoulder straps, and brass Guild clasp).
   - Enhance her **right-hand basalt-grey Slate** with subtle matte stone roughness + micro-crack texture so it reads unmistakably as calcified stone in `s08_slate_hand`.
4. **Pier 9 Monument (`pier9_monument` — Arthur Cross):**
   - Add sculpted stone coat lapels/collar + subtle moss/weathering tint near the base + crisp dark crack crevices + **recessed glowing amber eyes (`#FF9F1C`)** with clean emissive bloom on `s14_eyes_wake` (never clipped by hair or the master brass pin).

---

## Phase 4 — Episode 1 V3 Polish & Full Render (`stories/stillpoint_ep01_pier9/`)
1. **Fix `s12_dead_stone` / `s13_monument_wide` caption bleed:** Extend `s12_dead_stone` by `+0.50 s` and trim `s13_monument_wide` by `-0.50 s` so Maren's final words finish cleanly on `s12` and `s13` is a pure silent beat.
2. **Fix `s02_kova_warns` face clarity:** Ensure Kova's raised arm doesn't block his mouth during *"Look up! Rory, get out of the way!"* (adjust `yaw` or pose cleanly).
3. **Enable subtle cinematic Depth-of-Field (`dof`)** on close-ups (`s05_cost`, `s08_slate_hand`, `s14_eyes_wake`, `s15_chimed_back`) so the harbor string lights and town buildings soften into warm bokeh behind the characters.
4. **Run all gates & render V3:**
   - Regression check: `node render_episode.mjs ../stories/019_100_hearts_infinite/story.json --dry-run` (`0` errors).
   - Episode 1 dry-run: `node render_episode.mjs ../stories/stillpoint_ep01_pier9/story.json --dry-run` (`0` schema/lint/collision/framing/404 errors).
   - Quick stills: `node render_episode.mjs ../stories/stillpoint_ep01_pier9/story.json --quick` → inspect `quick_sheet.png` yourself and verify Rory's eyes are 100% clear, the `.glb` town/water/fog look genuinely cinematic, and 3D jackets/vests look crisp.
   - Full render: `node render_episode.mjs ../stories/stillpoint_ep01_pier9/story.json` → package **`stories/stillpoint_ep01_pier9/_ep01_pier9_v3.zip`** (`story.json`, `output/final_60fps.mp4`, `output/thumbnail.jpg`, `output/contact_sheet.png`, `output/v8_benchmark.json`, `audio/words.json`).

## Done When
- Old audit zips & Chatterbox clutter cleaned up (Phase 0 complete).
- `0` collisions, `0` framing errors, `0` black frames, `0` 404s, `gpu_memory_leak: false`, `ms_per_frame <= 60`.
- `stories/stillpoint_ep01_pier9/_ep01_pier9_v3.zip` is ready for side-by-side comparison against V2.
- **STOP before any `publish_episode.py`, `git commit`, or `git push`.**
