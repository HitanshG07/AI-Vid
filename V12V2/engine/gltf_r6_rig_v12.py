"""V12V2 rigid R6 actor: Starter Blocky meshes baked once at rest onto a clean 6-joint glTF node hierarchy.

Why rigid: the Starter Blocky blend carries 56 deform bones, IK/Stretch-To constraints, 33 drivers and 3 heads
(Man/Woman heads hidden). Exporting it leaked stray heads and shifted held props. Here only the 6 visible meshes are
evaluated (subdivision applied, armature at REST) into plain meshes; everything else from the blend is deleted.
Actors are empties + meshes -> glTF node TRS animation only (no skins, no constraints, no drivers).

Joint frames copy the Starter bone axes, so anim tuples keep Starter semantics:
  arms/legs (bone points down): local X = +X, Y = -Z, Z = +Y   -> +Z swings the RIGHT hand inward, -Z outward/up
  head/torso (bone points up):  local X = +X, Y = +Z, Z = -Y   -> +Y turns the head to the character's left
Actors face +Y; character right = +X.
"""
from __future__ import annotations

import json
import math
from pathlib import Path

REPO = Path(__file__).resolve().parents[2]
ASSETS = REPO / "assets"
STARTER = ASSETS / "rigs" / "starter_rigs" / "Starter_Blocky_Rig.blend"
ATLAS = ASSETS / "r6_decal_faces_v1" / "r6_decal_atlas_8x6.png"
ATLAS_COLS, ATLAS_ROWS = 6, 8
PART_NAMES = ("Torso", "Head", "Right Arm", "Left Arm", "Right Leg", "Left Leg")

# joint: (parent joint or None=root, pivot in rig space, frame kind, meshes it carries)
JOINTS = {
    "Torso": (None, (0.0, 0.0, 2.0), "up", ("Torso",)),
    "Head": ("Torso", (0.0, 0.0, 4.0), "up", ("Head",)),
    "ArmR": ("Torso", (1.5, 0.0, 3.5), "down", ("Right Arm",)),
    "ArmL": ("Torso", (-1.5, 0.0, 3.5), "down", ("Left Arm",)),
    "LegR": (None, (0.5, 0.0, 2.0), "down", ("Right Leg",)),
    "LegL": (None, (-0.5, 0.0, 2.0), "down", ("Left Leg",)),
}
# Fist centre (grip socket) in rig space: arm bottom is z=2.0, fist centre 0.3 above, slightly forward.
SOCKETS = {"GripR": ("ArmR", (1.5, 0.12, 2.3)), "GripL": ("ArmL", (-1.5, 0.12, 2.3))}
HEAD_CENTER = (0.0, 0.0, 4.5)
HEAD_HALF = 0.6

# Starter-bone euler (deg) -> joint-space rotation. Column vectors of the bone frame in rig space.
FRAMES = {"down": ((1, 0, 0), (0, 0, -1), (0, 1, 0)), "up": ((1, 0, 0), (0, 0, 1), (0, -1, 0))}


# ----------------------------------------------------------------------------- pure maths (unit-tested)
def _mat_from_cols(cols):
    return [[cols[c][r] for c in range(3)] for r in range(3)]


def _matmul(a, b):
    return [[sum(a[i][k] * b[k][j] for k in range(3)) for j in range(3)] for i in range(3)]


def _transpose(a):
    return [[a[j][i] for j in range(3)] for i in range(3)]


def euler_xyz(deg):
    x, y, z = (math.radians(v) for v in deg)
    cx, sx, cy, sy, cz, sz = math.cos(x), math.sin(x), math.cos(y), math.sin(y), math.cos(z), math.sin(z)
    rx = [[1, 0, 0], [0, cx, -sx], [0, sx, cx]]
    ry = [[cy, 0, sy], [0, 1, 0], [-sy, 0, cy]]
    rz = [[cz, -sz, 0], [sz, cz, 0], [0, 0, 1]]
    return _matmul(rz, _matmul(ry, rx))          # Blender XYZ euler = Rz @ Ry @ Rx


def joint_matrix(kind: str, deg) -> list:
    """Rig-space rotation for a Starter-convention euler on a joint of frame kind."""
    b = _mat_from_cols(FRAMES[kind])
    return _matmul(b, _matmul(euler_xyz(deg), _transpose(b)))


