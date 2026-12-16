# StudVerse V11.1 — Quickstart

Rules: `.claude/skills/studverse-r6-cinema/SKILL.md` (single source of truth) + `PROJECT_RULES.md`. Progress: `BUILD_STATE.md`.

## One-time setup (Windows 11, NVIDIA GPU)
```powershell
powershell -ExecutionPolicy Bypass -File setup.ps1
cd v11_renderer; npm install; npx playwright install chromium; cd ..
python tools/fetch_v11_assets.py --verify
```

## Calibration gate (5 s; run after any renderer/exporter change)
```powershell
tools/blender-5.2.5/blender.exe --gpu-backend opengl -b --factory-startup --python tools/test_v11_1_calibration.py -- --out_dir calib_out
cd v11_renderer; node render_v11.mjs --export_dir ../calib_out/v11_export --mode gate05; node render_v11.mjs --export_dir ../calib_out/v11_export --mode animatic; cd ..
python tools/test_v11_1_calibration.py --compare_with calib_out/qa --out_dir calib_out   # compare to reference/V11_1_CALIBRATION_BENCHMARK.jpg
```

## Episode loop
Blender build (`stories/<dir>/blender/`) -> Stage 1 + Stage 2 -> `tools/export_v11_glb.py` ->
`node v11_renderer/render_v11.mjs --export_dir stories/<dir>/v11_export --mode gate05|animatic|full` -> owner sign-off at Gate 0.5 ->
Stage 3 QA -> owner "approve" -> scheduled upload (7:00 PM IST, Made for Kids = No).
