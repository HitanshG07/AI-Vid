# StudVerse Tales — V11.1 glTF-Native Hybrid

Original Roblox-style R6 story Shorts. **Rules for every AI:** [.claude/skills/studverse-r6-cinema/SKILL.md](.claude/skills/studverse-r6-cinema/SKILL.md) (single source of truth),
[PROJECT_RULES.md](PROJECT_RULES.md), [AGENTS.md](AGENTS.md). **Progress:** [BUILD_STATE.md](BUILD_STATE.md). **Ledger:** [ledger/STORY_LEDGER.md](ledger/STORY_LEDGER.md)

Pipeline: Blender 5.2.5 LTS authoring -> `tools/export_v11_glb.py` (GLB + manifest) -> Three.js `v11_renderer/` (1080x1920 @ 30 fps),
with native Blender chunked rendering as fallback. Quickstart: [START_HERE.md](START_HERE.md).

## Where things live
- `stories/<ID>_<slug>/`: everything for one video (story.json, audio, blender/, v11_export/, qa/, output, zips)
- `engine/`, `tools/`, `v11_renderer/`: authoring libs, Blender + export/calibration tools, Three.js renderer
- `assets/`: rigs, outfits, hair, decal faces, HDRIs, PBR textures, props, SFX/BGM
- `pipeline/`: QA stages, receipt, upload helpers; `reference/`: benchmarks (incl. `V11_1_CALIBRATION_BENCHMARK.jpg`)