def apply(m, v):
    return tuple(sum(m[i][k] * v[k] for k in range(3)) for i in range(3))


def hand_point(side: str, deg) -> tuple:
    """Rig-space fist centre for an arm euler (rest pose otherwise)."""
    joint, sock = SOCKETS["Grip" + side]
    piv = JOINTS[joint][1]
    rel = tuple(s - p for s, p in zip(sock, piv))
    r = apply(joint_matrix("down", deg), rel)
    return tuple(p + q for p, q in zip(piv, r))


def compute_atlas_cell_uvs(col, row, cols=ATLAS_COLS, rows=ATLAS_ROWS):
    """Blender UVs (bl, br, tr, tl) for top-left-indexed cell. (V11, unchanged; glTF flips v.)"""
    u0, u1 = col / cols, (col + 1) / cols
    vt, vb = 1 - row / rows, 1 - (row + 1) / rows
    return ((u0, vb), (u1, vb), (u1, vt), (u0, vt))


def gltf_uv_offset(col, row, cols=ATLAS_COLS, rows=ATLAS_ROWS):
    return (round(col / cols, 6), round(row / rows, 6))


# ----------------------------------------------------------------------------- Blender side
try:
    import bpy  # type: ignore
    import bmesh  # type: ignore
    from mathutils import Matrix, Quaternion, Vector  # type: ignore
except ImportError:          # pure-python test path
    bpy = None

_TEMPLATE: dict = {}


def bake_r6_template() -> dict:
    """Load Starter Blocky once, evaluate its 6 visible meshes at REST (subsurf applied) into plain meshes.
    Deletes alternate heads, widgets, armature, drivers. Returns {part: mesh datablock} in rig space."""
    if _TEMPLATE:
        return _TEMPLATE
    with bpy.data.libraries.load(str(STARTER), link=False) as (_src, dst):
        dst.collections = ["Starter Blocky Rig"]
    col = dst.collections[0]
    bpy.context.scene.collection.children.link(col)
    objs = list(col.all_objects)
    arm = next(o for o in objs if o.type == "ARMATURE")
    arm.data.pose_position = "REST"
    arm.location, arm.rotation_euler = (0, 0, 0), (0, 0, 0)
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    for o in objs:
        if o.type == "MESH" and o.name in PART_NAMES and not o.hide_render:
            ev = o.evaluated_get(dg)
            me = bpy.data.meshes.new_from_object(ev, depsgraph=dg)
            me.transform(o.matrix_world)
            me.name = f"R6_{o.name.replace(' ', '')}"
            for uvl in list(me.uv_layers):
                me.uv_layers.remove(uvl)
            me.use_fake_user = True
            _TEMPLATE[o.name] = me
    for o in objs:
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.collections.remove(col)
    for c in list(bpy.data.collections):           # 'Shapes' widget collection etc. that came along
        if c.users == 0 or c.name.startswith("Shapes"):
            for o in list(c.objects):
                bpy.data.objects.remove(o, do_unlink=True)
            bpy.data.collections.remove(c)
    for coll in (bpy.data.meshes, bpy.data.armatures, bpy.data.materials, bpy.data.images, bpy.data.node_groups):
        for d in list(coll):
            if d.users == 0:
                coll.remove(d)
    missing = set(PART_NAMES) - set(_TEMPLATE)
    if missing:
        raise RuntimeError(f"Starter Blocky missing parts {missing}")
    return _TEMPLATE


def _empty(name, parent, loc, coll, size=0.2):
    e = bpy.data.objects.new(name, None)
    e.empty_display_size = size
    coll.objects.link(e)
    e.parent = parent
    e.location = loc
    e.rotation_mode = "QUATERNION"
    return e


def _material(name, image=None, color=(0.8, 0.8, 0.8), rough=0.55):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = rough
    if "Specular IOR Level" in b.inputs:
        b.inputs["Specular IOR Level"].default_value = 0.25
    if image is not None:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = image
        t.interpolation = "Closest"
        nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    else:
        b.inputs["Base Color"].default_value = (*srgb_to_linear(color), 1)
    return m


def srgb_to_linear(c):
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c[:3])


