# HANDOFF: 015_red_hair_lie_wig
STATUS: UPLOADED
<!-- STATUS values: STAGE_<n>_<name> | RENDERED | APPROVED | UPLOADED (cleanup_episode needs APPROVED/UPLOADED) -->

## a) Current stage & status
- **Stage:** Uploaded, thumbnail set, added to `StudVerse Stories` (`PLAsecFf-NJR4`), and scheduled on YouTube (`madeForKids = False`).
- **YouTube Video ID:** `zpzCh-Q4UCQ`
- **YouTube URL:** https://youtube.com/shorts/zpzCh-Q4UCQ
- **Title:** `In This Town, Every Lie Turns Your Hair Red—Hers Never Changed`
- **Publish Time:** Scheduled for `2026-12-01 22:15 IST` (`2026-12-01T16:45:00Z`)
- **Audience:** Not Made for Kids (`selfDeclaredMadeForKids = False`)
- **Final Export Specs:** `1080x1920`, `24.0 fps`, `31.90s`, `11.31 MB` (`final_015.mp4` + `thumbnail.jpg` graded with vibrant FFmpeg Roblox curve `eq=contrast=1.15:brightness=0.03:saturation=1.30:gamma=1.02,unsharp=5:5:0.45:5:5:0.0` & `-c:a copy`)
- **Passed:**
  - `00_audio.py --voice fish_manual`: Stitched `fish_part1.mp3` + local Kokoro `af_bella@0.96x` + `fish_part2.mp3` (`voice.mp3` = `31.82s`, `-16.1 LUFS`, 119 words 0% WER Whisper aligned, `MarginV=560` `subs.ass`) + `whoosh.wav` SFX synced at `18.75s` in `audio/beats.json`
  - `01_world.py`: Sunny park plaza (`0..775`, `KeySun=2.0`, `use_shadow=False` bounce lights, cleared `+X` open brick walkway past bench, `WindStreak_0..5` & `WindLeaf_0..11` centered around local `(0,0,0)` before parking at `-20`, `assert_nothing_packed()`)
  - `02_cast.py`: Distinct `585x559` coral cardigan Maya outfit, clean casual jacket/sweater Townsfolk outfits (zero `+` crosses), progressive streak-by-streak `BoyLieRed` shader, `Maya_InnerRedHair` + `Maya_BlondeWig` (`Prop_Tear` deleted)
  - `03_animate.py`: 17 cuts (`0..775`, 24 fps): continuous lit cupcake S05->S11a with `Cupcake_Flame` extinguished at brick impact (`f_drop_hit`); visible cyan wind streaks & 12 spinning green leaves (`t=18.5-20.2s`); 2D `heartbroken` expression (`eyes-heartbroken.png`, downturned sad brow + sky-blue tears under both eyes) across S11a/S11b/S12 with `Head` tilted `+8 deg` down and solemn `("o", "sad")` lip-sync on `"I never want to see you again."`
  - `04_render.py gate`: `GATE_PASS: 0 issues []`
  - `04_render.py final` + `05_thumbnail.py` + vibrant FFmpeg grade verified visually and via `test_v7_blender.py` (`13/13 passed`)

## b) Visual / technical QA findings
| Shot | Frames | Finding | Fix |
|---|---|---|---|
| S01-S17 | 0-775 | Fixed cupcake drop & flame snuff-out; replaced `Prop_Tear` white spot with 2D `heartbroken` crying eyes & solemn `o`/`sad` lip-sync; centered & animated `WindStreak_0..5` + `WindLeaf_0..11` in face-safe bands across `18.5-20.2s` + `whoosh.wav` SFX at `18.75s`; applied vibrant Roblox FFmpeg grade | `GATE_PASS: 0 issues []`, uploaded (`zpzCh-Q4UCQ`), scheduled `2026-12-01 22:15 IST`, and ran `cleanup_episode()` |

## c) Ready-to-paste next-step prompt
```
Episode 015 (zpzCh-Q4UCQ) is UPLOADED & scheduled for 2026-12-01 22:15 IST and cleaned via cleanup_episode().
Next episode starts at ID 016 (check both stories/ and ledger/pipeline.db).
```
