"""Characters: spawn Starter Rigs (or a fallback R6), plant on Z=0, outfits, faces, poses.
Facts used here come from RIG_FACTS.md (facing +Y, FK default, `Face Texture` node, Head on bone Head.001).
"""
import math
import os

import bpy

from .bl52_compat import fcurves_of, find_fcurve
from mathutils import Matrix, Vector

RIG_KINDS = ("Blocky", "2.0", "Man", "Boy", "Superhero", "Girl", "Woman")
FACES_DIR = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets_cache", "faces")


def starter_rigs_dir():
    own = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "rigs", "starter_rigs")
    return own if os.path.isdir(own) else os.path.join(bpy.utils.user_resource("SCRIPTS", path="addons"), "Roblox Starter Rigs", "Rigs")


# ---------------------------------------------------------------- spawn
def spawn_rig(name, kind="Blocky", location=(0, 0, 0), facing_deg=0.0):
    """Append a Starter Rig as its own collection. facing_deg rotates about Z; 0 = faces +Y.
    Falls back to make_fallback_rig() when the add-on is not installed."""
    path = os.path.join(starter_rigs_dir(), f"Starter_{kind}_Rig.blend")
    if not os.path.isfile(path):
        return make_fallback_rig(name, location, facing_deg)
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.collections = [f"Starter {kind} Rig"]
    col = dst.collections[0]
    col.name = name
    bpy.context.scene.collection.children.link(col)
    arm = next(o for o in col.objects if o.type == "ARMATURE")
    arm.name = f"{name}_rig"
    arm.location = location
    arm.rotation_euler = (0, 0, math.radians(facing_deg))
    for o in col.objects:
        if o.type == "MESH":
            o.name = f"{name}_{o.name.strip()}"
    # one material per character so face/outfit edits never leak to other actors
    mats = {}
    for o in body_parts(arm):
        for s in o.material_slots:
            if s.material:
                s.material = mats.setdefault(s.material.name, s.material.copy())
    for m in mats.values():                  # V7.4 toy-plastic sheen on skin/body
        b = next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if m.use_nodes else None
        if b:
            toy_plastic(b)
    plant_on_ground(arm)
    return arm


def make_fallback_rig(name, location=(0, 0, 0), facing_deg=0.0):
    """Minimal blocky R6 with Starter-Rig bone names + `Face Texture` wiring (for tests / no add-on)."""
    col = bpy.data.collections.new(name)
    bpy.context.scene.collection.children.link(col)
    adata = bpy.data.armatures.new(f"{name}_arm")
    arm = bpy.data.objects.new(f"{name}_rig", adata)
    col.objects.link(arm)
    bpy.context.view_layer.objects.active = arm
    bpy.ops.object.mode_set(mode="EDIT")
    # bone: (head, tail, parent) — same names/axes as Starter_Blocky_Rig
    spec = {
        "Master": ((0, 0, 0), (0, 0, 1), None),
        "Hips": ((0, 0, 2.0), (0, 0, 1.0), "Master"),
        "Uppertorso": ((0, 0, 2.0), (0, 0, 4.0), "Master"),
        "Head": ((0, 0, 4.0), (0, 0, 5.1), "Uppertorso"),
        "Upperarm.R": ((1.5, 0, 3.5), (1.5, 0, 2.0), "Uppertorso"),
        "Upperarm.L": ((-1.5, 0, 3.5), (-1.5, 0, 2.0), "Uppertorso"),
        "Upperleg.R": ((0.5, 0, 2.0), (0.5, 0, 0.0), "Hips"),
        "Upperleg.L": ((-0.5, 0, 2.0), (-0.5, 0, 0.0), "Hips"),
    }
    for bn, (h, t, par) in spec.items():
        b = adata.edit_bones.new(bn)
        b.head, b.tail = h, t
        if par:
            b.parent = adata.edit_bones[par]
    bpy.ops.object.mode_set(mode="OBJECT")
    mat = _fallback_material(name)
    # part: (bone, size xyz, center) — 1 stud cubes like R6
    parts = {
        "Torso": ("Uppertorso", (2, 1, 2), (0, 0, 3.0)),
        "Head": ("Head", (1.2, 1.2, 1.1), (0, 0, 4.55)),
        "Right Arm": ("Upperarm.R", (1, 1, 2), (1.5, 0, 3.0)),
        "Left Arm": ("Upperarm.L", (1, 1, 2), (-1.5, 0, 3.0)),
        "Right Leg": ("Upperleg.R", (1, 1, 2), (0.5, 0, 1.0)),
        "Left Leg": ("Upperleg.L", (1, 1, 2), (-0.5, 0, 1.0)),
    }
    for pn, (bone, size, center) in parts.items():
        me = bpy.data.meshes.new(f"{name}_{pn}")
        sx, sy, sz = (s / 2 for s in size)
        cx, cy, cz = center
        v = [(cx + x * sx, cy + y * sy, cz + z * sz) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
        f = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
        me.from_pydata(v, [], f)
        me.uv_layers.new(name="Face")
        if pn == "Head":  # put the face UV square on the +Y side only
            uv = me.uv_layers["Face"].data
            for poly in me.polygons:
                front = poly.normal.y > 0.5
                for li in poly.loop_indices:
                    co = me.vertices[me.loops[li].vertex_index].co
                    uv[li].uv = ((cx + sx - co.x) / (2 * sx), (co.z - cz + sz) / (2 * sz)) if front else (0.99, 0.99)
        else:
            for d in me.uv_layers["Face"].data:
                d.uv = (0.99, 0.99)
        me.materials.append(mat)
        ob = bpy.data.objects.new(f"{name}_{pn}", me)
        col.objects.link(ob)
        ob.parent = arm
        ob.parent_type = "BONE"
        ob.parent_bone = bone
        b = adata.bones[bone]
        ob.matrix_parent_inverse = (arm.matrix_world @ b.matrix_local @ Matrix.Translation((0, b.length, 0))).inverted()
    arm.location = location
    arm.rotation_euler = (0, 0, math.radians(facing_deg))
    return arm


def _fallback_material(name):
    m = bpy.data.materials.new(f"{name}_body")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    body = nt.nodes.new("ShaderNodeRGB"); body.name = "Image Texture"
    body.outputs[0].default_value = (0.64, 0.64, 0.64, 1)
    face = nt.nodes.new("ShaderNodeTexImage"); face.name = "Face Texture"
    face.extension = "CLIP"
    uvn = nt.nodes.new("ShaderNodeUVMap"); uvn.name = "UV Map"; uvn.uv_map = "Face"
    mix = nt.nodes.new("ShaderNodeMix"); mix.name = "Mix.001"; mix.data_type = "RGBA"
    nt.links.new(uvn.outputs[0], face.inputs[0])
    nt.links.new(face.outputs["Alpha"], mix.inputs[0])
    nt.links.new(body.outputs[0], mix.inputs[6])
    nt.links.new(face.outputs["Color"], mix.inputs[7])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    default = os.path.join(FACES_DIR, "Roblox HD Faces", "Default Roblox Face.png")
    if os.path.isfile(default):
        face.image = bpy.data.images.load(default, check_existing=True)
    return m


# ---------------------------------------------------------------- queries
def body_parts(arm):
    """Renderable meshes of this rig (skips bone widgets and hidden alt heads)."""
    return [o for o in arm.children_recursive if o.type == "MESH" and not o.hide_render]


def part(arm, key):
    """First body part whose name contains key ('Head', 'Torso', 'Right Arm'...)."""
    return next(o for o in body_parts(arm) if key in o.name)


def head_world(arm):
    """World-space centre of the head mesh (cameras + fill lights aim here)."""
    h = part(arm, "Head")
    bpy.context.view_layer.update()
    return sum((h.matrix_world @ Vector(c) for c in h.bound_box), Vector()) / 8


def store_head_rest(arm):
    """Cache the rest-pose head box (rig space) on the rig; head_frame() needs it. Call right after spawn_rig."""
    lo, hi = _head_bounds(arm)
    arm["head_lo"], arm["head_hi"] = list(lo), list(hi)


def head_frame(arm):
    """Posed head: centre, fwd (face normal), up, right, size (studs) + face_pt(u, v_top) on the front face, where
    (u, v_top) are face-canvas fractions (faces_layered: eyes v 0.37, mouth v 0.71)."""
    pb = arm.pose.bones["Head"]
    T = arm.matrix_world @ pb.matrix @ pb.bone.matrix_local.inverted()      # rest rig space -> posed world
    lo, hi = Vector(arm["head_lo"]), Vector(arm["head_hi"])
    R = T.to_3x3().normalized()
    c, size = T @ ((lo + hi) / 2), hi - lo
    fwd, up = (R @ Vector((0, 1, 0))).normalized(), (R @ Vector((0, 0, 1))).normalized()
    right = fwd.cross(up).normalized()

    def face_pt(u, v):
        return c + right * (u - 0.5) * size.x + up * (0.5 - v) * size.z + fwd * size.y / 2
    return {"centre": c, "fwd": fwd, "up": up, "right": right, "size": size, "face_pt": face_pt,
            "top": c + up * size.z / 2, "eye": face_pt(0.5, 0.37), "mouth": face_pt(0.5, 0.71)}


def facing_dot(arm, cam_pos):
    """cos(angle) between the face normal and the direction to the camera (1 = straight on)."""
    h = head_frame(arm)
    return h["fwd"].dot((cam_pos - h["eye"]).normalized())


def forward(arm):
    """World facing vector (rigs face local +Y)."""
    return (arm.matrix_world.to_3x3() @ Vector((0, 1, 0))).normalized()


# ---------------------------------------------------------------- ground
def plant_on_ground(arm):
    """Shift the rig so its lowest evaluated vertex sits on Z=0."""
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    zmin = math.inf
    for o in body_parts(arm):
        e = o.evaluated_get(dg)
        me = e.to_mesh()
        zmin = min([zmin] + [(e.matrix_world @ v.co).z for v in me.vertices])
        e.to_mesh_clear()
    if zmin != math.inf:
        arm.location.z -= zmin
    return zmin


# ---------------------------------------------------------------- faces
def _face_png(face):
    if os.path.isfile(face):
        return face
    p = os.path.join(FACES_DIR, "Roblox HD Faces", f"{face}.png")
    if not os.path.isfile(p):
        raise FileNotFoundError(f"face '{face}' not in {FACES_DIR}")
    return p


def _face_material(arm):
    m = part(arm, "Head").material_slots[0].material
    if "Face Texture" not in m.node_tree.nodes:
        raise KeyError(f"{m.name}: no 'Face Texture' node (see RIG_FACTS.md)")
    return m


def set_face(arm, face):
    """Static face. face = HD face name (e.g. 'Smile') or a PNG path."""
    _face_material(arm).node_tree.nodes["Face Texture"].image = bpy.data.images.load(_face_png(face), check_existing=True)


def face_schedule(arm, schedule):
    """Swap faces on exact frames: schedule = [(frame, face), ...] (constant interpolation).
    Builds one image node per face and keys a 0/1 'show' mask on each, so swaps are hard cuts."""
    m = _face_material(arm)
    nt = m.node_tree
    base = nt.nodes["Face Texture"]
    mix = next(l.to_node for l in nt.links if l.from_node == base and l.from_socket.name == "Alpha")
    uv_in = base.inputs[0].links[0].from_socket if base.inputs[0].links else None
    color_a = mix.inputs[6].links[0].from_socket  # body colour under the face
    faces = sorted({f for _, f in schedule})
    prev = color_a
    masks = {}
    for f in faces:
        img = nt.nodes.new("ShaderNodeTexImage")
        img.image = bpy.data.images.load(_face_png(f), check_existing=True)
        img.extension = base.extension
        if uv_in:
            nt.links.new(uv_in, img.inputs[0])
        show = nt.nodes.new("ShaderNodeMath"); show.operation = "MULTIPLY"
        show.label = f"show:{f}"
        nt.links.new(img.outputs["Alpha"], show.inputs[0])
        mx = nt.nodes.new("ShaderNodeMix"); mx.data_type = "RGBA"
        nt.links.new(show.outputs[0], mx.inputs[0])
        nt.links.new(prev, mx.inputs[6])
        nt.links.new(img.outputs["Color"], mx.inputs[7])
        prev = mx.outputs[2]
        masks[f] = show.inputs[1]
    nt.links.new(prev, mix.outputs[2].links[0].to_socket)  # replace the old face mix output
    for f, sock in masks.items():
        for fr, cur in schedule:
            sock.default_value = 1.0 if cur == f else 0.0
            sock.keyframe_insert("default_value", frame=fr)
    if nt.animation_data and nt.animation_data.action:
        for fc in fcurves_of(nt.animation_data.action):
            for k in fc.keyframe_points:
                k.interpolation = "CONSTANT"


def set_face_emission(arm, face_name, strength=5.0, color=(1.0, 0.12, 0.08), start_frame=None):
    """Drive Principled BSDF Emission from a scheduled face's show-mask so glowing eyes shine in Eevee."""
    m = _face_material(arm)
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Emission Color"].default_value = (*color[:3], 1.0)
    show_nodes = [n for n in nt.nodes if n.label == f"show:{face_name}"]
    if show_nodes:
        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.inputs[1].default_value = strength
        nt.links.new(show_nodes[0].outputs[0], mul.inputs[0])
        nt.links.new(mul.outputs[0], bsdf.inputs["Emission Strength"])
    elif start_frame is not None:
        bsdf.inputs["Emission Strength"].default_value = 0.0
        bsdf.inputs["Emission Strength"].keyframe_insert("default_value", frame=0)
        bsdf.inputs["Emission Strength"].default_value = strength
        bsdf.inputs["Emission Strength"].keyframe_insert("default_value", frame=start_frame)
    else:
        bsdf.inputs["Emission Strength"].default_value = strength


# ---------------------------------------------------------------- 3-layer faces + lip-sync
FACES_LAYERED = os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "faces_layered")


