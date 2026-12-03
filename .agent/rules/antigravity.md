# Antigravity: V7.3 Pass-1 gates

These gates are for Antigravity. Shared rules are in `blender_v7/PROJECT_RULES.md`; story and format rules are in `blender_v7/prompts/v73_story_rules.md`. Episodes 012-017 showed Antigravity fixing problems well when told, but missing these 7 on Pass 1. Check each one with numbers before showing any render.

1. **Audio:** always use a multi-voice `00_audio.py`, normalized to **-16 LUFS** (measure it). Never fall back to single-voice `run_voice()`.
2. **Framing:**
   - Close-ups use `dist_scale >= 1.18`, the engine default. Never pass a smaller value.
   - Wides are framed thigh-up or waist-up.
   - On the contact sheet, no forehead is cropped and empty floor never fills more than 40% of the frame.
3. **Camera shake:** no continuous shake on close-ups; `camera_helpers.shake_mad(cam, f0, f1) <= 1.5`. Use `add_dolly` for movement, or a 6-frame `add_impact_bump` for a hit.
4. **Poses and props:**
   - No inverted-V A-pose: arms rest in `REST_ARMS`.
   - No character stands frozen for 2+ s; every frame is covered by an acting preset or `animate_idle_talk`.
   - Props never vanish or teleport; parent them continuously with `attach_prop`.
5. **Lighting:** no giant `size=10-14` washed-out bounce lights. Use the `setup_scene()` defaults (Cycles OptiX + AgX - Punchy). Indoors, use `add_ceiling_lights` panels (size 3).
6. **Outfits:** no recycled hoodie or `+` cross shirt templates across the cast or crowd. Every actor and extra gets a distinct style and colour (`spawn_background_crowd` enforces this).
7. **Tears:** no 3D face tear blobs (`Prop_Tear`). Use the 2D `faces_layered` decals (`decal_schedule(arm, [(f, "tears_blue")])`) plus `apply_dialogue_lipsync(..., mood="sad")`.
