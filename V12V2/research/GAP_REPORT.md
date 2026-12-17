# Gap report: V12V2 showcase vs the measured benchmark

**What was compared.**
- **Ours:** `showcase/bus_stop_street/build/gate05.mp4`, measured with the same `measure.py`
  (`measure/_ours_showcase/metrics.json`).
- **Target:** the SensBloxx median (`STYLE_STATS.md`), with the other channels as range.

**What this changes.** No engine code was changed by this report. The proposed fixes are listed for owner approval.

## Measured gaps

| # | Metric | Ours | Target (SensBloxx) | Gap | Owner | Proposed fix |
|---|---|---|---|---|---|---|
| 1 | Duration | 22.7 s | 106–136 s | **5× too short** | story | Author episodes in the 100–136 s band (allowed band 100–165 s), using beat templates T1/T2 |
| 2 | Shots | 7 | 25–44 | too few | story, L1 | ~36 shots/episode; a shot every 2.4–3.9 s |
| 3 | Narration speed | 128 WPM | 194–224 | **far too slow** | audio | Kokoro speed ~1.35–1.45, sentence gap 0.12 s; re-check WER |
| 4 | Sentence length | 14.5 words | 5–8 | too long | story | Short lines plus one-word beats; grade-2 vocabulary |
| 5 | Captions on screen | 64% of frames | 99.4% | **captions vanish between words** | audio | Hold each word until the next one starts; no gaps |
| 6 | Chroma | 12.4 | 13–21 | slightly flat | L3 / viewer | Grade saturation 1.12 → ~1.25; a stronger warm accent |
| 7 | Contrast (L p95–p5) | 45 | 55–64 | **too flat** | viewer / L3 | Grade contrast 1.08 → ~1.2; deeper shadow side (less fill/ambient), brighter practicals |
| 8 | Cool fraction | 8% | 17–41% | not cool enough | L3 | Cooler sky/IBL tint and a cool moon key; keep warm practicals for contrast |
| 9 | Static shots | 29% | 0–17% | too many static | L1 | Static only for ≤1 beat per episode; default push 0.06–0.10, plus pan/tilt and handheld micro options |
| 10 | Pan/tilt | 14% | 8–21% | ok | L1 | Add `pan_left/right`, `tilt_up/down` moves (currently only dolly/crane) |
| 11 | Wide + establishing | 2 of 7 (29%) | **46%** | too few wides | L1 / story | Open on a world establishing shot held ~5 s; a wide at every act change |
| 12 | Character-free shots | 0% | 29% | none | L1 / L3 | New `subject: "world"` shots (sky, set, prop, sign inserts) |
| 13 | Crowds / extras | 0 | dozens in wides | missing | L2 | Extras system: instanced R6 bystanders with idle loops, varied outfits and hair, background-only |
| 14 | Rule signs | none | open and close sign inserts | missing | L4 | `sign` prop with story text (opening rule sign, closing ritual sign) |
| 15 | Haze | light fog all shots | 30% of shots, varied | ok but uniform | story / viewer | Per-act fog density; a heavier haze option |
| 16 | Gaze at camera | ~0% by design | 18% | ok | — | Keep; allow `gaze: camera` for direct-address beats |
| 17 | Lighting variety | 1 set, dusk | day/dusk/night/interior mix | single look | L3 | More kits (interior warm, day street, night); per-act time of day |
| 18 | Flash-frame transitions | none | world shifts | missing | L1 / viewer | `transition: flash_white/black` (2–6 frames) on twist cuts |
| 19 | Flashback grade | none | sepia / desaturated | missing | viewer | Per-shot `grade` preset (sepia, desat, red void) |
| 20 | Music drops | hard silence 3 s | partial ducks only | design mismatch | audio | `bgm_drops` = a 10–14 dB duck, not mute |
| 21 | Onsets / min | 61 | 26–34 | busier | audio | Rain-bed droplet ticks are too sharp: soften them |
| 22 | Loudness | −14.2 LUFS / −1.9 dBTP | SensBloxx −10.3 / +0.8 | intentional | — | **Keep −14 / ≤ −1** (owner rule; YouTube normalises) |
| 23 | Caption position | y 0.68 | y 0.69 | ok | — | — |

## What is already at or above benchmark
- **Cut rate:** 18.5/min, matching SensBloxx at 17.8.
- **Camera:** push-dominant camera.
- **Captions:** size and position.
- **Eyelines:** characters look at each other, not the lens.
- **World detail:** wet-street reflections, practicals and rain.
- **Engine checks:** clean grips and no occlusion (Stage 1).

## Priority (impact × effort)
1. **Story and format:** #1–4 (runtime, shots, WPM, sentences). This is the biggest gap and needs no engine change.
   Write the next episode with T1/T2.
2. **Captions always on:** #5. A one-line fix in the captions step.
3. **Grade and contrast:** #6–8. Retune `viewer.js` GRADE and the `layer_set_lighting` key/fill.
4. **Camera grammar:** #9–12, #18. New moves, `world` shots, flash transitions, establishing-first.
5. **World population:** #13–14. Extras and sign props (largest engine work).
6. **Variety:** #17, #19. More set kits and grade presets.
7. **Sound:** #20–21. Swap the silence drop for a duck; soften the rain ticks.
