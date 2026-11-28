# Stage 7: Final Eevee Render & FFmpeg Composite

Replace `<EP>` with the episode folder name (e.g. `012_never_answer_a_knock`).

```
You are working on AI-Vid V7.0 (Blender 4.2 LTS Eevee). First read C:\AI-Vid\CORE.md, C:\AI-Vid\config.yaml,
C:\AI-Vid\blender_v7\PROJECT_RULES.md, C:\AI-Vid\blender_v7\RIG_FACTS.md and
C:\AI-Vid\blender_v7\episodes\<EP>\HANDOFF.md. Episode folder: C:\AI-Vid\blender_v7\episodes\<EP>\

Do Stage 7 (Final):
1. Run: python blender_v7/episodes/<EP>/scripts/04_render.py final <bgm_mood>
   (100% 1080x1920 24 fps 16 samples -> finish_video: voice, captions, BGM, SFX, progress bar -> verified
   -> output\final_<EP>.mp4 + output\thumbnail.jpg; frames purged).
2. Watch the MP4 and check the thumbnail. Set HANDOFF STATUS: RENDERED.
3. Present it to the owner. Only on the owner saying "approve": publish per CLAUDE.md, set
   STATUS: APPROVED, then run cleanup_episode (see PROJECT_RULES.md section 3).

When done, update HANDOFF.md (a: stage/status/exact paths, b: shot-by-shot findings, c: the next stage prompt
from C:\AI-Vid\blender_v7\prompts\ with <EP> filled in) and stop. No paid API calls, no uploads.
```