def _face_pack(pack_dir=None):
    import json
    d = pack_dir or FACES_LAYERED
    with open(os.path.join(d, "pack.json"), encoding="utf-8") as f:
        return d, json.load(f)


def _mask_chain(nt, uv_in, prev, images, extension, prefix):
    """Stack image layers over socket prev; each layer gets a 0/1 'show' multiplier labelled prefix:name."""
    for name, path in images.items():
        img = nt.nodes.new("ShaderNodeTexImage")
        img.image = bpy.data.images.load(path, check_existing=True)
        img.extension = extension
        if uv_in:
            nt.links.new(uv_in, img.inputs[0])
        show = nt.nodes.new("ShaderNodeMath")
        show.operation, show.label = "MULTIPLY", f"{prefix}:{name}"
        show.inputs[1].default_value = 0.0
        nt.links.new(img.outputs["Alpha"], show.inputs[0])
        mx = nt.nodes.new("ShaderNodeMix")
        mx.data_type = "RGBA"
        nt.links.new(show.outputs[0], mx.inputs[0])
        nt.links.new(prev, mx.inputs[6])
        nt.links.new(img.outputs["Color"], mx.inputs[7])
        prev = mx.outputs[2]
    return prev


def _layer_masks(arm, prefix):
    nt = _face_material(arm).node_tree
    return {n.label.split(":", 1)[1]: n.inputs[1] for n in nt.nodes if n.label.startswith(prefix + ":")}


def _key_layer(arm, prefix, schedule):
    """schedule = [(frame, name), ...]: hard (CONSTANT) swaps between the layers of one group."""
    masks = _layer_masks(arm, prefix)
    for fr, cur in schedule:
        if cur is not None and cur not in masks:
            raise KeyError(f"{arm.name}: no {prefix} layer '{cur}' (have {sorted(masks)})")
        for name, sock in masks.items():
            sock.default_value = 1.0 if name == cur else 0.0
            sock.keyframe_insert("default_value", frame=fr)
    nt = _face_material(arm).node_tree
    if nt.animation_data and nt.animation_data.action:
        for fc in fcurves_of(nt.animation_data.action):
            for k in fc.keyframe_points:
                k.interpolation = "CONSTANT"


def layered_face(arm, expression="neutral", pack_dir=None):
    """Replace the single face texture with 3 stacked layers (eyes + mouth + decal) from faces_layered/pack.json.
    Then drive them with eyes_schedule / mouth_schedule / apply_lipsync. Do not combine with face_schedule."""
    d, pack = _face_pack(pack_dir)
    m = _face_material(arm)
    nt = m.node_tree
    base = nt.nodes["Face Texture"]
    mix = next(l.to_node for l in nt.links if l.from_node == base and l.from_socket.name == "Alpha")
    uv_in = base.inputs[0].links[0].from_socket if base.inputs[0].links else None
    prev = mix.inputs[6].links[0].from_socket                      # body colour under the face
    for group, key in (("eyes", "eyes"), ("decal", "decals"), ("mouth", "mouths")):
        files = {k: os.path.join(d, v) for k, v in pack.get(key, {}).items()}
        prev = _mask_chain(nt, uv_in, prev, files, base.extension, group)
    nt.links.new(prev, mix.outputs[2].links[0].to_socket)
    eyes, mouth, decal = pack["faces"][expression]
    _key_layer(arm, "eyes", [(0, eyes)])
    _key_layer(arm, "mouth", [(0, mouth)])
    if decal:
        _key_layer(arm, "decal", [(0, decal)])
    arm["face_rest"] = pack["talk"]["rest"].get(expression, "closed")
    return m


def eyes_schedule(arm, schedule):
    _key_layer(arm, "eyes", schedule)


def mouth_schedule(arm, schedule):
    _key_layer(arm, "mouth", schedule)


def decal_schedule(arm, schedule):
    """[(frame, 'tears_blue' | 'blush_heavy' | 'sweat_drop' | 'angry_vein' | 'stitched_grin' | None)] 2D emotion overlay
    swaps (None = no decal). Use instead of any 3D tear/blush mesh on the face."""
    _key_layer(arm, "decal", schedule)


def expression_schedule(arm, schedule, pack_dir=None):
    """[(frame, expression)] -> eyes + resting mouth swaps (talking overrides the mouth while speaking)."""
    _, pack = _face_pack(pack_dir)
    eyes_schedule(arm, [(f, pack["faces"][e][0]) for f, e in schedule])
    mouth_schedule(arm, [(f, pack["faces"][e][1]) for f, e in schedule])


def auto_blink(arm, start, end, every=80, length=3, open_eyes="normal"):
    """A 3-frame blink roughly every 3.3 s (24 fps), slightly irregular so it never looks mechanical."""
    sched, fr, i = [], start + every // 2, 0
    while fr + length < end:
        sched += [(fr, "blink"), (fr + length, open_eyes)]
        i += 1
        fr += every + (17 if i % 2 else -11)
    if sched:
        eyes_schedule(arm, sched)


def apply_lipsync(arm, mouth_json, speaking=None, rest=None):
    """Key the mouth layer per frame from audio/mouth.json (lipsync_dsp).
    speaking = [(start_frame, end_frame), ...] when this character talks (default: the whole track);
    outside those ranges the mouth rests on `rest` (default: the expression's resting mouth)."""
    import json
    from .lipsync_dsp import talk_frame
    with open(mouth_json, encoding="utf-8") as f:
        frames = json.load(f)["frames"]
    rest = rest or arm.get("face_rest", "closed")
    ranges = speaking or [(0, len(frames) - 1)]
    sched, last = [], None
    for f0, f1 in ranges:
        for fr in range(max(0, f0), min(f1, len(frames) - 1) + 1):
            shape = talk_frame(*frames[fr])
            shape = rest if shape == "closed" else shape
            if shape != last:
                sched.append((fr, shape))
                last = shape
        sched.append((min(f1, len(frames) - 1) + 1, rest))
        last = rest
    mouth_schedule(arm, sched)
    return len(sched)


# ---------------------------------------------------------------- outfits
# Roblox 585x559 shirt/pants template rectangles (x, y, w, h), image coords (top-left origin).
TEMPLATE = {
    "torso": {"F": (231, 74, 128, 128), "B": (427, 74, 128, 128), "R": (165, 74, 64, 128),
              "L": (361, 74, 64, 128), "U": (231, 8, 128, 64), "D": (231, 204, 128, 64)},
    "right": {"L": (19, 355, 64, 128), "B": (85, 355, 64, 128), "R": (151, 355, 64, 128),
              "F": (217, 355, 64, 128), "U": (217, 289, 64, 64), "D": (217, 485, 64, 64)},
    "left": {"F": (308, 355, 64, 128), "L": (374, 355, 64, 128), "B": (440, 355, 64, 128),
             "R": (506, 355, 64, 128), "U": (308, 289, 64, 64), "D": (308, 485, 64, 64)},
}
TW, TH = 585, 559


def _template_uv(ob, region):
    """Box-project a part (rest pose, rig-local) into Roblox template rects -> UV layer 'RobloxTemplate'.
    Character faces +Y, right = +X (RIG_FACTS)."""
    me = ob.data
    uvl = me.uv_layers.get("RobloxTemplate") or me.uv_layers.new(name="RobloxTemplate")
    bpy.context.view_layer.update()
    arm = ob.parent
    to_rig = arm.matrix_world.inverted() @ ob.matrix_world   # call before posing: rig-local rest space
    co = [to_rig @ v.co for v in me.vertices]
    lo = Vector((min(c.x for c in co), min(c.y for c in co), min(c.z for c in co)))
    hi = Vector((max(c.x for c in co), max(c.y for c in co), max(c.z for c in co)))
    sz = hi - lo
    n = lambda a, i: (a - lo[i]) / (sz[i] or 1)   # noqa: E731  0..1 along axis i
    rects = TEMPLATE[region]
    for poly in me.polygons:
        nrm = to_rig.to_3x3() @ poly.normal
        ax = max(range(3), key=lambda i: abs(nrm[i]))
        side = {(0, 1): "R", (0, -1): "L", (1, 1): "F", (1, -1): "B", (2, 1): "U", (2, -1): "D"}[(ax, 1 if nrm[ax] > 0 else -1)]
        x, y, w, h = rects[side]
        for li in poly.loop_indices:
            c = co[me.loops[li].vertex_index]
            # (u right, v down) as seen looking at that face from outside, top = +Z / front edge
            u, v = {"F": (1 - n(c.x, 0), 1 - n(c.z, 2)), "B": (n(c.x, 0), 1 - n(c.z, 2)),
                    "R": (n(c.y, 1), 1 - n(c.z, 2)), "L": (1 - n(c.y, 1), 1 - n(c.z, 2)),
                    "U": (1 - n(c.x, 0), n(c.y, 1)), "D": (1 - n(c.x, 0), 1 - n(c.y, 1))}[side]
            uvl.data[li].uv = ((x + u * w) / TW, 1 - (y + v * h) / TH)


