Read `CORE.md` and `config.yaml` before doing any work. **Three.js V8 (`three_v8/`) is the only engine**; follow `AGENTS.md`.

- Skills are owner-only: AI agents must never edit, rewrite, shorten or delete anything in `.claude/skills`, `.agents/skills` or `.agent/skills` (read-only on disk; propose changes to the owner, who edits `.claude/skills` and runs `.claude/sync_skills.ps1`). See CORE.md.
- Two storylines: **STILLPOINT** (`meta.series: "stillpoint"`, canon `docs/STILLPOINT_BIBLE.md`) and **standalone "In This World" Shorts** (`meta.series: "standalone"`). Never mix them.

## Story location (owner rule, enforced)
**ALL stories ever made (both Blender V7 and Three.js V8) MUST live in the repo-root `stories/` folder (e.g. `stories/019_100_hearts_infinite/`). Never create stories inside `three_v8/stories/`. Everything related to a story (zips, renders, outputs, thumbnails, audio, scratch files) must be stored in that story's own folder `stories/<ID>_<slug>/`, never in `three_v8/`, `three_v8/output/` or the repo root.**
**Zips (owner rule):** every package/zip of a story (any version: `_ep019_..._v2.zip`, `_v3.zip`, ...) MUST be written directly to `stories/<ID>_<slug>/`, never to `three_v8/`, `three_v8/output/` or the repo root. If one lands elsewhere, move it into the story folder immediately.

## Publishing (owner rule)
NEVER upload without explicit owner `"approve"`. ALWAYS default to **Scheduled 7:00 PM IST (`+05:30`)**, `Made for Kids = No` (`--now` only if explicitly requested).
