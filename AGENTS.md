Read `CORE.md` and `config.yaml` before doing any work. Never read `docs/_archive/` or old story folders.

- Skills are owner-only: never edit, rewrite, shorten or delete anything in `.claude/skills`, `.agents/skills` or
  `.agent/skills` (propose changes to the owner, who edits `.claude/skills` and runs `.claude/sync_skills.ps1`).

## Workflow: V7.4 Blender (Codex / GPT)
Engine rules: `blender_v7/PROJECT_RULES.md`. Story rules (the only file): `blender_v7/prompts/v74_story_rules.md`.
Write `story.yaml` + `scripts/01_world.py`, `02_cast.py`, `03_animate.py`; everything else is
`python -m blender_v7.engine.episode_cli stories/<ID>_<slug> preview | final [--resume] | package` (`publish` only on owner approval).

## Story location (owner rule, enforced)
**ALL stories ever made (both Blender V7 and Three.js V8) MUST live in the repo-root `stories/` folder (e.g. `stories/019_100_hearts_infinite/`). Never create stories inside `three_v8/stories/`. Everything related to a story (zips, renders, outputs, thumbnails, audio, scratch files) must be stored in that story's own folder `stories/<ID>_<slug>/`, never in `three_v8/`, `three_v8/output/` or the repo root.**
**Zips (owner rule):** every package/zip of a story (any version: `_ep019_..._v2.zip`, `_v3.zip`, ...) MUST be written directly to `stories/<ID>_<slug>/`, never to `three_v8/`, `three_v8/output/` or the repo root. If one lands elsewhere, move it into the story folder immediately.
Every story and ALL its files live in `stories/<ID>_<slug>/`. Never create anything in `blender_v7/episodes/` (only `_template/`).
After upload, run `cleanup_episode()`.

## Codex Pass-1 gates (blind spots seen in Episodes 012-017)
Keep: upfront planning, EEVEE Next default (AgX - Punchy + compositor bloom; `--engine CYCLES` opt-in), flicker checks, isolated `pack_dir` decals. Check these 5 on Pass 1:
1. **No slow-mo voice:** never stretch Fish Audio with `atempo`; natural 1.00x beats a duration target (trim the script).
2. **No flat textures:** no flat single-colour plastic outfits (585x559 templates via `make_outfit_textures`) and no
   untextured mud-brown ground; use the V7.4 toy-plastic shader + `sunny_vibrant`.
3. **No side-by-side statues:** angle characters 35-45 deg toward each other with eye-lines (`look_at_actor`) and
   presets / `pose(..., easing="BACK")`.
4. **Hair clearance:** long front hair (`girl_long` etc.) goes through `rig_helpers.hair_chest_clear()`; verify it on the
   contact sheet and the thumbnail.
5. **Hook banners:** the top hook banner is a high-contrast dark pill with bold, outlined gold text.
