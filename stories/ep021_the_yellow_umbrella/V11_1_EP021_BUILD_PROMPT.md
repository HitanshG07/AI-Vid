# StudVerse V11.1 glTF-Native Build Prompt — Episode 021: *The Yellow Umbrella* (Tight Kid-Friendly Cut)

Copy and paste this entire prompt into Claude Code or Antigravity inside `c:\AI-Vid\` after unzipping `studverse_v11_1_ep021_yellow_umbrella_pack.zip` into `c:\AI-Vid\`.

---

You are building **StudVerse V11.1 Episode 021: *The Yellow Umbrella*** in `c:\AI-Vid\stories\ep021_the_yellow_umbrella\` using the calibrated **V11.1 glTF-Native Hybrid** pipeline (Blender 5.2.5 LTS authoring -> single GLB + `v11_manifest.json` -> RTX 4060 Three.js fast renderer).

## 1. Pre-Built Assets Already in `stories/ep021_the_yellow_umbrella/`
- `story.json` — 12 tight, zero-redundancy shots synced strictly to `words.json` word boundaries (`75.24s` / `2257` frames at 30 fps, zero mid-word cuts).
- `words.json` — word-level timestamps (if you have local Whisper / `audio/wer.py`, optionally refine timestamps on `audio/ep021_vo.wav` and re-snap `story.json` shot cuts to zero mid-word cuts before animating).
- `audio/ep021_vo.wav` — final kid-friendly narration (`Puck`, `75.24s`, simple words, zero filler).
- `audio/ep021_bgm_score.mp3` — original instrumental piano/strings score.
- `audio/ep021_master_mix.mp3` — mastered 48 kHz stereo `-14.0 LUFS` mix with a 3.2-second dead-silence BGM dropout at `46.04s–49.24s` ("Then the big boss door opened").
- `captions/ep021_subs.ass` — 1-word `Montserrat Bold` 9:16 Shorts captions (`MarginV=420`).
- `lookdev_references/` — 8 bespoke 9:16 Pure-R6 reference frames + `ep021_qa_sheet.jpg`.

## 2. Mandatory V11.1 glTF-Native Cast & Asset Lock
Use ONLY the calibrated `engine/gltf_r6_rig_v11.py` helpers (`attach_gltf_face_decal(cols=6, rows=8)`, `bake_outfit_with_skin()`, `apply_gltf_outfit()`, `fix_ugc_hair_normals()`, `set_gltf_visibility()`):

1. **Leo (Protagonist — Kind Boy):**
   - Rig: Starter Blocky R6 (`assets/r6_starter/`).
   - Hair: `short_wavy_brown` (3,007 verts — verified clean in V11.1 calibration).
   - Outfit: `017_Chloe_v2` (light-blue collared shirt, dark navy pants, white/grey sneakers), skin-baked via `bake_outfit_with_skin()`.
2. **Victor (Antagonist — Man in the Fancy Suit):**
   - Rig: Starter Blocky R6.
   - Hair: `brown_bun` (1,151 verts — verified slick dark pompadour in `hair_lineup.png`).
   - Outfit: Charcoal tailored suit with red tie (`018_Vance` or clean custom UV baked onto skin via `bake_outfit_with_skin()`).
   - Hero Accessory: Shiny gold wristwatch on left wrist.
3. **Mrs. Clara (Sweet Old Lady -> THE BOSS):**
   - Rig: Starter Blocky R6.
   - Hair: `vintage_50s_brown` (5,999 verts, tinted silver-grey in Principled BSDF).
   - Outfit: Cozy rain coat in Set 01 (Shots 1–5) -> sharp navy boss blazer in Set 02 (Shots 9–12), skin-baked via `bake_outfit_with_skin()`.
4. **Blacklisted Assets (NEVER USE):** `messy_brown`, `beanie_hat`, `curly_hair_a`, `hide_render` visibility toggles, MixRGB/Shader-Mix nodes, or Eevee full-episode renders.

## 3. Two Sets & Zero-Placeholder Hero Props (Match `lookdev_references/`)
- **Set 01 (`set_01_rainy_crosswalk`, Shots 1–5):** Wet asphalt crosswalk, reflective puddles, warm streetlamps, dark city storefronts, HDRI `overcast_soil_puresky_2k.exr` (sharp sky + blurred IBL), thin shadowless rain streaks toggled via `set_gltf_visibility()` (visible Shots 1–5, scale-0 hidden Shots 6–12).
- **Set 02 (`set_02_office_waiting_room`, Shots 6–12):** Sunlit modern corporate lobby with floor-to-ceiling windows, warm wooden bench, brushed-steel elevator doors, potted plant, and hero frosted-glass double doors labeled **`THE BOSS`**, HDRI `spruit_sunrise_2k.exr`.
- **Hero Props (Zero Placeholders):**
  - **Leo's Bright Yellow Umbrella:** Smooth 8-ribbed bright yellow canopy (`#FFD000`), slender shaft, and curved wooden J-handle (open Shots 4–5, closed Shots 9–12).
  - **Mrs. Clara's Little Black Umbrella:** Intact (Shot 1) and snapped in half in puddle (Shots 2–4).
  - **Leo's Damp Paper Folder:** Held in Shots 6–9.

## 4. Execution Sequence & Mandatory Gate-0.5 HARD STOP
1. Build `stories/ep021_the_yellow_umbrella/build_ep021_v11.py` using `engine/gltf_r6_rig_v11.py` + `engine/anim_library_v11.py` + `engine/export_v11_glb.py` to export `ep021_v11.glb` + `v11_manifest.json`.
2. Run Three.js **Gate-0.5 fast animatic** (`360×640`, 15 fps, ~60 seconds):
   ```bash
   node v11_renderer/render_v11.mjs --story stories/ep021_the_yellow_umbrella --mode animatic
   node v11_renderer/render_v11.mjs --story stories/ep021_the_yellow_umbrella --mode gate05
   ```
3. **HARD STOP:** Do NOT run `--mode full` yet! Report back with:
   - `stories/ep021_the_yellow_umbrella/qa/gate05_contact_sheet.jpg` (12-shot contact sheet)
   - `stories/ep021_the_yellow_umbrella/qa/gate05_animatic.mp4`
   - Confirmation that all 6 V11.1 checks pass across all 12 shots.
4. Only after I approve Gate-0.5, run `--mode full` (1080×1920, 30 fps, ~3–4 minutes on RTX 4060) and mux with `audio/ep021_master_mix.mp3` and burn `captions/ep021_subs.ass`.
