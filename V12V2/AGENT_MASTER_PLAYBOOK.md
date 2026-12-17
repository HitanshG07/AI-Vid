# V12V2 Agent Master Playbook

This playbook works with any model: Claude, Codex, Gemini, GPT. Follow it top to bottom. Every command runs from the **repo root** (`C:\AI-Vid`) on Windows 11 with an RTX 4060.

```
BL  = tools/blender-5.2.5/blender.exe            (always: -b --factory-startup --gpu-backend opengl for builds)
PYA = venvs/audio_cpu/Scripts/python.exe          (numpy, soundfile, kokoro, faster-whisper, PIL)
PY  = python                                      (system Python 3.12; Stage 0 is stdlib-only)
EP  = stories/<ID>_<slug>                         (one folder per episode; everything for it lives there)
```

---

## 0. Conventions you must not get wrong

- **Units**: 1 stud = 1 Blender unit = 1 three.js unit. The ground (sidewalk top) is at `ctx.set["ground_z"]` (0.25 on `bus_stop_street`).
- **Facing**: actors face **+Y**. The character's right is **+X**. Root yaw 0 means facing +Y; yaw 180 means facing −Y, toward the street and the default camera side. Yaw rotates counter-clockwise.
- **Joint eulers (degrees)** use Starter-bone semantics on the rigid joints `Torso, Head, ArmR, ArmL, LegR, LegL`:
  - Arms and legs (bone points down): **X** raises the limb forward. **+Z swings the RIGHT hand inward** and −Z swings it outward/up, mirrored for the left (`wave_R` = `ArmR (0,0,-150)`).
  - Head and torso (bone points up): **X** = nod (negative looks down). **+Y** turns to the character's **left**.
  - Tested in `tests/` (arm polarity). Never key `Head.001` or any Starter bone; the Starter armature is deleted on import.
- **Coordinates in manifest/three.js**: Blender (x, y, z) → three (x, z, −y). The camera quaternion is `q_C · q_b` with C = −90° about X (`export_v12_glb.quat_three`).

## 1. Author `EP/story.json`

Start from `V12V2/templates/episode_starter/story.json`. Shots are defined by **word indexes**, never seconds.

| Key | Meaning |
|---|---|
| `episode_id`, `title`, `narration`, `meaning` | `narration` is the exact voiced script, split on whitespace. Word *i* is `narration.split()[i]`. `meaning` is the earned lesson (required by the channel). |
| `fps` / `tail_sec` | 30 / hold after the last word (default 0.6). |
| `audio` | `voice` (Kokoro `am_*`/`af_*`), `speed`, `lead_in`, `sentence_gap`, `bgm` (file in `assets/bgm`), `bgm_db`, `rain_db`, `bgm_drops:[{word, sec, db}]` (twist accent = **partial duck**, default 12 dB, 10–14; never full silence: none of the 42 benchmark Shorts mutes music), `sfx:[{word, file, db, offset}]` (files in `assets/sfx`), `master:"audio/master.wav"`. |
| `caption_emphasis` | Word indexes shown in gold (twist and power words). |
| `set` | `kit` (`bus_stop_street`), `hdri` (`storm_overcast`, `twilight_night`, `golden_sunset`, `clear_day`, `morning_sunrise`), `hdri_strength`, `hdri_rotation`, `rain`, `rim_energy`, `rim_color`, `fog {color, density}`, `exposure`. |
| `cast.<id>` | `gender` (required), `hair` (allow-list only), `skin` [sRGB 0–1], `shirt` / `pants` (585×559 PNGs in `assets/outfits`), optional `hair_tint`, `shirt_color` / `pants_color` when there is no template. |
| `props.<id>` | `asset` (key of `hero_props_v12.BUILDERS`), then either `holder` + `hand` (`R`/`L`) or `mark`. `from_word` / `to_word` show and hide it at word starts using scale 0 (swap intact → snapped this way). |
| `shots[]` | `id`, `words:[first,last]` (contiguous, covering every word exactly once), `preset`, `subject` (an actor id, or `"world"` for a character-free shot with `view` from the kit or explicit `pos`/`aim`/`focal`), optional `subject2` (frames the midpoint), `move` (default `push_in` 0.10), `move_amount`, `side` (±1), `camera_yaw`, `cam_dz`, `follow` (track a walking subject), `shake_words:[i]`, `transition_in:{type: flash_white\|flash_black, frames: 2–6}` (world shifts / impacts), `grade` (per-shot preset), `fog` (per-act haze density 0–0.08, default from `set.fog`). |
| `shots[].actors.<id>` | `mark` (from the kit), `yaw`, `pose`, `face`, `gaze`, `present:false` to hide at the cut. Actors not listed keep their last state. Actors never listed before their first shot are hidden. |
| `shots[].events[]` | `{word, actor, pose?, face?, gaze?, walk_to?, yaw?, style?}`. Fires at the word's start frame, clamped to 1 frame before the next cut. `style`: `back` (anticipation + overshoot, the default for events), `smooth` or `snap`. |

