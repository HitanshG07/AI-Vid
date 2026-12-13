"""Build assets/rigs/R6_Crowd_v1.blend (run in Blender 5.2.5):
    blender -b --factory-startup --python engine/build_rig_r6.py -- assets/rigs/R6_Crowd_v1.blend
One mesh (6 rigid parts, each 100% weighted to one bone), ~1,500 tris, one shared material tinted per object via
Object Info > Random. Loops (cyclic slotted actions): R6_Walk, R6_Idle, R6_Talk, R6_Phone.
"""
import math
import sys

import bpy

sys.path.insert(0, str(__import__("pathlib").Path(__file__).resolve().parent.parent))
from engine.bl52_compat import bind_slotted_action, fcurves_of

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else None
S = 0.28
NAME = "R6_Crowd_v1"
# part: (size studs, centre studs, bone, bone head studs, bone tail studs)
PARTS = {
    "Torso": ((2, 1, 2), (0, 0, 3), "torso", (0, 0, 2), (0, 0, 4)),
    "Head":  ((1.2, 1.2, 1.2), (0, 0, 4.6), "head", (0, 0, 4), (0, 0, 5.2)),
    "ArmR":  ((1, 1, 2), (1.5, 0, 3), "arm.R", (1.5, 0, 4), (1.5, 0, 2)),
    "ArmL":  ((1, 1, 2), (-1.5, 0, 3), "arm.L", (-1.5, 0, 4), (-1.5, 0, 2)),
    "LegR":  ((1, 1, 2), (0.5, 0, 1), "leg.R", (0.5, 0, 2), (0.5, 0, 0)),
    "LegL":  ((1, 1, 2), (-0.5, 0, 1), "leg.L", (-0.5, 0, 2), (-0.5, 0, 0)),
}


def build():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    m = bpy.data.materials.new("R6_Crowd_Shared")
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    oi, ramp = nt.nodes.new("ShaderNodeObjectInfo"), nt.nodes.new("ShaderNodeValToRGB")
    els = ramp.color_ramp.elements
    els[0].color, els[1].color = (0.85, 0.25, 0.2, 1), (0.2, 0.35, 0.85, 1)
    for pos, col in ((0.33, (0.95, 0.8, 0.2, 1)), (0.66, (0.25, 0.7, 0.35, 1))):
        e = els.new(pos); e.color = col
    ramp.color_ramp.interpolation = "CONSTANT"
    nt.links.new(oi.outputs["Random"], ramp.inputs["Fac"]); nt.links.new(ramp.outputs["Color"], bsdf.inputs["Base Color"])
    bsdf.inputs["Roughness"].default_value = 0.6

    bpy.ops.object.armature_add(); arm = bpy.context.object; arm.name = arm.data.name = NAME + "_Rig"
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.data.edit_bones; eb.remove(eb[0])
    root = eb.new("root"); root.head, root.tail = (0, 0, 0), (0, -0.3, 0)
    for part, (_, _, bone, h, t) in PARTS.items():
        b = eb.new(bone); b.head, b.tail = [c * S for c in h], [c * S for c in t]
        b.parent = root if bone in ("torso",) else None
    for bone in ("head", "arm.R", "arm.L", "leg.R", "leg.L"):
        eb[bone].parent = eb["torso"]
    bpy.ops.object.mode_set(mode="OBJECT")

    pieces = []
    for part, (size, centre, bone, _, _) in PARTS.items():
        bpy.ops.mesh.primitive_cube_add(size=1, location=[c * S for c in centre])
        o = bpy.context.object; o.scale = [c * S for c in size]
        bpy.ops.object.transform_apply(scale=True)
        bev = o.modifiers.new("Bevel", "BEVEL"); bev.width, bev.segments = 0.02, 3
        bpy.ops.object.modifier_apply(modifier="Bevel")
        vg = o.vertex_groups.new(name=bone); vg.add(range(len(o.data.vertices)), 1.0, "REPLACE")
        pieces.append(o)
    bpy.ops.object.select_all(action="DESELECT")
    for o in pieces:
        o.select_set(True)
    bpy.context.view_layer.objects.active = pieces[0]
    bpy.ops.object.join()
    body = bpy.context.object; body.name = body.data.name = NAME
    body.data.materials.clear(); body.data.materials.append(m)
    bpy.ops.object.shade_auto_smooth() if hasattr(bpy.ops.object, "shade_auto_smooth") else None
    body.parent = arm
    mod = body.modifiers.new("Armature", "ARMATURE"); mod.object = arm

    def loop(name, keys, length):
        """keys: {bone: [(frame, x_deg)]}; root bob optional via 'root_z'."""
        act = bpy.data.actions.new(name); act.use_fake_user = True
        bind_slotted_action(arm, act)
        for bone, ks in keys.items():
            pb = arm.pose.bones[bone]; pb.rotation_mode = "XYZ"
            for f, deg in ks:
                pb.rotation_euler = (math.radians(deg), 0, 0); pb.keyframe_insert("rotation_euler", frame=f)
            pb.rotation_euler = (0, 0, 0)
        for fc in fcurves_of(act, arm):
            fc.modifiers.new("CYCLES")
        act.frame_range = (1, length)
        return act

    walk = loop("R6_Walk", {"leg.R": [(1, 30), (16, -30), (31, 30)], "leg.L": [(1, -30), (16, 30), (31, -30)],
                            "arm.R": [(1, -25), (16, 25), (31, -25)], "arm.L": [(1, 25), (16, -25), (31, 25)]}, 30)
    loop("R6_Idle", {"torso": [(1, 0), (45, 2), (90, 0)], "head": [(1, 0), (60, -4), (90, 0)]}, 90)
    loop("R6_Talk", {"arm.R": [(1, 0), (10, -35), (22, -10), (36, -40), (48, 0)], "head": [(1, 0), (12, 6), (24, -3), (48, 0)]}, 48)
    loop("R6_Phone", {"arm.R": [(1, -95), (60, -100), (120, -95)], "head": [(1, 12), (120, 12)]}, 120)
    bind_slotted_action(arm, walk)
    return arm, body


def selftest(arm, body):
    tris = sum(len(p.vertices) - 2 for p in body.data.polygons)
    assert 800 <= tris <= 2200, f"tris {tris}"
    assert len(body.data.materials) == 1
    for n in ("R6_Walk", "R6_Idle", "R6_Talk", "R6_Phone"):
        assert n in bpy.data.actions and bpy.data.actions[n].use_fake_user
    assert all(max(g.weight for g in v.groups) == 1.0 and len(v.groups) == 1 for v in body.data.vertices), "non-rigid weights"
    print(f"R6_RIG_OK tris={tris} loops=4")


if __name__ == "__main__":
    a, b = build()
    selftest(a, b)
    if OUT:
        bpy.ops.wm.save_as_mainfile(filepath=bpy.path.abspath(OUT), compress=True)
        print("SAVED", OUT)
