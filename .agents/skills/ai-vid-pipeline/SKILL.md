---
name: ai-vid-pipeline
description: "Master skill for making a new story and/or producing a video in AI-Vid V8 (Three.js, StudVerse Tales). Covers BOTH storylines: STILLPOINT serialized episodes and standalone 'In This World' Shorts. Use for 'new story', 'new STILLPOINT episode', 'make a short', 'produce video <dir>', 'approve <dir>'. Covers idea, originality, story.json, voice, dry-run/quick/final render, self-verification, approval and publishing."
argument-hint: "[theme | stillpoint ep<NN> | <story dir> to produce | approve <story dir>]"
---
# AI-Vid Pipeline (V8 Three.js)

**Non-Claude AIs:** where this says "spawn an agent" (showrunner = high tier, verifier / render-qa = mid tier, researcher = low tier), do that step yourself on a model of that tier. Role files are in `.claude/agents/`.

## 0. Always first
Read `CORE.md`, `config.yaml`, `three_v8/STORY_CONTRACT.md`. The only engine is `three_v8/`. Decide the storyline:

| | STILLPOINT | Standalone "In This World" Short |
|---|---|---|
| Folder | `stories/stillpoint_ep<NN>_<slug>/` | `stories/<ID>_<slug>/` (next ID = highest in `stories/` + ledger + 1; 020+) |
| `meta.series` | `"stillpoint"` | `"standalone"` |
| Canon | `docs/STILLPOINT_BIBLE.md` (locked; never contradict it) | CORE.md section 4 |
| Length | 60-90 s, `9:16` (16:9 movie cut later via `meta.aspect`) | 35-55 s, `9:16` |
| Cast | `"preset"` from `three_v8/cast/stillpoint_cast.js` | fresh catalog cast (`style`, `outfit`, `hair`) |
| Sets | `oakhaven_market_pier` (+ only the zone this episode visits) | `town_street`, `school_campus` (+zone), `pinecrest_park` |
| Playlist | STILLPOINT | StudVerse Stories |

Never cross-contaminate: no Still-Pins, Slate, Oakhaven or STILLPOINT cast in standalone Shorts; no "In This World" rule card in STILLPOINT.

## A. Idea
- **Standalone:** spawn showrunner for 3 pitches (rule, twist, earned meaning); every premise web-verified via skill `verify-originality` (same rule OR same twist = REJECT); log in `ledger/STORY_LEDGER.md`.
- **STILLPOINT:** the episode comes from the Bible (Ep 1 beat sheet is locked). Later episodes advance the long arcs; check every beat against the 5 sealed world rules. New zones: build one in `three_v8/sets/` + `sets/marks.js` + register in `src/engine.js`, `src/vocab.js`, `story.schema.json` (vertical slice).

## B. Author `story.json`
- Follow `three_v8/STORY_CONTRACT.md`: marks only (see `three_v8/output/<set>_marks.png`), `shot_type` solves cameras, every effect is a declarative event.
- `meta`: `id`, `title`, `fps` 60, `series`, `aspect`, `highlight_words` (gold caption words), `thumbnail_frame`, optional `publish` {description, tags, playlist_name}.
- STILLPOINT tools: `held_props` (crate drop -> amber-rim hold at `hold_at`), `vfx_3d` `chime_ring` (Pin impact) and `monument_eyes_glow`, moods `harbor_overcast` / `harbor_golden`.
- Standalone tools: `rule_card`, `counters`, `aura`, `heart_transfer`, `comic_accent`, `camera_fx`.

## C. Voice
- Natural 1.00x only (Fish Audio / Kokoro); fix length by trimming lines, never `atempo`.
- Output in `stories/<dir>/audio/`: `voice.mp3`, `words.json` (word timings), `speakers.json` (dialogue spans for lip-sync). Copy the pattern of `stories/019_100_hearts_infinite/scripts/build_ep019_audio.py` into the story's own `scripts/`.
- Sum of shot `dur` must cover the voice length.

## D. Render + self-verify (0 Gemini calls)
```powershell
cd three_v8
node render_episode.mjs ../stories/<dir>/story.json --dry-run   # schema/lint/collisions/framing must all be 0
node render_episode.mjs ../stories/<dir>/story.json --quick     # output/quick_sheet.png
node render_episode.mjs ../stories/<dir>/story.json             # final_60fps.mp4, thumbnail.jpg, contact_sheet.png
```
Inspect every tile of the sheet + the thumbnail yourself (or spawn render-qa). Fix: framing, faces blocked by VFX / held props / Pins, clipped captions, flat static holds, sky voids. Repeat until polished. `gpu_memory_leak` in `v8_benchmark.json` must be false.

**STOP POINT:** present `output/final_60fps.mp4` + `output/thumbnail.jpg` to the owner.

## E. Publish (only after the owner says "approve")
`python three_v8/scripts/publish_episode.py stories/<dir> [--date YYYY-MM-DD]` -> private upload, scheduled 7:00 PM IST, Made for Kids = No, playlist by series, `youtube_receipt.json`. `--now` only if the owner explicitly asks.

## Owner rules
- Everything for a story (audio, renders, zips, thumbnails, scratch) lives in `stories/<dir>/`; never in `three_v8/`, `three_v8/output/` or the repo root.
- Never edit CORE.md, config.yaml, skills or the ledger, or delete/move files, unless the owner directs it.