# Roblox 585x559 template rects (x, y, w, h), image coords (V7/V10 rig_helpers, verified).
TEMPLATE = {
    "torso": {"F": (231, 74, 128, 128), "B": (427, 74, 128, 128), "R": (165, 74, 64, 128),
              "L": (361, 74, 64, 128), "U": (231, 8, 128, 64), "D": (231, 204, 128, 64)},
    "right": {"L": (19, 355, 64, 128), "B": (85, 355, 64, 128), "R": (151, 355, 64, 128),
              "F": (217, 355, 64, 128), "U": (217, 289, 64, 64), "D": (217, 485, 64, 64)},
    "left": {"F": (308, 355, 64, 128), "L": (374, 355, 64, 128), "B": (440, 355, 64, 128),
             "R": (506, 355, 64, 128), "U": (308, 289, 64, 64), "D": (308, 485, 64, 64)},
}
TW, TH = 585, 559


def template_uv(me, region):
    """Box-project rig-space mesh into the Roblox template rects (faces +Y, right = +X)."""
    uvl = me.uv_layers.new(name="UVMap")
    co = [v.co for v in me.vertices]
    lo = [min(c[i] for c in co) for i in range(3)]
    hi = [max(c[i] for c in co) for i in range(3)]
    n = lambda a, i: (a - lo[i]) / ((hi[i] - lo[i]) or 1)  # noqa: E731
    rects = TEMPLATE[region]
    for poly in me.polygons:
        nrm = poly.normal
        ax = max(range(3), key=lambda i: abs(nrm[i]))
        side = {(0, 1): "R", (0, -1): "L", (1, 1): "F", (1, -1): "B", (2, 1): "U", (2, -1): "D"}[(ax, 1 if nrm[ax] > 0 else -1)]
        x, y, w, h = rects[side]
        for li in poly.loop_indices:
            c = co[me.loops[li].vertex_index]
            u, v = {"F": (1 - n(c.x, 0), 1 - n(c.z, 2)), "B": (n(c.x, 0), 1 - n(c.z, 2)),
                    "R": (n(c.y, 1), 1 - n(c.z, 2)), "L": (1 - n(c.y, 1), 1 - n(c.z, 2)),
                    "U": (1 - n(c.x, 0), n(c.y, 1)), "D": (1 - n(c.x, 0), 1 - n(c.y, 1))}[side]
            u = min(max(u, 0.02), 0.98)
            v = min(max(v, 0.02), 0.98)
            uvl.data[li].uv = ((x + u * w) / TW, 1 - (y + v * h) / TH)


def bake_outfit_with_skin(png, skin_rgb, out_path) -> str:
    """585x559 template alpha-over solid skin -> opaque PNG (numpy, no Mix nodes)."""
    import numpy as np
    img = bpy.data.images.load(str(png), check_existing=False)
    if tuple(img.size) != (TW, TH):
        raise ValueError(f"{png}: {tuple(img.size)} is not a 585x559 classic template")
    px = np.empty(TW * TH * 4, dtype=np.float32)
    img.pixels.foreach_get(px)
    px = px.reshape(-1, 4)
    a = px[:, 3:4]
    rgb = px[:, :3] * a + np.array(skin_rgb[:3], dtype=np.float32) * (1 - a)
    out = Path(out_path)
    out.parent.mkdir(parents=True, exist_ok=True)
    res = bpy.data.images.new(out.stem, TW, TH, alpha=False)
    res.pixels.foreach_set(np.concatenate([rgb, np.ones_like(a)], axis=1).ravel())
    res.filepath_raw = str(out)
    res.file_format = "PNG"
    res.save()
    bpy.data.images.remove(img)
    res.filepath = str(out)
    res.reload()
    return res


