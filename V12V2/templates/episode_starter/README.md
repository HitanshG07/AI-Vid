# Episode starter (V12V2)

A minimal, valid 3-shot episode on the `bus_stop_street` kit. At about 22–25 s it falls in the 20–30 s band. It already passes Stage 0 once its audio exists.

## Use
1. Copy this folder to `stories/<ID>_<slug>/` (for example `stories/ep022_lost_kite/`).
2. Edit `story.json`:
   - Write the `narration` first. Shot `words` are indexes into `narration.split()`. They must be contiguous and cover every word exactly once.
   - Keep the narration and the lexicon consistent. If the words say *floor* or *down*, the shot subject needs `gaze: "down"`. *Smiled* needs a happy face. *Sad* or *wet* must not be happy-only.
   - Use only marks, poses, faces, presets and props that exist. The lists are in `V12V2/AGENT_MASTER_PLAYBOOK.md` §1. New blocking needs new marks in `engine/layers/layer_set_lighting.py` (L3).
   - Keys starting with `_` are notes and can be deleted.
3. Run the pipeline from the repo root:
   - Windows: `powershell -File V12V2/templates/episode_starter/build.ps1 stories/<ID>_<slug>`
   - Bash: `sh V12V2/templates/episode_starter/build.sh stories/<ID>_<slug>`

   Steps: audio (TTS → words → master → captions) → Stage 0 → Blender build → Gate-0.5 render → Stage 1 → audit sheet. The script stops at the first failing gate.
4. Open `qa/audit.jpg` and `build/gate05.mp4` and go through the **Gate-0.5 HARD STOP checklist** in `V12V2/SKILL.md`. Then wait for the owner's approval before running `--mode full`.

After you change the narration, re-run the audio step and re-check every shot's word indexes. Timings come from `audio/words.json`, never from guesses.
