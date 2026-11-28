"""V7.2 smoke scene (run inside Blender): a dressed KayKit living room, a Starter rig wearing catalog hair with
the inner scalp fill + a 585x559 outfit, an original 3-layer face lip-syncing to audio/mouth.json, one close-up
and one wide with a hard cut. Saved to <out.blend>; the QA gate must report 0 issues.
    blender -b --factory-startup --python-exit-code 1 --python smoke_v72.py -- <out.blend> <mouth.json> <outfit_dir>
"""
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from engine import camera_helpers as cam, lighting_helpers as lit, qa_gate, rig_helpers as rig, world_helpers as world  # noqa: E402

out, mouth_json, outfit_dir = sys.argv[sys.argv.index("--") + 1:][:3]
bpy.ops.wm.read_factory_settings(use_empty=True)
lit.setup_scene(duration_sec=2.0, samples=16, name="smoke_v72")
lit.mood("golden_hour")
world.floor(size=40, color=(0.42, 0.30, 0.20))
# back wall + side wall so the room reads as a room
for name, loc, scl in (("WallBack", (0, -7, 5), (12, 0.2, 5)), ("WallSide", (-12, 0, 5), (0.2, 7, 5))):
    bpy.ops.mesh.primitive_cube_add(location=loc)
    w = bpy.context.active_object
    w.name, w.scale = name, scl
    m = bpy.data.materials.new(name); m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.55, 0.62, 0.7, 1)
    w.data.materials.append(m)
for key, loc, rot in (("kk-couch_pillows", (-4.5, -5.0, 0), 0), ("kk-rug_rectangle_stripes_A", (-1, -1, 0), 0),
                      ("kk-table_low", (-4.5, -1.5, 0), 0), ("kk-lamp_standing", (-9.5, -5.5, 0), 0),
                      ("kk-shelf_B_large_decorated", (5.5, -6.2, 0), 0), ("kk-pictureframe_large_A", (-1, -6.75, 4.2), 0),
                      ("kk-armchair", (4.5, -1.5, 0), -60), ("kk-book_set", (-4.3, -1.5, 1.4), 20)):
    world.load_kit_asset(key, loc=loc, rot_z=rot)

kid = rig.spawn_rig("Ari", "Blocky", location=(0.5, 1.5, 0), facing_deg=0)
rig.apply_outfit_template(kid, os.path.join(outfit_dir, "shirt.png"), os.path.join(outfit_dir, "pants.png"))
rig.attach_hair(kid, "short_wavy_brown", inner_fill=True)
rig.layered_face(kid, "happy")
rig.apply_lipsync(kid, mouth_json)
rig.auto_blink(kid, 0, 48, every=30)
rig.animate_idle_talk(kid, 0, 48, speaking=True, head_turn_deg=6.0)
lit.attach_character_fill_light(kid)

close = cam.make_camera("CAM_S1_closeup")
cam.frame_shot(close, kid, "closeup")
wide = cam.make_camera("CAM_S2_wide")
wide.data.lens = 24
wide.location = (2.0, 12.0, 5.5)
cam.look_at(wide, Vector((-1.5, -2.0, 2.4)))
cam.cut_to(close, 0)
cam.cut_to(wide, 24)
cam.assert_no_key_on_cuts()

issues = qa_gate.check(step=2)
print("SMOKE72_GATE", len(issues), qa_gate.summarize(issues)[:5])
world.assert_nothing_packed()
bpy.ops.wm.save_as_mainfile(filepath=out)
print("SMOKE72_OK", out)
