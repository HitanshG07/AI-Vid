---
name: produce-video
description: Produce an AI-Vid V8 video (Three.js) for a story folder, either a STILLPOINT episode or a standalone "In This World" Short. The AI renders and visually verifies; only publishing is automated and needs owner approval.
argument-hint: "<story dir, e.g. stories/020_slug or stories/stillpoint_ep01_slug>"
---
Follow `.claude/skills/ai-vid-pipeline/SKILL.md` section 0 and phases C-E for the given story folder:

1. **Check:** `story.json` exists in `stories/<dir>/` with `meta.series` set; `audio/voice.mp3`, `words.json`, `speakers.json` present (phase C if not).
2. **Gate:** `cd three_v8; node render_episode.mjs ../stories/<dir>/story.json --dry-run` -> fix every hint until 0 schema / lint / collision / framing errors.
3. **Preview:** `--quick` -> inspect `stories/<dir>/output/quick_sheet.png` yourself; fix and repeat.
4. **Final:** run without flags -> inspect `contact_sheet.png` + `thumbnail.jpg`; confirm `v8_benchmark.json` has no page errors and `gpu_memory_leak: false`.
5. **STOP:** present `output/final_60fps.mp4` + `output/thumbnail.jpg`. Publish only after the owner says "approve":
   `python three_v8/scripts/publish_episode.py stories/<dir>` (scheduled 7:00 PM IST; `--now` only if asked).
