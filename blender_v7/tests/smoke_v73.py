"""V7.3 dynamic smoke scene (run inside Blender): a dressed school hallway (lockers, posters, string lights, oversized
ceiling + floor), two dressed actors with catalog hair + layered faces, a background crowd, 3 living-camera cuts of
1.0 s each (track / over-the-shoulder dolly / reverse-OTS dolly-out + impact bump), physical acting (crouch_pickup,
cross_arms, look_at_actor, inspect flip) and two-speaker emotion-locked lip-sync. Cycles OptiX + AgX - Punchy.
The QA gate must report 0 issues.
    blender -b --factory-startup --python-exit-code 1 --python smoke_v73.py -- <out.blend> <mouth.json> <work_dir>
"""
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from engine import camera_helpers as cam, lighting_helpers as lit, qa_gate, rig_helpers as rig, world_helpers as world  # noqa: E402

out, mouth_json, work = sys.argv[sys.argv.index("--") + 1:][:3]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = lit.setup_scene(duration_sec=3.0, samples=16, name="smoke_v73")
lit.mood("day_bright")
print("SMOKE73_ENGINE", sc.render.engine, sc.view_settings.look)

# --- set: hallway zone (lockers + posters) with a string-lit back wall
wall = world._mat("HallWall", (0.62, 0.80, 0.95), rough=0.8)
world._box("WallBack", (0, -6, 5.5), (40, 0.4, 11), wall)
world._box("WallLeft", (-12, 4, 5.5), (0.4, 24, 11), wall)
world._box("WallRight", (12, 4, 5.5), (0.4, 24, 11), wall)
world.add_locker_bank((-10.5, -5.3, 0), count=7, color=(0.95, 0.45, 0.20))
world.add_locker_bank((3.0, -5.3, 0), count=7, color=(0.20, 0.55, 0.95), name="Lockers2")
world.add_wall_posters((-0.5, -5.8, 4.5), 5.0, count=2, z=6.3, seed=3)
world.add_wall_posters((-11.8, 2, 4.5), 8.0, count=3, normal_deg=-90, z=5.0, seed=5, name="PostersL")
world.add_string_lights((-11, -5.5, 9.6), (11, -5.5, 9.6), count=18, sag=0.5)

# --- cast
ari = rig.spawn_rig("Ari", "Blocky", location=(-1.6, 0.6, 0), facing_deg=-60)
bo = rig.spawn_rig("Bo", "Blocky", location=(2.0, 1.2, 0), facing_deg=70)
for a, style, col, hair in ((ari, "jacket_open", (0.85, 0.20, 0.30), "short_wavy_brown"),
                            (bo, "polo", (0.20, 0.70, 0.55), "ponytail_black")):
    sh, pa = rig.make_outfit_textures(style, os.path.join(work, a.name), primary=col, accent=(0.98, 0.92, 0.70),
                                      pants_color=(0.16, 0.20, 0.32))
    rig.apply_outfit_template(a, sh, pa)
    rig.attach_hair(a, hair, inner_fill=True)
    rig.layered_face(a, "neutral")
    lit.attach_character_fill_light(a)
    lit.attach_rim_light(a)
rig.expression_schedule(bo, [(0, "angry"), (48, "neutral")])
rig.auto_blink(bo, 0, 47, every=40, open_eyes="angry")       # blinks re-open into the CURRENT expression's eyes
rig.auto_blink(ari, 0, 49, every=40)
rig.decal_schedule(ari, [(0, None), (52, "sweat_drop")])
rig.expression_schedule(ari, [(0, "neutral"), (50, "scared")])

# hero prop: a note on the floor, picked up by Ari and flipped in shot 3
note = world._box("Note", (-1.6 + 0.45, 0.6 + 1.25, 0.03), (0.5, 0.35, 0.04), world._mat("Note", (1.0, 0.95, 0.55), rough=0.4))
mark = world._box("NoteMark", (0, 0, 0.025), (0.3, 0.06, 0.01), world._mat("NoteInk", (0.85, 0.1, 0.1)), parent=note)
mark.location = (0, 0, 0.025)

# --- acting: shot 1 crouch pickup, shot 2 Bo crosses arms + glare, shot 3 Ari turns to Bo and flips the note
rig.animate_crouch_pickup(ari, 0, 26, prop=note)
rig.animate_idle_talk(ari, 27, 71, speaking=False, preserve_arms=True)
rig.look_at_actor(bo, ari, 0, ease_frames=1)
rig.animate_cross_arms(bo, 20, 70)
rig.animate_idle_talk(bo, 20, 70, speaking=True, preserve_arms=True)
rig.look_at_actor(ari, bo, 46, ease_frames=6)

# --- background crowd (varied outfits, no '+' tees), far enough back to never block a face
crowd = world.spawn_background_crowd([(-7.5, -3.4, 25), (-3.0, -4.2, -5), (5.0, -3.8, -30), (8.6, -1.6, -60)],
                                     hair_pool=("messy_brown", "girl_long", "beanie_black", "curly_hair_a"),
                                     out_dir=os.path.join(work, "crowd"), start=0, end=71, look_at=ari, seed=11)
for a in crowd:
    rig.layered_face(a, "neutral")

# --- living cameras (1.0 s shots)
c1, c2, c3 = cam.make_camera("CAM_S1_track"), cam.make_camera("CAM_S2_ots"), cam.make_camera("CAM_S3_reverse")
c1.data.lens = 24
c1.location = (-3.0, 13.5, 5.0)
cam.look_at(c1, Vector((-0.4, -1.5, 2.4)))
cam.add_track(c1, 0, 24, delta_xy=(0.9, 0.0))
cam.frame_ots(c2, bo, ari, dist_scale=1.25)
cam.set_dof(c2, bo, 2.8)
cam.add_dolly(c2, 24, 48, delta_dist=0.45, mode="in")
bpy.context.scene.frame_set(60)
cam.frame_ots(c3, ari, bo, dist_scale=1.0)            # reverse OTS: Ari faces Bo, so a straight close-up shoots through Bo
cam.set_dof(c3, ari, 2.8)
cam.add_dolly(c3, 48, 72, delta_dist=0.35, mode="out")
cam.add_impact_bump(c3, 52, amplitude=0.08, duration_frames=6)
cam.cut_to(c1, 0)
cam.cut_to(c2, 24)
cam.cut_to(c3, 48)
cam.assert_no_key_on_cuts()
rig.animate_inspect_prop_flip(ari, note, 50, 70)

# --- dialogue: Bo talks shot 1-2 (angry), Ari answers in shot 3 (scared)
rig.apply_dialogue_lipsync({"Ari": ari, "Bo": bo}, mouth_json, [("Bo", 0.0, 1.95), ("Ari", 2.05, 3.0)],
                           mood={"Bo": "angry", "Ari": "scared"})

world.add_ceiling_and_floor_safe(center=(0, 2), size=(24, 16), height=11.0, cams=[c1, c2, c3])
world.assert_nothing_packed()
issues = qa_gate.check(step=1)
print("SMOKE73_GATE", len(issues), qa_gate.summarize(issues)[:8])
bpy.ops.wm.save_as_mainfile(filepath=out)
print("SMOKE73_OK", out)
