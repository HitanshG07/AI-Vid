# Episode 011 Handoff — `011_never_answer_a_knock`

STATUS: UPLOADED

## YouTube Upload (`@studversetales`)
- **Video ID / URL:** `rvxxm8bDimE` (`https://youtube.com/shorts/rvxxm8bDimE`)
- **Studio Edit:** `https://studio.youtube.com/video/rvxxm8bDimE/edit`
- **Playlist:** `StudVerse Stories` (`PLAsecFf-NJR4`)
- **Scheduled Publish:** `2026-11-28T13:30:00Z` (19:00 IST)

## Stage 7 Final Render Output
- **Video:** `output/final_011_never_answer_a_knock.mp4` (`1080x1920`, `24.0 fps`, `47.67s`, video & audio durations match `47.666667s`, `render_seconds=1259.7s` at 16 samples, `mystery` BGM + 13 SFX + captions muxed).
- **Thumbnail:** `output/thumbnail.jpg` (rendered from clean un-subtitled Shot 19 Blender frame with `NEVER ANSWER AFTER MIDNIGHT` headline — zero baked captions or progress bar).
- **Final Polish Applied:**
  - S07 (`00:14–00:15`): Parked `Prop_Phone_Hand` on `SideTable` (`phone_card` overlay shows the text) and lowered Sam's framing (`aim.z += 0.35`) so `phone_card` clears his hair.
  - S13 (`00:27`): Relaxed Sam's arms (`preset="idle"`) and moved `CAM_B13` to `(-0.2, -4.2, 4.6)` (`lens=22`) so his striped sleeve no longer blocks Toby's face.
  - S06 & Closeups: Reduced Sam's rim light (`energy=32.0`), moved `LivingRoom_HallFill` (`energy=140.0`), and added `LivingRoom_WallBounce` / `LivingRoom_BackBounce` so Sam's hair stays jet black and closeups have subtle room depth.
  - S09 (`00:18–00:19`): Smooth-shaded `FrontDoor_Knob`, `FrontDoor_KnobRose`, and `FrontDoor_Deadbolt` (`use_smooth = True`).
  - S10 (`00:22`): Kept Toby 2.0 studs behind Sam at the hallway doorway (`(-6.8, 1.4)` vs `(-8.8, 0.4)`).

## V7.1 Upgrade & Episode 012 Rebuild (Ready for QA Inspection Before Final Render)

### Phase 1: Render Speedups (No Quality Loss)
- `engine/_bl_render.py`: `sc.render.image_settings.compression = 0` and `sc.render.use_persistent_data = True` (verified face texture swaps update cleanly across cuts).
- `engine/lighting_helpers.py`: `lamp.data.use_shadow = False` on `attach_character_fill_light()`, added `attach_rim_light()` for cool hair/wall separation; `FINAL_SAMPLES` restored to `16`.

### Phase 2: V7.1 Animation & Camera Engine (`rig_helpers.py`, `camera_helpers.py`)
- Relaxed natural idle arms (`Upperarm.R: (4, 0, 2)`, `Upperarm.L: (4, 0, -2)`, `Lowerarm: (-10, 0, 0)`).
- Auto-facing `animate_walk(..., auto_face=True)` (`atan2(-dx, dy)` + torso lean/bob) — zero backward moonwalking.
- Added `face_target(arm, target_xy, frame)` for eye contact and prop reactions.
- Added non-overwriting `animate_idle_talk(..., preserve_arms=True)` and new action presets (`block`, `hold_phone`, `hold_flashlight`, `pull_curtain`, `menacing_loom`).
- Added `camera_helpers.frame_prop()` (tight cutaway insert shots) and `camera_helpers.add_shake()` (damped camera jitter keyed strictly from `start_frame + 1` onward).

### Phase 3: Dressed Living Room & Open-Window Porch (`scripts/01_world.py`)
- **Open Window Cutout:** Replaced solid `ExtHouseTrim` with 6 segmented `ExtWall_*` siding panels leaving `(X=3..7, Z=2.5..6.5)` open to the midnight porch, streetlamp, and trees.
- **Interior Sightlines:** Beveled sofa with cushions, warm glowing floor lamp, framed wall art, paneled front door + deadbolt + turning brass lever (`FrontDoor_Knob`), 5-pleat `Curtain_L`/`Curtain_R`, hallway archway (`WallLeft` opening + recessed hallway), and handheld `Prop_Phone_Hand` + `Prop_Flashlight` (with `Flashlight_Beam`).
- **Midnight Porch:** Porch columns, railings, balusters, front steps, warm glowing sconce, horizontal lap siding, cold blue streetlamp cone, and distant tree silhouettes.

### Phase 4: Shot-by-Shot Fixes (`02_cast.py`, `03_animate.py`, `04_render.py`)
- **Hair:** Sam (`mafia_side_part_black` + cool rim light), Toby & Mimic (`charmer_brown` — zero temple clipping, `hair_blocks_face=0`).
- **Acting & Continuity:** S03/S06/S13 eye contact & `point`/`block` gestures with panicked faces; S04/S08 physical `FrontDoor` rattle + `add_shake`; S07 glowing `Prop_Phone_Hand` in Sam's hand; S09 tight `frame_prop` cutaway on turning `FrontDoor_Knob`; S10 forward run with `Prop_Flashlight` toward hallway archway; S11 Mimic clearly waving (`preserve_arms=True`) on dressed porch; S14 slow creeping `push_in`; S15 clear of Sam; S16 Sam walks forward and visibly pulls `Curtain_L` open; S17 empty porch reveal + `add_shake`; S19–S22 Toby behind Sam with `Red Glowing Eyes` + `menacing_loom` (no `arms_up`/`cheer`), both facing each other in S22.
- **Clean Thumbnail (`04_render.py`):** Renders `output/thumbnail.jpg` from the clean un-subtitled Blender frame of Shot 19 (no baked captions or progress bar).

### QA Stills & Verification
- `qa_stills/stage3_world_check.png`, `qa_stills/hair_fit_check.png`, `qa_stills/contact_sheet.png`, and `qa_stills/shot03/07/09/11/15/16/17/18/21/22_mid.png` inspected.
- `python blender_v7/tests/test_v7_blender.py`: PASS (8/8).
- `python pipeline/test_v6_suite.py`: PASS (30/30).

## Next-Stage Prompt (Stage 7: Final Render)
```text
Run Stage 7 final render for Episode 012 (C:\AI-Vid\blender_v7\episodes\012_never_answer_a_knock) at 16 samples (NO upload yet):
1. cd C:\AI-Vid\blender_v7 && python episodes/012_never_answer_a_knock/scripts/04_render.py final mystery
2. Verify output/final_012_never_answer_a_knock.mp4 and output/thumbnail.jpg, then report ready for review.
```
