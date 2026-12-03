Read `CORE.md` and `config.yaml` before doing any work. Never read `docs/_archive/` or old story folders.

- Skills are owner-only: AI agents must never edit, rewrite, shorten or delete anything in `.claude/skills`, `.agents/skills` or `.agent/skills` (read-only on disk; propose changes to the owner, who edits `.claude/skills` and runs `.claude/sync_skills.ps1`). See CORE.md.

## Story location (owner rule, enforced)
Every new story and ALL its files (story.yaml, scripts, audio, scene.blend, renders, logs, HANDOFF.md) live in `stories/<ID>_<slug>/`. Never create anything in `blender_v7/episodes/` (only `_template/` lives there). `engine.assert_story_dir` makes voice and final render refuse episodes outside `stories/`. After upload, run `cleanup_episode()` (it removes logs, qa_stills, zips, extra jpgs).

## V7.3 Pass-1 gates (Codex / GPT)
Keep doing these: upfront planning, Cycles OptiX, flicker checks, isolated `pack_dir` decals. Shared rules: `blender_v7/PROJECT_RULES.md`. Story and format rules: `blender_v7/prompts/v73_story_rules.md`. Check these 5 on Pass 1:
1. **No slow-mo voice:** never stretch Fish Audio with `atempo`. A natural `1.00x` read always beats hitting a duration target; adjust the script length instead.
2. **No flat textures:** no flat single-colour plastic outfits (use 585x559 templates with detail via `make_outfit_textures` or a catalog outfit) and no untextured mud-brown ground planes.
3. **No side-by-side statues:** don't stand characters side by side facing the camera in wides. Angle them 35-45 degrees toward each other, keep eye-lines active (`look_at_actor`), and use V7.3 acting presets.
4. **Hair clearance:** long front hair (`girl_long` etc.) always goes through `rig_helpers.hair_chest_clear()`. Verify it on the contact sheet and the thumbnail.
5. **Hook banners:** the top hook banner is a high-contrast dark pill with bold, outlined gold text.
