# AI-Vid V8 — Three.js Rulebook (single source of truth)

Read `CORE.md` + `config.yaml` + `three_v8/STORY_CONTRACT.md` before any work. **Three.js V8 (`three_v8/`) is the ONLY engine.**
Copy the shape of the newest `stories/*/story.json`.

## 1. Two storylines, one engine
| | STILLPOINT (flagship serial) | Standalone "In This World" Shorts |
|---|---|---|
| Folder | `stories/stillpoint_ep<NN>_<slug>/story.json` | `stories/<ID>_<slug>/story.json` (020+) |
| `meta.series` | `"stillpoint"` | `"standalone"` (default) |
| Format | 60-90 s `9:16` Shorts now; movie-like `16:9` episodes later (`meta.aspect: "16:9"`) | `9:16`, 35-55 s |
| Rules | `docs/STILLPOINT_BIBLE.md` (locked universe) | Section 4 below |
| Cast | presets from `three_v8/cast/stillpoint_cast.js` (`"preset": "kova_age11"`) | fresh catalog cast per story |
| Sets | `oakhaven_market_pier` (Zone 1; one new zone per episode) | `town_street`, `school_campus`, `pinecrest_park` (+ any) |

Never mix them: no STILLPOINT characters, Still-Pins or Slate in standalone Shorts, and no "In This World" rule cards in STILLPOINT.

## 2. Pipeline (0 Gemini calls while iterating)
```powershell
cd three_v8
node render_episode.mjs ../stories/<dir>/story.json --dry-run   # schema + lint + OBB + framing (must be 0 / 0 / 0 / 0)
node render_episode.mjs ../stories/<dir>/story.json --quick     # key stills -> output/quick_sheet.png
node render_episode.mjs ../stories/<dir>/story.json             # final_60fps.mp4 + thumbnail.jpg + contact_sheet.png
```
- `--aspect 16:9` (or `meta.aspect`) renders 2560x1440; default 1440x2560 @ 60 fps. NVIDIA GPU is asserted.
- Inspect `output/contact_sheet.png` + `thumbnail.jpg` yourself; fix every flaw (framing, clipped text, flat beat, VFX or prop over a face) and re-render until polished.
- Captions: `meta.highlight_words` sets the gold caption words per story.
- New set marks: `node render_episode.mjs --render-marks` -> `three_v8/output/<set>_marks.png`.

## 3. Owner rules (never defy)
1. **Story location:** ALL stories ever made (both Blender V7 and Three.js V8) MUST live in the repo-root `stories/` folder (e.g. `stories/019_100_hearts_infinite/`). Never create stories inside `three_v8/stories/`. Everything related to a story (zips, renders, outputs, thumbnails, audio, scratch files) must be stored in that story's own folder `stories/<ID>_<slug>/`, never in `three_v8/`, `three_v8/output/` or the repo root.
2. **Zips:** every package/zip of a story (any version: `_ep019_..._v2.zip`, `_v3.zip`, ...) MUST be written directly to `stories/<ID>_<slug>/`, never to `three_v8/`, `three_v8/output/` or the repo root. If one lands elsewhere, move it into the story folder immediately.
3. **Publishing:** NEVER upload without the owner's explicit `"approve"`. ALWAYS default to **Scheduled 7:00 PM IST (`+05:30`)**, `Made for Kids = No` (`--now` only if explicitly requested):
   `python three_v8/scripts/publish_episode.py stories/<dir> [--date YYYY-MM-DD] [--now]`
4. **Owner-only changes:** never edit `CORE.md`, `config.yaml`, the ledger, skills (`.claude/skills`, `.agents/skills`, `.agent/skills`) or move/delete files unless the owner directs it. Never spend Gemini quota unless the owner asks.
5. **Characters:** authentic blocky Roblox R6 only (straight boxes, flat blocky arm ends, smooth cylinder head, 2D anime face decals). Hairs from the verified catalog (`three_v8/src/hair_catalog.js`); `beanie_hat.glb` is blacklisted (Rory's beanie is procedural `hat: "crimson_beanie"`).
6. **Audio + lights:** natural 1.00x voice (trim the script, never stretch); `hiss_crack` banned; no noise SFX.

## 4. Standalone Shorts story rules
- Title `In This World, <rule>` / `In This Town, <rule>`, rule visible in the first 2 s (`rule_card`), stake by ~5 s, 3 escalating reactions, one twist + visible payoff, closing dilemma question. Earned meaning shown, never stated.
- Kid-safe (no romance, creepy not gory), standalone (no Part 1/2), 4th-grade spoken English.
- Every premise web-verified for originality (skill `verify-originality`) and logged in `ledger/STORY_LEDGER.md`.

## 5. STILLPOINT rules
Everything canon lives in `docs/STILLPOINT_BIBLE.md` (5 sealed world rules, locked cast, Oakhaven zones, Episode 1 beat sheet). Build only the zone the episode visits (vertical slice). Held props use `held_props` (cubicIn drop, amber `#FF9F1C` rim at `hold_at`); the Pin sound is `chime_ring` + bass thump.

## 6. Repo map
- `three_v8/`: engine (`src/`, `sets/`, `cast/`, `props/`, `scripts/mux_audio.py`, `scripts/publish_episode.py`, `story.schema.json`)
- `assets/v8_cache/`: face PNGs (`faces_layered/`) + 3D kits (`v38_pack/kits/`), gitignored; `assets/sfx/`: SFX + BGM
- `pipeline/`: `config_loader`, `upload_queue` (YouTube helpers), `analytics_sync`, `db`, `learning_brief`, `make_sfx`
- `stories/`, `ledger/`, `ideas/`, `branding/`, `docs/STILLPOINT_BIBLE.md`
