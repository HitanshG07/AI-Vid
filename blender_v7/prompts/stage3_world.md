# Stage 3: World & Custom Props

Replace `<EP>` with the episode folder name (e.g. `012_never_answer_a_knock`).

```
You are working on AI-Vid V7.0 (Blender 4.2 LTS Eevee). First read C:\AI-Vid\CORE.md, C:\AI-Vid\config.yaml,
C:\AI-Vid\blender_v7\PROJECT_RULES.md, C:\AI-Vid\blender_v7\RIG_FACTS.md and
C:\AI-Vid\blender_v7\episodes\<EP>\HANDOFF.md. Episode folder: C:\AI-Vid\blender_v7\episodes\<EP>\

Do Stage 3 (World):
1. Edit episodes\<EP>\scripts\01_world.py: mood, floor/set, props. Link shared assets from assets_cache\
   (world_helpers.link_asset / lighting_helpers.load_hdri), never pack. Run every prop through
   world_helpers.normalize_asset(obj, target_height) (1 BU = 1 stud, base on Z=0).
2. Run: blender -b --factory-startup --python-exit-code 1 --python episodes/<EP>/scripts/01_world.py
3. Render a check still (or use MCP look) and confirm scale/lighting reads on a phone.

When done, update HANDOFF.md (a: stage/status/exact paths, b: shot-by-shot findings, c: the next stage prompt
from C:\AI-Vid\blender_v7\prompts\ with <EP> filled in) and stop. No paid API calls, no uploads.
```
