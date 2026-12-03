# V7.3 production + story rules (two formats)

Pick ONE mode per episode and write it in `story.yaml` as `format: short_dense` or `format: epic_story`.
`v72_story_rules.md` still applies (visible rule, numbers, comment call). Where the two disagree, this file wins.

## Mode A: `short_dense` (35-45 s)
- **Benchmarks:** *Invisibility Potion* (16.9M views, 36 s), *Field Trip* (585K views, 35 s).
- **Cuts:** 22-32 cuts. The average shot lasts 1.2-1.8 s, and no shot is longer than 2.2 s.
- **Frame 0.0 s:** physical action is already happening (fall, crawl, panic run, a prop flip), never a standing intro.
- **Locations:** 2-3 distinct locations or sub-zones, e.g. hallway, then lockers, then classroom.
- **Gags:** a visual gag every 3-5 s.
- **Ending:** a punchy twist, then an emotional or comedic payoff in the last 3 s.

## Mode B: `epic_story` (90-150 s)
- **Benchmarks:** *I Can't Stop Running* (10.2M views, 2:42), *First Eye Contact = Marriage* (8.1M views, 1:45), *The Locked Library* (578K views, 2:28).
- **Cuts:** 65-110+ cuts. The average shot lasts 1.3-2.0 s.
- **World:** 4+ locations, with at least one funny side character.
- **Running gag:** one recurring visual gag that shows up 3 times and pays off at the end.
- **Comment prompts:** 1-2 mid-story comment prompts, e.g. "Comment 'A' if you'd open it".
- **Structure:** three acts, each with its own twist, escalating each time.

## Acting and camera (both modes)
- **No statues:** every character is in an acting preset or `animate_idle_talk` on every frame. Listeners breathe and shift their weight. Use `look_at_actor` so characters look at whoever is speaking.
- **Presets:** use the 1-line presets in `engine/rig_helpers.py`:
  - `animate_cross_arms`, `animate_crouch_pickup`, `animate_fall_flat`, `animate_crawl`
  - `animate_sit_floor`, `animate_lie_down`, `animate_lean_shoulder`, `animate_head_on_desk`
  - `animate_peek_window`, `animate_grab_sleeve`, `animate_drink_prop`, `animate_inspect_prop_flip`
  - `animate_panic_run`
- **Props:** use continuous parenting (`attach_prop`). Props never hide or teleport.
- **Lip-sync:** one `apply_dialogue_lipsync(cast, mouth.json, speaker_ranges, mood=...)` call for the whole episode. Every speaker talks on every one of their lines. A sad or crying speaker uses `mood="sad"`, so the mouth never smiles mid-line.
- **Emotion decals:** use the 2D decals via `decal_schedule`: `tears_blue`, `blush_heavy`, `sweat_drop`, `angry_vein`, `stitched_grin`. Never use a 3D tear or blush mesh.
- **Living camera:** every shot moves. Use `add_dolly` (push or pull of 0.3-0.5 studs) or `add_track`.
  - Use `add_impact_bump` (6 frames) on falls, slams and twists.
  - Continuous shake on close-ups is banned: `shake_mad <= 1.5`.
  - For dialogue, prefer `frame_ots` (over-the-shoulder) to isolated mugshots.
  - Use `frame_prop_insert` for hero props.
  - Close-ups keep `dist_scale >= 1.18` with f/2.8 depth of field (the engine enforces both).
- **Sets:** use `setup_scene()`, which defaults to Cycles OptiX + AgX - Punchy.
  - Any indoor scene with a camera looking up gets `add_ceiling_and_floor_safe(...)`, which also adds the ceiling light panels.
  - Dress every zone with `add_string_lights`, `add_wall_posters`, `add_bookshelf_row`, `add_locker_bank` and `add_bus_interior`.
  - Public places get `spawn_background_crowd`: every extra wears a different outfit, never the `+` tee.
  - Long front hair always gets `hair_chest_clear()`.

## Audio and pacing (both modes)
- **Voice:** Fish Audio `roblox rant` (`--voice fish_manual`) at **1.00x natural speed**. Never slow-stretch it (no `atempo < 0.92`); a natural read beats hitting a duration target.
- **Loudness:** normalize to -16 LUFS.
- **Silence:** leave 0.35-0.45 s of silence before each major twist or key line.
- **SFX:** 1-2 per shot (whoosh, boom, thud, tick, chime, gasp).
- **No synthetic noise:** zero white-noise crackles made with `rng.normal`, and no `hiss_crack`.
- **Grade:** if a scene did not render with AgX - Punchy (for example on Eevee), run `render_helpers.vibrant_grade(mp4)` (`eq=contrast=1.08:saturation=1.12`) once on the final.
