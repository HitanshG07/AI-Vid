# V10-Native Build Prompt (Works in Claude Code & Antigravity)
## Episode 021: "Never Let The Ring Go Dark" — StudVerse V10 + Blender 5.2.5 LTS

Use ONLY the `studverse-r6-cinema` skill and the active episode folder `stories/ep021_never_let_the_ring_go_dark/`.

## STRICT CONTEXT & REPO SAFETY LOCK
- **Episode Isolation:** Follow ONLY `studverse-r6-cinema` and `stories/ep021_never_let_the_ring_go_dark/`. Do NOT pull characters, scripts, cameras, or plot elements from other `stories/*` folders (`018`, `019`, `ep020`, `stillpoint_ep01_pier9`) or legacy `V8/`.
- **Do NOT Overwrite V10 Core:** Leave `engine/*`, `pipeline/*`, `config.yaml`, `CLAUDE.md`, and `AGENTS.md` untouched. Place all Episode 021 build scripts under `stories/ep021_never_let_the_ring_go_dark/blender/`.
- **Zero Unrequested Rewrites:** Keep the supplied `story.json`, `words.json`, `captions/ep021_subs.ass`, `audio/ep021_master_mix.mp3`, and carved archway text verbatim.

## Read These Files First
1. `.claude/skills/studverse-r6-cinema/SKILL.md` (mirrored at `.agent/skills/studverse-r6-cinema/SKILL.md`)
2. `.claude/skills/studverse-r6-cinema/references/blender52-r6-specs.md`
3. `.claude/skills/studverse-r6-cinema/references/audio-caption-spec.md`
4. `.claude/skills/studverse-r6-cinema/references/sensblox-frame-study.md`
5. `stories/ep021_never_let_the_ring_go_dark/story.json`
6. `stories/ep021_never_let_the_ring_go_dark/words.json`
7. `assets/r6_decal_faces_v1/manifest.json`
8. Inspect `engine/bl52_compat.py`, `engine/render_helpers.py`, and `engine/qa_gate.py` so your Blender 5.2.5 LTS calls match V10's proven APIs.
9. Visually inspect `stories/ep021_never_let_the_ring_go_dark/lookdev_references/scene_01_hook.jpg` through `scene_16_new_rule_ending.jpg` to match Kova, the neon-orange blocky cat, the cliffside town, the bell tower, the archway, and the 3-act lighting flip.

## V10 Engine Reuse vs. Cinema Quality Overrides (Zero Quality Drop!)
- **REUSE from V10:**
  - `engine/bl52_compat.py`: `setup_scene(scene)` (`BLENDER_EEVEE`, `use_raytracing=True` screen-space GI/reflections, `AgX - Punchy`, `30 fps`, `1080x1920`), `bind_slotted_action`, `fcurves_of`, and `setup_compositor_nodes` (Blender 5.2 `compositing_node_group`).
  - `engine/render_helpers.py` (`wake_lock` + 300-frame subprocess chunking), `engine/qa_gate.py`, and `pipeline/stage3_pixel_audio_qa.py`.
  - Existing `assets/sfx/`, `assets/outfits/`, and `assets/props_cc0/` where helpful.
- **STRICTLY OVERRIDE for @SensBloxx-Beating Quality:**
  - **NEVER** use `assets/rigs/StudVerse_R15_Blocky_v1.blend` (R15 forbidden).
  - **NEVER** use `assets/rigs/R6_Crowd_v1.blend` for named heroes (it is a flat `Roughness=0.6` random-tint crowd mesh without face UVs; restrict it to distant background crowd silhouettes only).
  - Build a dedicated **Hero Pure-R6 rig builder** (`stories/ep021_never_let_the_ring_go_dark/blender/build_hero_r6.py`) with smooth beveled cylindrical Roblox R6 heads, `2x1x2` torsos, `1x1x2` arms/legs, `Roughness=0.34`, `Coat Weight=0.20`, `Specular=0.50`, real `585x559` UV clothing, UGC hair, and `assets/r6_decal_faces_v1/r6_decal_atlas_8x6.png` driven strictly by `CONSTANT` UV keyframes.
  - Lock `scene.render.use_motion_blur = False`, Compositor `Hue/Sat = 1.18`, `Glare (FOG_GLOW, threshold=1.8)`, parented per-hero face fill light, and 3-act color curve (Act 1 warm amber -> Act 2 icy-blue storm flip + wet puddles `Roughness=0.08` + rain `visible_shadow=False` + volumetric silver fog -> Act 3 golden-rainbow prism dome at `109.4s` -> golden sunrise at `120.2s`).
  - Animate all 36 word-locked dynamic cameras from `story.json` (hard cuts only, end action keyframes 1 frame before cuts, camera on `+Y` face side, snappy 45–75 deg R6 acting, readable 3D carved archway signs `NEVER LET THE RING GO DARK` -> `EVERY PUDDLE HOLDS A LIGHT` with full left/right margin).
  - Never modify Windows HAGS or TDR registry keys on the RTX 4060 laptop.

## Mandatory Execution Order (STOP AT GATE 0.5 FIRST)
1. **Phase 1 — Build Scripts:** Write `build_hero_r6.py`, `build_world.py`, `animate_shots.py`, and `render_chunks.py` inside `stories/ep021_never_let_the_ring_go_dark/blender/`.
2. **Phase 2 — Gate-0.5 Audit (~20s render — DO NOT FULL-RENDER YET):** Render and visually verify inside `stories/ep021_never_let_the_ring_go_dark/qa/`:
   - `gate05_lookdev_quad.jpg` (1: Hero R6 cast lineup, 2: Kova `void_awe_idle` + `strain_idle` close-up, 3: Shot 01 amber wide vs. Shot 20 icy fog wide, 4: Shot 09 archway + 1-word caption safe-zone check)
   - `gate05_motion_strip.jpg` (6 frames step 5 of Shot 29 bell-tower sprint verifying zero clipping and crisp R6 arcs)
   - `gate05_audio_10s.wav` (`85.0s–95.0s` verifying crisp `CLICK.` over the `87.3s–93.8s` BGM dropout)
   Run `engine/qa_gate.py` + visual inspection and fix every defect before full render.
3. **Phase 3 — Chunked Render & Final Mux:** Render all 4,110 frames in 300-frame chunks using `wake_lock`, mux PNGs + `stories/ep021_never_let_the_ring_go_dark/audio/ep021_master_mix.mp3` + `stories/ep021_never_let_the_ring_go_dark/captions/ep021_subs.ass` via FFmpeg (`libx264 -crf 18 -pix_fmt yuv420p -colorspace bt709 -movflags +faststart`) to `stories/ep021_never_let_the_ring_go_dark/output/ep021_final_3d.mp4`, then run `pipeline/stage3_pixel_audio_qa.py` + a 12-tile contact sheet check.
