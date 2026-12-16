# StudVerse V11.1 glTF-Native Hybrid (branch `v10`)

**Single source of truth:** `.claude/skills/studverse-r6-cinema/SKILL.md` (+ its `references/`). Then `PROJECT_RULES.md` and `BUILD_STATE.md`.
Pipeline: **Blender 5.2.5 LTS authoring** (`tools/blender-5.2.5/blender.exe --gpu-backend opengl`) -> `tools/export_v11_glb.py` (one merged
scene clip + `v11_manifest.json`) -> **Three.js renderer** `v11_renderer/` (`node render_v11.mjs --mode gate05|animatic|full`).
Native Blender chunked rendering is the fallback. V7/V8/V9/V10 Blender-only rules no longer apply.

- Resume: `BUILD_STATE.md` lists done/next steps; update it after every sub-step.
- Calibration gate: `tools/test_v11_1_calibration.py` must pass (benchmark `reference/V11_1_CALIBRATION_BENCHMARK.jpg`) before renderer/exporter changes ship.
- Stories: `stories/<ID>_<slug>/` only; everything for a story (audio, renders, GLB export, zips, qa) lives in its folder.
- Publishing: NEVER upload without explicit owner "approve". Default scheduled 7:00 PM IST, Made for Kids = No.
- Never change Windows GPU / registry / driver settings (owner's gaming laptop).
- Never weaken a QA gate, loudness check or VRAM limit (Blender subprocesses in 300-frame chunks).