def srgb_to_linear(c):
    """sRGB 0-1 triple (what a designer picks / story.json stores) -> linear for shader sockets."""
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c[:3])


TOY_ROUGHNESS, TOY_COAT = 0.34, 0.20      # V7.4: semi-gloss vinyl toy sheen (catches rim light; never chalky matte)


def toy_plastic(bsdf):
    bsdf.inputs["Roughness"].default_value = TOY_ROUGHNESS
    if "Coat Weight" in bsdf.inputs:
        bsdf.inputs["Coat Weight"].default_value = TOY_COAT


def _outfit_material(name, png, color):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    toy_plastic(bsdf)
    if not png:
        bsdf.inputs["Base Color"].default_value = (*srgb_to_linear(color), 1)
        return m
    uvn = nt.nodes.new("ShaderNodeUVMap"); uvn.uv_map = "RobloxTemplate"
    img = nt.nodes.new("ShaderNodeTexImage"); img.interpolation = "Closest"
    img.image = bpy.data.images.load(png, check_existing=True)
    mix = nt.nodes.new("ShaderNodeMix"); mix.data_type = "RGBA"
    mix.inputs[6].default_value = (*srgb_to_linear(color), 1)   # skin shows through transparent template areas
    nt.links.new(uvn.outputs[0], img.inputs[0])
    nt.links.new(img.outputs["Alpha"], mix.inputs[0])
    nt.links.new(img.outputs["Color"], mix.inputs[7])
    nt.links.new(mix.outputs[2], bsdf.inputs["Base Color"])
    return m


def apply_outfit(arm, shirt=None, pants=None, skin=(0.96, 0.80, 0.69), shirt_color=(0.2, 0.4, 0.8),
                 pants_color=(0.15, 0.15, 0.2)):
    """Roblox classic clothing. shirt/pants = 585x559 template PNGs (optional; solid colours otherwise).
    Torso + arms take the shirt, legs take the pants, head keeps its face material (skin-tinted)."""
    plan = {"Torso": ("torso", shirt, shirt_color if not shirt else skin),
            "Right Arm": ("right", shirt, shirt_color if not shirt else skin),
            "Left Arm": ("left", shirt, shirt_color if not shirt else skin),
            "Right Leg": ("right", pants, pants_color if not pants else skin),
            "Left Leg": ("left", pants, pants_color if not pants else skin)}
    for key, (region, png, col) in plan.items():
        ob = part(arm, key)
        if png:
            _template_uv(ob, region)
        ob.data.materials.clear()
        ob.data.materials.append(_outfit_material(f"{arm.name}_{key}", png, col))
    # head: replace the body-atlas input under the face with flat skin
    nt = _face_material(arm).node_tree
    mix = next(l.to_node for l in nt.links if l.from_node.name == "Face Texture" and l.from_socket.name == "Alpha")
    rgb = nt.nodes.new("ShaderNodeRGB"); rgb.outputs[0].default_value = (*srgb_to_linear(skin), 1)
    nt.links.new(rgb.outputs[0], mix.inputs[6])


def apply_outfit_template(arm, shirt, pants, skin=(0.96, 0.80, 0.69)):
    """Any classic Roblox shirt + pants pair (585x559 images, png/webp) onto a Starter rig via apply_outfit."""
    for img_path in (shirt, pants):
        im = bpy.data.images.load(img_path, check_existing=True)
        if tuple(im.size) != (585, 559):
            raise ValueError(f"{img_path}: {tuple(im.size)}, expected the 585x559 classic clothing template")
    apply_outfit(arm, shirt=shirt, pants=pants, skin=skin)


# ---------------------------------------------------------------- poses
# FK euler degrees per bone (Starter Rig names). Verified visually 2026-11-27 (front/side pose sheet).
POSES = {
    "idle": {"Upperarm.R": (4, 0, 2), "Upperarm.L": (4, 0, -2), "Lowerarm.R": (-10, 0, 0), "Lowerarm.L": (-10, 0, 0)},
    "wave": {"Upperarm.R": (0, 0, -150), "Lowerarm.R": (-15, 0, 0), "Upperarm.L": (4, 0, -2), "Lowerarm.L": (-10, 0, 0)},
    "arms_up": {"Upperarm.R": (0, 0, -160), "Upperarm.L": (0, 0, 160)},
    "point": {"Upperarm.R": (88, 0, -6), "Lowerarm.R": (-8, 0, 0), "Upperarm.L": (4, 0, -2), "Lowerarm.L": (-10, 0, 0)},
    "block": {"Upperarm.R": (72, 0, 18), "Lowerarm.R": (-35, 0, 0), "Upperarm.L": (65, 0, -15), "Lowerarm.L": (-25, 0, 0)},
    "hold_phone": {"Upperarm.R": (72, 0, -10), "Lowerarm.R": (-55, 0, 12), "Upperarm.L": (4, 0, -2), "Lowerarm.L": (-10, 0, 0), "Head": (-14, -6, 0)},
    "hold_flashlight": {"Upperarm.R": (78, 0, 4), "Lowerarm.R": (-14, 0, 0), "Upperarm.L": (6, 0, -2), "Lowerarm.L": (-10, 0, 0)},
    "pull_curtain": {"Upperarm.R": (95, 0, -8), "Lowerarm.R": (-14, 0, 0), "Upperarm.L": (20, 0, -8), "Lowerarm.L": (-12, 0, 0)},
    "menacing_loom": {"Uppertorso": (-12, 0, 0), "Head": (-10, 0, 0), "Upperarm.R": (22, 0, 4), "Upperarm.L": (22, 0, -4), "Lowerarm.R": (-28, 0, 0), "Lowerarm.L": (-28, 0, 0)},
    "scared": {"Upperarm.R": (60, 0, -18), "Upperarm.L": (60, 0, 24), "Lowerarm.R": (-25, 0, 0), "Lowerarm.L": (-25, 0, 0), "Head": (10, 0, 0)},
    "look_left": {"Head": (0, 35, 0)},     # 'Head' twists about its local Y (+ = character's left);
    "look_right": {"Head": (0, -35, 0)},   # never key 'Head.001' (Stretch-To constraint overrides it)
    "nod_down": {"Head": (-15, 0, 0)},
    "step": {"Upperleg.R": (25, 0, 0), "Upperleg.L": (-25, 0, 0), "Upperarm.R": (-25, 0, 0), "Upperarm.L": (25, 0, 0)},
}


def _bone_rot_at(arm, bone, frame):
    act = arm.animation_data.action if arm.animation_data else None
    path = f'pose.bones["{bone}"].rotation_euler'
    out = []
    for i in range(3):
        fc = find_fcurve(act, path, index=i) if act else None
        out.append(math.degrees(fc.evaluate(frame)) if fc else math.degrees(arm.pose.bones[bone].rotation_euler[i]))
    return out


def pose(arm, frame, bones=None, preset=None, xy=None, interpolation="BEZIER", easing=None, anticipation=False):
    """Key a pose at frame. bones={bone: (x,y,z) deg}; preset=POSES key; xy=(x,y) moves the rig
    on the ground plane only — Z is never keyed, so feet stay planted at Z=0.
    V7.4: easing="BACK" = cartoon overshoot + settle on these keys; anticipation=True first keys a small counter-dip
    (15 % the other way, X/pitch only) 3 frames earlier for any bone pitching > 20 deg. Don't BACK-ease INTO a
    contact pose (arms resting at the sides): the overshoot pushes past it into the torso."""
    want = dict(POSES.get(preset, {}) if preset else {})
    want.update(bones or {})
    if anticipation and frame >= 3:
        dip = {}
        for b, tgt in want.items():
            if b in arm.pose.bones:
                cur = _bone_rot_at(arm, b, frame - 3)
                delta = [t - c for t, c in zip(tgt, cur)]
                if abs(delta[0]) > 20:             # pitch-only dip: a sideways (Z) dip would swing arms into the torso
                    dip[b] = (cur[0] - 0.15 * delta[0], cur[1], cur[2])
        if dip:
            pose(arm, frame - 3, bones=dip)
    for pb in arm.pose.bones:
        if pb.name in want or (preset and pb.name in {b for p in POSES.values() for b in p}):
            pb.rotation_mode = "XYZ"
            pb.rotation_euler = [math.radians(a) for a in want.get(pb.name, (0, 0, 0))]
            pb.keyframe_insert("rotation_euler", frame=frame)
    if xy is not None:
        arm.location.x, arm.location.y = xy
        arm.keyframe_insert("location", index=0, frame=frame)
        arm.keyframe_insert("location", index=1, frame=frame)
    keyed = {f'pose.bones["{n}"].rotation_euler' for n in want}
    for fc in (fcurves_of(arm.animation_data.action) if arm.animation_data and arm.animation_data.action else []):
        pts = sorted(fc.keyframe_points, key=lambda k: k.co.x)
        for i, k in enumerate(pts):
            if int(round(k.co.x)) == frame:
                k.interpolation = interpolation
                # a key's interpolation shapes the segment AFTER it: BACK goes on the previous key so the move
                # INTO this pose overshoots and settles (not the move out of it)
                if easing == "BACK" and i > 0 and fc.data_path in keyed:
                    prev = pts[i - 1]
                    prev.interpolation, prev.easing, prev.back = "BACK", "EASE_OUT", 1.2


# ---------------------------------------------------------------- 3D hair
def _hair_material(name, color):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color[:3], 1.0)
    bsdf.inputs["Roughness"].default_value = 0.72
    return m


def _join_boxes(name, boxes):
    """Build one clean mesh from [(center_xyz, size_xyz, rot_deg_xyz), ...]."""
    import bmesh
    bm = bmesh.new()
    for center, size, rot_deg in boxes:
        ret = bmesh.ops.create_cube(bm, size=1.0)
        verts = ret["verts"]
        mat = (
            Matrix.Translation(center)
            @ Matrix.Rotation(math.radians(rot_deg[2]), 4, "Z")
            @ Matrix.Rotation(math.radians(rot_deg[1]), 4, "Y")
            @ Matrix.Rotation(math.radians(rot_deg[0]), 4, "X")
            @ Matrix.Diagonal((*size, 1.0))
        )
        bmesh.ops.transform(bm, matrix=mat, verts=verts)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    return me


