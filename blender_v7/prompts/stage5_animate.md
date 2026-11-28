# Stage 5: Shot-by-Shot Animation

Replace `<EP>` with the episode folder name (e.g. `012_never_answer_a_knock`).

```
You are working on AI-Vid V7.0 (Blender 4.2 LTS Eevee). First read C:\AI-Vid\CORE.md, C:\AI-Vid\config.yaml,
C:\AI-Vid\blender_v7\PROJECT_RULES.md, C:\AI-Vid\blender_v7\RIG_FACTS.md and
C:\AI-Vid\blender_v7\episodes\<EP>\HANDOFF.md. Episode folder: C:\AI-Vid\blender_v7\episodes\<EP>\

Do Stage 5 (Animation):
1. Edit episodes\<EP>\scripts\03_animate.py: one camera per shot, camera_helpers.cut_to on the
   audio\cuts.json frames (frame = round(sec*24)), framing presets / frame_group for two-shots,
   cameras on the facing side unless ots/reverse_ots, camera moves only from cut+1 (never key a cut frame),
   rig_helpers.pose / face_schedule on beat frames (Head bone for head turns, never Head.001).
2. cam.assert_no_key_on_cuts() must pass. Run:
   blender -b --factory-startup --python-exit-code 1 --python episodes/<EP>/scripts/03_animate.py

When done, update HANDOFF.md (a: stage/status/exact paths, b: shot-by-shot findings, c: the next stage prompt
from C:\AI-Vid\blender_v7\prompts\ with <EP> filled in) and stop. No paid API calls, no uploads.
```
