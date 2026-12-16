# StudVerse V11.1 glTF-Native Hybrid — Core Rulebook

Single source of truth for craft and pipeline: `.claude/skills/studverse-r6-cinema/SKILL.md`. Toolchain, gates and bans: `PROJECT_RULES.md`.
Progress: `BUILD_STATE.md`. The old V8 (`three_v8/`) and V10 Blender-only rules are retired.

## Pipeline
1. Story `stories/<ID>_<slug>/story.json` (+ `words.json`, audio) -> Stage 0 lint.
2. Blender 5.2.5 scene build -> Stage 1 asset preflight -> Stage 2 `engine/qa_gate.py`.
3. `tools/export_v11_glb.py` -> `v11_export/scene_v11.glb` + `v11_manifest.json`.
4. `v11_renderer`: `--mode gate05` (look-dev quad) -> `--mode animatic` (Gate 0.5, owner sign-off) -> `--mode full`.
5. Stage 3 pixel+audio QA, signed receipt, thumbnail, owner "approve" -> scheduled upload.

## Owner rules (never defy)
1. **Story location:** everything for a story (zips, renders, exports, thumbnails, audio, scratch) lives in `stories/<ID>_<slug>/`, never the repo root.
2. **Publishing:** NEVER upload without the owner's explicit "approve". Default **Scheduled 7:00 PM IST (`+05:30`)**, Made for Kids = No.
3. **Owner-only changes:** never edit `CORE.md`, `config.yaml`, the ledger or skills (`.claude/skills`, `.agents/skills`, `.agent/skills`), or move/delete files, unless the owner directs it.
4. **Characters:** authentic blocky Roblox R6 (Starter Blocky rigs, classic outfits, UGC hair, 2D decal faces). `beanie_hat.glb` is blacklisted.
5. **Audio:** natural 1.00x voice (trim the script, never stretch); no noise SFX.
6. **Stories:** every premise web-verified for originality and logged in `ledger/STORY_LEDGER.md`; kid-safe; complete with an earned meaning.

## Repo map
`engine/` (V11 libs `anim_library_v11`, `hero_props_v11`, `gltf_r6_rig_v11` + shared core, `qa_gate`), `tools/` (Blender, rhubarb, export/fetch/calibration),
`v11_renderer/`, `pipeline/` (stages, receipt, upload_queue), `audio/`, `assets/`, `stories/`, `ledger/`, `ideas/`, `reference/`, `branding/`, `docs/`.