HAIR_DIR = os.environ.get("AIVID_HAIR_DIR") or os.path.join(os.path.dirname(os.path.dirname(os.path.abspath(__file__))), "assets", "hair")
HAIR_CATALOG = "hair_catalog.json"
BOX_STYLES = ("messy_spiky", "side_part", "bob", "beanie")


def hair_catalog():
    """assets_cache/hair/hair_catalog.json, written by tools/import_fitted_hairs.py:
    {name: {asset_id, blend, head_center, head_size}}. head_* = the Starter Rig Head (rig space)
    the hair mesh was pre-aligned to."""
    import json
    p = os.path.join(HAIR_DIR, HAIR_CATALOG)
    if not os.path.exists(p):
        return {}
    with open(p, encoding="utf-8") as f:
        return json.load(f)


def hair_file(name):
    """Pre-aligned assets_cache/hair/<name>.blend if the catalog lists it, else None."""
    e = hair_catalog().get(name)
    p = e and os.path.join(HAIR_DIR, e["blend"])
    return p if p and os.path.exists(p) else None


def _tint_material(mat, tint):
    """Local copy of a (linked) hair material recoloured UNIFORMLY to tint: the texture only keeps a gentle
    0.78-1.05 brightness variation (strand shading), so light/blonde inner streaks never survive a dark tint."""
    m = mat.copy() if mat else bpy.data.materials.new("HairTint")
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    base = bsdf.inputs["Base Color"]
    rgba = (*tint[:3], 1.0)
    if base.is_linked:
        src = base.links[0].from_socket
        bw = nt.nodes.new("ShaderNodeRGBToBW")
        rng = nt.nodes.new("ShaderNodeMapRange")
        rng.inputs["To Min"].default_value, rng.inputs["To Max"].default_value = 0.78, 1.05
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
        mix.inputs[0].default_value = 1.0
        nt.links.new(src, bw.inputs[0])
        nt.links.new(bw.outputs[0], rng.inputs["Value"])
        nt.links.new(rng.outputs[0], mix.inputs[6])               # grey shading x tint = uniform colour
        mix.inputs[7].default_value = rgba
        nt.links.new(mix.outputs[2], base)
    else:
        base.default_value = rgba
    m["hair_tint"] = list(tint[:3])
    return m


def _head_bounds(arm):
    """Head mesh bbox in rig space (+X right, +Y forward, +Z up)."""
    h = part(arm, "Head")
    bpy.context.view_layer.update()
    inv = arm.matrix_world.inverted()
    pts = [inv @ (h.matrix_world @ Vector(c)) for c in h.bound_box]
    return (Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))),
            Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts))))


def attach_hair_mesh(arm, hair_name, color_tint=None, inner_fill=False):
    """Catalog hair, LINKED (scene.blend only references it) and parented to the Head bone.
    The mesh was pre-aligned by tools/import_fitted_hairs.py from Roblox's own AddAccessory fit,
    so placement is exact: only the catalog head -> this rig's head delta is applied
    (identity for an unscaled Blocky rig; covers other rig kinds and scaled kids)."""
    e = hair_catalog().get(hair_name)
    path = hair_file(hair_name)
    if not path:
        raise FileNotFoundError(f"hair '{hair_name}' not in {HAIR_DIR}/{HAIR_CATALOG}: export "
                                f"hair_fitted.obj and run blender_v7/tools/import_fitted_hairs.py")
    with bpy.data.libraries.load(path, link=True) as (src, dst):
        dst.meshes = [n for n in src.meshes if n == "Hair_" + hair_name] or src.meshes[:1]
    me = dst.meshes[0]
    ob = bpy.data.objects.new(f"{arm.name}_Hair", me)
    for col in arm.users_collection:
        col.objects.link(ob)
    if color_tint:
        for i, slot in enumerate(ob.material_slots):
            slot.link = "OBJECT"
            slot.material = _tint_material(me.materials[i], color_tint)
    hlo, hhi = _head_bounds(arm)
    src_c, src_s = Vector(e["head_center"]), Vector(e["head_size"])
    k = sum((hhi - hlo)[i] / src_s[i] for i in range(3)) / 3
    fit = Matrix.Translation((hlo + hhi) / 2) @ Matrix.Diagonal((k, k, k, 1.0)) @ Matrix.Translation(-src_c)
    ob.matrix_world = arm.matrix_world @ fit
    bpy.context.view_layer.update()
    mw = ob.matrix_world.copy()
    if arm.data.bones.get("Head"):
        ob.parent, ob.parent_type, ob.parent_bone = arm, "BONE", "Head"
    else:
        ob.parent = arm
    bpy.context.view_layer.update()
    ob.matrix_world = mw
    if inner_fill:
        add_inner_fill(ob, color=color_tint)
    if hair_name in OPEN_BACK:
        add_skull_cap(arm, ob, color_tint or _avg_hair_color(ob))
        ob.visible_shadow = False            # thick long bangs would cast a hard dark bar across the forehead
    return ob


OPEN_BACK = {"girl_long", "long_black", "ponytail_black_long", "pigtails_black", "y2k_ponytail_black"}


def add_skull_cap(arm, hair_ob, color):
    """Snug rounded hair-coloured dome over the top + back of the Head (open-back hairs show a bald gap otherwise).
    UV sphere fitted to the head bounds x1.05, the face-front and below-ear verts removed, parented to the Head
    bone. Never a floating box."""
    import bmesh
    hlo, hhi = _head_bounds(arm)
    c, size = (hlo + hhi) / 2, hhi - hlo
    bm = bmesh.new()
    bmesh.ops.create_uvsphere(bm, u_segments=24, v_segments=14, radius=0.5)
    for v in bm.verts:
        v.co = Vector((v.co.x * size.x * 1.05, v.co.y * size.y * 1.05, v.co.z * size.z * 1.05))
    kill = [v for v in bm.verts
            if (v.co.y > 0.10 * size.y and v.co.z < 0.30 * size.z)    # face front below the hairline
            or v.co.z < -0.30 * size.z]                               # below the ears / jaw
    bmesh.ops.delete(bm, geom=kill, context="VERTS")
    me = bpy.data.meshes.new(f"{arm.name}_SkullCap")
    bm.to_mesh(me)
    bm.free()
    for poly in me.polygons:
        poly.use_smooth = True
    mat = bpy.data.materials.new(f"{arm.name}_SkullCapMat")
    mat.use_nodes = True
    b = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*color[:3], 1.0)
    b.inputs["Roughness"].default_value = 0.6
    me.materials.append(mat)
    cap = bpy.data.objects.new(f"{arm.name}_SkullCap", me)
    for col in arm.users_collection:
        col.objects.link(cap)
    cap.matrix_world = arm.matrix_world @ Matrix.Translation(c + Vector((0, -0.02 * size.y, 0.04 * size.z)))
    bpy.context.view_layer.update()
    mw = cap.matrix_world.copy()
    if arm.data.bones.get("Head"):
        cap.parent, cap.parent_type, cap.parent_bone = arm, "BONE", "Head"
    else:
        cap.parent = arm
    bpy.context.view_layer.update()
    cap.matrix_world = mw
    cap.visible_shadow = False
    return cap


def _avg_hair_color(ob):
    """Mean colour of the opaque texels (alpha > 160/255) of the hair's first image texture, x0.85."""
    import numpy as np
    for slot in ob.material_slots:
        m = slot.material
        nodes = m.node_tree.nodes if (m and m.use_nodes) else []
        img = next((n.image for n in nodes if n.type == "TEX_IMAGE" and n.image), None)
        if img and img.size[0]:
            px = np.array(img.pixels[:], dtype=np.float32).reshape(-1, 4)
            opaque = px[:, 3] > 160 / 255
            px = px[opaque] if opaque.any() else px
            return tuple(float(c) * 0.85 for c in px[:, :3].mean(axis=0))
    return (0.29, 0.19, 0.13)                                        # warm brown fallback


def add_inner_fill(hair_ob, shrink=0.965, color=None):
    """Solid shell just inside the hair (same mesh, x0.965 about its centre, flat average hair colour) so
    gaps between strands show hair colour instead of bald scalp. Shares the (linked) mesh: no extra data."""
    me = hair_ob.data
    co = [v.co for v in me.vertices]
    c = Vector([(min(v[i] for v in co) + max(v[i] for v in co)) / 2 for i in range(3)])
    fill = bpy.data.objects.new(hair_ob.name + "_Fill", me)
    for col in hair_ob.users_collection:
        col.objects.link(fill)
    fill.parent = hair_ob
    fill.matrix_parent_inverse = Matrix()
    fill.matrix_basis = Matrix.Translation(c) @ Matrix.Diagonal((shrink, shrink, shrink, 1.0)) @ Matrix.Translation(-c)
    mat = bpy.data.materials.new(hair_ob.name + "_FillMat")
    mat.use_nodes = True
    bsdf = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*(color[:3] if color else _avg_hair_color(hair_ob)), 1.0)
    bsdf.inputs["Roughness"].default_value = 0.8
    for slot in fill.material_slots:
        slot.link = "OBJECT"
        slot.material = mat
    fill.visible_shadow = False
    return fill


# Roblox R6 head attachment points (studs from head centre, Roblox axes: +Y up, character faces -Z).
HEAD_ATT = {"HairAttachment": (0, 0.6, 0), "HatAttachment": (0, 0.6, 0), "LegacyHat": (0, 0.5, 0),
            "FaceFrontAttachment": (0, 0, -0.6), "FaceCenterAttachment": (0, 0, 0)}
FRINGE_LIFT = 0.12   # studs up, keeps fringes off the eyes


def _glb_library(path):
    """Import a .glb/.gltf hair ONCE into a sibling <name>.glbhair.blend (single mesh 'GlbHair_<stem>';
    the glTF importer already converts Y-up to Z-up; origin kept = the accessory Handle)."""
    stem = os.path.splitext(os.path.basename(path))[0]
    lib = os.path.splitext(path)[0] + ".glbhair.blend"
    mname = "GlbHair_" + stem
    if os.path.exists(lib) and os.path.getmtime(lib) >= os.path.getmtime(path):
        return lib, mname
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=path)
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == "MESH"]
    if not meshes:
        raise ValueError(f"no mesh in {path}")
    import bmesh
    me = bpy.data.meshes.new(mname)
    bm = bmesh.new()
    for o in meshes:
        off = len(me.materials)
        for m in o.data.materials:
            me.materials.append(m)
        tmp = o.data.copy()
        tmp.transform(o.matrix_world)
        for poly in tmp.polygons:
            poly.material_index += off
        bm.from_mesh(tmp)
        bpy.data.meshes.remove(tmp)
    bm.to_mesh(me)
    bm.free()
    bpy.data.libraries.write(lib, {me}, fake_user=True, path_remap="ABSOLUTE")
    for o in new:
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.meshes.remove(me)
    return lib, mname


