Read `CORE.md` and `config.yaml` before doing any work. Never read `docs/_archive/` or old story folders.

## Workflow: V7.4 Blender (Claude Code)
Default engine: EEVEE Next (AgX - Punchy + compositor bloom); `--engine CYCLES` is opt-in.
Engine rules: `blender_v7/PROJECT_RULES.md`. Story rules (the only file): `blender_v7/prompts/v74_story_rules.md`.
1. Write `story.yaml` + `scripts/01_world.py`, `02_cast.py`, `03_animate.py`; voice via `engine.audio_bridge.run_voice` (Fish 1.00x).
2. `python -m blender_v7.engine.episode_cli stories/<ID>_<slug> preview` -> inspect `qa_stills/contact_sheet.png` yourself,
   fix every flaw (framing, clipped text, flat beat, VFX on a face) with 0 Gemini Vision calls, repeat until polished.
3. `... final [--resume]`, then `... package`; present `output/final_*.mp4` + `thumbnail.jpg` for review.
4. Only when the owner says **approve**: `... publish` (`--now` only if asked). Then `cleanup_episode()`.
Never run `daemon.py --mode produce|full` or `vision_qa.py` unless the owner asks.

## Story location (owner rule, enforced)
**ALL stories ever made (both Blender V7 and Three.js V8) MUST live in the repo-root `stories/` folder (e.g. `stories/019_100_hearts_infinite/`). Never create stories inside `three_v8/stories/`. Everything related to a story (zips, renders, outputs, thumbnails, audio, scratch files) must be stored in that story's own folder `stories/<ID>_<slug>/`, never in `three_v8/`, `three_v8/output/` or the repo root.**
**Zips (owner rule):** every package/zip of a story (any version: `_ep019_..._v2.zip`, `_v3.zip`, ...) MUST be written directly to `stories/<ID>_<slug>/`, never to `three_v8/`, `three_v8/output/` or the repo root. If one lands elsewhere, move it into the story folder immediately.
Every story and ALL its files live in `stories/<ID>_<slug>/`. Never create anything in `blender_v7/episodes/` (only `_template/`).
`engine.assert_story_dir` makes voice and final render refuse episodes outside `stories/`.

## Claude Pass-1 checks (blind spots seen in Episodes 012-017)
Keep: multi-zone sets, fresh cast with `hair_blocks_face()` = 0, natural 1.00x Fish Audio. Before showing any render:
- (a) **Sky void:** indoor sets use `world_helpers.add_ceiling_and_floor_safe(..., cams=[...])`; no sky at the top or bottom of any 9:16 frame.
- (b) **Furniture scale:** KayKit furniture vs adult R6 waist: table top ~2.4 studs, chair seat ~2.8 (`target_height=`).
- (c) **Audio and lights:** never `rng.normal` noise / `hiss_crack`; never `use_shadow=True` on fill, rim or bounce lights.
- (d) **VFX placement:** `qa_gate` ignores VFX (`is_vfx`), so check the stills yourself: no status window, beam or heart over a face.
