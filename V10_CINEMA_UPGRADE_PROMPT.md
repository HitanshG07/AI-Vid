# 1-Shot V10 Cinema Quality Upgrade Prompt (Claude Code & Antigravity)
## Upgrades Ep021 & All Future Episodes to Real Poly Haven PBR + 2K HDRIs + CC0 3D Props + Cinematic `qa_gate.py`

I just extracted `studverse_v10_cinema_upgrade_v1.zip` into this repo. It added/upgraded:
- `tools/fetch_cinema_assets.py` (auto-downloads 8 Poly Haven 1K PBR textures, 5 2K `.exr` HDRIs, and 6 CC0 3D glTF town props)
- `engine/pbr_cinema_lib.py` (Blender 5.2.5 LTS box-projected PBR + wet puddles, 2K HDRI World shader, 0-cost Compositor Mist Pass + Fog Glow, and glTF prop importer)
- Upgraded `engine/qa_gate.py` (`allow_no_actor`, `allow_tight_crop`, `FLOOR_FLOAT = 0.58`)
- `assets/fonts/Montserrat-Bold.ttf` (already confirmed working)
- Updated `studverse-r6-cinema` skill (`.claude/skills/`, `.agent/skills/`, `.agents/skills/`)

Execute all steps below automatically (zero manual work for me), then **STOP at Gate 0.5** for my visual sign-off before full render:

1. **Auto-Fetch the Real CC0 Cinema Asset Library:**
   Run `python tools/fetch_cinema_assets.py` and confirm `assets/cinema_library_manifest.json` created cleanly with all 8 PBR texture sets, 5 2K HDRIs, and 6 CC0 glTF props.

2. **Upgrade `stories/ep021_never_let_the_ring_go_dark/blender/build_world.py` Using `engine/pbr_cinema_lib.py`:**
   - **Real Box-Projected PBR + Fix Crooked Roof Wedges:** Texture the plaza ground, archway, houses, roofs, cliffs, bell tower, and bonfire logs with `make_pbr_material()` (`cobblestone` with `wet_puddle=0.85` in Act 2/3, `stone_wall`, `plaster_wall` with warm Mediterranean tints, `roof_tiles`, `cliff_rock`, `wood_planks`, `bark_log`). Fix the house roofs so they sit cleanly aligned as proper pitched gable/hip roofs (no sideways/skewed floating red wedges!) with recessed dark window frames and overhangs.
   - **Real 2K HDRI Skies (Eliminate Pitch-Black Act-2 Sky & Flat Ground):** Replace flat world shaders with `set_hdri_world()` (`golden_sunset` in Act 1, `storm_overcast` in Act 2 so the storm sky has moody dark clouds instead of pure `#000000` black, and `morning_sunrise` in Act 3 Beat 10). Keep warm low bounce lights in Act 1 so foreground cobblestones read richly textured, never muddy brown/black.
   - **Real CC0 3D Town Props:** Replace blocky streetlamps (including the pink-striped pole), barrels, crates, plaza benches, and cliff rocks with real imported Poly Haven glTF props (`import_polyhaven_prop`: `street_lamp`, `lantern`, `barrel`, `wooden_crate`, `cliff_rocks`, `plaza_bench`). Seat the 1.5x neon-orange blocky cat cleanly on top of the imported wrought-iron `street_lamp` hood.
   - **Kill the Rectangular Fog Band & Upgrade Mist Pass:** Wire `setup_cinema_compositor()` for Blender 5.2's 0-cost Mist Pass + Fog Glow bloom (`hue_sat=1.16`, `glare_threshold=1.8`). Replace the single rectangular `FogWall` box (which still showed as a flat horizontal band/brick with voxel stair-stepping in shots 1, 2, 19, 20, and 32) with an organic cluster of overlapping multi-height billowy cloud domes/spheres (`emit <= 0.05`, feathered noise density) so it reads as a towering rolling storm bank. Keep `sc.eevee.volumetric_samples = 16` and `taa_render_samples = 12`.
   - **Upgrade Shot 31–32 Rainbow Climax (No Laser Pick-Up Sticks):** Replace the ~50 thin criss-crossing neon laser lines in Shots 31–32 with soft, wide translucent volumetric/shader rainbow prism light shafts radiating cleanly from the bell tower + a glowing translucent rainbow dome canopy arching over the town, AND re-light the overhead sky lanterns warm gold in Shot 32 so they don't silhouette pitch-black against the dome!

3. **Upgrade Framing, Shot 17 & R6 Acting Using the New `engine/qa_gate.py` (`animate_shots.py` & `compiled.json`):**
   - **Pure Cat Shots (06 & 34) & Clean Sign/Aerial Shots (09, 10, 32, 35):** Mark shots `06, 09, 10, 32, 34, 35` with `"allow_no_actor": true` (or `"type": "sign_only"` / `"aerial"` / `"prop_insert"`). REMOVE Mrs. Finch from Shots 06 & 34 so both shots stay framed directly on the orange blocky cat atop the wrought-iron `street_lamp` from start to finish, and remove the forced corner Kova/townsfolk from Shots 09, 10, 32, 35.
   - **Fix Shot 17 (Departing Train Flashback):** Re-aim Shot 17's camera squarely onto Kova in the foreground watching Mom's departing train receding down the lit track (no empty white/brown frame with Kova pushed to the left edge).
   - **True `@SensBloxx` Tight Close-Ups & Snappy 60° R6 Sprint:** Mark dramatic close-ups (`13, 16, 25, 26, 27`) with `"allow_tight_crop": true` for punchier emotional framing, and unlock full `55–65 deg` R6 sprint leg arcs now that `FLOOR_FLOAT = 0.58`.

4. **Rebuild, Verify & Pause at Gate 0.5:**
   - Rebuild `ep021.blend`, run `engine/qa_gate.py` (confirm **0 issues**), re-render `qa/gate05_lookdev_quad.jpg`, `qa/gate05_motion_strip.jpg`, `qa/staging_sheet.jpg`, plus a single full-res check frame of **Shot 17** and **Shot 32**, benchmark 3 full-res (`1080x1920`, `samples=12`) frames for the real ETA, and **STOP for my visual sign-off before running `render_chunks.py full`**.
