# V10 BUILD_STATE

Branch `v10` (from `studversev9` @ 626a5eb, already pushed = archive). Plan: ~/.claude/plans/pasted-content-id-c653-you-are-hashed-hejlsberg.md

## Phase 0 — progress
| Item | Status |
|---|---|
| .gitignore tools/ venvs/ | DONE (0e5883d) |
| Blender 5.2.5 LTS | DONE `tools/blender-5.2.5/blender.exe`, sha256 verified |
| Python 3.12 | DONE `%LocalAppData%\Programs\Python\Python312` |
| venvs/audio_cpu | DONE (kokoro 0.9.4, faster-whisper, cv2, jsonschema...) |
| venvs/qwen3_tts | DONE (torch cu124, faster-qwen3-tts 0.5.4, transformers 5.15.1) |
| Rhubarb 1.14.0 | DONE `tools/rhubarb/rhubarb.exe` |
| sox | winget user install reported success; PATH TBD |
| espeak-ng | DONE (Program Files/eSpeak NG/espeak-ng.exe) |
| HAGS / TDR | SKIPPED by owner (never change; gaming laptop) |
| Delete three_v8/ stillpoint*/ studverse_v9/, new CLAUDE.md | DONE (4f9f5e3) |
| Port V7.4 engine -> engine/, audio/lipsync_dsp.py, pipeline/finish_video.py, upload_queue.py | DONE (4f9f5e3): 30fps, BLENDER_EEVEE, --gpu-backend opengl, 300f chunks, wake-lock, mtime gate skip removed; self-check `python -m engine.test_core` |
| PROJECT_RULES.md | DONE |
| config.yaml, schemas, finish_video 2-pass loudnorm/LRA7/MarginV, rig_helpers rebuild, qa_gate rebuild | TODO (Phase 2-4) |
| Old Blender/Python cleanup | TODO (after verification) |

## Phase 1
| Gate | Result |
|---|---|
| Smoke 1 (Qwen3-TTS 1.7B CustomVoice bf16 + Whisper small.en int8) | **PASS** 2026-12-13. WER l01 .042, l02 0, l03 0, l04 .062, l05 0 (<=0.12). VRAM before 2545 / after 2395 MB (worker fully released). Model load 39 s, peak alloc 4467 MB, 5 lines 66 s wall. Speakers: ryan (rant), aiden (side). Note: delivered 146-217 WPM, brief targets ~240. Whisper hears "Robux" as "roebucks" (counted as error). Files: audio/worker_qwen3.py, audio/smoke1.py, audio/wer.py, audio/smoke/s1/smoke1_result.json |
| Smoke 2 (Blender 5.2.5 OpenGL, 300 f, 32 spp, mblur 0.5/3) | **FAIL (contaminated)**: 1.504 s/f (limit 1.3), device VRAM peak 7712 MB (limit 5.8 GB; baseline 2504 MB, Blender delta 5208 MB). PUBG (TslGame.exe) was running on the GPU during the run. Elbow gap: none (plug fix verified on close-up). Rain visible, crowd OK. Files: engine/smoke2_scene.py, engine/smoke2_run.py, tools/smoke2/smoke2_result.json |

## NEXT
1. Re-run Smoke 2 with no game running: `venvs/audio_cpu/Scripts/python.exe engine/smoke2_run.py` (rebuild scene first via smoke2_scene.py). Not yet checked: puddle shimmer, rain under roof (top view), rain at 390 px.
2. If still > 1.3 s/f on a clean GPU: profile (shadow pool, motion-blur steps, rain instance count) - never lower thresholds.
3. Then: old Blender/Python cleanup (owner-approved), Phase 2.
