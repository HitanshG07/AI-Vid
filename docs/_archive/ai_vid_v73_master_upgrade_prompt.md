# AI-Vid V7.3 Master Upgrade Prompt (For Claude Code)

Copy and paste everything inside the code block below straight into **Claude Code** on branch `v7` in `C:\AI-Vid`.

```text
Upgrade AI-Vid from V7.2 to **V7.3** on branch `v7` in `C:\AI-Vid` to eliminate static "on-stage drama" puppet animation, add dynamic physical acting, living cameras, dense multi-zone worlds, full-episode lip-sync, dual story modes (`short_dense` 35–45s and `epic_story` 90–150s), a verified Shorts thumbnail fix, and tailored per-AI rulebooks based on our Episodes 012–017 benchmarks.

Keep all existing V6 (`pipeline/test_v6_suite.py` 30/30) and V7 (`blender_v7/tests/test_v7_blender.py` 13/13) tests passing, add new V7.3 regression tests, and verify with a 3-second dynamic V7.3 smoke clip. Do NOT push to git or upload to YouTube.

---

## 1. Dynamic Acting, Slapstick & Continuous Lip-Sync (`blender_v7/engine/rig_helpers.py`)
Stop characters from freezing like standing mannequins between beats. Add reusable, `qa_gate`-safe physical animation primitives callable in 1 line by any episode script:

- **Physical & Slapstick Action Presets:**
  - `animate_cross_arms(arm, f0, f1)` (annoyed/tsundere folded arms, zero torso clipping)
  - `animate_crouch_pickup(arm, f0, f1, prop=None)` (smooth knee/torso bend + reach + stand up)
  - `animate_fall_flat(arm, f0, f1)` (slapstick tumble/faceplant with impact bounce)
  - `animate_crawl(arm, f0, f1, start_xy, end_xy)` (prone crawl under beds/tables)
  - `animate_sit_floor(arm, f0, f1)` & `animate_lie_down(arm, f0, f1)` (sleepovers, benches, collapsing)
  - `animate_lean_shoulder(arm, f0, f1, side=1)` & `animate_head_on_desk(arm, f0, f1)` (emotional/embarrassed beats)
  - `animate_peek_window(arm, f0, f1)` & `animate_grab_sleeve(arm, target_arm, f0, f1)`
  - `animate_drink_prop(arm, prop, f0, f1)` & `animate_inspect_prop_flip(arm, prop, f0, f1)` (hold up bottle/note and rotate 180° to reveal hidden back label)
  - `animate_panic_run(arm, f0, f1, start_xy, end_xy)` (high-energy exaggerated arm-pumping sprint with pelvis bob)
- **Continuous Living Idles & Talking Gestures:**
  - Upgrade `animate_idle_talk(...)` so **no character ever freezes motionless**: subtle chest breathing, natural relaxed arm hang (strictly ban stiff 30° inverted-V A-poses), subtle weight shifts, head turns toward whoever is speaking (`look_at_actor(arm, target_arm, f0, ease_frames=6)`), and expressive hand/shoulder talk gestures synced to speaking windows.
- **Full-Episode Active-Speaker Lip-Sync (`apply_dialogue_lipsync(...)`):**
  - Provide a clean 1-call helper that maps `audio/mouth.json` + speaker ranges (`cuts.json` / `narration_segments.json`) so **every** speaking character animates their mouth accurately on **every** line (never frozen closed smiles during dialogue), with emotion-locked viseme pools (e.g. `mood="sad"` restricts spoken frames to `mouth-sad`, `mouth-o`, `mouth-a` so crying characters never smile mid-sentence!).
- **2D Layered Emotions (Ban 3D Face Blobs):**
  - Add reusable 2D layered decals in `assets_cache/faces_layered/`: `tears_blue` (crisp sky-blue tears under both eyes), `blush_heavy`, `sweat_drop`, `angry_vein`, `stitched_grin` — never attach 3D oval meshes to faces for tears.

---

## 2. Living Camera System (`blender_v7/engine/camera_helpers.py`)
Viral Roblox Shorts never sit on dead locked tripods for 3–4 seconds. Add clean kinetic camera motion helpers (all respecting `assert_no_key_on_cuts()`):

- `add_dolly(cam, f0, f1, delta_dist=0.45, mode="in"|"out")` — smooth subtle push-in / pull-out across any shot.
- `add_track(cam, f0, f1, delta_xy=(0.8, 0.0))` — smooth lateral tracking pan following walking/running actors.
- `add_impact_bump(cam, frame, amplitude=0.10, duration_frames=6)` — brief 6-frame physical impact jolt on falls, door slams, or plot twists (explicitly ban continuous high-amplitude shake `mad_med > 2` on tight close-ups!).
- `frame_ots(cam, speaker, listener, f0, dist_scale=1.25)` — proper over-the-shoulder framing so dialogue feels spatial and connected instead of isolated flat mugshots.
- `frame_prop_insert(cam, prop, f0, f1, spin_deg=0)` — tight dynamic close-up on hero props (flipping potion bottles, spinning clock hands, writing notes, glowing items).
- Enforce `dist_scale >= 1.18` default on `frame_shot(..., "closeup")` so hair tops and floating head counters are never sliced off, with `use_dof = True` (`f/2.8`) focused cleanly on the active subject.

---

## 3. Vibrant Defaults, Multi-Zone Set Dressing & Crowd Spawner (`blender_v7/engine/world_helpers.py` + `lighting_helpers.py`)
Fix the dull pastel look and sparse empty-stage feel at the engine level:

- **Cycles OptiX + `AgX - Punchy` Default (`lighting_helpers.py`):**
  - Default `setup_scene(...)` to **Cycles OptiX** on RTX 4060 (with OptiX denoiser + `OPTIX_CACHE_PATH`, Eevee fallback if needed) and set `scene.view_settings.look = 'AgX - Punchy'` (fallback `'AgX - Medium High Contrast'`) so daytime scenes pop right out of Blender without muddy grey desaturation.
  - Keep `use_shadow = False` on all fill, rim, bounce, and character lights (`0.0` wall flicker).
- **Lived-In Room Clutter & Multi-Zone Helpers (`world_helpers.py`):**
  - Add reusable 1-line set-dressing helpers (all lean & `assert_nothing_packed()`-safe): `add_string_lights(...)`, `add_wall_posters(...)`, `add_bookshelf_row(...)`, `add_locker_bank(...)`, `add_bus_interior(...)`, `add_ceiling_and_floor_safe(...)` (automatically oversized so sky void NEVER peeks out at top/bottom of 9:16 frames!).
  - Add `spawn_background_crowd(positions, hair_pool, ...)`: lightweight background extras with varied casual outfits (strictly NO recycled `+` medical-cross shirts or identical hoodies!) and subtle idle/looking animations so schools, buses, and plazas feel alive.
- **Hair & Outfit Guardrails:**
  - Keep `hair_blocks_face()` check mandatory and add a helper check/nudge for long front hairs (`girl_long` etc.) so strands never clip through character chests.

---

## 4. Dual-Format Viral Story & SFX Rules (`blender_v7/prompts/v73_story_rules.md`)
Write a crisp V7.3 production & story-craft guide supporting **both** formats (selected per episode):

- **Mode A — `short_dense` (35–45s, 22–32 cuts, ~1.2–1.8s avg shot length):**
  - Reference benchmark: *Invisibility Potion* (16.9M, 36s), *Field Trip* (585K, 35s).
  - Nonstop visual gags, physical action on frame `0.0s`, 2–3 distinct locations/sub-zones, 1–2 crisp SFX per shot, punchy twist + emotional/comedic payoff.
- **Mode B — `epic_story` (90–150s, 65–110+ cuts, ~1.3–2.0s avg shot length):**
  - Reference benchmark: *I Can't Stop Running* (10.2M, 2:42), *First Eye Contact = Marriage* (8.1M, 1:45), *The Locked Library* (578K, 2:28).
  - Multi-location world-building, funny side characters, recurring visual running gags, 1–2 mid-story comment prompts, escalating 3-act twists, heavy comedic/dramatic SFX.
- **Universal Audio & Pacing Rules:**
  - Fish Audio `roblox rant` (`--voice fish_manual`) at **`1.00×` natural speed** (NEVER slow-stretch with `atempo < 0.92`!), `-16 LUFS` normalized, `0.35–0.45s` silence drops before major twists/dialogue, **1–2 SFX per shot** (whoosh, boom, thud, tick, chime, gasp), and **ZERO** synthetic white-noise `rng.normal` crackles or `hiss_crack`.
  - Include a 1-second vibrant post-grade preset option in `render_helpers.py` only if needed (`eq=contrast=1.08:saturation=1.12`) when `AgX - Punchy` isn't active.

---

## 5. Audit & Fix the YouTube Shorts Thumbnail Upload Bug (`pipeline/upload_youtube.py`)
- Inspect `pipeline/upload_youtube.py` to find why uploaded Shorts consistently display a random auto-picked frame instead of `output/thumbnail.jpg`.
- Fix any bug in `thumbnails().set(...)` invocation, response verification, or error swallowing.
- If YouTube Data API v3 rejects or ignores `thumbnails.set` on Shorts (known platform limitation), explicitly log a loud clear warning after upload AND optionally support a clean 1-frame (`0.04s`) un-captioned thumbnail hero frame option OR print the exact 10-second YouTube Studio manual swap reminder so it never fails silently.

---

## 6. Author Tailored Per-AI Rulebooks (Based on Our Verified Episodes 012–017 Benchmark)
Keep `PROJECT_RULES.md` 100% AI-agnostic as the shared source of truth, and create/update three dedicated, concise AI instruction files tailored to each agent's verified blind spots so **Claude Code, Codex, and Antigravity all produce 9.5/10 episodes on Pass 1**:

1. **`CLAUDE.md`** (Claude Code — verified 8.8 → 9.4/10 Pass-1 leader):
   - Keep its strong multi-zone sets, fresh cast/hair (`hair_blocks_face()`), and natural `1.00×` Fish Audio.
   - Add hard checks for its 2 verified blind spots: (a) always use oversized `add_ceiling_and_floor_safe(...)` so sky void never shows at top/bottom of 9:16 frames, (b) verify linked KayKit furniture scale against adult R6 waist height (`table ~2.4`, `chair ~2.8`), (c) never add `rng.normal` white noise or `use_shadow=True` on fill lights.
2. **`.agent/rules/antigravity.md`** (Antigravity — verified 5.8 → 9.0/10 surgical responder):
   - Add strict numeric Pass-1 gates for all 7 verified Antigravity blind spots:
     1. Mandatory multi-voice `00_audio.py` normalized to `-16 LUFS` (never fallback to single-voice `run_voice()`).
     2. Mandatory `dist_scale >= 1.18` close-ups + thigh/waist-up wide framing (never crop foreheads or leave 40%+ empty floor).
     3. Strictly ban continuous shake on close-ups (`mad_med <= 1.5`; use `add_dolly` or 6-frame `add_impact_bump` only).
     4. Strictly ban inverted-V A-poses, frozen multi-second statues, and disappearing/teleporting props (continuous parenting mandatory).
     5. Strictly ban giant `size=10–14` washed-out bounce lights; use `AgX - Punchy` Cycles OptiX defaults.
     6. Strictly ban recycled hoodie or `+` cross shirt templates across cast/crowd.
     7. Strictly ban 3D face tear blobs (`Prop_Tear`) — use 2D `faces_layered` decals + emotion-locked lip-sync.
3. **`AGENTS.md`** (Codex / GPT — verified 6.8 → 9.5/10 engineering leader):
   - Keep its strong upfront planning, Cycles OptiX, flicker checks, and isolated `pack_dir` decals.
   - Add hard Pass-1 gates for its 5 verified blind spots:
     1. Strictly ban slow-mo `atempo` stretching on Fish Audio (`1.00×` natural speed always beats hitting an arbitrary duration target).
     2. Strictly ban flat single-color plastic outfits and untextured mud-brown ground planes on Pass 1.
     3. Strictly ban side-by-side front-facing wide statues — angle characters 35–45° toward each other with active eye-lines and dynamic V7.3 actions.
     4. Mandatory chest-clearance nudge on long front hairs (`girl_long` etc.) verified on contact sheet & thumbnail.
     5. Always place top hook banners in high-contrast dark pills with outlined/bold gold text.

---

## 7. Verification & Smoke Test
1. Add unit/integration tests in `blender_v7/tests/test_v7_blender.py` covering the new V7.3 acting presets, living cameras (`add_dolly`, `add_track`, `frame_ots`), emotion-locked lip-sync, and `add_ceiling_and_floor_safe`.
2. Render a **3-second V7.3 dynamic smoke clip** (`tests/_smoke_v73/`) demonstrating: Cycles OptiX + `AgX - Punchy`, 3 rapid living-camera cuts (`1.0s` each), physical action (`crouch_pickup` + `cross_arms` + `look_at_actor`), full lip-sync, background crowd, and `qa_gate` = **0 issues**.
3. Run both `python blender_v7/tests/test_v7_blender.py` and `python pipeline/test_v6_suite.py` (100% pass).
4. Commit cleanly to branch `v7` (nothing pushed or uploaded) and report back with the commit hash, test counts, `upload_youtube.py` thumbnail findings, and the 3-second smoke clip path for my review.
```
