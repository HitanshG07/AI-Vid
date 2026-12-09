---
name: threejs-r6-cinema
description: Cinema directing, deterministic R6 spring animation, 35mm/85mm lens grammar, and PBR harbor lighting rules for StudVerse Tales Three.js V8 (STILLPOINT & standalone Shorts).
---
# Three.js R6 Cinema Directing & Animation Standard (`three_v8/`)

Use this skill whenever authoring or upgrading `three_v8/` code, sets, rigs, or `story.json` episodes for **STILLPOINT** (serialized flagship universe) or **Standalone "In This World" Shorts**.

## 1. Deterministic R6 Animation Laws (`src/anim.js`, `src/rig.js`)
- **Zero wall-clock state:** Every animation function MUST be closed-form O(1) evaluated from frame time `t` / elapsed `dt` so `storyQa(step)` and random-access `snap(name, f)` are 100% deterministic.
- **No synchronous "twinning":** Drive pose transitions through `springStep(dt, 0, 1, { freq, zeta, antic })` with hierarchical overlapping phase lag:
  - `HeadPivot` leads (`0.00 s`) -> `Torso` twists/leans (`+0.05 s`) -> Lead Arm arcs (`+0.08 s`) -> Follow Arm counterbalances (`+0.13 s`).
- **Curved arm arcs & torso twist:** Always add outward parabolic arc on raised arms and non-zero `twist` on acting presets (`point`, `rescue_lunge`, `shock_recoil`, `offer_heart`, `talk_expressive`), with `HeadPivot` counter-rotating `-0.85 * twist` so 2D anime faces stay locked on target.
- **Parent 3D clothing to `parts.Torso`:** Any 3D jacket, vest, hoodie, or chest accessory MUST be parented to `parts.Torso` (offset `y - 3.0`), NEVER `root`, so clothing twists and breathes with the torso. Keep `ArmMeshL`/`ArmMeshR` as plain `THREE.Mesh` objects (`qa_framing.js` reads their geometry).
- **Audio-driven dialogue:** Drive `talk_expressive` gestures from live `audio.rms` syllable peaks, never uniform sine waving. Keep Stone Monuments (`monumentEyes`) 100% static (zero breathing or blinking).

## 2. Cinema Directing vs. Generic Roblox Short Feel (`src/camera.js`, `src/postfx.js`, `story.json`)
- **For STILLPOINT (`meta.series: "stillpoint"`):**
  - **NEVER** use cartoon Short overlays (`comic_accent` `!`/`sweat`, white `impact_lines` speedlines) or `roblox-story-bg.mp3`. Use atmospheric score (`music_soft.wav` / `music_swell.wav`), diegetic VFX (`chime_ring`, `#FF9F1C` amber wireframe, `monument_eyes_glow`), and silent *ma* breathing beats (`0.6–1.4 s`).
  - **Lens grammar (`camera.lens`):** `35mm` for wides/two-shots, `50mm` for grounded dialogue/OTS, `85mm` + `dof: 3.4–4.2` for compressed emotional close-ups, subtle `dutch: ±0.04..0.06` only on shock/revelation beats, and `rack_to` for focus pulls.
  - **Lighting contrast:** Maintain `4:1–6:1` key-to-fill ratios (warm key vs. cool shadow bounce + `FogExp2`), `±32°` off-axis 3/4 rim light, and the post-AgX `ColorGradeEffect` (cool indigo shadows + warm amber highlights + subtle vignette).
  - **Show the hero action:** Never leave the protagonist off-screen during the climax action beat (e.g., Kova, Rory, and the frozen crate MUST all be clearly visible in `s03_freeze`).
- **For Standalone Shorts (`meta.series: "standalone"`):** Keep `ColorGradeEffect` neutral (`[1,1,1]`, vignette `0`) and preserve full backward compatibility with `stories/019_100_hearts_infinite/story.json`.

## 3. Non-Negotiable Owner Rules
- **Story location:** ALL stories and ALL renders/zips/audio MUST live in repo-root `stories/<ID>_<slug>/`.
- **Publishing:** NEVER run `publish_episode.py` without explicit owner `"approve"`; ALWAYS default to Scheduled **7:00 PM IST (`+05:30`)**, `Made for Kids = No`, `containsSyntheticMedia = False`.
- **QA Gates:** Always pass `--dry-run` (`0` schema, `0` lint, `0` collisions, `0` framing errors, `0` 404s) and inspect `--quick` stills before full 60 fps capture.


## Locked Visual Reference Sheets
- Cast target: `reference/STILLPOINT_EP01_CHARACTER_SHEET.png` (authentic blocky Roblox R6 proportions, matte PBR hair/skin/fabric, high-contrast pale crystalline `right_knuckles` Slate, cracked basalt Monument).
- Environment target: `reference/OAKHAVEN_PIER9_ASSET_SHEET.png` (weathered damp timber planks, warm glowing harbor windows, twilight indigo water reflections, volumetric sunset god-rays, `N8AO` contact shadows, emissive-only bloom).
