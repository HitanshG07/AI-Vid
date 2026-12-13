"""Build assets/rigs/StudVerse_R15_Blocky_v1.blend (run in Blender 5.2.5):
    blender -b --factory-startup --python engine/build_rig_r15.py -- assets/rigs/StudVerse_R15_Blocky_v1.blend

Rigid Roblox-style R15: 15 bevelled parts bone-parented (no skinning), recessed cylindrical joint plugs at
elbows/knees, clamps (elbow [-135,0], knee [0,135], waist +-35/30/20), +0.047 stud shoulder lift, Face_Decal_Patch
(90 deg front cylindrical quad, +0.0025 m offset, UV [0,1]), NLA tracks locomotion/acting/idle, 2-bone leg IK with
foot-lock targets. 1 stud = 0.28 m; character ~5.2 studs tall.
"""
import math
import sys

import bpy
from mathutils import Vector

OUT = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else None
S = 0.28                                    # metres per stud
BEVEL, PLUG_DEPTH, PLUG_WIDTH = 0.022, 0.94, 0.96
RIG_NAME = "StudVerse_R15_Blocky_v1"

# part: (size studs (x,y,z), centre studs (x,y,z), bone)
PARTS = {
    "Head":          ((1.20, 1.20, 1.20), (0, 0, 4.60), "head"),
    "UpperTorso":    ((2.00, 1.00, 1.20), (0, 0, 3.40), "chest"),
    "LowerTorso":    ((2.00, 1.00, 0.40), (0, 0, 2.60), "hips"),
    "RightUpperArm": ((1.00, 1.00, 0.95), (1.50, 0, 3.55), "upperarm.R"),
    "RightLowerArm": ((1.00, 1.00, 0.85), (1.50, 0, 2.65), "forearm.R"),
    "RightHand":     ((1.00, 1.00, 0.30), (1.50, 0, 2.08), "hand.R"),
    "LeftUpperArm":  ((1.00, 1.00, 0.95), (-1.50, 0, 3.55), "upperarm.L"),
    "LeftLowerArm":  ((1.00, 1.00, 0.85), (-1.50, 0, 2.65), "forearm.L"),
    "LeftHand":      ((1.00, 1.00, 0.30), (-1.50, 0, 2.08), "hand.L"),
    "RightUpperLeg": ((1.00, 1.00, 1.00), (0.50, 0, 1.90), "thigh.R"),
    "RightLowerLeg": ((1.00, 1.00, 0.95), (0.50, 0, 0.90), "shin.R"),
    "RightFoot":     ((1.00, 1.00, 0.30), (0.50, 0, 0.15), "foot.R"),
    "LeftUpperLeg":  ((1.00, 1.00, 1.00), (-0.50, 0, 1.90), "thigh.L"),
    "LeftLowerLeg":  ((1.00, 1.00, 0.95), (-0.50, 0, 0.90), "shin.L"),
    "LeftFoot":      ((1.00, 1.00, 0.30), (-0.50, 0, 0.15), "foot.L"),
}
SHOULDER_LIFT = 0.047                                    # studs, upper arms sit slightly above the torso top
# bone: (head studs, tail studs, parent)
BONES = {
    "root":       ((0, 0, 0), (0, -1, 0), None),
    "hips":       ((0, 0, 2.40), (0, 0, 2.80), "root"),
    "chest":      ((0, 0, 2.80), (0, 0, 4.00), "hips"),
    "head":       ((0, 0, 4.00), (0, 0, 5.20), "chest"),
    "upperarm.R": ((1.50, 0, 4.00 + SHOULDER_LIFT), (1.50, 0, 3.10), "chest"),
    "forearm.R":  ((1.50, 0, 3.10), (1.50, 0, 2.23), "upperarm.R"),
    "hand.R":     ((1.50, 0, 2.23), (1.50, 0, 1.93), "forearm.R"),
    "upperarm.L": ((-1.50, 0, 4.00 + SHOULDER_LIFT), (-1.50, 0, 3.10), "chest"),
    "forearm.L":  ((-1.50, 0, 3.10), (-1.50, 0, 2.23), "upperarm.L"),
    "hand.L":     ((-1.50, 0, 2.23), (-1.50, 0, 1.93), "forearm.L"),
    "thigh.R":    ((0.50, 0, 2.40), (0.50, 0, 1.40), "hips"),
    "shin.R":     ((0.50, 0, 1.40), (0.50, 0, 0.30), "thigh.R"),
    "foot.R":     ((0.50, 0, 0.30), (0.50, -0.6, 0.0), "shin.R"),
    "thigh.L":    ((-0.50, 0, 2.40), (-0.50, 0, 1.40), "hips"),
    "shin.L":     ((-0.50, 0, 1.40), (-0.50, 0, 0.30), "thigh.L"),
    "foot.L":     ((-0.50, 0, 0.30), (-0.50, -0.6, 0.0), "shin.L"),
}
# Rotation clamps (deg, local X = hinge): bone -> (min_x, max_x, min_y, max_y, min_z, max_z)
CLAMPS = {"forearm.R": (-135, 0, 0, 0, 0, 0), "forearm.L": (-135, 0, 0, 0, 0, 0),
          "shin.R": (0, 135, 0, 0, 0, 0), "shin.L": (0, 135, 0, 0, 0, 0),
          "chest": (-30, 30, -35, 35, -20, 20)}