### Vocabulary (read the source of truth if in doubt)

- **Presets** (`engine/camera_presets.PRESETS`): `establish_35`, `wide_35`, `two_shot_50`, `three_quarter_50`, `over_shoulder_50`, `close_85` (DOF), `insert_85` (DOF).
- **Moves** (`schema_v12.MOVES`): `push_in` (default), `pull_out`, `dolly_left`, `dolly_right`, `crane_up` (pedestal), `pan_left`, `pan_right`, `tilt_up`, `tilt_down`, `handheld`, `static`. **Stage 0 allows at most 1 `static` shot per episode** (benchmark: SensBloxx 7 % static, 69 % push/pull, 16 % pan/tilt).
- **World views** (`layer_set_lighting` kit `views`): `street_high`, `lamp_rain`, `rain_street_low`, `busstop_sign`. Use `subject:"world"` for establishing / sign / sky / prop holds (benchmark: 29 % of SensBloxx shots have no character).
- **Grades** (`schema_v12.GRADES`, `viewer.js GRADE_PRESETS`): `none`, `sepia` (flashback), `desat` (grief / numb), `red_void` (other realm / danger), `cool_night`, `warm_memory`. Base look = AgX (Blender LUT) + split-tone (cool shadows, warm highlights), sat 1.25, contrast 1.26.
- **Transitions**: hard cut by default (99 % in the benchmark); `flash_white`/`flash_black` 2–6 frames only for world shifts and impacts.
- **Gaze** (`schema_v12.GAZES`): `camera`, `forward`, `down`, `up`, `left`, `right`, `actor:<id>`.
- **Poses** (`anim_library_v12.POSES`): `rest`, `sad`, `hold_umbrella_R`, `share_umbrella_R`, `hold_low_R`, `sad_hold_low_R`, `shrug`, `point_R`, `wave_R`, `hands_chest`, `recoil`, `sit`. You can also pass a dict of joint → [x, y, z]; unlisted joints take the rest pose.
- **Faces** (`assets/faces/emotion_map.json`):
  - neutral: `neutral`, `calm`, `thinking`, `listening`
  - happy: `happy`, `gentle_smile`, `big_smile`, `grateful`, `relieved`
  - smug: `proud`, `smug`, `sly`
  - sad: `sad`, `worried`, `lonely`, `crying`, `ashamed`
  - angry: `angry`, `stern`, `annoyed`, `furious`
  - shocked: `shocked`, `gasp`, `scared`
  - other: `awe`, `strain`, `effort`
