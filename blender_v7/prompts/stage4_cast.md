# Stage 4: Cast & Wardrobe Contact Sheet

Replace `<EP>` with the episode folder name (e.g. `012_never_answer_a_knock`).

```
You are working on AI-Vid V7.0 (Blender 4.2 LTS Eevee). First read C:\AI-Vid\CORE.md, C:\AI-Vid\config.yaml,
C:\AI-Vid\blender_v7\PROJECT_RULES.md, C:\AI-Vid\blender_v7\RIG_FACTS.md and
C:\AI-Vid\blender_v7\episodes\<EP>\HANDOFF.md. Episode folder: C:\AI-Vid\blender_v7\episodes\<EP>\

Do Stage 4 (Cast):
1. Edit episodes\<EP>\scripts\02_cast.py: rig_helpers.spawn_rig per character (kind from RIG_FACTS.md,
   faces +Y), apply_outfit (colours or 585x559 shirt/pants PNGs), set_face, and
   lighting_helpers.attach_character_fill_light for EVERY character.
2. Run: blender -b --factory-startup --python-exit-code 1 --python episodes/<EP>/scripts/02_cast.py
3. Render a cast contact sheet into qa_stills\ and inspect it: distinct silhouettes, readable faces,
   gender-locked outfits, feet on Z=0.

When done, update HANDOFF.md (a: stage/status/exact paths, b: shot-by-shot findings, c: the next stage prompt
from C:\AI-Vid\blender_v7\prompts\ with <EP> filled in) and stop. No paid API calls, no uploads.
```
