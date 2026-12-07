# AI-Vid V8 — 60-Second Quickstart

## One-Time Setup (Windows 11, NVIDIA GPU + Chrome)
1. `powershell -ExecutionPolicy Bypass -File setup.ps1`
2. `cd three_v8; npm install`
3. Put the asset cache at `assets/v8_cache/` (must contain `faces_layered/eyes-anime_normal.png` and `v38_pack/kits/`).

## The Loop
```powershell
cd three_v8
node render_episode.mjs ../stories/<dir>/story.json --dry-run   # 0 schema / lint / collision / framing errors
node render_episode.mjs ../stories/<dir>/story.json --quick     # stills -> stories/<dir>/output/quick_sheet.png
node render_episode.mjs ../stories/<dir>/story.json             # final_60fps.mp4 + thumbnail.jpg + contact_sheet.png
```
- `--aspect 16:9` (or `meta.aspect`) renders a 2560x1440 movie cut; default is 1440x2560 Shorts.
- `node render_episode.mjs --render-marks` writes the labelled stage-mark maps for every set.

## Publish (owner says "approve" first)
```powershell
python three_v8/scripts/publish_episode.py stories/<dir> [--date YYYY-MM-DD] [--now]
```
Default: private upload, scheduled 7:00 PM IST, Made for Kids = No. `--now` goes public immediately.