def _hair_manifest(path):
    import json
    mf = os.path.join(os.path.dirname(path), "manifest.json")
    if not os.path.isfile(mf):
        return None
    with open(mf, encoding="utf-8") as f:
        return json.load(f).get(os.path.splitext(os.path.basename(path))[0])


def attach_glb_hair(arm, path, attach=(0.0, 0.0, 0.0), attach_name="HairAttachment", offset=(0.0, 0.0, 0.0),
                    nudge=(0.0, 0.0, 0.0), inner_fill=True, color_tint=None):
    """Roblox accessory hair from a .glb in studs (e.g. via tools/fetch_assets.py), placed by attachment maths:
    handle = HEAD_ATT[attach_name] - attach + offset + nudge (+ FRINGE_LIFT up), Roblox head-space studs,
    scaled by this rig's head size (a Roblox head is 1.2 studs wide). LINKED, parented to the Head bone."""
    lib, mname = _glb_library(path)
    with bpy.data.libraries.load(lib, link=True) as (src, dst):
        dst.meshes = [mname]
    me = dst.meshes[0]
    ob = bpy.data.objects.new(f"{arm.name}_Hair", me)
    for col in arm.users_collection:
        col.objects.link(ob)
    if color_tint:
        for i, slot in enumerate(ob.material_slots):
            slot.link = "OBJECT"
            slot.material = _tint_material(me.materials[i], color_tint)
    hlo, hhi = _head_bounds(arm)
    k = (hhi - hlo).x / 1.2
    man = _hair_manifest(path)
    if man:                                          # pre-aligned UGC (assets/hair): verts already around head_center
        hx, hy, hz = man["head_center"]
        src = Vector((hx, -hz, hy))                  # glTF (x, y-up, z) -> Blender (x, -z, y)
        dst = (hlo + hhi) / 2 + Vector(nudge)
        ob.matrix_world = arm.matrix_world @ Matrix.Translation(dst) @ Matrix.Diagonal((k, k, k, 1.0)) @ Matrix.Translation(-src)
    else:
        rx, ry, rz = (HEAD_ATT[attach_name][i] - attach[i] + offset[i] + nudge[i] for i in range(3))
        ry += FRINGE_LIFT
        rel = Vector((rx, -rz, ry)) * k              # Roblox (x, y-up, -z forward) -> rig (x, +y forward, z-up)
        ob.matrix_world = arm.matrix_world @ Matrix.Translation((hlo + hhi) / 2 + rel) @ Matrix.Diagonal((k, k, k, 1.0))
    bpy.context.view_layer.update()
    mw = ob.matrix_world.copy()
    if arm.data.bones.get("Head"):
        ob.parent, ob.parent_type, ob.parent_bone = arm, "BONE", "Head"
    else:
        ob.parent = arm
    bpy.context.view_layer.update()
    ob.matrix_world = mw
    if inner_fill:
        add_inner_fill(ob)
    return ob


def hair_blocks_face(arm, hair_ob):
    """Hair vertices inside the face's eye and mouth zone (front 28 % depth, middle 52 % width,
    20-65 % head height — excludes upper forehead where bangs naturally sit). 0 = face clear."""
    hlo, hhi = _head_bounds(arm)
    c, size = (hlo + hhi) / 2, hhi - hlo
    to_rig = arm.matrix_world.inverted() @ hair_ob.matrix_world
    return sum(1 for v in hair_ob.data.vertices
               if abs((p := to_rig @ v.co).x - c.x) < 0.26 * size.x
               and p.y > hhi.y - 0.28 * size.y
               and (hlo.z + 0.20 * size.z) < p.z < (hlo.z + 0.65 * size.z))


def attach_hair(arm, hair_name=None, color_tint=None, style="messy_spiky", color=(0.12, 0.08, 0.06), inner_fill=False):
    """Catalog hair when hair_catalog.json lists hair_name (attach_hair_mesh), else the
    stylized box hair below (styles: messy_spiky, side_part, bob, beanie). inner_fill adds the scalp shell."""
    if hair_name and hair_file(hair_name):
        return attach_hair_mesh(arm, hair_name, color_tint, inner_fill=inner_fill)
    if hair_name in BOX_STYLES:
        style = hair_name
    elif hair_name:
        print(f"[attach_hair] '{hair_name}' not in {HAIR_DIR}; using box style '{style}'")
    color = color_tint or color
    hc = head_world(arm)
    s = arm.scale[0] if arm.scale[0] else 1.0
    # Head mesh top/back/sides relative to head_world (rig faces +Y, right = +X)
    if style == "side_part":
        boxes = [
            ((0.0, -0.04, 0.56), (1.34, 1.32, 0.36), (0, 0, 0)),
            ((0.0, -0.62, 0.14), (1.32, 0.24, 0.88), (0, 0, 0)),
            ((-0.62, -0.10, 0.18), (0.20, 1.15, 0.72), (0, 0, 0)),
            ((0.62, -0.10, 0.24), (0.20, 1.15, 0.58), (0, 0, 0)),
            ((0.20, 0.54, 0.56), (0.95, 0.34, 0.22), (8, -10, -12)),
            ((-0.38, 0.50, 0.58), (0.50, 0.28, 0.20), (6, 12, 10)),
        ]
    elif style == "bob":
        boxes = [
            ((0.0, -0.05, 0.56), (1.36, 1.34, 0.36), (0, 0, 0)),
            ((0.0, -0.64, -0.05), (1.36, 0.26, 1.18), (0, 0, 0)),
            ((-0.64, -0.12, -0.02), (0.22, 1.16, 1.10), (0, 0, 0)),
            ((0.64, -0.12, -0.02), (0.22, 1.16, 1.10), (0, 0, 0)),
            ((0.0, 0.58, 0.44), (1.28, 0.24, 0.28), (5, 0, 0)),
        ]
    elif style == "beanie":
        boxes = [
            ((0.0, 0.0, 0.62), (1.30, 1.30, 0.46), (0, 0, 0)),
            ((0.0, 0.0, 0.38), (1.40, 1.40, 0.24), (0, 0, 0)),
            ((0.0, 0.0, 0.88), (0.34, 0.34, 0.26), (0, 0, 0)),
        ]
    else:  # messy_spiky
        boxes = [
            ((0.0, -0.06, 0.54), (1.32, 1.28, 0.34), (0, 0, 0)),
            ((0.0, -0.62, 0.14), (1.30, 0.22, 0.84), (0, 0, 0)),
            ((-0.62, -0.14, 0.22), (0.18, 1.05, 0.62), (0, 0, 0)),
            ((0.62, -0.14, 0.22), (0.18, 1.05, 0.62), (0, 0, 0)),
            ((0.0, 0.32, 0.74), (0.42, 0.48, 0.34), (-22, 0, 0)),
            ((-0.36, 0.20, 0.72), (0.36, 0.44, 0.32), (-15, -20, 14)),
            ((0.36, 0.20, 0.72), (0.36, 0.44, 0.32), (-15, 20, -14)),
            ((0.0, -0.18, 0.76), (0.50, 0.50, 0.34), (18, 0, 0)),
        ]
    # Transform local hair boxes into rig-facing world space at head_world
    fwd = forward(arm)
    yaw = math.atan2(fwd.y, fwd.x) - math.pi / 2
    rot_z = Matrix.Rotation(yaw, 4, "Z")
    scaled = [
        (hc + (rot_z @ Vector(c)) * s, (sz[0] * s, sz[1] * s, sz[2] * s), (r[0], r[1], r[2] + math.degrees(yaw)))
        for c, sz, r in boxes
    ]
    me = _join_boxes(f"{arm.name}_Hair", scaled)
    me.materials.append(_hair_material(f"{arm.name}_HairMat", color))
    ob = bpy.data.objects.new(f"{arm.name}_Hair", me)
    for col in arm.users_collection:
        col.objects.link(ob)
    b = arm.data.bones.get("Head")
    if b:
        ob.parent = arm
        ob.parent_type = "BONE"
        ob.parent_bone = "Head"
        ob.matrix_parent_inverse = (arm.matrix_world @ b.matrix_local @ Matrix.Translation((0, b.length, 0))).inverted()
    else:
        ob.parent = arm
        ob.matrix_parent_inverse = arm.matrix_world.inverted()
    return ob


