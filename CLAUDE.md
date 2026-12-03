Read `CORE.md` and `config.yaml` before doing any work. Never read `docs/_archive/` or old story folders.

## Default workflow: AI-Crafted (V6.4 Lean Craft Mode)
Only publishing is automated. When the owner asks for a new Short:
1. Claude writes the story, runs Gate 1 (`qa_gate.py --stage pre`), voice (`voice_subs.py` + `compile_story.py --sync-words`) and Gate 2 (`--stage audio`), records in Studio (only when the owner says record), renders with `run_take.py --final`, then visually inspects `rec/qa_beats.png` and `thumbnail.jpg` itself.
2. Any flaw (bad framing, awkward pacing, clipped text, flat beat) -> Claude fixes it and re-verifies on its own, with 0 Gemini Vision calls while iterating, until it looks genuinely polished.
3. Claude presents `<ID>_FINAL.mp4` for review. Nothing enters the upload queue until the owner says **approve**, which runs `python pipeline/upload_queue.py --approve <ID>`: it marks the episode APPROVED and uploads it right away (thumbnail, tags, playlist, next 19:00 IST slot, MP4 cleanup); the daily `AIVid_Publish` task retries anything approved that did not upload.
Never run `daemon.py --mode produce|full` or `vision_qa.py` unless the owner asks.

## Story location (owner rule, enforced)
Every new story and ALL its files (story.yaml, scripts, audio, scene.blend, renders, logs, HANDOFF.md) live in `stories/<ID>_<slug>/`. Never create anything in `blender_v7/episodes/` (only `_template/` lives there). `engine.assert_story_dir` makes voice and final render refuse episodes outside `stories/`. After upload, run `cleanup_episode()` (it removes logs, qa_stills, zips, extra jpgs).

## V7.3 Pass-1 checks (Claude Code: what Episodes 012-017 showed I miss)
Keep doing these: multi-zone sets, a fresh cast with `hair_blocks_face()` checked, natural `1.00x` Fish Audio. Rules for both story formats: `blender_v7/prompts/v73_story_rules.md`. Before showing any render, check:
- (a) **Sky void:** every indoor set uses `world_helpers.add_ceiling_and_floor_safe(..., cams=[...])`, which sizes the floor and ceiling from each camera's frustum. No sky may show at the top or bottom of a 9:16 frame on the contact sheet.
- (b) **Furniture scale:** compare linked KayKit furniture against an adult R6's waist height: table top about 2.4 studs, chair seat about 2.8. Pass `target_height=` if the index size is off.
- (c) **Audio and lights:** never add `rng.normal` white noise or `hiss_crack` to the audio, and never set `use_shadow=True` on fill, rim or bounce lights.
