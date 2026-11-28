"""Fitted-hair pipeline check. Run inside Blender with AIVID_HAIR_DIR set to an empty temp dir:
    blender -b --factory-startup --python-exit-code 1 --python hair_check.py
Writes a fake hair_fitted.obj (Studio-style, Y-up, studs): dummy slot 0 "spiky_blonde" = a 1.2-stud
reference head + a cap sitting on it the way AddAccessory would place it. Runs tools/import_fitted_hairs.py,
then checks: catalog written, cap lands on the Starter rig head exactly as on the reference head (no offsets),
linked not stored, Head-bone parent, turns with the head, tint, kid-scaled rig, box fallback. Prints HAIR_OK.
"""
import os
import sys

import bpy
from mathutils import Vector

V7 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, V7)
sys.path.insert(0, os.path.join(V7, "tools"))
from engine import rig_helpers as rig, world_helpers as world  # noqa: E402
import import_fitted_hairs  # noqa: E402

hair_dir = os.environ["AIVID_HAIR_DIR"]
assert rig.HAIR_DIR == hair_dir


def box(cx, cy, cz, sx, sy, sz):
    return [(cx + sx / 2 * x, cy + sy / 2 * y, cz + sz / 2 * z) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]


QUADS = ((0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3))
# Roblox space (Y up, face toward -Z). Head centre at (0, 4.5, 0). Cap: 1.3 wide, 0.4 tall, its bottom 0.1 below the
# head top, shifted 0.1 toward the back (+Z), so we can check it lands at the same spot on the rig head.
parts = {"spiky_blonde_RefHead": box(0, 4.5, 0, 1.2, 1.2, 1.2), "spiky_blonde_Hair": box(0, 5.2, 0.1, 1.3, 0.4, 1.3)}
obj = os.path.join(hair_dir, "hair_fitted.obj")
with open(os.path.join(hair_dir, "hair_fitted.mtl"), "w") as fh:
    fh.write("newmtl HairMat\nKd 0.8 0.8 0.8\n")
with open(obj, "w") as fh:
    fh.write("mtllib hair_fitted.mtl\n")
    n = 0
    for name, verts in parts.items():
        fh.write(f"o {name}\ng {name}\nusemtl HairMat\n")
        fh.writelines(f"v {x} {y} {z}\n" for x, y, z in verts)
        fh.writelines("f " + " ".join(str(n + i + 1) for i in q) + "\n" for q in QUADS)
        n += 8

import_fitted_hairs.run_in_blender(obj)
cat = rig.hair_catalog()
assert set(cat) == {"spiky_blonde"} and cat["spiky_blonde"]["asset_id"] == 376524487, cat
assert os.path.exists(os.path.join(hair_dir, "spiky_blonde.blend"))

bpy.ops.wm.read_factory_settings(use_empty=True)
arm = rig.spawn_rig("Sam", "Blocky", location=(1.0, 2.0, 0), facing_deg=30)
hair = rig.attach_hair(arm, "spiky_blonde", color_tint=(0.3, 0.2, 0.1))
assert hair.data.library is not None, "hair mesh is stored, not linked"
assert hair.parent == arm and hair.parent_type == "BONE" and hair.parent_bone == "Head", (hair.parent, hair.parent_bone)
assert hair.material_slots[0].link == "OBJECT" and hair.material_slots[0].material.library is None
world.assert_nothing_packed()


def fit(a, h):
    """Cap centre + size relative to the head, in head units (rig space: +Y forward)."""
    lo, hi = rig._head_bounds(a)
    to_rig = a.matrix_world.inverted() @ h.matrix_world
    pts = [to_rig @ v.co for v in h.data.vertices]
    clo = Vector([min(p[i] for p in pts) for i in range(3)])
    chi = Vector([max(p[i] for p in pts) for i in range(3)])
    s = (hi - lo).x
    return ((clo + chi) / 2 - (lo + hi) / 2) / s, (chi - clo) / s


rel, size = fit(arm, hair)
# expected from the fake OBJ, in head units: centre (0, -0.1/1.2 [back = -Y], 0.7/1.2), size (1.3, 1.3, 0.4)/1.2
exp_rel, exp_size = Vector((0, -0.1 / 1.2, 0.7 / 1.2)), Vector((1.3, 1.3, 0.4)) / 1.2
assert (rel - exp_rel).length < 0.03 and (size - exp_size).length < 0.03, (rel, size)

kid = rig.spawn_rig("Toby", "Blocky", location=(-3, 0, 0))
kid.scale = (0.86,) * 3
rig.plant_on_ground(kid)
krel, ksize = fit(kid, rig.attach_hair(kid, "spiky_blonde"))
assert (krel - exp_rel).length < 0.03 and (ksize - exp_size).length < 0.03, ("kid", krel, ksize)


def hair_vs_head():
    bpy.context.view_layer.update()
    h = rig.part(arm, "Head")
    centre = lambda o: sum((o.matrix_world @ Vector(c) for c in o.bound_box), Vector()) / 8  # noqa: E731
    return centre(hair) - centre(h), hair.matrix_world.to_quaternion()


rig.pose(arm, 0, preset="idle")
rig.pose(arm, 10, preset="look_left")
bpy.context.scene.frame_set(0)
off0, q0 = hair_vs_head()
bpy.context.scene.frame_set(10)
off1, q1 = hair_vs_head()
turn, moved = q0.rotation_difference(q1).angle, abs(off1.length - off0.length)
assert turn > 0.1, f"hair does not turn with Head ({turn:.3f} rad)"
assert moved < 0.05, f"hair slides off the head ({off0.length:.3f} -> {off1.length:.3f})"

box_hair = rig.attach_hair(rig.spawn_rig("Box", "Blocky", location=(4, 0, 0)), "nope", style="side_part")
assert box_hair.data.library is None and box_hair.parent_bone == "Head"
print(f"HAIR_OK rel={tuple(round(v, 3) for v in rel)} size={tuple(round(v, 3) for v in size)} turn={turn:.2f}")
