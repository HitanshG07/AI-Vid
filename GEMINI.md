Read `CORE.md` and `config.yaml` before doing any work. Never read `docs/_archive/` or old story folders.

- Skills are owner-only: AI agents must never edit, rewrite, shorten or delete anything in `.claude/skills`, `.agents/skills` or `.agent/skills` (read-only on disk; propose changes to the owner, who edits `.claude/skills` and runs `.claude/sync_skills.ps1`). See CORE.md.

## Story location (owner rule, enforced)
**ALL stories ever made (both Blender V7 and Three.js V8) MUST live in the repo-root `stories/` folder (e.g. `stories/019_100_hearts_infinite/`). Never create stories inside `three_v8/stories/`. Everything related to a story (zips, renders, outputs, thumbnails, audio, scratch files) must be stored in that story's own folder `stories/<ID>_<slug>/`, never in `three_v8/`, `three_v8/output/` or the repo root.**
**Zips (owner rule):** every package/zip of a story (any version: `_ep019_..._v2.zip`, `_v3.zip`, ...) MUST be written directly to `stories/<ID>_<slug>/`, never to `three_v8/`, `three_v8/output/` or the repo root. If one lands elsewhere, move it into the story folder immediately.
Every new story and ALL its files (story.yaml, scripts, audio, scene.blend, renders, logs, HANDOFF.md) live in `stories/<ID>_<slug>/`. Never create anything in `blender_v7/episodes/` (only `_template/` lives there). `engine.assert_story_dir` makes voice and final render refuse episodes outside `stories/`. After upload, run `cleanup_episode()` (it removes logs, qa_stills, zips, extra jpgs).
