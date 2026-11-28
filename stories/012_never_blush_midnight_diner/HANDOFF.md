# Never Blush at the Midnight Diner

STATUS: UPLOADED

## Current cut

The ten Kokoro phrases are assembled from their natural lengths. The hook alone uses the demonic pitch, echo and bass chain on am_fenrir at 0.88x, followed by a 0.40 s gap. The rest of the narrator uses the scripted per-phrase speeds. Clara speaks the new last line on af_heart at 0.84x. The voice ends with a 0.75 s tail and measures 34.67 s at frame precision. Whisper measured 0% word error. The legacy V6 minimum is 35 s.

The first eight shots retain their staging and follow the new voice timeline. The Server holds behind the counter in Shot 09. Shot 10 starts his run, changes to the action angle, and closes the oversize lid over him. His soda cap identifies the enclosed platter while the Waiter slides it toward Clara and bows. Clara's stitched grin uses the existing DSP visemes as the camera pushes in, then holds on the sting. The dedicated thumbnail is carried forward byte-for-byte.

## QA and export

The full-scene gate passed with zero issues. The updated 36-still contact sheet was reviewed. Final export and review are complete. output/final_012.mp4 runs 34.666667 s at 1080x1920 and 24 fps (832 frames), with matching AAC duration. The encoded Shot 09 scan covered all 87 frames and found no blackout or grey flash. The original thumbnail SHA-256 matched after export. The encoded ending samples are in qa_stills/final_review.jpg.

## Rebuild

Run scripts 00_audio.py, 01_world.py, 02_cast.py and 03_animate.py in order. Stages 01 to 03 run inside Blender with the episode scripts directory on PYTHONPATH. Run 04_render.py gate, then qa. Inspect the contact sheet and finish with 04_render.py final after a zero-issue gate. No push or upload.



## Final polish

All practical point lights and character fill/rim lights have shadows disabled. The lighting-only warm flicker was removed while the sign changes and alarm lighting remain animated. The mix uses keys and bass without the random noise/crackle layer or opening hiss cue. The wider, lower cloche has a clear lift and slam and clears the stools on the slide. The reverse angle shows Clara turn toward it, then turn back before the original Shot 12 zoom.

The stitched mouth atlas now draws the full upper and lower lips and attaches stitches to those contours across six custom apertures. The existing DSP drives the new art. Every word in the final line has at least one open DSP frame, and the closed variant is keyed for the full 18-frame sting hold. The narration file and thumbnail are preserved by checksum.

The rebuilt scene passed the all-frame gate with zero issues. The polished MP4 is 34.666667 s (1080x1920, 24 fps, 832 frames), with a matching AAC duration. Adjacent raw frames had zero RGB change in the sampled static ceiling and wall regions in Shots 01 and 02. Encoded mean differences were 0.0027/255 and 0.0001/255 respectively, down from 1.6989/255 and 0.3624/255. The 5 kHz-plus RMS in the hook-to-setup pause dropped from -50.46 to -69.25 dBFS. The revised score contains no synthetic noise or crackle and the opening hiss cue is absent. The narration and thumbnail SHA-256 hashes match the prior cut. The gate reported 0 issues.



## YouTube release

Owner approval was received on 2026-11-29. YouTube processed the approved 34.666667 s MP4 successfully and confirmed it is private until the scheduled release.

- Video ID `Ca27Zq_RtME`
- Scheduled for **2026-11-29 at 19:00 IST** (13:30 UTC)
- [YouTube Short](https://youtube.com/shorts/Ca27Zq_RtME)
- Playlist confirmed as StudVerse Stories.
Project cleanup removed the local scene.blend and final_012.mp4. The rebuild sources, audio, QA files, and thumbnail remain in the episode directory.