- **Marks** (`layer_set_lighting.kit_bus_stop_street`): `shelter_l`, `shelter_r`, `leo_spot`, `mia_spot`, `mia_share`. Value = (x, y, z, yaw). For new blocking, add marks to the kit (L3); never hard-code positions in the story.
- **Set kits** (`story.set.kit`): `bus_stop_street` (rainy dusk), `day_street` (sun, BAKERY/TOYS/MARKET shops, no rain), `night_street` (moon + 15 kW warm lamps, wet road, rain), `warm_interior` (cafe room, open 4th wall, pendants, dusk windows, lit back room). The new kits share the marks `leo_spot`, `mia_spot`, `mia_share` (two-shot pair), `left_a`, `left_b`; views: streets `street_high`, `street_low`, `lamp_up`, `shop_sign`; interior `room_wide`, `door_glow`, `window_dusk`, `menu_sign`. Calibration parity is verified on the street kit; the interior has its own runner (`_kits_test/calib_interior/`), see VERIFICATION.
- **Crowd** (`story.crowd`, `engine/crowd_v12.py`): `{"seed", "standers", "walkers", "area":[x0,x1,y0,y1], "keep_clear":[[x,y,r]], "umbrella_share", "walk_lane_y":[y]}`. Extras are rigid R6 with gender-locked outfits, allow-list hair, closed-mouth faces, living idles; they face the street, keep 7 studs from the cast's marks, 5.2 studs from each other and 3.6 studs from walk lanes; walkers on a lane share direction/speed and wait off-screen in line. Stage 1 checks extras for clipping and teleports too.
- **Rule-sign shots**: keep the camera move inside the text-safe margin (sign wording >= 8 % from every frame edge at START, MID and END); pans on signs are small (`move_amount` <= 0.05) or aim at the sign centre (Ep021-showcase S1 END clipped "SHELTER").
- **Kit gates**: street kits are covered by the hard automated calibration gate (6/6). `warm_interior` is "use with visual review": owner Gate-0.5 sign-off on its audit sheet until a per-room probe grid exists (interior parity MAE 0.080 / SSIM 0.836).
- **Rule sign** (prop `asset: "sign"`): `{"asset":"sign","text":"SHELTER CLOSED|ROOF REPAIR","width":3.6,"style":"post"|"wall","at":[x,y,z,yaw]}` (`|` breaks lines). Pair it with a `subject:"world"` insert shot at the open and/or the close (benchmark: SensBloxx states the world rule on a sign). Any prop may use `at` instead of a kit `mark`.
- **Props** (`hero_props_v12.BUILDERS`): `umbrella_yellow_open`, `umbrella_yellow_closed`, `umbrella_black_intact`, `umbrella_black_snapped`, `bench`, `bus_shelter`, `boss_doors` (office only, never on the street), `folder`, `wristwatch`, `streetlamp`, `potted_plant`.
- **Hair allow-list**: `short_wavy_brown`, `brown_bun`, `vintage_50s_brown`, `spiky_blonde`, `blonde_a`, `girl_long`, `ponytail_black`. **Blacklisted**: `messy_brown`, `beanie_hat`, `curly_hair_a`.

### Writing rules that the gates enforce or the owner expects

