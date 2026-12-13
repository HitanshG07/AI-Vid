# Studverse V9 (`studverse_v9/`) — Clean-Slate Three.js Technical Architecture

## 1. Workspace Context & Absolute Zero-Reuse Policy
- **Target Repo:** `HitanshG07/AI-Vid` (currently on branch `stillpoint`, Windows 11 + PowerShell + NVIDIA GPU).
- **OVERRIDE ROOT DOCS:** The repo root contains legacy `CLAUDE.md` and `CORE.md` that say `"three_v8/ is the ONLY engine"` and `"ALL stories MUST live in repo-root stories/"`. **IGNORE those legacy rules for `studverse_v9/`.** Do NOT edit `CLAUDE.md`, `CORE.md`, `config.yaml`, or root `.gitignore`.
- **ZERO REUSE MANDATE:** Do **NOT** copy, import, reference, or reuse a single line of code, shader, rig, face PNG, texture, prop, or config from `three_v8/`, `stillpoint_v9/`, `V8/`, `assets/v8_cache/`, `stories/`, `pipeline/`, `templates/`, or `docs/`.
- **100% Self-Contained Folder:** Everything—code, `package.json`, `studverse_v9/.gitignore`, configs, assets, AND `studverse_v9/episodes/ep01_the_fence/`—lives exclusively inside **`studverse_v9/`**.
- **Windows 11 Compatibility:** All Node scripts MUST use `path.join`/`path.resolve`, cross-platform child_process spawns (`ffmpeg` on PATH), and PowerShell-safe npm scripts (no Unix-only `rm -rf` or bash syntax).
- **NO Google Colab** and **NO Roblox Studio exports**.
- **NEVER auto-commit, push to Git, or run `publish_episode.py`**.
- **NEVER run a full 60 fps render** before dry-run passes (`0/0/0/0`) AND proof stills (`quick_sheet.png`) are approved by the user.

## 2. Required Directory Structure (`studverse_v9/`)
```text
studverse_v9/
├── .gitignore                 # Local ignores: node_modules/, dist/, output/*.mp4, output/frames/
├── package.json               # type: "module", vite, three, gsap, playwright, sharp
├── vite.config.js             # Local dev server for Playwright WebGL2 capture
├── configs/
│   ├── engine_rules.json
│   └── atmospheres.json
├── engine/
│   ├── glb_loader.js          # Brand-new zero-NaN PBR sanitizer, normal repair, Draco/KTX2, GPU disposal registry
│   ├── rig_controller.js      # Brand-new shared-skeleton AnimationMixer, 0.25s crossFadeTo, upper/lower masking
│   ├── procedural_life.js     # Brand-new post-mixer breathing, damped Look-At IK, spring physics (CoatHem/BagStrap)
│   ├── face_compositor.js     # Brand-new procedural 1024x1024 Canvas2D vector face/viseme renderer (ZERO legacy PNGs)
│   ├── atmosphere_manager.js  # Brand-new Poly Haven HDRI (PMREMGenerator), FogExp2, shadows, UnrealBloomPass, particles
│   ├── camera_director.js     # Brand-new named Blender Empty camera anchors + deterministic motion + handheld noise + DoF
│   ├── post_grading.js        # Brand-new clamped linear grading max(vec3(0.0), color) + ACESFilmic (NO BrightnessContrastEffect)
│   └── qa_gate.js             # Brand-new schema/lint/collision/framing dry-run + 16x16 black-frame grid + GPU leak check
├── renderer/
│   ├── index.html             # Brand-new Three.js viewport harness
│   ├── main.js                # Brand-new deterministic clock stepping (delta = 1/60)
│   └── capture.mjs            # Brand-new Playwright runner: --watch (450x800 preview, 1440x2560 capture), [STEP X/Y], proof, FFmpeg pipe
├── assets/
│   ├── hubs/                  # hub_anchor4_ep01.glb
│   ├── parcels/               # parcel_canyon.glb (Eps 1-3), parcel_pines.glb (Ep 4+)
│   ├── characters/            # niko_11.glb, sora.glb, hale.glb (all sharing rig_studverse_master skeleton)
│   ├── animations/            # animations_bank.glb (single mesh-free NLA mocap bank)
│   ├── props/                 # stew_pot.glb, chipped_mug.glb, notice_board.glb, metal_toy.glb
│   └── hdris/                 # Poly Haven CC0 2K HDR/EXR files
└── episodes/
    └── ep01_the_fence/
        ├── story.json
        ├── audio/
        └── output/            # quick_sheet.png, proof_shot_*.png, final_ep01.mp4
```

