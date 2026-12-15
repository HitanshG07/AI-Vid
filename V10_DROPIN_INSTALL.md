# StudVerse V10 Native Drop-In Guide (Zero Overwrites)

Unzip `studverse_v10_native_ep021_pack.zip` directly into your V10 repo root (e.g., `C:\AI-Vid\`).

## Zero-Collision Guarantee
This archive intentionally omits `CLAUDE.md`, `AGENTS.md`, `README.md`, `config.yaml`, `engine/*`, and `pipeline/*` so **zero existing V10 files are overwritten**.

## What Gets Added Cleanly
- `.claude/skills/studverse-r6-cinema/` — Claude Code skill (also pre-synced to `.agent/skills/studverse-r6-cinema/` for Antigravity and `.agents/skills/studverse-r6-cinema/`). If you later edit it, run `powershell -File .claude\sync_skills.ps1`.
- `.agent/rules/studverse-r6-cinema.md` — Antigravity workspace rule enforcing Strict Episode Context Lock + Pure-R6 Hero quality guardrail.
- `assets/r6_decal_faces_v1/` — 48 transparent PNG 2D decal faces + 8x6 UV atlas + `manifest.json` + preview sheet (sits alongside `assets/faces/` without modifying anything).
- `stories/ep021_never_let_the_ring_go_dark/` — Full Episode 021 production folder (`story.json`, `words.json`, `captions/ep021_subs.ass`, `audio/`, `lookdev_references/`, and `V10_AGENT_BUILD_PROMPT.md`).