def build_actor(name: str, coll, location=(0, 0, 0), yaw_deg=0.0, skin=(0.96, 0.80, 0.69), shirt=None,
                pants=None, shirt_color=(0.3, 0.4, 0.7), pants_color=(0.15, 0.15, 0.2), hair=None,
                hair_tint=None, out_dir=None) -> dict:
    """Spawn one rigid R6 actor. Returns {'root', 'joints', 'sockets', 'decal', 'hair', 'meshes'}."""
    tpl = bake_r6_template()
    root = _empty(f"{name}", None, location, coll, 0.5)
    root.rotation_mode = "XYZ"
    root.rotation_euler = (0, 0, math.radians(yaw_deg))
    root["v12_actor"] = name
    joints = {}
    for j, (par, piv, _kind, _meshes) in JOINTS.items():
        parent = joints[par] if par else root
        ppiv = JOINTS[par][1] if par else (0, 0, 0)
        joints[j] = _empty(f"{name}_J_{j}", parent, tuple(a - b for a, b in zip(piv, ppiv)), coll)
    out_dir = Path(out_dir or (REPO / "V12V2" / "_cache"))
    shirt_img = bake_outfit_with_skin(shirt, skin, out_dir / f"{name}_shirt.png") if shirt else None
    pants_img = bake_outfit_with_skin(pants, skin, out_dir / f"{name}_pants.png") if pants else None
    region = {"Torso": "torso", "Right Arm": "right", "Left Arm": "left", "Right Leg": "right", "Left Leg": "left"}
    meshes = {}
    for j, (_par, piv, _kind, parts) in JOINTS.items():
        for p in parts:
            me = tpl[p].copy()
            me.name = f"{name}_{p.replace(' ', '')}"
            me.transform(Matrix.Translation(Vector(piv) * -1))
            if p == "Head":
                mat = _material(f"{name}_HeadSkin", color=skin)
            else:
                img = shirt_img if p in ("Torso", "Right Arm", "Left Arm") else pants_img
                if img is not None:
                    me.transform(Matrix.Translation(Vector(piv)))
                    template_uv(me, region[p])
                    me.transform(Matrix.Translation(Vector(piv) * -1))
                    mat = _material(f"{name}_{p.replace(' ', '')}_Outfit", image=img)
                else:
                    col = shirt_color if p in ("Torso", "Right Arm", "Left Arm") else pants_color
                    mat = _material(f"{name}_{p.replace(' ', '')}_Mat", color=col)
            me.materials.clear()
            me.materials.append(mat)
            ob = bpy.data.objects.new(me.name, me)
            coll.objects.link(ob)
            ob.parent = joints[j]
            meshes[p] = ob
    sockets = {s: _empty(f"{name}_{s}", joints[j], tuple(a - b for a, b in zip(pos, JOINTS[j][1])), coll, 0.15)
               for s, (j, pos) in SOCKETS.items()}
    decal = attach_face_decal(name, joints["Head"], coll)
    hair_ob = attach_hair(name, hair, joints["Head"], coll, hair_tint) if hair else None
    return {"root": root, "joints": joints, "sockets": sockets, "decal": decal, "hair": hair_ob, "meshes": meshes}


def attach_face_decal(name, head_joint, coll, offset=0.012):
    """FaceDecal_<name>: quad on the head's +Y face, cell (0,0) UVs, ONE Principled BSDF, its OWN cloned image."""
    hw, hz = HEAD_HALF * 0.86, HEAD_HALF * 0.86
    y = HEAD_HALF + offset
    cz = HEAD_CENTER[2] - JOINTS["Head"][1][2]
    me = bpy.data.meshes.new(f"FaceDecal_{name}")
    # seen from the front (+Y looking -Y): viewer's left = +X (character's right)
    me.from_pydata([(hw, y, cz - hz), (-hw, y, cz - hz), (-hw, y, cz + hz), (hw, y, cz + hz)], [], [(0, 1, 2, 3)])
    uvl = me.uv_layers.new(name="UVMap")
    for i, uv in enumerate(compute_atlas_cell_uvs(0, 0)):
        uvl.data[i].uv = uv
    ob = bpy.data.objects.new(f"FaceDecal_{name}", me)
    coll.objects.link(ob)
    ob.parent = head_joint
    # One atlas image in the GLB (size); render_v12 clones the Texture per FaceDecalMat_* at load so offsets never
    # leak between characters (the V11 bug), and Stage 1 verifies distinct texture uuids in the running browser.
    img = bpy.data.images.load(str(ATLAS), check_existing=True)
    m = bpy.data.materials.new(f"FaceDecalMat_{name}")
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = 0.6
    if "Specular IOR Level" in b.inputs:
        b.inputs["Specular IOR Level"].default_value = 0.1
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image, t.interpolation, t.extension = img, "Linear", "CLIP"
    nt.links.new(t.outputs["Color"], b.inputs["Base Color"])
    nt.links.new(t.outputs["Alpha"], b.inputs["Alpha"])
    if hasattr(m, "surface_render_method"):
        m.surface_render_method = "BLENDED"
    m.use_backface_culling = True
    me.materials.append(m)
    ob["v12_face"] = name
    ob["v12_face_track"] = json.dumps([])
    return ob


