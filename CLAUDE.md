Read `CORE.md` and `config.yaml` before doing any work. **Three.js V8 (`three_v8/`) is the only engine.**

## Workflow: V8 Three.js (Claude Code)
Story contract: `three_v8/STORY_CONTRACT.md`. STILLPOINT canon: `docs/STILLPOINT_BIBLE.md`.
1. Write `stories/<dir>/story.json` (`meta.series`: `"stillpoint"` or `"standalone"`) + voice/words/speakers in `audio/`.
2. `cd three_v8; node render_episode.mjs ../stories/<dir>/story.json --dry-run` until 0 schema / lint / collision / framing errors,
   then `--quick`; inspect `output/quick_sheet.png` yourself and fix every flaw (framing, clipped text, flat beat, VFX or prop on a face).
3. Full render (no flag) -> present `output/final_60fps.mp4` + `output/thumbnail.jpg` for review.
4. Only when the owner says **approve**: `python three_v8/scripts/publish_episode.py stories/<dir>` (scheduled 7:00 PM IST,
   Made for Kids = No; `--now` only if asked).

## Story location (owner rule, enforced)
**ALL stories ever made (both Blender V7 and Three.js V8) MUST live in the repo-root `stories/` folder (e.g. `stories/019_100_hearts_infinite/`). Never create stories inside `three_v8/stories/`. Everything related to a story (zips, renders, outputs, thumbnails, audio, scratch files) must be stored in that story's own folder `stories/<ID>_<slug>/`, never in `three_v8/`, `three_v8/output/` or the repo root.**
**Zips (owner rule):** every package/zip of a story (any version: `_ep019_..._v2.zip`, `_v3.zip`, ...) MUST be written directly to `stories/<ID>_<slug>/`, never to `three_v8/`, `three_v8/output/` or the repo root. If one lands elsewhere, move it into the story folder immediately.

## Publishing (owner rule)
NEVER upload without explicit owner `"approve"`. ALWAYS default to **Scheduled 7:00 PM IST (`+05:30`)**, `Made for Kids = No` (`--now` only if explicitly requested).

## Pass-1 checks before showing any render
- (a) No VFX, rule card, held prop or Pin over a face (`qa_framing` ignores VFX: check the stills yourself).
- (b) STILLPOINT and standalone never cross-contaminate (cast, props, rule cards, playlists).
- (c) New marks verified on `three_v8/output/<set>_marks.png`; no actor inside a prop.
- (d) Natural 1.00x voice; no `hiss_crack`; captions clear of faces.
