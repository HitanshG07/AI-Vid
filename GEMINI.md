Read `CORE.md` and `config.yaml` before doing any work. Never read `docs/_archive/` or old story folders.

- Skills are owner-only: AI agents must never edit, rewrite, shorten or delete anything in `.claude/skills`, `.agents/skills` or `.agent/skills` (read-only on disk; propose changes to the owner, who edits `.claude/skills` and runs `.claude/sync_skills.ps1`). See CORE.md.

## Story location (owner rule, enforced)
Every new story and ALL its files (story.yaml, scripts, audio, scene.blend, renders, logs, HANDOFF.md) live in `stories/<ID>_<slug>/`. Never create anything in `blender_v7/episodes/` (only `_template/` lives there). `engine.assert_story_dir` makes voice and final render refuse episodes outside `stories/`. After upload, run `cleanup_episode()` (it removes logs, qa_stills, zips, extra jpgs).
