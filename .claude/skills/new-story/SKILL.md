---
name: new-story
description: Create a new AI-Vid V8 story.json (Three.js) from a theme, either a standalone "In This World" Roblox Short or the next STILLPOINT episode.
argument-hint: "[theme | stillpoint ep<NN>]"
---
This is an alias. Follow `.claude/skills/ai-vid-pipeline/SKILL.md` section 0 and phases A-C (pick the storyline, idea + originality, author `story.json`, voice) and stop after `--dry-run` passes with 0 errors, unless the owner also asked to produce it (then continue with `produce-video`).
- Standalone: `stories/<ID>_<slug>/`, `meta.series: "standalone"`, premise web-verified and logged in the ledger.
- STILLPOINT: `stories/stillpoint_ep<NN>_<slug>/`, `meta.series: "stillpoint"`, canon from `docs/STILLPOINT_BIBLE.md`, cast via presets.
