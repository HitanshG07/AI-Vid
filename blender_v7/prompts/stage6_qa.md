# Stage 6: 3-Still Visual QA & Targeted Fixes

Replace `<EP>` with the episode folder name (e.g. `012_never_answer_a_knock`).

```
You are working on AI-Vid V7.0 (Blender 4.2 LTS Eevee). First read C:\AI-Vid\CORE.md, C:\AI-Vid\config.yaml,
C:\AI-Vid\blender_v7\PROJECT_RULES.md, C:\AI-Vid\blender_v7\RIG_FACTS.md and
C:\AI-Vid\blender_v7\episodes\<EP>\HANDOFF.md. Episode folder: C:\AI-Vid\blender_v7\episodes\<EP>\

Do Stage 6 (QA):
1. Run: python blender_v7/episodes/<EP>/scripts/04_render.py qa
2. Inspect qa_stills\contact_sheet.png shot by shot (start/mid/end): framing, faces lit and visible,
   clipping, empty frames, wrong facing side, pacing, flat beats.
3. Fix the responsible script (01-03), re-run from that stage, re-render QA. Repeat until every shot is polished.
   Optional: python .../04_render.py preview for a 25% motion check.

When done, update HANDOFF.md (a: stage/status/exact paths, b: shot-by-shot findings, c: the next stage prompt
from C:\AI-Vid\blender_v7\prompts\ with <EP> filled in) and stop. No paid API calls, no uploads.
```
