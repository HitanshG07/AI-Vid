Read `CORE.md` and `config.yaml` before doing any work. **Three.js V8 (`three_v8/`) is the only engine.**

- Skills are owner-only: never edit, rewrite, shorten or delete anything in `.claude/skills`, `.agents/skills` or
  `.agent/skills` (propose changes to the owner, who edits `.claude/skills` and runs `.claude/sync_skills.ps1`).

## Workflow: V8 Three.js (Codex / GPT / any agent)
Story contract: `three_v8/STORY_CONTRACT.md` (one declarative `story.json`, no coordinates, no code).
- **STILLPOINT** (`meta.series: "stillpoint"`, `stories/stillpoint_ep<NN>_<slug>/`): canon in `docs/STILLPOINT_BIBLE.md`, cast presets in `three_v8/cast/stillpoint_cast.js`.
- **Standalone "In This World" Shorts** (`meta.series: "standalone"`, `stories/<ID>_<slug>/`, `9:16`, 35-55 s): rules in `CORE.md` section 4.
```powershell
cd three_v8
node render_episode.mjs ../stories/<dir>/story.json --dry-run    # must be 0 errors
node render_episode.mjs ../stories/<dir>/story.json --quick      # inspect output/quick_sheet.png
node render_episode.mjs ../stories/<dir>/story.json              # final + thumbnail + contact sheet
```
Publishing only on owner **approve**: `python three_v8/scripts/publish_episode.py stories/<dir>`.

## Story location (owner rule, enforced)
**ALL stories ever made (both Blender V7 and Three.js V8) MUST live in the repo-root `stories/` folder (e.g. `stories/019_100_hearts_infinite/`). Never create stories inside `three_v8/stories/`. Everything related to a story (zips, renders, outputs, thumbnails, audio, scratch files) must be stored in that story's own folder `stories/<ID>_<slug>/`, never in `three_v8/`, `three_v8/output/` or the repo root.**
**Zips (owner rule):** every package/zip of a story (any version: `_ep019_..._v2.zip`, `_v3.zip`, ...) MUST be written directly to `stories/<ID>_<slug>/`, never to `three_v8/`, `three_v8/output/` or the repo root. If one lands elsewhere, move it into the story folder immediately.

## Publishing (owner rule)
NEVER upload without explicit owner `"approve"`. ALWAYS default to **Scheduled 7:00 PM IST (`+05:30`)**, `Made for Kids = No` (`--now` only if explicitly requested).

## Pass-1 gates
1. **No slow-mo voice:** natural 1.00x; trim the script instead of stretching audio.
2. **Faces stay clear:** no VFX, held prop, Pin or rule card over a face; check the stills yourself.
3. **No side-by-side statues:** angle characters toward each other (`facing`, `look_at`), use pose/face swaps.
4. **No cross-contamination** between STILLPOINT and standalone stories.
