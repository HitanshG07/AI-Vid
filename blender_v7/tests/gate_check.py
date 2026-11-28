"""qa_gate check (run inside Blender): blender -b --factory-startup --python-exit-code 1 --python gate_check.py
Clean frame passes; arm swung into own torso fails; two rigs overlapping fail; floating fails; a face hidden behind
another character fails occlusion; allow() clears exactly the allowed issue. Prints GATE_OK."""
import os
import sys

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from engine import camera_helpers as cam, lighting_helpers as lit, qa_gate, rig_helpers as rig  # noqa: E402

bpy.ops.wm.read_factory_settings(use_empty=True)
lit.setup_scene(duration_sec=2.0, samples=4, name="gate")
a = rig.spawn_rig("Sam", "Blocky", location=(-3, 0, 0))
b = rig.spawn_rig("Toby", "Blocky", location=(3, 0, 0))
for arm in (a, b):
    rig.pose(arm, 0, preset="idle", xy=(arm.location.x, 0))
# f10: Sam's right arm swung across his own torso
rig.pose(a, 10, bones={"Upperarm.R": (0, 0, 75)}, interpolation="CONSTANT")
rig.pose(a, 11, preset="idle", interpolation="CONSTANT")
# f20: Toby walks into Sam (overlap); f30 back apart
rig.pose(b, 19, preset="idle", xy=(3, 0), interpolation="CONSTANT")
rig.pose(b, 20, preset="idle", xy=(-2.2, 0.3), interpolation="CONSTANT")
rig.pose(b, 21, preset="idle", xy=(3, 0), interpolation="CONSTANT")
# f40: Toby floating
b.location.z = 0.0
b.keyframe_insert("location", index=2, frame=39)
b.location.z = 1.0
b.keyframe_insert("location", index=2, frame=40)
b.location.z = 0.0
b.keyframe_insert("location", index=2, frame=41)
for fc in b.animation_data.action.fcurves:
    for k in fc.keyframe_points:
        k.interpolation = "CONSTANT"
# camera in front of Sam; f30 Toby steps between the camera and Sam's face
c = cam.make_camera("CAM_A")
c.location = (-3, 12, 4.4)
cam.look_at(c, rig.head_world(a))
cam.cut_to(c, 0)
rig.pose(b, 29, preset="idle", xy=(3, 0), interpolation="CONSTANT")
rig.pose(b, 30, preset="idle", xy=(-3, 5), interpolation="CONSTANT")
rig.pose(b, 31, preset="idle", xy=(3, 0), interpolation="CONSTANT")

clean = qa_gate.check(frames=[0])
rig.pose(a, 60, preset="scared", interpolation="CONSTANT")
rig.pose(b, 60, preset="scared", interpolation="CONSTANT")
scared = qa_gate.check(frames=[60], occlusion=False)
assert scared == [], scared
assert clean == [], clean
got = {fr: [m for f, m in qa_gate.check(frames=[10, 20, 30, 40]) if f == fr] for fr in (10, 20, 30, 40)}
assert any("Sam_rig: Right Arm in Torso" == m for m in got[10]), got[10]
assert any(m.startswith("Sam_rig:") and "in Toby_rig:" in m for m in got[20]), got[20]
assert any("Sam_rig face blocked by Toby_rig" in m for m in got[30]), got[30]
assert any("Toby_rig: floating" in m for m in got[40]), got[40]
qa_gate.allow("Sam_rig: Right Arm in Torso", frames=(10, 10))
after = [m for f, m in qa_gate.check(frames=[10])]
assert "Sam_rig: Right Arm in Torso" not in after, after
print("GATE_OK", {k: len(v) for k, v in got.items()}, got[20][:2], got[30][:1])
