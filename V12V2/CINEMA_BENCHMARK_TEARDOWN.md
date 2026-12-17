# Cinema Benchmark Teardown: measured (V12V2)

**Sources.** 42 Shorts from 9 channels were downloaded for private analysis only and measured on 2026-12-17:
- SensBloxx: 12 videos.
- Gneef, GreenBroRants, Xenost, Ashyyy, VoidCast, Unlucky Guy, Dylan Stories, W4llyRants: 30 videos.

The raw videos are git-ignored and never redistributed. Every number below traces to a file in `research/`:

| Source | Contents |
|---|---|
| `research/measure/<id>/metrics.json` | Automatic: cuts, optical-flow camera motion, Lab colour, captions, EBU R128, whisper speech |
| `research/STYLE_STATS.md` | Medians and p10–p90 per group, plus Spearman ρ vs views |
| `research/shots/<id>.json` | 3,565 shots hand-coded from frames: scale, angle, gaze, planes, lighting, vfx, purpose |
| `research/stories/<id>.json` | Beat breakdowns. See `research/STORY_PATTERNS.md` |
| `research/PACKAGING.md` | Titles, thumbnails, descriptions, duration and posting time vs views |

**Two styles exist.**
- **SensBloxx** is "world-first cinema": slow cuts, wide atmospheric worlds, a warm ending.
- **Gneef, GreenBroRants, Xenost, VoidCast and Ashyyy** are "face ping-pong": cuts every 1.2 s, medium shots looking at
  camera, emotion carried by decal swaps.

Our brief targets SensBloxx-level cinema, so **the SensBloxx column is the target**. The others are listed for range.

Format below: median [p10–p90].

## 1. Lighting & colour

| Metric | SensBloxx | Others | Notes |
|---|---|---|---|
| L* mean (0–100) | 38 [33–53] | 48 [37–60] | SensBloxx is darker and moodier |
| L* contrast p95–p5 | 60 [55–64] | 67 [61–81] | Strong contrast in both |
| Chroma | 15.5 [13–21] | 29 [21–36] | SensBloxx is restrained/desaturated; the others are candy-coloured |
| Warm pixels (b*>12) | 21% | 44% | |
| Cool pixels (b*<−6) | 30% | 23% | SensBloxx leans cool, with warm accents |
| Vignette (corner/centre L) | 1.04 | 1.08 | **No visible vignette.** Their corners are often bright sky |
| Practicals visible (coded) | 17% of shots (set A) | 0–2% flat tier, 54–69% cinematic tier | |
| Haze/fog (coded) | **30%** | 2–9% flat tier, 38–78% cinematic tier | |
| Lighting mix (set A) | day 26 / warm interior 24 / night 17 / dusk 14 / flat 12 / cool interior 7 % | | Many lighting situations per video |
| Colour shift for flashbacks / other realms | Sepia, grey or red void, desaturated memory | same | A grade change marks a world change |

## 2. World building (3 planes)

| Metric | SensBloxx | Others |
|---|---|---|
| Wide + establishing shots | **46%** | 25–28% |
| Shots with no character (world/prop holds) | **29%** | 14–23% |
| Depth planes (avg) | 2.7 | 2.5 |
| Foreground framing element | 27% (coral, rails, ribs) | 16% (bars, grass, shoulders) |
| Crowds of extras in wides | frequent (dozens) | occasional |
| In-world sign text stating the rule | Opening sign plus closing sign insert (e.g. "back on shore before sunset") | timestamp pills, floating tags (Ashyyy 54% of shots) |
| Opening shot | World or aerial establishing shot (6 of 12) | Character medium (19 of 21 have a person in shot 1) |

## 3. Acting & gaze

| Metric | SensBloxx | Others |
|---|---|---|
| Gaze at camera | **18%** | 34–84% (VoidCast 84%) |
| Face change within a shot | 7% | 28% (Gneef ping-pong) |
| Reaction shot within 2 shots of a reveal | 35% | 23% |
| Two-shots | 13% | 19% |
| Performance device | Body staging in wide worlds; faces change between shots | Decal swaps every ~1 s; cartoon VFX (poofs, drool, hit-boxes) instead of acting |

## 4. Camera grammar

