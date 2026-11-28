# Stage 2: Kokoro Audio & Whisper words.json

Replace `<EP>` with the episode folder name (e.g. `012_never_answer_a_knock`).

```
You are working on AI-Vid V7.0 (Blender 4.2 LTS Eevee). First read C:\AI-Vid\CORE.md, C:\AI-Vid\config.yaml,
C:\AI-Vid\blender_v7\PROJECT_RULES.md, C:\AI-Vid\blender_v7\RIG_FACTS.md and
C:\AI-Vid\blender_v7\episodes\<EP>\HANDOFF.md. Episode folder: C:\AI-Vid\blender_v7\episodes\<EP>\

Do Stage 2 (Audio):
1. From C:\AI-Vid\blender_v7 run:
   python -c "from engine.audio_bridge import run_voice; print(run_voice('episodes/<EP>'))"
   (Kokoro 0.98x + 0.25 s beat pauses + Whisper words.json + subs.ass into audio\, beats synced, audio\cuts.json).
2. Gate 2: python pipeline/qa_gate.py --stage audio --story blender_v7/episodes/<EP>/story.yaml (fix until PASS).
3. Check duration is inside Sprint (45-58 s) or Storybook (120-160 s).

When done, update HANDOFF.md (a: stage/status/exact paths, b: shot-by-shot findings, c: the next stage prompt
from C:\AI-Vid\blender_v7\prompts\ with <EP> filled in) and stop. No paid API calls, no uploads.
```