- 5-year-old clarity, with an earned meaning for 20–40 year olds.
- **Episode targets (Ep022+, measured from SensBloxx, see `research/STORY_PATTERNS.md`)**: **106–136 s** (use the 100–165 s band), **~36 shots** (a shot every 2.4–3.9 s), narration **~205 WPM** (Kokoro speed ~1.35–1.45, `sentence_gap` ~0.12), **5–8 word sentences** with one-word beat lines, grade-2 vocabulary, first person.
- **Beat template T1/T2**: line 1 `In this world, <rule>.` → line 2 `You see, <playful examples>` (≤6 s) → stakes by ~14 s → `My name is <Name>` + mocked weakness at ~23 % → plant an elder saying / object by 35 % → reframe twist at **50–60 %** → 3 escalations (`Then another. And another.`) → climax ~80 % paid off by the plant → warm present-tense ritual ending (`Now, every <time>, … Just in case.`). No cliffhangers, no soft-moral endings (SensBloxx's lowest-view videos).
- **World-first camera**: open on a held `world` establishing shot (~5 s), ~45 % wide/establishing shots, ≤20 % gaze at camera, rule signs as inserts at open and close.
- **Packaging**: title = the rule / warning in 3–6 Title Case words (no CAPS, no "In this world" in the title); thumbnail = real frame + one big white word; post 18:30–19:30 IST.
- The duration (last word end + tail) must fall in a band: **20–30 s, 31–56 s, 56.1–80 s, or 100–165 s**.
- The lexicon (`qa/lexicon.json`): if the narration says *floor / down / ground*, the shot subject must have `gaze:"down"`. *Smiled / happy* needs a happy-family face. *Stern / angry* needs the angry family. *Sad / wet / alone* forbids happy-only faces. *Snapped / shocked* needs shocked, sad or angry.
- Each shot is at least 15 frames. Two actors side by side need about 4.4 studs or more between centres, or Stage 1 `arm_clip` fails.

## 2. Audio → words → master → captions

```
PYA V12V2/engine/audio_master_v12.py vo EP        # Kokoro TTS -> EP/audio/vo.wav + words.json (faster-whisper)
PYA V12V2/engine/audio_master_v12.py mix EP       # VO + rain bed + SFX + BGM drops -> EP/audio/master.wav (-14 LUFS, <=-1 dBTP)
PYA V12V2/engine/audio_master_v12.py captions EP  # EP/audio/captions.ass (1 word, Montserrat Bold)
```
(`all` runs all three.) If `[align] WARNING` prints, the heard word count differs from the script. Reword the script (for example "Speed run." rather than "Speedrun"), regenerate, and only then set shot word indexes.

## 3. Stage 0 lint (cheap, run first and after every story edit)

```
PY V12V2/qa/stage0_lint.py EP          ->  EP/qa/stage0.json, exit 1 on failure
```
Checks: schema, words match the script, word coverage, presets, moves, gazes, faces, duration band, zero mid-word cuts, shots ≥ 15 frames, hair lists, outfits are 585×559, gender, the narration lexicon, and master loudness (−14.0 ± 0.5 LUFS, TP ≤ −1.0).

## 4. Build (Blender, ~15 s for a 23 s episode)

```
BL -b --factory-startup --gpu-backend opengl --python V12V2/engine/build_episode.py -- EP
```
Order: L3 set → L2 rigs (plans) → L4 props/VFX → L1 camera → sample → bake L2 + L4 → L1 occlusion solve (re-bakes if a camera moved) → write the camera and rim → save `EP/build/scene.blend` → export `scene.glb` + `manifest.json` + `build_report.json`.
Read `build_report.json`. It lists `failures`, `occlusion` per shot, `camera_variants` (non-zero = the solver re-angled), and `glb_bytes` (must be ≤ 25 MB).

## 5. Gate-0.5 render (WebGL2, RTX via ANGLE D3D11)

```
cd V12V2/v12_renderer && node render_v12.mjs --build ../../EP/build --mode gate05
```
This writes `EP/build/gate05.mp4` (540×960, 30 fps, audio + burned captions), `EP/build/gate05_frames/s<id>_<START|MID|END>.jpg` and `render_report_gate05.json` (GPU name, face texture uuids). Install once with `npm run setup` in `V12V2/v12_renderer`.
Other modes: `--mode animatic` (360×640 at 15 fps), `--mode calibration --frames 0,30,60`, `--mode full` (1080×1920 master), and `--compare-ref <img|video>` for a side-by-side hstack.

## 6. Stage 1 geometry QA (Blender, needs the render report from step 5)

```
BL -b EP/build/scene.blend --gpu-backend opengl --python V12V2/qa/stage1_geometry_qa.py -- EP --exit
```
Writes `EP/qa/stage1.json`.

## 7. Audit sheet

```
PYA V12V2/qa/gate05_audit_sheet.py EP      ->  EP/qa/audit.jpg (START/MID/END per shot, timestamp + spoken words)
```
**Open `audit.jpg` and look at every cell yourself.** Geometry gates cannot judge emotion, readability or taste.

## 8. HARD STOP: Gate-0.5 checklist (the owner approves before any full render)

- [ ] Stage 0 and Stage 1 pass. `build_report.failures` is empty.
- [ ] In every audit cell, the subject's face is fully visible and unblocked, and the eye is near the upper third.
- [ ] Faces match the words on that cell (sad lines are not smiling; "looked down" is looking down).
- [ ] Partners look at each other when the story says they interact (eyelines cross).
- [ ] Arms rest naturally (no A-pose). No arm passes through another body. Props sit in the fist.
- [ ] Rain visibly falls (compare START and END cells). No giant streaks across close-ups.
- [ ] Every set surface is textured. Open doors and shop windows show lit interiors. No signage from other sets (no "THE BOSS" outside the office).
- [ ] A warm practical and a cool sky or rim are both present. The frame is not flat grey.
- [ ] Captions sit in the lower-middle and never cover a face.
- [ ] `gate05.mp4` played once muted: the story reads. Played with sound: the twist drop lands.
- [ ] **Show the owner `audit.jpg` + `gate05.mp4` and wait for an explicit approval.** Do not render the master before that.

## 9. Full master, Stage 3 and thumbnail (after owner approval only)

```
cd V12V2/v12_renderer && node render_v12.mjs --build ../../EP/build --mode full      -> EP/build/master.mp4
PYA V12V2/qa/stage3_final_qa.py EP                                                   -> EP/qa/stage3.json
PYA V12V2/tools/make_thumbnail_v12.py EP                                             -> EP/thumbnail.jpg
```
Stage 3 checks: 1080×1920, 30 fps, yuv420p, BT.709 TV range tags, loudness of the encoded audio, cut ghosting, and decal coverage ≤ 88% non-skin. The thumbnail is a two-panel 1080×1920 image made from real story frames plus teaser text.
On Blender fallback renders, always use 300-frame chunks (VRAM rule).

## 10. Publishing

- **Never upload** without the owner's explicit word **"approve"** for that episode.
- The default schedule is **7:00 PM IST**. **Made for Kids = No**.
- Package the episode folder (audit zip parts < 45 MB, at most 10 parts, in a dated folder).

---

## Failure routing (`qa/failure_router.py` groups failures by `layer`)

| `layer` | Owns | Fix in |
|---|---|---|
| `story` / `audio` | schema, script, words, loudness | `EP/story.json`, `engine/audio_master_v12.py` |
| `L1` | cuts, bands, presets, framing, occlusion, rim | `engine/layers/layer_timing_camera.py`, `engine/camera_presets.py` (or the shot's `preset`/`side`/`camera_yaw`/`cam_dz`) |
| `L2` | actors, poses, gaze, faces, presence, clipping, heads, decals, hair | `engine/layers/layer_rig_anim.py`, `engine/anim_library_v12.py`, `engine/gltf_r6_rig_v12.py` |
| `L3` | set, textures, lights, sky, marks | `engine/layers/layer_set_lighting.py`, `engine/set_dressing_kit.py` |
| `L4` | rain, puddles, cones, props, grips | `engine/layers/layer_vfx_props.py`, `engine/vfx_presets.py`, `engine/hero_props_v12.py` |
| `export` | GLB size and contents | `engine/export_v12_glb.py`, `engine/blender_compat.py` |

Fix only the owning layer, rebuild, and re-run every gate. **Never relax a threshold to pass.**

## The 12 production failures and the gate that catches each

| # | Failure | Prevented by | Caught by |
|---|---|---|---|
| 1 | Blocked camera / lens | L1 occlusion solver (10 candidate angles) | Stage 1 `occlusion` (> 15% of rays) |
| 2 | Teleporting / vanishing actors | Hold keys at cuts; scale 0 only at cuts | Stage 1 `teleport` (> 0.6 stud/frame), `vanished` |
| 3 | A-pose arms / clipping | `REST_ABDUCT = 7` | Stage 1 `a_pose` (> 14°), `arm_clip` (< 0.1 stud, exact BVH) |
| 4 | Gaze / emotion mismatch | Lexicon-driven authoring | Stage 0 `gaze_emotion_lexicon` + the audit sheet |
| 5 | Static rain / flat sets | Animated rain layers; PBR kit | Stage 1 `rain_static`, `rain_shadow`, `untextured_set_mesh` |
| 6 | Bad prop grips | Origin = grip, parented to the fist socket | Stage 1 `grip_authored` (≤ 0.035 stud) |
| 7 | Outdated gates | Every gate reads the V12 schema | Stage 0 schema checks |
| 8 | Mirrored arm polarity | Starter-bone frames in `gltf_r6_rig_v12.FRAMES` | `tests/` arm-polarity unit test |
| 9 | Stray Starter heads | Template bake keeps only the 6 visible parts | Stage 1 `head_count`, `stray_mesh`, `glb_head_count` |
| 10 | Grip drift after export | No constraints; node TRS only | Stage 1 `grip_exported` (GLB re-import) |
| 11 | Furniture slicing the frame | Occlusion BVH includes all set meshes | Stage 1 `occlusion` |
| 12 | Brittle calibration | AgX both sides; perceptual metrics | `calibration/run_calibration.py` (MAE ≤ 0.04, SSIM ≥ 0.90) |

One-command self-check: `PY V12V2/verify_all.py`.
