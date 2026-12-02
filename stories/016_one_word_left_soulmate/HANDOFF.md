# Episode 016 — One Word Left

STATUS: UPLOADED

- YouTube video ID `LR_AE9X7zDQ`
- Scheduled publish time `2026-12-02 19:00 IST` (`2026-12-02T13:30:00Z`)
- YouTube confirmed processing succeeded and the video is private until publication.
- Audience is Not Made for Kids. YouTube returned `madeForKids: false` and `selfDeclaredMadeForKids: false`.
- After processing, YouTube accepted `output/thumbnail.jpg` through the thumbnail API and returned a Shorts thumbnail variant.

The uploaded export was 23.583333 seconds and 9,261,120 bytes. Verified 1080×1920 at 24 fps, 566 decoded H.264 frames, matching AAC duration, and burned-in captions. The scene gate passed with zero issues across all 559 source frames. The approved scene was rendered without scene edits and conformed to the new dialogue cuts.

## Audio

- Lily uses CUDA Kokoro `af_heart` at 0.82× with −2.5 dB gain. Boy's isolated “Stay.” uses `atempo=0.84` and −2 dB gain. Both use the 35 ms soft echo and −3 dB shelf at 5 kHz. The remaining Fish Audio dialogue runs at natural speed.
- The rebuilt voice runs 23.60 seconds and measures −16.04 LUFS integrated and −1.26 dBTP. The aligned line starts are 14.76 seconds for Lily and 16.06 seconds for Boy.
- The script inserts 0.40 seconds before “Stay.” and holds 0.70 seconds at the end of the dialogue track.
- Whisper realignment regenerated the transcript, timestamped words, nine cuts, 560-margin two-word captions, and mouth data. The effects mix is `audio/review_mix.wav` and stays outside the audit ZIP.

## Scene

- Cycles OptiX on the RTX 4060, with AgX contrast, a procedural golden cloud sky, textured pavement and asphalt, painted lane dashes, brick storefronts, striped awnings, flowers, trees, lanterns, and a glass bus shelter.
- The KayKit patio tables, chairs and plants and the parked Kenney delivery van are linked CC0 dressing. The world and cast passed the packed-asset assertion, with the shared helper's existing rig exception.
- Eight generated 585×559 outfit textures cover the adult and flashback rigs. Lily's hair sits farther forward and higher, with a rounded clearance adjustment below the crown. Evaluated mesh checks reported zero torso intersections for both hair layers on all 141 target frames. The actors turn inward in the wide shots, sit in the flashback, and Lily walks away down the sidewalk. Her wheeled case is framed beside her at the bus stop.
- The opening navy pill is a scene element and appears in the clean thumbnail. Wide hero counters scale by 1.40×. The text uses 4.25-strength emission, and the infinity reveal has rising gold particles through the closing sequence.
- Reviewed the 27 start, middle and end OptiX stills, the thumbnail, and adjacent frames around the counter changes. A static plaza patch changed by 0.013 RGB levels before the reveal and at most 0.293 across the illuminated transition, measured on a 255-level scale.

## Rebuild and review

Run `00_audio.py` with normal Python. Run `01_world.py`, `02_cast.py`, and `03_animate.py` inside Blender in order with `--python-exit-code 1`. Then run `04_render.py gate`, `04_render.py qa`, `05_thumbnail.py`, `06_mix.py`, and `07_package.py` with normal Python.

Pass 1 regression baseline was V6 30/30 and V7 13/13. Pass 2 edits are episode-local. The approved final uses `04_render.py final` and the current scene gate receipt.
