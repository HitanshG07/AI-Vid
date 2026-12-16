# PROMPT 1 — Clean `c:\AI-Vid` Repo for StudVerse V11.1 glTF-Native Hybrid

Copy-paste everything below into **Claude Code** or **Antigravity** opened in `c:\AI-Vid`:

---

You are cleaning the `c:\AI-Vid` repository so it is a spotless **StudVerse V11.1 glTF-Native Hybrid** workspace before we extract/calibrate V11.1 and start our fresh new episode.

Follow a **strict 2-step Dry-Run -> Confirm -> Execute** workflow so nothing precious is ever deleted by accident.

### PROTECTED — KEEP (DO NOT TOUCH, MOVE, OR MODIFY)
- Root config & docs: `.git/`, `secrets/`, `config.yaml`, `requirements.txt`, `setup.ps1`, `CLAUDE.md`, `AGENTS.md`, `CORE.md`, `GEMINI.md`, `PROJECT_RULES.md`, `README.md`, `START_HERE.md`, `BUILD_STATE.md`
- Agent configs & skills: `.claude/`, `.agent/`, `.agents/`, `.cursor/`
- Active tools & renderer: `tools/blender-5.2.5/`, `tools/rhubarb/`, `tools/export_v11_glb.py`, `tools/fetch_v11_assets.py`, `tools/render_gate05_animatic.py`, `tools/test_v11_1_calibration.py`, `v11_renderer/`
- Python environments: `venvs/`, `.f5_venv/`
- Active audio scripts: `audio/00_audio.py`, `audio/lipsync_dsp.py`, `audio/rhubarb_sync.py`, `audio/sfx_director.py`, `audio/wer.py`, `audio/worker_kokoro.py`, `audio/worker_qwen3.py`
- Active asset libraries: `assets/` (ALL active libraries **EXCEPT** `assets/v8_cache/`), `3d-assets/`
- Active code & project folders: `engine/` (active V11.1 + shared core, **EXCEPT** `engine/smoke2_*.py`), `pipeline/`, `schema/`, `templates/`, `branding/`, `docs/`, `ideas/`, `ledger/`, `reference/`
- Protected story folders: `stories/stillpoint_ep01_pier9/`, `stories/_inbox/`

### TARGETS TO REMOVE / ARCHIVE (LEGACY BLOAT)
1. **Legacy version folders, docs & cache:**
   - `V8/`
   - `V10/`
   - `V11/ep021_v11_audit_2026-12-15/`
   - `V10_CINEMA_UPGRADE_PROMPT.md`
   - `V10_DROPIN_INSTALL.md`
   - `assets/v8_cache/`
   - Any legacy V8/V10 `.zip` archives at repo root (list them explicitly in Step 1 if found; do NOT touch `studverse_v11_1_hybrid_pack.zip` if present).
2. **Old superseded episodes (ask me whether to delete permanently OR move to `_archive_old/`):**
   - `stories/018_kindness_zero_gold/`
   - `stories/019_100_hearts_infinite/`
   - `stories/ep020_campus_chaos/`
   - `stories/ep021_never_let_the_ring_go_dark/`
3. **Old smoke tests, backups & clutter:**
   - `tools/blender_4x_config_backup/`
   - `tools/smoke2/`
   - `tools/fetch_cinema_assets.py`
   - `engine/smoke2_*.py`
   - `audio/smoke/`
   - `audio/smoke1.py`
   - `audits/`
   - `packages/`
   - `audio-sample/`

### STEP 1 — DRY-RUN AUDIT (NO DELETIONS YET — HARD STOP)
1. Scan every target path listed above inside `c:\AI-Vid`.
2. Print a clean table showing:
   - Each existing target path, its exact size (MB / GB), and file count (skip missing paths cleanly).
   - Total disk space that will be reclaimed.
   - Confirmation that **zero** paths from the `PROTECTED — KEEP` list are included.
3. **HARD STOP:** Ask me to confirm:
   - (A) Delete ALL listed targets permanently, OR
   - (B) Delete legacy/smoke bloat permanently, and move the 4 old episodes (`018`, `019`, `ep020`, `ep021`) into `c:\AI-Vid\_archive_old\`.
   Do **NOT** delete or move a single file until I reply.

### STEP 2 — EXECUTE CLEANUP & UPDATE `BUILD_STATE.md` (ONLY AFTER MY CONFIRMATION)
1. Execute my chosen cleanup option cleanly (using PowerShell `Remove-Item -Recurse -Force` / `Move-Item` as approved; if `V11/` becomes empty after removing `V11/ep021_v11_audit_2026-12-15/`, remove the empty `V11/` folder too).
2. Verify all `PROTECTED — KEEP` directories still exist intact.
3. Print:
   - The clean remaining top-level `c:\AI-Vid` tree (plus `stories/`, `tools/`, `audio/`, `engine/` listings).
   - Exact total disk space reclaimed (MB / GB).
4. Update `BUILD_STATE.md` to record:
   - Clean **StudVerse V11.1 glTF-Native Hybrid** workspace status (date, disk space reclaimed, active V11.1 tools/renderer, and ready state for Prompt 2 V11.1 calibration).
