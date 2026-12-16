# StudVerse V11.1 glTF-Native Hybrid — Project Rules

Craft, shot, rig, face, prop, lighting, camera, audio and caption rules: `.claude/skills/studverse-r6-cinema/SKILL.md` (single source of truth).

## Toolchain
- Authoring: Blender 5.2.5 LTS portable `tools/blender-5.2.5/blender.exe`, always `--gpu-backend opengl`. EEVEE, 30 fps, 1080x1920.
- Export: `tools/export_v11_glb.py` -> `stories/<dir>/v11_export/scene_v11.glb` + `v11_manifest.json` (single merged scene clip, baked constraints, `export_lights=False`).
- Render: `v11_renderer/` (Three.js 0.170 + Playwright Chromium, built-in `three/addons/csm/CSM.js`): `node render_v11.mjs --export_dir <dir> --mode gate05|animatic|full`.
  Fallback: native Blender `animation=True` in 300-frame chunks, one Blender process per chunk.
- Characters: real Starter Blocky R6 rigs (`assets/rigs/starter_rigs/`), 585x559 outfits (`assets/outfits/`), UGC `.glb` hair (`assets/hair/`, `fix_ugc_hair_normals`),
  2D face decals from `assets/r6_decal_faces_v1/` (6 cols x 8 rows, names in `manifest.json`) via `engine/gltf_r6_rig_v11.attach_gltf_face_decal`.
- Assets: `python tools/fetch_v11_assets.py --verify` (25 CC0 Poly Haven assets).
- Python 3.12 venvs: `venvs/qwen3_tts` (GPU TTS, torch cu124, faster-qwen3-tts 0.5.4, transformers 5.15.1) and `venvs/audio_cpu` (kokoro, faster-whisper, cv2, QA).
- Rhubarb 1.14.0 `tools/rhubarb/rhubarb.exe`; ffmpeg, sox, espeak-ng on PATH.
- `tools/` and `venvs/` are gitignored; never commit them.

## Hard bans
Godot, Blender Vulkan backend, F5-TTS, Fish Audio / OpenAudio S1-mini, Chatterbox, Step-Audio-EditX, edge-tts, Pixabay audio, Paribes Starter_Man_Rig,
Mixamo rigs on R6, upstream `qwen-tts`, flash-attn, graphic tees with `+` emblems, the standalone `three-csm` package.

## Gates (never bypassed or weakened)
V11.1 calibration (`tools/test_v11_1_calibration.py`) -> Stage 0 story lint -> Stage 1 asset preflight -> Stage 2 `engine/qa_gate.py` (scene)
-> Gate 0.5 animatic + owner sign-off -> full render -> Stage 3 pixel+audio QA on the final MP4.
Upload requires SHA-256-signed `qa/qa_receipt.json` + non-empty `thumbnail.jpg` + owner "approve".

## Formats
`micro_punch` 20–30 s, `sprint` 31–56 s, `feature` 56.1–80 s (owner-approved 2026-12-16), `epic` 100–165 s; 80.1–99.9 s is rejected.
Loudness: -14 LUFS integrated (accept [-15,-13]), true peak <= -1.0 dBTP, LRA <= 9.

## Machine
Never change Windows GPU/registry/driver settings (HAGS, TDR). Keep each Blender subprocess short (300-frame chunks).
