Gemini / Antigravity: same rules as `AGENTS.md`.

Read `.claude/skills/studverse-r6-cinema/SKILL.md` (single source of truth; mirrored in `.agent/skills/` and `.agents/skills/`), then `PROJECT_RULES.md`,
`CORE.md` and `BUILD_STATE.md` before any work. **StudVerse V11.1 glTF-Native Hybrid** is the only pipeline: Blender 5.2.5 authoring ->
`tools/export_v11_glb.py` -> Three.js `v11_renderer/` (native Blender 300-frame chunks as fallback). V8 and V10 Blender-only rules are retired.

- Skills are owner-only: never edit, rewrite, shorten or delete anything in `.claude/skills`, `.agents/skills` or `.agent/skills` (propose changes to the owner).
- Stories and everything for them live in `stories/<ID>_<slug>/`.
- Publishing: NEVER upload without explicit owner "approve"; default Scheduled 7:00 PM IST (`+05:30`), Made for Kids = No.
- Gates (`PROJECT_RULES.md`) are never bypassed or weakened. Never change Windows GPU / registry / driver settings.
