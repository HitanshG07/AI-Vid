# AI-Vid: Original Roblox-style Story Videos on Three.js V8

**Rules for every AI:** [AGENTS.md](AGENTS.md) and [CORE.md](CORE.md). **Ledger:** [ledger/STORY_LEDGER.md](ledger/STORY_LEDGER.md)

One engine (`three_v8/`, 2K @ 60 fps, blocky R6 cast, declarative `story.json`) powers two storylines on StudVerse Tales:
- **STILLPOINT**: flagship serialized universe (Kova Cross). Canon: [docs/STILLPOINT_BIBLE.md](docs/STILLPOINT_BIBLE.md).
- **Standalone "In This World" Shorts**: self-contained 35-55 s `9:16` stories (Episodes 020+).

## Quickstart
1. One-time: `powershell -ExecutionPolicy Bypass -File setup.ps1`, then `cd three_v8; npm install`.
   Copy the local asset cache to `assets/v8_cache/` (`faces_layered/`, `v38_pack/kits/`; not in git).
2. New story (Claude Code): `/new-story <theme>` or `/new-story stillpoint ep02`.
3. Render: `/produce-video stories/<dir>` (dry-run -> quick -> final).
4. Publish after you approve: `python three_v8/scripts/publish_episode.py stories/<dir>` (scheduled 7:00 PM IST).

## Where things live
- `stories/<dir>/`: everything for one video (story.json, audio, output, zips)
- `three_v8/`: engine, sets, cast presets, schema (`STORY_CONTRACT.md`)
- `assets/`: SFX/BGM (`sfx/`), shared faces + kits (`v8_cache/`)
- `pipeline/`: YouTube upload helpers, analytics sync, config loader
- `ledger/verification/`: proof that each standalone story is original