def set_face_cell(decal, col, row):
    """Blender-side preview of an atlas cell (export always resets to (0,0))."""
    uvl = decal.data.uv_layers[0]
    for i, uv in enumerate(compute_atlas_cell_uvs(col, row)):
        uvl.data[i].uv = uv


def attach_hair(name, hair, head_joint, coll, tint=None):
    """Allowed UGC hair from assets/hair (pre-aligned around manifest head_center), parented to the head joint."""
    from .schema_v12 import ALLOWED_HAIR
    if hair not in ALLOWED_HAIR:
        raise ValueError(f"hair '{hair}' is not on the V12 allow-list")
    path = ASSETS / "hair" / f"{hair}.glb"
    man = json.loads((ASSETS / "hair" / "manifest.json").read_text())[hair]
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == "MESH"]
    bm = bmesh.new()
    me = bpy.data.meshes.new(f"{name}_Hair")
    for o in meshes:
        off = len(me.materials)
        for mm in o.data.materials:
            me.materials.append(mm)
        tmp = o.data.copy()
        tmp.transform(o.matrix_world)
        for poly in tmp.polygons:
            poly.material_index += off
        bm.from_mesh(tmp)
        bpy.data.meshes.remove(tmp)
    bm.to_mesh(me)
    bm.free()
    for o in new:
        bpy.data.objects.remove(o, do_unlink=True)
    hx, hy, hz = man["head_center"]
    src = Vector((hx, -hz, hy))                            # glTF y-up -> Blender z-up
    k = 1.2 / man["head_size"][0]
    dst = Vector(HEAD_CENTER) - Vector(JOINTS["Head"][1])
    me.transform(Matrix.Translation(dst) @ Matrix.Diagonal((k, k, k, 1)) @ Matrix.Translation(-src))
    ob = bpy.data.objects.new(f"{name}_Hair", me)
    coll.objects.link(ob)
    ob.parent = head_joint
    if tint:
        for i, mm in enumerate(me.materials):
            c = mm.copy()
            c.name = f"{name}_HairMat{i}"
            b = next((n for n in c.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None)
            if b:
                for l in list(b.inputs["Base Color"].links):
                    c.node_tree.links.remove(l)
                b.inputs["Base Color"].default_value = (*srgb_to_linear(tint), 1)
            me.materials[i] = c
    fix_ugc_hair_normals(ob)
    return ob


def fix_ugc_hair_normals(ob, min_verts=300):
    """(V11) single-user data, outward normals, smooth, >= min_verts, double-sided materials."""
    me = ob.data
    if "custom_normal" in me.attributes:
        me.attributes.remove(me.attributes["custom_normal"])
    bm = bmesh.new()
    bm.from_mesh(me)
    passes = 0
    while len(bm.verts) < min_verts and passes < 2:
        bmesh.ops.subdivide_edges(bm, edges=list(bm.edges), cuts=1, use_grid_fill=True)
        passes += 1
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    for f in bm.faces:
        f.smooth = True
    bm.to_mesh(me)
    bm.free()
    for mm in me.materials:
        if mm:
            mm.use_backface_culling = False
    return len(me.vertices)


def set_gltf_visibility(obj, f_show, f_hide=None, scale=(1, 1, 1)):
    """(V11) CONSTANT scale keys 0 -> scale -> 0. glTF cannot animate hide_render; scale 0 is the switch."""
    keys = []
    if f_show > 0:
        keys.append((0, (0, 0, 0)))
        keys.append((f_show - 1, (0, 0, 0)))
    keys.append((f_show, scale))
    if f_hide is not None:
        keys.append((f_hide - 1, scale))
        keys.append((f_hide, (0, 0, 0)))
    for f, s in keys:
        obj.scale = s
        obj.keyframe_insert("scale", frame=max(0, f))
    from .blender_compat import set_interp
    set_interp(obj, "scale", "CONSTANT")