JOINT_PLUGS = {"forearm.R": (1.50, 3.10), "forearm.L": (-1.50, 3.10), "shin.R": (0.50, 1.40), "shin.L": (-0.50, 1.40)}


def v(t):
    return Vector(t) * S


def clear():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)


def part_mesh(name, size, centre, mat):
    bpy.ops.mesh.primitive_cube_add(size=1, location=v(centre))
    o = bpy.context.object
    o.name = o.data.name = name
    o.scale = v(size)
    bpy.ops.object.transform_apply(scale=True)
    b = o.modifiers.new("Bevel", "BEVEL"); b.width, b.segments, b.limit_method = BEVEL, 2, "ANGLE"
    o.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL").keep_sharp = True
    o.data.materials.append(mat)
    return o


def material(name, rgb):
    m = bpy.data.materials.new(name)
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*rgb, 1)
    bsdf.inputs["Roughness"].default_value = 0.55
    return m


def face_decal_patch(head, radius, height, centre_z):
    """90 deg front cylindrical quad strip just outside the head's front face, UVs spanning [0,1]."""
    segs, verts, faces, uvs = 8, [], [], []
    for i in range(segs + 1):
        u = i / segs
        a = math.radians(-45 + 90 * u)
        x, y = math.sin(a) * radius, -math.cos(a) * radius
        verts += [(x, y, centre_z - height / 2), (x, y, centre_z + height / 2)]
    for i in range(segs):
        faces.append((2 * i, 2 * i + 2, 2 * i + 3, 2 * i + 1))
    me = bpy.data.meshes.new("Face_Decal_Patch")
    me.from_pydata(verts, [], faces)
    uvl = me.uv_layers.new(name="UVMap")
    for poly in me.polygons:
        for li in poly.loop_indices:
            vi = me.loops[li].vertex_index
            uvl.data[li].uv = ((vi // 2) / segs, vi % 2)
    o = bpy.data.objects.new("Face_Decal_Patch", me)
    bpy.context.collection.objects.link(o)
    return o


def build():
    clear()
    skin, shirt, pants = material("SV_Skin", (0.96, 0.80, 0.62)), material("SV_Shirt", (0.20, 0.45, 0.85)), \
        material("SV_Pants", (0.16, 0.16, 0.22))
    mats = {"Head": skin, "UpperTorso": shirt, "LowerTorso": pants}
    for k in PARTS:
        mats.setdefault(k, skin if ("Arm" in k or "Hand" in k) else pants)
    mats["RightUpperArm"] = mats["LeftUpperArm"] = shirt

    bpy.ops.object.armature_add(location=(0, 0, 0))
    arm = bpy.context.object
    arm.name = arm.data.name = RIG_NAME
    bpy.ops.object.mode_set(mode="EDIT")
    eb = arm.data.edit_bones
    eb.remove(eb[0])
    for name, (h, t, parent) in BONES.items():
        b = eb.new(name); b.head, b.tail = v(h), v(t)
        if parent:
            b.parent = eb[parent]
    for name in ("ik_foot.R", "ik_foot.L"):
        side = 0.5 if name.endswith("R") else -0.5
        b = eb.new(name); b.head, b.tail = v((side, 0, 0.0)), v((side, -0.6, 0.0)); b.parent = eb["root"]
    bpy.ops.object.mode_set(mode="OBJECT")

    for bone, lim in CLAMPS.items():
        pb = arm.pose.bones[bone]; pb.rotation_mode = "XYZ"
        c = pb.constraints.new("LIMIT_ROTATION"); c.owner_space = "LOCAL"
        c.use_limit_x = c.use_limit_y = c.use_limit_z = True
        c.min_x, c.max_x, c.min_y, c.max_y, c.min_z, c.max_z = (math.radians(a) for a in lim)
    for pb in arm.pose.bones:
        pb.rotation_mode = "XYZ"
    # Post-NLA 2-bone leg IK (foot lock): influence keyed by animators; 0 by default so FK clips play untouched
    for side in ("R", "L"):
        c = arm.pose.bones[f"shin.{side}"].constraints.new("IK")
        c.name, c.target, c.subtarget, c.chain_count, c.influence = "FootLock", arm, f"ik_foot.{side}", 2, 0.0
        c.pole_target, c.use_tail = None, True

    bpy.context.view_layer.update()
    objs = []
    for name, (size, centre, bone) in PARTS.items():
        o = part_mesh(name, size, centre, mats[name])
        objs.append((o, bone))
    for bone, (x, z) in JOINT_PLUGS.items():
        width = 1.0 * PLUG_WIDTH
        bpy.ops.mesh.primitive_cylinder_add(radius=width / 2 * S, depth=1.0 * PLUG_DEPTH * S, location=v((x, 0, z)),
                                            rotation=(0, math.radians(90), 0), vertices=24)
        p = bpy.context.object; p.name = f"Plug_{bone}"
        p.data.materials.append(skin if bone.startswith("forearm") else pants)
        objs.append((p, bone))
    head = next(o for o, b in objs if o.name == "Head")
    patch = face_decal_patch(head, radius=0.6 * S + 0.0025, height=1.2 * S * 0.9, centre_z=4.60 * S)
    patch.location.x = 0
    objs.append((patch, "head"))
    for o, bone in objs:
        mw = o.matrix_world.copy()
        o.parent, o.parent_type, o.parent_bone = arm, "BONE", bone
        bpy.context.view_layer.update()
        o.matrix_world = mw
    # Hair/chest anti-clip: anything named Hair* parented later gets pushed +0.015 m out along -Y by convention
    arm["hair_pushout_m"] = 0.015
    arm["rig_schema"] = RIG_NAME
    ad = arm.animation_data_create()
    for tr in ("locomotion", "acting", "idle"):
        ad.nla_tracks.new().name = tr
    return arm


def selftest(arm):
    import mathutils
    pb = arm.pose.bones["forearm.R"]
    pb.rotation_euler.x = math.radians(-170)          # beyond clamp
    bpy.context.view_layer.update()
    eff = pb.matrix_basis.to_euler()                   # basis is raw; check constrained world angle instead
    up, fo = arm.pose.bones["upperarm.R"].matrix, pb.matrix
    ang = math.degrees(up.to_3x3().col[1].angle(fo.to_3x3().col[1]))
    assert ang <= 135.5, f"elbow clamp failed: {ang:.1f}"
    pb.rotation_euler.x = math.radians(-120); bpy.context.view_layer.update()
    # elbow gap check: plug must overlap both arm segments at 120 deg (distance plug centre -> elbow pivot ~ 0)
    plug = bpy.data.objects["Plug_forearm.R"]
    pivot = arm.matrix_world @ pb.head
    assert (plug.matrix_world.translation - pivot).length < 0.01, "plug not on elbow pivot"
    pb.rotation_euler.x = 0
    tris = sum(len(o.data.polygons) for o in bpy.data.objects if o.type == "MESH")
    uv = bpy.data.objects["Face_Decal_Patch"].data.uv_layers[0].data
    us = [d.uv.x for d in uv]; vs = [d.uv.y for d in uv]
    assert min(us) == 0 and max(us) == 1 and min(vs) == 0 and max(vs) == 1, "decal UVs not [0,1]"
    assert len(arm.animation_data.nla_tracks) == 3
    print(f"R15_RIG_OK parts={len(PARTS)} bones={len(arm.pose.bones)} faces={tris} elbow_clamped={ang:.1f}")


if __name__ == "__main__":
    a = build()
    selftest(a)
    if OUT:
        bpy.ops.wm.save_as_mainfile(filepath=bpy.path.abspath(OUT), compress=True)
        print("SAVED", OUT)
