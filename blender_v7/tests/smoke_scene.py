"""Build the V7 smoke scene and save it. Run inside Blender:
    blender -b --factory-startup --python-exit-code 1 --python smoke_scene.py -- <out.blend>
2 s @ 24 fps: floor, fallback R6 + Starter Blocky rig (outfit, face swap, poses), per-character
fill lights, 2 shot cameras with a hard cut at frame 24, no camera key on the cut frame.
"""
import os
import sys

import bpy

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from engine import camera_helpers as cam, lighting_helpers as lit, rig_helpers as rig, world_helpers as world  # noqa: E402

out = sys.argv[sys.argv.index("--") + 1]
bpy.ops.wm.read_factory_settings(use_empty=True)
lit.setup_scene(duration_sec=2.0, samples=16, name="smoke")
lit.mood("golden_hour")
world.floor()

a = rig.make_fallback_rig("Ava", location=(-2.2, 0, 0), facing_deg=20)
b = rig.spawn_rig("Ben", "Blocky", location=(2.2, 0, 0), facing_deg=-20)
rig.apply_outfit(b, shirt_color=(0.85, 0.2, 0.2), pants_color=(0.1, 0.12, 0.3))
rig.face_schedule(b, [(0, "Friendly Smile"), (30, "Absolutely Shocked")])
for r in (a, b):
    lit.attach_character_fill_light(r)
rig.pose(b, 0, preset="idle")
rig.pose(b, 30, preset="wave")
rig.pose(a, 0, preset="idle")
rig.pose(a, 40, preset="point")

c1 = cam.make_camera("CAM_S1_wide")
cam.frame_group(c1, [a, b])
c2 = cam.make_camera("CAM_S2_closeup")
cam.frame_shot(c2, b, "closeup")
cam.set_dof(c2, b, fstop=4.0)
# a slow push inside shot 2, keyed one frame after the cut, never on it
c2.keyframe_insert("location", frame=25)
c2.location -= (c2.location - rig.head_world(b)).normalized() * 0.6
c2.keyframe_insert("location", frame=47)

cam.cut_to(c1, 0)
cam.cut_to(c2, 24)
cam.assert_no_key_on_cuts()
for c, r, k in ((c1, b, "wide"), (c2, b, "closeup")):
    assert cam.facing_side_ok(c, r, k), f"{c.name} is behind {r.name}"

# negative check: a key on the cut frame must be caught
c1.keyframe_insert("location", frame=24)
try:
    cam.assert_no_key_on_cuts()
    raise SystemExit("guard failed to catch key on cut")
except AssertionError:
    c1.keyframe_delete("location", frame=24)

world.assert_nothing_packed()
bpy.ops.wm.save_as_mainfile(filepath=out)
print("SMOKE_OK", out, "planted", [round(rig.plant_on_ground(r), 4) for r in (a, b)], "cuts", cam.cut_frames())