| Metric | SensBloxx | Others |
|---|---|---|
| Cuts per minute | **17.8 [14–21]** | 46 [37–58] |
| Shot length median | **2.8 s [2.4–3.9]**, p90 5.7 s | 1.2 s, p90 2.0 s |
| First cut | 5.5 s (opening world shot is held) | 1.35 s |
| Push/pull (optical flow) | **69%** | 66% |
| Pan/tilt | 16% | 5% |
| Static | **7%** | 19% |
| Handheld | 5% | 3% |
| Scale mix (set A, all channels) | medium 32, wide 27, med-close 14, insert 10, full 8.5, establishing 5, close 3 % | |
| Angles | eye 67, high 20, low 12 % (SensBloxx low 12%; GreenBro 22%; Dylan 55%) | |
| Transitions | 99% hard cuts; flash frames under 0.4 s mark world shifts | |
| Climax grammar | Establishing threat → full shot of hero → impact insert | |

Shot length correlates positively with views (ρ=+0.16 to +0.21), and percent static correlates negatively (ρ=−0.35).
Push and pan/tilt moves both correlate positively (ρ=+0.34, +0.40).

## 5. Post / atmosphere / captions

| Metric | All channels | Notes |
|---|---|---|
| Captions present | **99.4–99.8% of frames** | Captions never leave the screen, even between sentences |
| Caption position | y = 0.69 of frame height (SensBloxx, every video); others 0.64–0.78; Xenost top at 0.15 | One word at a time, white, black outline |
| Caption text height | 2.8% of frame height | |
| Bloom/glow | Glow in 11.6% of shots; particles 4%; rain 2.3%; flash 1.6% | |

## 6. Sound

| Metric | SensBloxx | Others |
|---|---|---|
| Integrated loudness | **−10.3 LUFS** | −14.2 [−17 to −12.8] |
| True peak | **+0.8 dBTP** (clipping) | −0.55 |
| LRA | 2 LU | 2.3 LU |
| Narration WPM | **205 [194–224]** | 264 [236–294] |
| Full-mix silences ≥0.35 s | none measured | none measured: music ducks but never stops |
| Onsets (hits) / min | 32 | 42 |

**Decisions on sound.**
- We keep **−14 LUFS / ≤ −1 dBTP**. This is the owner rule, and YouTube normalises to about −14 anyway, so their louder
  master gives no advantage after normalisation. The −10.3 is recorded as a fact, not adopted.
- **No hard 3-second silences.** None of the 42 videos has one; drops are partial ducks. The V12V2 `bgm_drops` should
  become a 10–14 dB duck, not mute.

## 7. Pacing / format

| Metric | SensBloxx | Others |
|---|---|---|
| Duration | **124 s [106–136]** | 148 s (Xenost comedy 56 s) |
| Shots per video | 36 | 112 |
| Views by duration | 60–129 s best (1.26× channel median); ≥160 s worst (0.75×) | |

## Parameter map → V12V2

Each target maps to an engine owner. Where the current value is off target, the gap is in `research/GAP_REPORT.md`.

| Pillar | Target | Owner |
|---|---|---|
| Colour | L* 33–45 dusk/night, chroma 13–20, cool 25–35% with warm accents, no heavy vignette | `viewer.js` GRADE + VIGNETTE, `layer_set_lighting` |
| Haze | Fog/haze in ~30% of shots; per-set density | `story.set.fog`, `viewer.js` FogExp2 |
| World | 40–50% wide/establishing, 25–30% character-free holds, crowds, rule signs | `layer_set_lighting` kits, new extras system (L2), sign props (L4) |
| Gaze | ≤20% at camera; eyelines at partner/world | `layer_rig_anim` gaze defaults |
| Camera | 2.4–3.9 s shots (p90 ≤ 8 s), ≥90% moving (push 65–70%, pan/tilt ~15%, handheld ~5%) | `layer_timing_camera`, `camera_presets` |
| Captions | Always on screen, y=0.69, 2.8% height | `audio_master_v12.captions` |
| Sound | 200–215 WPM, partial music ducks, −14 LUFS | `audio_master_v12` (voice speed, ducking) |
| Story | 106–136 s, T1/T2 beat templates | `STORY_PATTERNS.md`, story authoring |