# ---------------------------------------------------------------- patterned 585x559 outfits
def make_outfit_textures(style, out_dir, primary=(0.18, 0.30, 0.55), accent=(0.88, 0.88, 0.92),
                         pants_color=(0.14, 0.16, 0.24)):
    """Generate crisp 585x559 Roblox shirt & pants PNGs (hoodies, graphic tees, jeans/sneakers)
    using Blender's built-in numpy + bpy.data.images (zero external PIL dependency)."""
    import numpy as np
    os.makedirs(out_dir, exist_ok=True)
    p_col = (*primary[:3], 1.0)
    a_col = (*accent[:3], 1.0)
    leg_col = (*pants_color[:3], 1.0)
    dark_p = (*(max(0.0, v * 0.65) for v in primary[:3]), 1.0)
    dark_leg = (*(max(0.0, v * 0.62) for v in pants_color[:3]), 1.0)

    def _fill(buf, x0, y0, w, h, col):
        # top-left image coords -> numpy bottom-up (row 0 = bottom)
        r0, r1 = max(0, TH - (y0 + h)), min(TH, TH - y0)
        c0, c1 = max(0, x0), min(TW, x0 + w)
        if r1 > r0 and c1 > c0:
            buf[r0:r1, c0:c1] = col

    def _save_buf(buf, path):
        img = bpy.data.images.new("_tmp_outfit", width=TW, height=TH, alpha=True)
        img.pixels.foreach_set(buf.ravel())
        img.filepath_raw = path
        img.file_format = "PNG"
        img.save()
        bpy.data.images.remove(img)

    # --- Shirt PNG (585x559) ---
    sh = np.zeros((TH, TW, 4), dtype=np.float32)
    for x, y, w, h in TEMPLATE["torso"].values():          # 3 px bleed: no skin-coloured sliver at the waist seam
        _fill(sh, x - 3, y - 3, w + 6, h + 6, p_col)
    for arm_key in ("right", "left"):
        for x, y, w, h in TEMPLATE[arm_key].values():
            if style in ("graphic_tee", "plain_tee", "polo", "band_tee"):       # short sleeves
                _fill(sh, x, y, w, int(h * 0.42), p_col)
                _fill(sh, x, y + int(h * 0.36), w, int(h * 0.06), a_col if style != "plain_tee" else dark_p)
            else:
                _fill(sh, x, y, w, int(h * 0.84), p_col)
                _fill(sh, x, y + int(h * 0.74), w, int(h * 0.10), dark_p)
                if style == "striped_hoodie":
                    _fill(sh, x, y + int(h * 0.28), w, int(h * 0.10), a_col)
                    _fill(sh, x, y + int(h * 0.46), w, int(h * 0.08), a_col)
    fx, fy, fw, fh = TEMPLATE["torso"]["F"]
    if style == "striped_hoodie":
        _fill(sh, fx + 22, fy + 82, fw - 44, fh - 88, dark_p)
        _fill(sh, fx + 50, fy + 6, 4, 42, a_col)
        _fill(sh, fx + 74, fy + 6, 4, 42, a_col)
        _fill(sh, fx, fy + fh - 12, fw, 12, dark_p)
    elif style == "graphic_tee":
        _fill(sh, fx + 44, fy, 40, 8, a_col)
    elif style == "polo":                                          # collar + 2-button placket
        _fill(sh, fx + 34, fy, 60, 12, a_col)
        _fill(sh, fx + 60, fy + 12, 8, 30, dark_p)
    elif style == "band_tee":                                      # wide chest band + thin stripe
        _fill(sh, fx, fy + 44, fw, 26, a_col)
        _fill(sh, fx, fy + 76, fw, 6, dark_p)
    elif style == "jacket_open":                                   # open jacket over a contrasting tee
        _fill(sh, fx + 40, fy, 48, fh, a_col)
        _fill(sh, fx + 38, fy, 3, fh, dark_p)
        _fill(sh, fx + 87, fy, 3, fh, dark_p)
    shirt_path = os.path.abspath(os.path.join(out_dir, f"shirt_{style}.png"))
    _save_buf(sh, shirt_path)

    # --- Pants PNG (585x559) ---
    pa = np.zeros((TH, TW, 4), dtype=np.float32)
    for x, y, w, h in TEMPLATE["torso"].values():
        _fill(pa, x, y + int(h * 0.85), w, int(h * 0.15), dark_leg)
    for arm_key in ("right", "left"):
        for x, y, w, h in TEMPLATE[arm_key].values():
            _fill(pa, x - 3, y - 3, w + 6, int(h * 0.86) + 3, leg_col)
            _fill(pa, x + w // 2 - 1, y + 6, 2, int(h * 0.78), dark_leg)
            _fill(pa, x, y + int(h * 0.86), w, int(h * 0.14), (0.14, 0.14, 0.16, 1.0))
            _fill(pa, x, y + h - 6, w, 6, (0.88, 0.88, 0.90, 1.0))
    pants_path = os.path.abspath(os.path.join(out_dir, f"pants_{style}.png"))
    _save_buf(pa, pants_path)
    return shirt_path, pants_path


# ---------------------------------------------------------------- living animation helpers
def _yaw_at(arm, frame):
    fc = find_fcurve(arm.animation_data.action, "rotation_euler", index=2) if arm.animation_data and arm.animation_data.action else None
    return fc.evaluate(frame) if fc else arm.rotation_euler.z


def _key_yaw(arm, frame, yaw, interpolation="BEZIER"):
    arm.rotation_euler.z = yaw
    arm.keyframe_insert("rotation_euler", index=2, frame=frame)
    fc = find_fcurve(arm.animation_data.action, "rotation_euler", index=2)
    for k in fc.keyframe_points:
        if int(round(k.co.x)) == frame:
            k.interpolation = interpolation


def face_target(arm, target_xy, frame, head_pitch_deg=0.0, turn_frames=5):
    """Turn the character (+Y forward) toward target_xy: a smooth turn over turn_frames (4-6 reads natural)
    starting at frame, the short way round. turn_frames=0 snaps. Don't force CONSTANT on yaw keys afterwards."""
    dx = target_xy[0] - arm.location.x
    dy = target_xy[1] - arm.location.y
    if abs(dx) > 1e-4 or abs(dy) > 1e-4:
        cur = _yaw_at(arm, frame)
        goal = math.atan2(-dx, dy)
        goal = cur + (goal - cur + math.pi) % (2 * math.pi) - math.pi      # shortest way round
        if turn_frames and abs(goal - cur) > math.radians(2):
            _key_yaw(arm, frame, cur)
            _key_yaw(arm, frame + turn_frames, goal)
        else:
            _key_yaw(arm, frame, goal)
    if head_pitch_deg:
        pose(arm, frame, bones={"Head": (head_pitch_deg, 0, 0)})


def animate_walk(arm, start_frame, end_frame, start_pos, end_pos, run=False, auto_face=True, bob=None):
    """Walk/run from start_pos to end_pos at CONSTANT speed (LINEAR root), with a real step cycle:
    contact (legs split, body low) -> passing (legs together, body high) -> contact (other leg).
    Body bob keys the armature Z (back to 0 at the end). auto_face turns toward the path first."""
    dx, dy = end_pos[0] - start_pos[0], end_pos[1] - start_pos[1]
    if auto_face and (abs(dx) > 1e-4 or abs(dy) > 1e-4):
        cur = _yaw_at(arm, start_frame)
        goal = math.atan2(-dx, dy)
        goal = cur + (goal - cur + math.pi) % (2 * math.pi) - math.pi
        _key_yaw(arm, start_frame, goal)
    if end_frame <= start_frame:
        pose(arm, start_frame, preset="idle", xy=end_pos)
        return
    half = 6 if run else 9                     # frames per step (contact -> next contact)
    leg_amp = 40.0 if run else 28.0
    arm_amp = 36.0 if run else 22.0
    elbow = 40.0 if run else 14.0          # Lowerarm X + bends the elbow (negatives are clamped to 0)
    lean = -10.0 if run else -3.0          # Uppertorso X - = lean forward
    bob = (0.22 if run else 0.12) if bob is None else bob
    arm.location.z = 0.0
    arm.keyframe_insert("location", index=2, frame=start_frame)
    fr, sgn = start_frame, 1.0
    while fr < end_frame:
        pose(arm, fr, bones={                                        # contact: legs split, body low
            "Uppertorso": (lean, 0, sgn * 3.0),
            "Upperleg.R": (sgn * leg_amp, 0, 0), "Upperleg.L": (-sgn * leg_amp, 0, 0),
            "Upperarm.R": (-sgn * arm_amp, 0, 2), "Upperarm.L": (sgn * arm_amp, 0, -2),
            "Lowerarm.R": (elbow, 0, 0), "Lowerarm.L": (elbow, 0, 0)})
        arm.location.z = 0.0
        arm.keyframe_insert("location", index=2, frame=fr)
        mid = fr + half // 2
        if mid < end_frame:                                          # passing: legs together, body high
            pose(arm, mid, bones={
                "Uppertorso": (lean, 0, 0),
                "Upperleg.R": (0, 0, 0), "Upperleg.L": (0, 0, 0),
                "Upperarm.R": (0, 0, 2), "Upperarm.L": (0, 0, -2),
                "Lowerarm.R": (elbow, 0, 0), "Lowerarm.L": (elbow, 0, 0)})
            arm.location.z = bob
            arm.keyframe_insert("location", index=2, frame=mid)
        fr += half
        sgn = -sgn
    pose(arm, end_frame, preset="idle")
    arm.location.z = 0.0
    arm.keyframe_insert("location", index=2, frame=end_frame)
    for f, (x, y) in ((start_frame, start_pos), (end_frame, end_pos)):   # root: 2 keys, LINEAR = constant speed
        arm.location.x, arm.location.y = x, y
        arm.keyframe_insert("location", index=0, frame=f)
        arm.keyframe_insert("location", index=1, frame=f)
    act = arm.animation_data.action
    for i in (0, 1):
        fc = find_fcurve(act, "location", index=i)
        for k in list(fc.keyframe_points):
            if start_frame < k.co.x < end_frame:                     # drop stray root keys inside the walk
                fc.keyframe_points.remove(k)
        for k in fc.keyframe_points:
            if int(round(k.co.x)) == start_frame:
                k.interpolation = "LINEAR"


def animate_wave(arm, start_frame, end_frame, xy=None, period=10, swing_deg=28.0):
    """Raised right arm with the FOREARM oscillating side to side (a real wave, not a held pose)."""
    pose(arm, start_frame, preset="wave", xy=xy)
    ux, uy, uz = POSES["wave"]["Upperarm.R"]
    fr, sgn = start_frame + period // 2, 1.0
    while fr < end_frame:      # R6 arms are one block: sway the whole arm a little AND swing the forearm
        pose(arm, fr, bones={"Upperarm.R": (ux, uy, uz + sgn * swing_deg * 0.55), "Lowerarm.R": (-15, 0, sgn * swing_deg)})
        fr += period // 2
        sgn = -sgn
    pose(arm, end_frame, bones={"Upperarm.R": POSES["wave"]["Upperarm.R"], "Lowerarm.R": POSES["wave"]["Lowerarm.R"]})


def animate_idle_talk(arm, start_frame, end_frame, speaking=True, head_turn_deg=0.0, preserve_arms=False):
    """V7.3: arms rest in REST_ARMS (relaxed hang, never an inverted-V A-pose); listeners keep breathing/swaying.
    Subtle breathing, head glances (Head bone, never Head.001), and optional talking arm gestures.
    When preserve_arms=True, only Head & Uppertorso are keyed so explicit poses (wave/point/block/etc.) stay intact."""
    if end_frame <= start_frame:
        return
    span = max(1, end_frame - start_frame)
    mid = start_frame + span // 2
    q1 = start_frame + span // 3
    q2 = start_frame + (2 * span) // 3
    if speaking and not preserve_arms:
        pose(arm, start_frame, bones={"Head": (0, head_turn_deg, 0), "Upperarm.R": (22, 0, -4), "Lowerarm.R": (-32, 0, 0), "Upperarm.L": (4, 0, -2), "Lowerarm.L": (-10, 0, 0), "Uppertorso": (2, 0, 0)})
        pose(arm, q1, bones={"Head": (4, head_turn_deg * 0.5, 0), "Upperarm.R": (42, 0, -8), "Lowerarm.R": (-48, 0, 0), "Upperarm.L": (18, 0, 4), "Lowerarm.L": (-18, 0, 0), "Uppertorso": (-2, 0, 0)})
        pose(arm, q2, bones={"Head": (-3, -head_turn_deg * 0.4, 0), "Upperarm.R": (26, 0, -4), "Lowerarm.R": (-28, 0, 0), "Upperarm.L": (32, 0, 6), "Lowerarm.L": (-28, 0, 0), "Uppertorso": (2, 0, 0)})
        pose(arm, end_frame, bones={"Head": (0, 0, 0), "Uppertorso": (0, 0, 0)} | REST_ARMS)
    else:
        rest = {} if preserve_arms else REST_ARMS
        pose(arm, start_frame, bones={"Head": (0, head_turn_deg, 0), "Uppertorso": (1.5, 0, 0)} | rest)
        pose(arm, mid, bones={"Head": (-2, head_turn_deg * 0.6, 0), "Uppertorso": (-1.5, 0, 1.5)} | rest)
        pose(arm, end_frame, bones={"Head": (0, 0, 0), "Uppertorso": (0, 0, 0)} | rest)
        fr, sgn = start_frame + 24, 1.0          # listeners keep breathing / shifting weight every ~1 s
        while fr < end_frame - 6:
            if fr != mid:
                pose(arm, fr, bones={"Uppertorso": (1.2 * sgn, 0, 1.5 * sgn)})
            fr += 24
            sgn = -sgn


def animate_recoil(arm, frame, intensity=1.0):
    """Quick lean-back + arms-up flinch on shock/scare beats."""
    pose(arm, frame, bones={"Uppertorso": (0, 0, 0), "Head": (0, 0, 0), "Upperarm.R": (0, 0, 0), "Upperarm.L": (0, 0, 0)})
    pose(arm, frame + 5, bones={
        "Uppertorso": (12 * intensity, 0, 0),
        "Head": (12 * intensity, 0, 0),
        "Upperarm.R": (58 * intensity, 0, -32 * intensity),
        "Upperarm.L": (58 * intensity, 0, 32 * intensity),
        "Lowerarm.R": (35, 0, 0),
        "Lowerarm.L": (35, 0, 0),
    })
    pose(arm, frame + 16, bones={
        "Uppertorso": (5 * intensity, 0, 0),
        "Head": (5 * intensity, 0, 0),
        "Upperarm.R": (28 * intensity, 0, -15),
        "Upperarm.L": (28 * intensity, 0, 15),
        "Lowerarm.R": (20, 0, 0),
        "Lowerarm.L": (20, 0, 0),
    })



# ---------------------------------------------------------------- V7.3 physical acting presets
# Sign facts (verified by side renders, V7.3.1): Head/Uppertorso X - = pitch FORWARD (look down / lean in), + = back.
# Upperarm/Upperleg X + = swing forward. Lowerarm X is limited to 0..125 (+ = elbow bends forward; negatives do
# nothing); Lowerleg X is limited to -125..0 (- = knee bends). Lowerarm Z is locked: fold arms inward by rolling
# the Upperarm on Y.
# R6 shoulders are tucked into the torso: any Z (sideways) rotation on a RAISED arm (X > ~45) clips the torso box,
# so raised poses keep Z = 0 (lean sideways with Uppertorso Y instead).
REST_ARMS = {"Upperarm.R": (3, 0, 3), "Upperarm.L": (3, 0, -3), "Lowerarm.R": (8, 0, 0), "Lowerarm.L": (8, 0, 0)}
ACT_BONES = ("Uppertorso", "Head", "Upperarm.R", "Upperarm.L", "Lowerarm.R", "Lowerarm.L", "Upperleg.R", "Upperleg.L",
             "Lowerleg.R", "Lowerleg.L")
NEUTRAL = {b: (0, 0, 0) for b in ACT_BONES} | REST_ARMS


def _min_z(arm, frame, legs_only=True):
    """Lowest evaluated leg vertex at frame (what qa_gate's floor check measures; legs_only=False = whole body)."""
    bpy.context.scene.frame_set(frame)
    dg = bpy.context.evaluated_depsgraph_get()
    zmin = math.inf
    for o in body_parts(arm):
        if legs_only and "Leg" not in o.name:
            continue
        e = o.evaluated_get(dg)
        me = e.to_mesh()
        zmin = min([zmin] + [(e.matrix_world @ v.co).z for v in me.vertices])
        e.to_mesh_clear()
    return zmin


def _key_root(arm, frame, z=None, pitch=None, roll=None):
    if z is not None:
        arm.location.z = z
        arm.keyframe_insert("location", index=2, frame=frame)
    for i, v in ((0, pitch), (1, roll)):
        if v is not None:
            arm.rotation_euler[i] = math.radians(v)
            arm.keyframe_insert("rotation_euler", index=i, frame=frame)


def _root_z(arm, frame):
    act = arm.animation_data.action if arm.animation_data else None
    fc = find_fcurve(act, "location", index=2) if act else None
    return fc.evaluate(frame) if fc else arm.location.z


def _ground(arm, frames):
    """Key root Z at each frame so the lowest body point touches Z=0 (no sinking/floating after the body pitches).
    Two passes: the first key changes the curve between frames, the second settles it."""
    for _ in range(2):
        for fr in frames:
            _key_root(arm, fr, z=_root_z(arm, fr) - _min_z(arm, fr))


def _act(arm, f0, f1, keys, ground=False):
    """keys = [(t 0..1, bones, root{z,pitch,roll} or None)] -> pose keys between f0 and f1."""
    frames = []
    for t, bones, root in keys:
        fr = round(f0 + t * (f1 - f0))
        pose(arm, fr, bones=bones)
        if root:
            _key_root(arm, fr, **root)
        frames.append(fr)
    if ground:
        _ground(arm, range(f0, f1 + 1, 2))
    return frames


def look_at_actor(arm, target_arm, f0, ease_frames=6, head_only=False):
    """Eye-line: turn toward another actor over ease_frames (head_only = a glance, body stays)."""
    t = target_arm.matrix_world.translation
    if not head_only:
        return face_target(arm, (t.x, t.y), f0, turn_frames=ease_frames)
    d = arm.matrix_world.inverted() @ t
    yaw = max(-45.0, min(45.0, math.degrees(math.atan2(-d.x, d.y))))
    pose(arm, f0, bones={"Head": (0, 0, 0)})
    pose(arm, f0 + ease_frames, bones={"Head": (0, yaw, 0)})


CROSS = {"Upperarm.R": (35, -70, 0), "Lowerarm.R": (110, 0, 0), "Upperarm.L": (40, 70, 0), "Lowerarm.L": (110, 0, 0),
         "Head": (6, 0, 0), "Uppertorso": (3, 0, 0)}     # upper-arm Y roll turns the elbow bend inward across the chest


def animate_cross_arms(arm, f0, f1):
    """Folded arms (annoyed / tsundere): forearms stacked IN FRONT of the chest, never through it."""
    t = 0.25 if f1 - f0 > 16 else 0.5
    _act(arm, f0, f1, [(0, REST_ARMS, None), (t, CROSS, None), (1, CROSS | {"Head": (2, 6, 0)}, None)])


def animate_crouch_pickup(arm, f0, f1, prop=None):
    """Knee bend + torso fold + reach, then stand. prop (optional) is grabbed at the bottom and stays parented."""
    low = {"Upperleg.R": (70, 0, 0), "Upperleg.L": (70, 0, 0), "Lowerleg.R": (-95, 0, 0), "Lowerleg.L": (-95, 0, 0),
           "Uppertorso": (-35, 0, 0), "Head": (-10, 0, 0), "Upperarm.R": (70, 0, 0), "Lowerarm.R": (10, 0, 0),
           "Upperarm.L": (20, 0, -4), "Lowerarm.L": (20, 0, 0)}
    up = NEUTRAL | {"Upperarm.R": (55, 0, -6), "Lowerarm.R": (60, 0, 0)}
    frames = _act(arm, f0, f1, [(0, NEUTRAL, None), (0.4, low, None), (0.55, low, None), (1, up, None)], ground=True)
    if prop is not None:
        attach_prop(arm, prop, frames[1], hand="R")
    return frames


def _grip_group(arm, hand="R"):
    """Vertex group 'PropGrip' on the arm mesh = its hand end (lowest 12% in rest pose). Constraints that target it
    follow the DEFORMED hand (the R6 Hand bones do not sit on the visible hand)."""
    ob = part(arm, "Right Arm" if hand == "R" else "Left Arm")
    vg = ob.vertex_groups.get("PropGrip")
    if vg is None:
        zs = [v.co.z for v in ob.data.vertices]
        lo, hi = min(zs), max(zs)
        vg = ob.vertex_groups.new(name="PropGrip")
        vg.add([v.index for v in ob.data.vertices if v.co.z <= lo + 0.12 * (hi - lo)], 1.0, "REPLACE")
    return ob


def attach_prop(arm, prop, frame, hand="R"):
    """Continuous parenting: from `frame` the prop SNAPS into the visible hand (Copy Location onto the deformed
    hand-end vertices) and travels with it; before `frame` it stays where it was (influence keyed 0 -> 1).
    Calling it again for the same actor reuses the grip (never stacks). Rotation stays the prop's own, so
    inspect/flip keys still work."""
    ob = _grip_group(arm, hand)
    c = next((k for k in prop.constraints if k.type == "COPY_LOCATION" and k.target == ob), None)
    if c is not None:
        return c
    c = prop.constraints.new("COPY_LOCATION")
    c.name = f"grip_{arm.name}"
    c.target, c.subtarget = ob, "PropGrip"
    for fr, v in ((frame - 1, 0.0), (frame, 1.0)):
        c.influence = v
        c.keyframe_insert("influence", frame=fr)
    return c


def animate_fall_flat(arm, f0, f1):
    """Slapstick faceplant: trip, pitch forward onto the floor, small impact bounce, lie there."""
    fr = f0 + max(4, (f1 - f0) // 3)
    trip = {"Upperarm.R": (60, 0, 0), "Upperarm.L": (60, 0, 0), "Upperleg.R": (-25, 0, 0), "Head": (-15, 0, 0)}
    flat = {"Upperarm.R": (170, 0, 0), "Upperarm.L": (170, 0, 0), "Upperleg.R": (0, 0, 0), "Head": (25, 0, 0)}
    pose(arm, f0, bones=NEUTRAL)
    _key_root(arm, f0, z=0.0, pitch=0)
    pose(arm, f0 + 3, bones=trip)
    _key_root(arm, f0 + 3, pitch=-15)
    pose(arm, fr, bones=flat)
    _key_root(arm, fr, pitch=-90)
    _ground(arm, range(f0, fr + 1))
    zf = _root_z(arm, fr)
    _key_root(arm, min(f1, fr + 3), z=zf + 0.3, pitch=-84)
    _key_root(arm, min(f1, fr + 6), z=zf, pitch=-90)
    _key_root(arm, f1, z=zf, pitch=-90)


def animate_lie_down(arm, f0, f1, face_up=True):
    """Lie on the back (sleepover / collapse). Rotates about the feet, then grounds the body."""
    p = 90 if face_up else -90
    lie = NEUTRAL | {"Upperarm.R": (0, 0, -8), "Upperarm.L": (0, 0, 8), "Head": (-8 if face_up else 8, 0, 0)}
    fr = f0 + max(6, (f1 - f0) // 3)
    _act(arm, f0, f1, [(0, NEUTRAL, {"pitch": 0}), ((fr - f0) / max(1, f1 - f0), lie, {"pitch": p}), (1, lie, {"pitch": p})])
    _ground(arm, range(f0, f1 + 1))


def animate_sit_floor(arm, f0, f1):
    """Sit on the floor: legs forward, torso upright, hands on knees."""
    sit = {"Upperleg.R": (88, 0, 0), "Upperleg.L": (88, 0, 0), "Lowerleg.R": (0, 0, 0), "Lowerleg.L": (0, 0, 0),
           "Uppertorso": (4, 0, 0), "Upperarm.R": (40, 0, 4), "Upperarm.L": (40, 0, -4), "Lowerarm.R": (20, 0, 0),
           "Lowerarm.L": (20, 0, 0), "Head": (0, 0, 0)}
    return _act(arm, f0, f1, [(0, NEUTRAL, None), (0.35, sit, None), (1, sit | {"Head": (4, 8, 0)}, None)], ground=True)


def animate_crawl(arm, f0, f1, start_xy, end_xy):
    """Prone crawl (under beds/tables): body pitched flat, alternating arm/leg strokes, root slides LINEAR."""
    dx, dy = end_xy[0] - start_xy[0], end_xy[1] - start_xy[1]
    _key_yaw(arm, f0, math.atan2(-dx, dy))
    fr, sgn, frames = f0, 1.0, []
    while fr <= f1:
        pose(arm, fr, bones={"Upperarm.R": (150 + sgn * 25, 0, 0), "Upperarm.L": (150 - sgn * 25, 0, 0),
                             "Upperleg.R": (sgn * 18, 0, 0), "Upperleg.L": (-sgn * 18, 0, 0), "Head": (35, 0, 0),
                             "Lowerarm.R": (0, 0, 0), "Lowerarm.L": (0, 0, 0)})
        _key_root(arm, fr, pitch=-90)
        frames.append(fr)
        fr += 8
        sgn = -sgn
    for f, (x, y) in ((f0, start_xy), (f1, end_xy)):
        arm.location.x, arm.location.y = x, y
        arm.keyframe_insert("location", index=0, frame=f)
        arm.keyframe_insert("location", index=1, frame=f)
    for i in (0, 1):
        for k in find_fcurve(arm.animation_data.action, "location", index=i).keyframe_points:
            if int(round(k.co.x)) == f0:
                k.interpolation = "LINEAR"
    _ground(arm, range(f0, f1 + 1, 2))


def animate_panic_run(arm, f0, f1, start_xy, end_xy):
    """Exaggerated arm-pumping sprint: run cycle + big arm swing + pelvis bob + forward lean."""
    animate_walk(arm, f0, f1, start_xy, end_xy, run=True, bob=0.32)
    fr, sgn = f0, 1.0
    while fr < f1:
        pose(arm, fr, bones={"Upperarm.R": (-sgn * 70, 0, -10), "Upperarm.L": (sgn * 70, 0, 10),
                             "Lowerarm.R": (75, 0, 0), "Lowerarm.L": (75, 0, 0), "Uppertorso": (-16, 0, sgn * 4),
                             "Head": (-10, 0, 0)})
        fr += 6
        sgn = -sgn


def animate_lean_shoulder(arm, f0, f1, side=1):
    """Lean the head onto a neighbour's shoulder (side=1 -> character's right)."""
    lean = {"Uppertorso": (-4, 0, -8 * side), "Head": (6, 0, -22 * side)}
    _act(arm, f0, f1, [(0, {"Uppertorso": (0, 0, 0), "Head": (0, 0, 0)}, None), (0.4, lean, None), (1, lean, None)])


def animate_head_on_desk(arm, f0, f1):
    """Embarrassed/defeated: whole body tips forward, forearms folded on the desk, head drops onto them.
    (A root pitch tips the whole body, legs included, so it reads at any camera angle.)"""
    down = {"Upperarm.R": (74, 0, 0), "Lowerarm.R": (95, 0, 0), "Upperarm.L": (80, 0, 0), "Lowerarm.L": (95, 0, 0),
            "Head": (-28, 0, 0)}
    _act(arm, f0, f1, [(0, NEUTRAL, {"pitch": 0}), (0.3, down, {"pitch": -22}), (0.65, down | {"Head": (-32, 0, 0)}, {"pitch": -24}),
                       (1, down, {"pitch": -22})], ground=True)


def animate_peek_window(arm, f0, f1):
    """Sneaky peek: slight crouch, lean sideways, head pops out, hands up on the frame."""
    peek = {"Uppertorso": (-10, 10, 0), "Head": (-6, 14, 10), "Upperarm.R": (70, 0, 0), "Lowerarm.R": (40, 0, 0),
            "Upperarm.L": (70, 0, 0), "Lowerarm.L": (40, 0, 0), "Upperleg.R": (20, 0, 0), "Upperleg.L": (20, 0, 0),
            "Lowerleg.R": (-30, 0, 0), "Lowerleg.L": (-30, 0, 0)}
    return _act(arm, f0, f1, [(0, NEUTRAL, None), (0.35, peek, None), (0.7, peek | {"Head": (-6, 18, 12)}, None),
                              (1, peek, None)], ground=True)


def animate_grab_sleeve(arm, target_arm, f0, f1):
    """Turn to the other actor and tug their sleeve twice."""
    look_at_actor(arm, target_arm, f0, ease_frames=5)
    reach = {"Upperarm.R": (75, 0, 4), "Lowerarm.R": (12, 0, 0), "Head": (-4, 0, 0)}
    tug = {"Upperarm.R": (62, 0, 4), "Lowerarm.R": (30, 0, 0), "Head": (-8, 0, 0)}
    _act(arm, f0 + 5, f1, [(0, REST_ARMS, None), (0.3, reach, None), (0.5, tug, None), (0.7, reach, None), (1, tug, None)])


def animate_drink_prop(arm, prop, f0, f1):
    """Raise a held bottle to the mouth, tilt the head back, lower it. Prop parented to the right forearm."""
    attach_prop(arm, prop, f0, hand="R")
    hold = {"Upperarm.R": (55, 0, -6), "Lowerarm.R": (60, 0, 0), "Head": (0, 0, 0)}
    sip = {"Upperarm.R": (100, 0, 0), "Lowerarm.R": (100, 0, 0), "Head": (22, 0, 0)}      # Head +X = chin up
    _act(arm, f0, f1, [(0, hold, None), (0.3, sip, None), (0.7, sip, None), (1, hold, None)])


def animate_inspect_prop_flip(arm, prop, f0, f1):
    """Hold a note/bottle up to the face and flip it 180 deg to reveal its back label."""
    attach_prop(arm, prop, f0, hand="R")
    up = {"Upperarm.R": (80, 0, -8), "Lowerarm.R": (55, 0, 0), "Head": (-6, 0, 0)}
    _act(arm, f0, f1, [(0, REST_ARMS, None), (0.25, up, None), (1, up | {"Head": (-6, 4, 0)}, None)])
    a, b = round(f0 + 0.45 * (f1 - f0)), round(f0 + 0.75 * (f1 - f0))
    z0 = prop.rotation_euler.z
    for fr, z in ((a, z0), (b, z0 + math.pi)):
        prop.rotation_euler.z = z
        prop.keyframe_insert("rotation_euler", index=2, frame=fr)


# ---------------------------------------------------------------- V7.3 full-episode lip-sync
MOOD_VISEMES = {          # emotion-locked lip-sync: spoken frames only ever use these mouths
    "sad": ("sad", "o", "a"),
    "scared": ("o", "wide", "s"),
    "angry": ("wide", "a", "s", "e"),
    "happy": ("e", "a", "o", "s", "wide"),
}
_NEAREST = {"s": "o", "a": "o", "e": "a", "o": "a", "wide": "a"}


def mood_viseme(shape, mood):
    """Map one talk shape into the mood's allowed pool ('closed' passes through -> rest mouth)."""
    pool = MOOD_VISEMES.get(mood)
    if not pool or shape == "closed" or shape in pool:
        return shape
    alt = _NEAREST.get(shape, "a")
    return alt if alt in pool else pool[0]


def apply_dialogue_lipsync(cast, mouth_json, speaker_ranges, mood=None, fps=24):
    """Full-episode active-speaker lip-sync in one call.
    cast = {"Mia": arm, ...}; speaker_ranges = [(speaker, start_sec, end_sec), ...] or a path to a JSON list of
    {"speaker", "start", "end"} (narration_segments.json / cuts.json); mood = "sad" or {"Mia": "sad"}.
    Every actor talks on every one of its lines and rests otherwise. Returns {name: mouth keys}."""
    import json
    from .lipsync_dsp import talk_frame
    if isinstance(speaker_ranges, (str, os.PathLike)):
        with open(speaker_ranges, encoding="utf-8") as f:
            speaker_ranges = [(r["speaker"], r["start"], r["end"]) for r in json.load(f)]
    with open(mouth_json, encoding="utf-8") as f:
        frames = json.load(f)["frames"]
    out = {}
    for name, arm in cast.items():
        m = mood.get(name) if isinstance(mood, dict) else mood
        rest = "sad" if m == "sad" else arm.get("face_rest", "closed")
        sched, last = [(0, rest)], rest
        for s, a, b in speaker_ranges:
            if s != name:
                continue
            f0, f1 = round(a * fps), min(round(b * fps), len(frames) - 1)
            for fr in range(max(0, f0), f1 + 1):
                shape = mood_viseme(talk_frame(*frames[fr]), m)
                shape = rest if shape == "closed" else shape
                if shape != last:
                    sched.append((fr, shape))
                    last = shape
            if last != rest:
                sched.append((f1 + 1, rest))
                last = rest
        mouth_schedule(arm, sched)
        out[name] = len(sched)
    return out


def hair_chest_clear(arm, hair_ob, margin=0.06, max_push=0.6, falloff=0.9):
    """Long front hair (girl_long...) must not pass through the chest. VERTEX-level: the crown/top/back stay anchored
    on the head; only the hanging FRONT strands below the jaw are pushed forward along the rig's forward axis, eased
    in over `falloff` studs below the jawline. The mesh is made local first (catalog hair is linked).
    Returns the push in studs (0 = already clear)."""
    bpy.context.view_layer.update()
    torso = part(arm, "Torso")
    inv = arm.matrix_world.inverted()
    tp = [inv @ torso.matrix_world @ Vector(c) for c in torso.bound_box]
    front, back = max(p.y for p in tp), min(p.y for p in tp)
    half_w = max(abs(p.x) for p in tp)
    hlo, _ = _head_bounds(arm)
    jaw = hlo.z                                                      # head bottom: everything above stays put
    to_rig = inv @ hair_ob.matrix_world
    me = hair_ob.data
    pts = [to_rig @ v.co for v in me.vertices]
    need = 0.0
    for p in pts:
        if p.z < jaw and abs(p.x) < half_w and back < p.y < front + margin:
            need = max(need, front + margin - p.y)
    if need <= 0:
        return 0.0
    need = min(need, max_push)
    if me.library:                                                   # linked catalog mesh -> local copy we may edit
        me = me.copy()
        hair_ob.data = me
        for c in hair_ob.children:
            if c.name.endswith("_Fill"):
                c.data = me
    back_to_mesh = to_rig.inverted().to_3x3()
    mid_y = (front + back) / 2
    for v, p in zip(me.vertices, pts):
        if p.z >= jaw or p.y < mid_y:                                # crown/back/top untouched
            continue
        w = min(1.0, (jaw - p.z) / falloff)
        w = w * w * (3 - 2 * w)                                      # smoothstep from the jawline down
        v.co += back_to_mesh @ Vector((0.0, need * w, 0.0))
    me.update()
    return round(need, 3)