## 3. Mandatory Three.js Rendering & QA Rules
1. **Ban `BrightnessContrastEffect` Permanently:** Causes negative linear-space pixels -> `NaN` pure-white streaks. Implement `post_grading.js` with `color = max(vec3(0.0), color)` + `THREE.ACESFilmicToneMapping` + `glb_loader.js` PBR sanitization (`roughness` `[0.04, 1.0]`, `metalness` `[0.0, 1.0]`, NaN vertex/normal repair).
2. **`16x16` Full-Frame Black-Frame Detector:** Never use a 5-pixel sampler. Sample a `16x16` uniform grid across each rendered frame.
3. **Zero GPU Memory Leaks (`gpu_memory_leak: false`):** Track every `BufferGeometry`, `Material`, `Texture`, and `WebGLRenderTarget` in `glb_loader.js` and dispose them cleanly; assert `renderer.info.memory` returns to baseline.
4. **3-Layer Fluid Animation Stack (Zero Rigid/Static Movement):**
   - **Layer 1 (Mocap Bank):** Load `animations_bank.glb` once; bind clips to every character's `THREE.AnimationMixer`.
   - **Layer 2 (Blending & Masking):** Transition clips with `action.crossFadeTo(nextAction, 0.25, true)` and support upper-body gesture masking over lower-body walks.
   - **Layer 3 (Procedural Secondary Motion — runs AFTER `mixer.update(delta)`):**
     - Chest/shoulder breathing (`0.22–0.30 Hz`).
     - Damped `Neck` (30%) + `Head` (70%) Look-At IK (`±45°` yaw, `±25°` pitch), leading torso turns by `0.15s`.
     - Damped spring solver (`k`, `d`) on `CoatHem` and `BagStrap` bones.
     - Brand-new procedural `1024x1024` `CanvasTexture` vector face renderer (`face_compositor.js`) with seeded blinking (`2.5–5.5s`) + `words.json` viseme lip-sync (ZERO copied legacy PNGs).
     - Deterministic camera motion + subtle handheld noise (`±0.008 rad`) + DoF (`bokehScale` `3.8–4.4` on close-ups) locked to speaker's `Head`.
   - **Pose Framing Rule:** Raised arms angle outward with bent elbows so flat cuff ends never point straight into the lens.
5. **Live Visibility (`--watch`) & Deterministic Capture:**
   - `--watch` MUST launch a visible Chromium window (`450x800` preview while capturing full `1440x2560` frames) and log `[STEP X/Y]` to stdout.
   - Deterministic clock (`delta = 1 / 60`, never `performance.now()`) piped to FFmpeg (`-pix_fmt yuv420p -crf 16`).
6. **Proof-First Workflow (Windows PowerShell Commands):**
   - `cd studverse_v9`
   - Step A: `node renderer/capture.mjs --episode ep01_the_fence --dry-run --mock-assets` -> must pass `0 schema, 0 lint, 0 collision, 0 framing`.
   - Step B: `node renderer/capture.mjs --episode ep01_the_fence --proof --watch --mock-assets` -> renders Shots `[1, 3, 5, 8]` + `quick_sheet.png` and **STOPS** for user approval.
   - Step C (ONLY after explicit user approval): `node renderer/capture.mjs --episode ep01_the_fence --render --approved --watch`.
