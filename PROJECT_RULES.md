# StudVerse V10 — Project Rules

## Toolchain
- Blender 5.2.5 LTS portable: `tools/blender-5.2.5/blender.exe`, always `--gpu-backend opengl`. EEVEE (`BLENDER_EEVEE`), 30 fps, 1080x1920.
- Python 3.12 venvs: `venvs/qwen3_tts` (GPU TTS, torch cu124, faster-qwen3-tts 0.5.4, transformers 5.15.1) and `venvs/audio_cpu` (kokoro, faster-whisper, cv2, QA).
- Rhubarb 1.14.0 `tools/rhubarb/rhubarb.exe`; ffmpeg, sox, espeak-ng on PATH.
- `tools/` and `venvs/` are gitignored; never commit them.

## Hard bans
Three.js, Playwright, Godot, Blender Vulkan backend, F5-TTS, Fish Audio / OpenAudio S1-mini, Chatterbox, Step-Audio-EditX, edge-tts, Pixabay audio, Paribes Starter_Man_Rig, Mixamo rigs on R6, upstream `qwen-tts`, flash-attn, graphic tees with `+` emblems.

## Gates (never bypassed or weakened)
Stage 0 story lint -> Stage 1 asset preflight -> Stage 2 `engine/qa_gate.py` (scene) -> Stage 3 pixel+audio QA on `final.mp4`.
Upload requires SHA-256-signed `qa/qa_receipt.json` + non-empty `thumbnail.jpg` + owner "approve".

## Formats
`micro_punch` 20–30 s, `sprint` 31–56 s, `epic` 100–165 s; 56.1–99.9 s is rejected.
Loudness: -14 LUFS integrated (accept [-15,-13]), true peak <= -1.0 dBTP, LRA <= 9.

## Machine
Never change Windows GPU/registry/driver settings (HAGS, TDR). Keep each Blender subprocess short (300-frame chunks).
