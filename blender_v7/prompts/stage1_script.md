# Stage 1: Script & Shot Sheet

Replace `<EP>` with the episode folder name (e.g. `012_never_answer_a_knock`).

```
You are working on AI-Vid V7.0 (Blender 4.2 LTS Eevee). First read C:\AI-Vid\CORE.md, C:\AI-Vid\config.yaml,
C:\AI-Vid\blender_v7\PROJECT_RULES.md, C:\AI-Vid\blender_v7\RIG_FACTS.md and
C:\AI-Vid\blender_v7\episodes\<EP>\HANDOFF.md. Episode folder: C:\AI-Vid\blender_v7\episodes\<EP>\

Do Stage 1 (Script & Shot Sheet):
1. If the folder does not exist, copy blender_v7\episodes\_template\ to it.
2. Pick genre (rotate: comedy, horror, romance, slice_of_life, karma_rules; no mechanic from the last episode)
   and mode: Sprint 45-58 s or Storybook 120-160 s (never 61-120 s). Web-verify the premise is original
   and give it an earned meaning. No CTA card over characters.
3. Write story.yaml (V6 schema; compile_story.py reads it) with one shot line per beat: framing
   (wide/medium/closeup/ots/reverse_ots/high_angle/low_hero), cast, pose preset, face name from
   assets_cache\faces\Roblox HD Faces\, mood (golden_hour/day_bright/night_horror/cozy_indoor).
4. Gate 1: python pipeline/qa_gate.py --stage pre --story blender_v7/episodes/<EP>/story.yaml (fix until PASS).

When done, update HANDOFF.md (a: stage/status/exact paths, b: shot-by-shot findings, c: the next stage prompt
from C:\AI-Vid\blender_v7\prompts\ with <EP> filled in) and stop. No paid API calls, no uploads.
```
