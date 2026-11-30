# Episode 014 — He Lied on His Roblox Dev Resume

STATUS: UPLOADED

YouTube video ID: TGNvRu20NiE
YouTube URL: https://youtube.com/shorts/TGNvRu20NiE
Scheduled publish time: 2026-11-30 07:00 IST (2026-11-30T01:30:00Z)
YouTube processing: succeeded. Visibility before release: private. Audience: Not Made for Kids (`madeForKids = False`). Playlist: `StudVerse Stories` (`PLAsecFf-NJR4`).

## Production & QA Summary
- **Audio & Transcript (`scripts/00_audio.py`):** 16-line script (`36.17s`, `868` frames @ 24 fps) using 5 distinct Kokoro-82M voices (`am_adam`, `af_bella`, `af_heart`, `am_michael`, `am_fenrir`) with per-voice EQ separation, 100% exact local Whisper transcript (`audio/raw_transcript.txt`), yellow `punchy_2word` captions at `MarginV=560` + `BLOXCORP — JOB INTERVIEW` opening banner (`audio/subs.ass`), and `audio/mouth.json` DSP lip-sync.
- **Set & Cast (`scripts/01_world.py`, `scripts/02_cast.py`):** Bright high-rise `BLOXCORP` conference room with 11 procedural window-grid skyscrapers, soft clouds, sunlit blue sky gradient, hinged glass door, linked CC0 `kk-chair_A` chairs & plants (`assert_nothing_packed()` passed, `scene.blend` 8.13 MB), custom 585×559 tailored suits/blazers/ties, distinct female hairs (`girl_long` + `pigtails_black`), and `use_shadow = False` on all lights.
- **Animation & Verification (`scripts/03_animate.py`, `scripts/04_render.py`, `scripts/05_thumbnail.py`):**
  - Shot 00 glass-door walk-in entrance, OTS/medium/2-shot dialogue with `f/2.8` DoF and head-turn eye-lines, angry `Interviewer2`, 2 snappy cuts on Lines 12–13, and Shot 15's table-pickup `PIZZA` reveal.
  - `qa_gate.json`: **0 issues**.
  - `flicker_check.json`: `mean_rgb_delta_8bit = 0.0`, `p99_rgb_delta_8bit = 0.0`.
  - Final render: `output/final_014.mp4` (`1080×1920`, `24.0 fps`, `36.17s`), custom `output/thumbnail.jpg` (`ROBLOX INTERVIEW` / `LIED ON EVERY LINE`).
- **Post-Upload Cleanup:** Executed `engine.render_helpers.cleanup_episode()` per `PROJECT_RULES.md`, removing temporary render/scene artifacts (`scene.blend`, `qa_stills/`, `output/final_014.mp4`, `.zip`) while keeping `story.yaml`, `scripts/`, `audio/`, `output/thumbnail.jpg`, and `HANDOFF.md`.
