# Audio, Voiceover, BGM Dropout & 1-Word Caption Spec

## 1. Storyteller Voiceover ($0/mo Local Commercial-Safe Stack)
- **Target Cadence:** Warm, crisp, youthful male storyteller at **`175-195 WPM`** (`~390-430 words` over `2:00-2:15`). Earnest adventure tone (NOT flat monotone, NOT screaming meme-rant).
- **Local Engines (Zero API Cost):**
  - **Primary Narrator (`venvs/audio_cpu`, Kokoro-82M):** `am_michael` or `am_fenrir` at `speed = 1.08-1.14`, rendered in continuous story beats (3-5 sentences per chunk so prosody flows naturally, never isolated 3-word fragments!).
  - **Secondary / Female Cast:** `af_bella` or `af_heart` (native English Kokoro voices; never use Mandarin-native Qwen speakers for English).
  - **Optional Expressive Hero/Rant Accent (`venvs/qwen3_tts`):** `Qwen3-TTS-12Hz-1.7B-VoiceDesign` / `Base` for dramatic vocalized SFX (`BWAAAAAAAH!`, `BOOM!`) or high-emotion dialogue lines, keeping prompt descriptions non-contradictory.
- **Pacing & Silence Hygiene:**
  - Strip leading silence (`silenceremove`) so Beat 1 starts at **`0.00-0.08s`**.
  - Trim routine inter-sentence gaps to `0.12-0.20s`, reserving deliberate **`0.28-0.45s` breath pauses** strictly before major reveals (`"I opened my mouth to scream... and I breathed."`).
  - Pre-normalize the isolated dialog track (`voice_stem.wav`) to **`-15.0 LUFS`**, stereo (dual-mono centered), before mixing BGM or SFX.

## 2. Background Music (BGM) & Low-Point Dropout
- **Style:** One cohesive cinematic minimal-piano + warm synth/orchestral bed (bittersweet wonder -> rising urgency -> triumphant resolution). Use real royalty-free/CC0 stereo music tracks in `assets/bgm/` (strictly ban procedural NumPy square-wave or chiptune synth loops!).
- **Loudness & Ducking:**
  - Under narration (Act 1 wonder): **`-22 to -24 LUFS`** (`~7-9 dB` below VO).
  - Act 2 escalation (twist/run): lift gently to **`-20 LUFS`** with sidechain ducking on speech peaks.
  - **Low-Point Dropout (Signature Hook):** At Beat 8 (`~65-75%` runtime, e.g. hero's first attempt fails), automate a crisp **`2.0-3.0s` BGM fade-out / silence trough** (`-45 dB` or mute) so the silence stings, then slam the music back in at **`-17 to -18 LUFS`** when Beat 9's spectacle erupts!

## 3. Organic Stereo Foley & SFX Layering
- Layer real CC0/licensed foley WAVs from `assets/sfx/` timed directly to visual actions and narrator onomatopoeia:
  - **Ambient beds (`-28 to -24 LUFS`):** Ocean surf, wind, distant birds, underwater muffled rumble, crackling embers, town bustle.
  - **Action foley (`-18 to -14 LUFS`):** Hammer hits, splashes, footsteps on wet sand/wood, shell chimes, bell clangs, ladder climbs.
  - **Hero impact hits (`-12 to -10 LUFS`, matched to vocalized SFX):** Conch horn blast (`BWAAAH`), tidal crash (`BOOM`), lava steam (`TSSSSSS`), mud splat (`SPLAT`), fireball whoosh (`WHOOSH`).
- **Master Export:** Stereo `48 kHz` AAC `192 kbps`, integrated **`-14.0 LUFS` (+/- 0.5)**, true peak **`-1.0 dBTP`**, `LRA 5.0-7.5` (linear loudnorm pass only; never let dynamic AGC pump quiet gaps louder than speech!). Run Whisper WER (`<= 0.03`) and silence QA strictly on isolated `voice_stem.wav`.

## 4. 1-Word Shorts Captions (ASS Subtitle Spec)
Matches SensBloxx's clean readability and upgrades retention with crisp emphasis accents:

- **Chunking:** **1 word per card** (`2` words only for ultra-short pairings like `"in this"`, `"of it"`). Never exceed 1 line.
- **Casing:** Clean lowercase default (preserving proper nouns and `"I"`), switching to **ALL CAPS** strictly on vocalized SFX (`BOOM`, `BWAAAAAAAH`, `SPLAT`, `TSSSSSSS`) and peak twist words.
- **Typography:** `Montserrat ExtraBold` or `Inter ExtraBold` (`78-88 pt` on `1080x1920`), `PrimaryColour = &H00FFFFFF` (pure white), `OutlineColour = &H00000000` (solid black), `Outline = 7`, `Shadow = 3`, `BackColour = &H66000000`.
- **Placement (Shorts UI Safe Zone):** `Alignment = 2` (bottom-center), fixed **`MarginV = 560`** (`~70%` down from top — clears YouTube Shorts bottom title/buttons and right-side like/comment icons, never covers character faces, never bounces vertically!).
- **StudVerse Upgrade (Micro-Pop & Accent):**
  - Subtle `80ms` pop-in on every word (`\fscx108\fscy108\t(0,80,\fscx100\fscy100)`).
  - Highlight power/twist words in crisp gold (`&H002AD4FF`) and danger/impact SFX words in punchy red (`&H003B3BFF`), capped at `<= 15%` of words so highlights stay impactful.
