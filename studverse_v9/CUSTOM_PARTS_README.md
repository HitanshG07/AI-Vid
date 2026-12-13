# Custom parts (VRoid Studio / Sketchfab CC0 / Mixamo)

The cast is built on the Roblox Starter Rigs (Blender 4.2 add-on). Anything you drop in replaces the built-in fallback
(procedural hair, painted clothing, starter animation clips).

1. **Drop the files in, using these exact names:**
   - Hair: `assets/custom_parts/hair/niko_hair.glb` (or `.vrm`), `sora_hair`, `hale_hair`
   - Outfits: `assets/custom_parts/clothes/niko_outfit.glb` (or `.vrm`), `sora_outfit`, `hale_outfit`
   - Clips: `assets/custom_parts/mixamo/<clip>.fbx` (Mixamo "FBX Binary", 30 fps, either skin option). The file name
     is the clip name: `relaxed_idle`, `casual_talk`, `stir_pot`, `hand_over_mug`, `crouch_sneak`, `freeze_lookback`,
     `adult_stride`, `child_run`.
2. **Check what each file contains.**
   - `.vrm` from VRoid Studio: export as usual. Only the meshes are used: names containing `Hair` for hair,
     clothing/body meshes for outfits.
   - `.glb` from Sketchfab: use CC0 or CC-BY models only (credit CC-BY authors in the description), and trim the file
     so it holds only the hair or only the outfit.
   - Geometry is never cut. Hair is scaled onto the head; outfits are fitted to the body and take their weights from
     the nearest body surface.
3. **Rebuild with one command** (from the repo root), then run the usual dry-run and proof:
   ```
   "C:\Program Files\Blender Foundation\Blender 4.2\blender.exe" --background --python studverse_v9/blender/build_roblox_cast.py
   ```
   Add `-- niko` (or `sora`, `hale`, `bank`) after the command to rebuild only one part.
