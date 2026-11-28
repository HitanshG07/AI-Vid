"""V7.2 engine checks (run inside Blender with AIVID_TMP set to an empty temp dir):
    blender -b --factory-startup --python-exit-code 1 --python v72_check.py
kit loader (linked, studs, base on Z=0) | glb hair by attachment maths + inner fill | 585x559 outfit template |
layered face + lip-sync keys | walk LINEAR root + bob | smooth face_target | oscillating wave. Prints V72_OK."""
import json
import math
import os
import sys

import bpy
from mathutils import Vector

V7 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, V7)
from engine import rig_helpers as rig, world_helpers as world  # noqa: E402

tmp = os.environ["AIVID_TMP"]
bpy.ops.wm.read_factory_settings(use_empty=True)
report = {}

# 1. kit asset: linked collection instance, metres -> studs, base on the floor, target_height rescale
chair = world.load_kit_asset("kk-armchair", loc=(4, 0, 0), rot_z=90)
assert chair.instance_type == "COLLECTION" and chair.instance_collection.library is not None
h = json.loads(open(os.path.join(world.V38, "_blend", "kaykit-furniture__armchair.json")).read())["height"] * chair.scale.z
assert abs(h - 0.881 * world.STUDS_PER_M) < 0.05, h                # index real-world height (0.881 m) in studs
lo = min((chair.matrix_world @ o.matrix_world @ Vector(c)).z for o in chair.instance_collection.objects for c in o.bound_box)
assert abs(lo) < 0.02, lo
car = world.load_kit_asset("vehicles/kenney/van.glb", loc=(-8, 6, 0), target_height=6.0)
assert abs(car.scale.x - 6.0 / json.loads(open(os.path.join(world.V38, "_blend", "kenney__van.json")).read())["height"]) < 1e-6
world.assert_nothing_packed()
report["kit"] = round(h, 2)

# 2. glb hair: a synthetic 1.3-stud cap exported as .glb, attached by HairAttachment maths
bpy.ops.mesh.primitive_cube_add(size=1.0)
cap = bpy.context.active_object
cap.scale = (1.3, 1.3, 0.4)
bpy.ops.object.transform_apply(scale=True)
img = bpy.data.images.new("capTex", 4, 4, alpha=True)
img.pixels = [0.4, 0.25, 0.1, 1.0] * 16
mat = bpy.data.materials.new("capMat"); mat.use_nodes = True
tex = mat.node_tree.nodes.new("ShaderNodeTexImage"); tex.image = img
bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
mat.node_tree.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
cap.data.materials.append(mat)
glb = os.path.join(tmp, "testcap.glb")
bpy.ops.object.select_all(action="DESELECT"); cap.select_set(True)
bpy.ops.export_scene.gltf(filepath=glb, use_selection=True, export_format="GLB")
bpy.data.objects.remove(cap)
arm = rig.spawn_rig("Kid", "Blocky")
hair = rig.attach_glb_hair(arm, glb, attach=(0, 0.2, 0))       # handle 0.2 below its attachment point
assert hair.data.library is not None and hair.parent_bone == "Head"
hlo, hhi = rig._head_bounds(arm)
k = (hhi - hlo).x / 1.2
rel = arm.matrix_world.inverted() @ hair.matrix_world.translation - (hlo + hhi) / 2
want = Vector((0, 0, 0.6 - 0.2 + rig.FRINGE_LIFT)) * k
assert (rel - want).length < 0.02, (rel, want)
fill = next(c for c in hair.children if c.name.endswith("_Fill"))
fc = fill.material_slots[0].material.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value
assert abs(fill.scale.x - 0.965) < 1e-6 or abs(fill.matrix_basis.to_scale().x - 0.965) < 1e-4
assert fill.data == hair.data and abs(fc[0] - 0.4 * 0.85) < 0.05, tuple(fc)
report["glb_hair_rel"] = tuple(round(v, 3) for v in rel)

# 3. outfit template (585x559) and size guard
shirt, pants = os.path.join(tmp, "shirt.png"), os.path.join(tmp, "pants.png")
for p, col in ((shirt, (0.8, 0.1, 0.1, 1)), (pants, (0.1, 0.1, 0.5, 1))):
    im = bpy.data.images.new(os.path.basename(p), 585, 559)
    im.pixels = list(col) * (585 * 559)
    im.filepath_raw, im.file_format = p, "PNG"
    im.save()
rig.apply_outfit_template(arm, shirt, pants)
bad = os.path.join(tmp, "bad.png")
im = bpy.data.images.new("bad", 64, 64); im.filepath_raw, im.file_format = bad, "PNG"; im.save()
try:
    rig.apply_outfit_template(arm, bad, pants)
    raise AssertionError("size guard did not fire")
except ValueError:
    pass

# 4. layered face + lip-sync from a mouth.json
rig.layered_face(arm, "neutral")
mj = os.path.join(tmp, "mouth.json")
frames = [[0, 0, 0]] * 4 + [[0.9, 0, 0.6]] * 4 + [[0.9, 0.8, 0]] * 4 + [[0.3, 0, 0]] * 4 + [[0, 0, 0]] * 4
json.dump({"fps": 24, "frames": frames}, open(mj, "w"))
n = rig.apply_lipsync(arm, mj, speaking=[(0, 15)])
masks = rig._layer_masks(arm, "mouth")
sc = bpy.context.scene


def shown(f):
    sc.frame_set(f)
    return [name for name, sock in masks.items() if sock.default_value > 0.5]


assert shown(1) == ["closed"] and shown(5) == ["o"] and shown(9) == ["e"] and shown(13) == ["s"], (shown(1), shown(5), shown(9), shown(13))
assert shown(18) == ["closed"]
eyes = rig._layer_masks(arm, "eyes")
rig.auto_blink(arm, 0, 200)
report["lipsync_keys"] = n

# 5. walk: constant speed root + bob; smooth turn; oscillating wave
w = rig.spawn_rig("Walker", "Blocky", location=(0, -6, 0))
rig.animate_walk(w, 0, 36, (0, -6), (0, 3))
ys, zs = [], []
for f in range(0, 37, 3):
    sc.frame_set(f)
    ys.append(w.location.y)
    zs.append(w.location.z)
steps = [round(b - a, 4) for a, b in zip(ys, ys[1:])]
assert max(steps) - min(steps) < 1e-3, steps                       # LINEAR = equal steps
assert max(zs) > 0.08 and abs(zs[-1]) < 1e-6, zs                    # bob up mid-stride, down at the end
t = rig.spawn_rig("Turner", "Blocky", location=(8, 0, 0))
rig.face_target(t, (2, 0), 10, turn_frames=5)
yaw = []
for f in (10, 12, 15):
    sc.frame_set(f)
    yaw.append(math.degrees(t.rotation_euler.z))
assert abs(yaw[0]) < 1 and 10 < yaw[1] < 80 and abs(yaw[2] - 90) < 1, yaw
wv = rig.spawn_rig("Waver", "Blocky", location=(-8, 0, 0))
rig.animate_wave(wv, 0, 30)
fa = []
for f in (5, 10):
    sc.frame_set(f)
    fa.append(math.degrees(wv.pose.bones["Lowerarm.R"].rotation_euler.z))
assert fa[0] * fa[1] < 0 and abs(fa[0]) > 15, fa                    # forearm swings to both sides
report.update(walk_step=steps[0], bob=round(max(zs), 2), turn=[round(y) for y in yaw], wave=[round(a) for a in fa])
print("V72_OK", report)
