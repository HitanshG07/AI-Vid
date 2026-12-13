"""
Studverse V9 starter kit: builds every Episode 1 .glb from scratch (Blender 4.2 LTS, no external files).

    blender --background --python studverse_v9/blender/build_starter_kit.py

Outputs into studverse_v9/assets/:
  (characters: build_roblox_cast.py, on the Roblox Starter Rigs)
  animations/animations_bank.glb               skeleton + 8 action clips
  hubs/hub_anchor4_ep01.glb                    store + seam, CAM_* / MARK_* / PROP_* / LIGHT_* / COL_* nodes
  parcels/parcel_canyon.glb                    layered red-rock canyon
  props/stew_pot.glb, chipped_mug.glb, notice_board.glb, metal_toy.glb

Conventions (match engine/rig_controller.js):
  * Layout numbers are Three.js/glTF coordinates (Y up, +Z = character front); T() converts to Blender (Z up, -Y front).
  * Every bone points straight up with roll 0, so glTF rest rotations are identity and one bank drives the whole cast.
  * Euler poses are Three.js 'XYZ' order (== Blender 'ZYX').
"""
import bpy, bmesh, json, math, os, re, sys
import numpy as np
from mathutils import Vector, Euler, Matrix

HERE = os.path.dirname(os.path.abspath(__file__))
ROOT = os.path.dirname(HERE)
ASSETS = os.path.join(ROOT, "assets")
LAYOUT = json.load(open(os.path.join(HERE, "hub_layout_ep01.json"), encoding="utf8"))
RNG = np.random.default_rng(7)


def T(x, y, z):
    """Three.js (Y up, +Z front) -> Blender (Z up, -Y front)."""
    return Vector((x, -z, y))


def log(msg):
    print(f"[kit] {msg}", flush=True)


# ---------------------------------------------------------------- scene / export
def reset():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.context.scene.render.fps = 30
    _TEX.clear()
    _MATS.clear()


def link(ob):
    bpy.context.scene.collection.objects.link(ob)
    return ob


def export(rel, draco=False, animations=False):
    path = os.path.join(ASSETS, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.export_scene.gltf(
        filepath=path, export_format="GLB", export_yup=True, export_apply=True, export_extras=True,
        export_skins=True, export_lights=False, export_cameras=False,
        export_animations=animations, export_animation_mode="ACTIONS",
        export_draco_mesh_compression_enable=draco, export_draco_mesh_compression_level=6,
    )
    log(f"wrote {rel} ({os.path.getsize(path) / 1e6:.2f} MB)")


# ---------------------------------------------------------------- procedural textures
def srgb_to_lin(h):
    h = h.lstrip("#")
    c = [int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return [x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in c]


def _fbm(size, octaves=5, seed=0, stretch=(1, 1)):
    rng = np.random.default_rng(seed)
    out = np.zeros((size, size))
    for o in range(octaves):
        n = 2 ** (o + 2)
        g = rng.random((int(n * stretch[1]) + 1, int(n * stretch[0]) + 1))
        ys = np.linspace(0, g.shape[0] - 1, size)
        xs = np.linspace(0, g.shape[1] - 1, size)
        gi = np.array([np.interp(xs, np.arange(g.shape[1]), row) for row in g])
        img = np.array([np.interp(ys, np.arange(g.shape[0]), gi[:, j]) for j in range(size)]).T
        out += img / (2 ** o)
    out -= out.min()
    return out / max(out.max(), 1e-6)


def _image(name, rgb, non_color=False):
    size = rgb.shape[0]
    img = bpy.data.images.new(name, size, size, alpha=True)
    px = np.ones((size, size, 4), dtype=np.float32)
    px[..., :3] = rgb
    img.pixels.foreach_set(px.ravel())
    img.file_format = "PNG"
    img.pack()
    if non_color:
        img.colorspace_settings.name = "Non-Color"
    return img


_TEX = {}


def normal_map(kind):
    """Tileable-ish bump turned into a tangent-space normal map (fabric, knit, wood, rock, asphalt, metal)."""
    if kind in _TEX:
        return _TEX[kind]
    s = 256
    if kind == "knit":
        y, x = np.mgrid[0:s, 0:s] / s
        h = np.abs(np.sin(x * math.pi * 48)) * 0.6 + np.abs(np.sin((y + np.abs(np.sin(x * math.pi * 48)) * 0.02) * math.pi * 64)) * 0.4
    elif kind == "fabric":
        y, x = np.mgrid[0:s, 0:s] / s
        h = 0.12 * np.sin(x * math.pi * 128) * np.sin(y * math.pi * 128) + _fbm(s, 6, 3) * 0.5
    elif kind == "wood":
        h = _fbm(s, 5, 11, stretch=(0.15, 3))
    elif kind == "rock":
        h = _fbm(s, 6, 5)
    elif kind == "metal":
        h = _fbm(s, 6, 9) * 0.4
    else:  # asphalt
        h = _fbm(s, 6, 21) + (np.random.default_rng(4).random((s, s)) > 0.93) * 0.6
    gy, gx = np.gradient(h)
    k = 6.0
    n = np.dstack([-gx * k, -gy * k, np.ones_like(h)])
    n /= np.linalg.norm(n, axis=2, keepdims=True)
    _TEX[kind] = _image(f"N_{kind}", n * 0.5 + 0.5, non_color=True)
    return _TEX[kind]


def color_map(name, base, var, kind):
    if name in _TEX:
        return _TEX[name]
    s = 256
    c = np.array(srgb_to_lin(base))
    if kind == "strata":
        rng = np.random.default_rng(77)
        bands = np.repeat(rng.random(64) * 0.35 + 0.75, s // 64 + 1)[:s]
        f = (bands[:, None] * (0.85 + 0.3 * _fbm(s, 5, 13)))
    elif kind == "wood":
        f = 0.8 + 0.4 * _fbm(s, 5, 17, stretch=(0.12, 4))
    else:
        f = 1 - var / 2 + var * _fbm(s, 6, hash(name) % 1000)
    rgb = np.clip(c[None, None, :] * f[..., None], 0, 1)
    _TEX[name] = _image(f"C_{name}", rgb)
    return _TEX[name]


def alpha_link_image():
    if "chainlink" in _TEX:
        return _TEX["chainlink"]
    s = 128
    y, x = np.mgrid[0:s, 0:s] / s
    d = np.minimum(np.abs(((x + y) % 0.5) - 0.25), np.abs(((x - y) % 0.5) - 0.25))
    a = (d > 0.215).astype(np.float32)
    img = bpy.data.images.new("chainlink", s, s, alpha=True)
    px = np.ones((s, s, 4), dtype=np.float32)
    px[..., 0:3] = np.array(srgb_to_lin("#B9BEC2"))
    px[..., 3] = a
    img.pixels.foreach_set(px.ravel())
    img.file_format = "PNG"
    img.pack()
    _TEX["chainlink"] = img
    return img


_MATS = {}


def mat(name, color, rough=0.6, metal=0.0, normal=None, nstrength=0.5, cmap=None, emission=None, estrength=0.0, blend=None, alpha_img=None, uv_scale=1.0):
    if name in _MATS:
        return _MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*srgb_to_lin(color), 1)
    bsdf.inputs["Roughness"].default_value = rough
    bsdf.inputs["Metallic"].default_value = metal
    uv = None
    if uv_scale != 1.0:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        mp = nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (uv_scale, uv_scale, 1)
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
        uv = mp.outputs["Vector"]
    if cmap is not None:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = cmap
        if uv:
            nt.links.new(uv, t.inputs["Vector"])
        nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    if normal:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = normal_map(normal)
        if uv:
            nt.links.new(uv, t.inputs["Vector"])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = nstrength
        nt.links.new(t.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    if emission:
        bsdf.inputs["Emission Color"].default_value = (*srgb_to_lin(emission), 1)
        bsdf.inputs["Emission Strength"].default_value = estrength
    if alpha_img is not None:
        t = nt.nodes.new("ShaderNodeTexImage")
        t.image = alpha_img
        if uv:
            nt.links.new(uv, t.inputs["Vector"])
        nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(t.outputs["Alpha"], bsdf.inputs["Alpha"])
    if blend == "BLEND":
        m.blend_method = "BLEND"
        bsdf.inputs["Alpha"].default_value = 1.0
    elif blend == "CLIP":
        m.blend_method = "CLIP"
        m.alpha_threshold = 0.5
    _MATS[name] = m
    return m


# ---------------------------------------------------------------- geometry (all sizes/positions in Three.js coords)
def _obj(name, bm, material=None, smooth=True):
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = smooth
    ob = link(bpy.data.objects.new(name, me))
    if material:
        ob.data.materials.append(material)
    return ob


def _uv(bm):
    return bm.loops.layers.uv.verify()


def rbox(name, size, center, material, bevel=0.02, segs=3, rot=(0, 0, 0), taper=1.0):
    """Rounded box. size/center in Three.js coords; rot = Three.js Euler XYZ."""
    w, h, d = size
    bm = bmesh.new()
    _uv(bm)
    bmesh.ops.create_cube(bm, size=1.0, calc_uvs=True)
    for v in bm.verts:
        x, y, z = v.co.x * w, v.co.y * d, v.co.z * h  # blender axes: x, y(depth), z(height)
        if v.co.z > 0 and taper != 1.0:
            x *= taper
            y *= taper
        v.co = Vector((x, y, z))
    r = min(bevel, w / 2.05, h / 2.05, d / 2.05)
    if r > 1e-4:
        bmesh.ops.bevel(bm, geom=list(bm.edges) + list(bm.verts), offset=r, segments=segs, affect="EDGES", profile=0.5)
    _place(bm, center, rot)
    ob = _obj(name, bm, material)
    _weighted_normals(ob)
    return ob


def _place(bm, center, rot=(0, 0, 0)):
    eb = Euler((rot[0], -rot[2], rot[1]), "YZX")  # three XYZ -> blender axes (x, -z, y)
    m = Matrix.Translation(T(*center)) @ eb.to_matrix().to_4x4()
    bmesh.ops.transform(bm, matrix=m, verts=bm.verts)


def _weighted_normals(ob):
    mod = ob.modifiers.new("wn", "WEIGHTED_NORMAL")
    mod.keep_sharp = True
    mod.weight = 50


def cyl(name, r, h, center, material, segs=24, rot=(0, 0, 0), r2=None, caps=True):
    bm = bmesh.new()
    _uv(bm)
    bmesh.ops.create_cone(bm, cap_ends=caps, segments=segs, radius1=r, radius2=r if r2 is None else r2, depth=h, calc_uvs=True)
    _place(bm, center, rot)
    return _obj(name, bm, material)


def sphere(name, r, center, material, scale=(1, 1, 1), segs=24, rings=12, rot=(0, 0, 0), top_half=False):
    bm = bmesh.new()
    _uv(bm)
    bmesh.ops.create_uvsphere(bm, u_segments=segs, v_segments=rings, radius=r, calc_uvs=True)
    if top_half:
        bmesh.ops.delete(bm, geom=[v for v in bm.verts if v.co.z < -1e-4], context="VERTS")
    for v in bm.verts:
        v.co = Vector((v.co.x * scale[0], v.co.y * scale[2], v.co.z * scale[1]))
    _place(bm, center, rot)
    return _obj(name, bm, material)


def torus(name, R, r, center, material, rot=(0, 0, 0), arc=2 * math.pi, segs=32, rsegs=10, start=0.0):
    bm = bmesh.new()
    rings = []
    for i in range(segs + 1 if arc < 2 * math.pi else segs):
        a = start + arc * i / segs
        ring = []
        for j in range(rsegs):
            b = 2 * math.pi * j / rsegs
            ring.append(bm.verts.new(((R + r * math.cos(b)) * math.cos(a), (R + r * math.cos(b)) * math.sin(a), r * math.sin(b))))
        rings.append(ring)
    n = len(rings)
    for i in range(n if arc >= 2 * math.pi else n - 1):
        a, b = rings[i], rings[(i + 1) % n]
        for j in range(rsegs):
            bm.faces.new((a[j], a[(j + 1) % rsegs], b[(j + 1) % rsegs], b[j]))
    _place(bm, center, rot)
    return _obj(name, bm, material)


def tube(name, pts, r0, r1, material, flat=1.0, sides=8):
    """Tapered strand along Three.js points (hair strands, ponytails, straps)."""
    bm = bmesh.new()
    P = [T(*p) for p in pts]
    rings = []
    for i, p in enumerate(P):
        t = i / (len(P) - 1)
        tan = (P[min(i + 1, len(P) - 1)] - P[max(i - 1, 0)]).normalized()
        ref = Vector((0, 0, 1)) if abs(tan.z) < 0.9 else Vector((1, 0, 0))
        n1 = tan.cross(ref).normalized()
        n2 = tan.cross(n1).normalized()
        r = r0 + (r1 - r0) * t ** 0.8
        rings.append([bm.verts.new(p + (n1 * math.cos(a) * r + n2 * math.sin(a) * r * flat)) for a in [2 * math.pi * k / sides for k in range(sides)]])
    for a, b in zip(rings, rings[1:]):
        for j in range(sides):
            bm.faces.new((a[j], a[(j + 1) % sides], b[(j + 1) % sides], b[j]))
    tip = bm.verts.new(P[-1] + (P[-1] - P[-2]).normalized() * r1)
    for j in range(sides):
        bm.faces.new((rings[-1][j], rings[-1][(j + 1) % sides], tip))
    bm.faces.new(list(reversed(rings[0])))
    bmesh.ops.recalc_face_normals(bm, faces=bm.faces)
    return _obj(name, bm, material)


def bez(p0, p1, p2, n=7):
    return [tuple((1 - t) ** 2 * a + 2 * (1 - t) * t * b + t * t * c for a, b, c in zip(p0, p1, p2)) for t in [i / (n - 1) for i in range(n)]]


def text_mesh(name, s, size, center, material, extrude=0.01, rot=(0, 0, 0), align="CENTER"):
    cu = bpy.data.curves.new(name + "_c", "FONT")
    cu.body = s
    cu.size = size
    cu.extrude = extrude
    cu.align_x = align
    cu.align_y = "CENTER"
    tmp = link(bpy.data.objects.new(name + "_tmp", cu))
    dg = bpy.context.evaluated_depsgraph_get()
    me = bpy.data.meshes.new_from_object(tmp.evaluated_get(dg))
    bpy.data.objects.remove(tmp)
    bm = bmesh.new()
    bm.from_mesh(me)
    bmesh.ops.rotate(bm, verts=bm.verts, cent=(0, 0, 0), matrix=Matrix.Rotation(math.radians(90), 3, "X"))  # face Three +Z
    _place(bm, center, rot)
    return _obj(name, bm, material, smooth=False)


def chainlink(name, x0, x1, y0, y1, z, pitch, r, material):
    """Diamond chain-link mesh as thin square wires on both diagonals (continuous, no alpha texture)."""
    bm = bmesh.new()
    h = y1 - y0
    for sign in (1, -1):
        c = x0 - h if sign > 0 else x0
        end = x1 if sign > 0 else x1 + h
        while c <= end:
            # wire through (c, y0) with direction (sign, 1), clipped to the panel
            t0 = max(0.0, (x0 - c) / sign if sign > 0 else (c - x1))
            t1 = min(h, (x1 - c) / sign if sign > 0 else (c - x0))
            if t1 > t0 + 1e-3:
                pa = T(c + sign * t0, y0 + t0, z); pb = T(c + sign * t1, y0 + t1, z)
                d = (pb - pa).normalized()
                n1 = Vector((0, 1, 0)).cross(d).normalized() * r
                n2 = d.cross(n1).normalized() * r
                q = [n1 + n2, n1 - n2, -n1 - n2, -n1 + n2]
                va = [bm.verts.new(pa + o) for o in q]; vb = [bm.verts.new(pb + o) for o in q]
                for k in range(4):
                    bm.faces.new((va[k], va[(k + 1) % 4], vb[(k + 1) % 4], vb[k]))
            c += pitch
    return _obj(name, bm, material, smooth=True)


def empty(name, loc3, quat=None, yaw=0.0, props=None):
    ob = link(bpy.data.objects.new(name, None))
    ob.empty_display_size = 0.2
    ob.location = T(*loc3)
    if quat is not None:
        ob.rotation_mode = "QUATERNION"
        ob.rotation_quaternion = quat
    else:
        ob.rotation_euler = (0, 0, yaw)
    for k, v in (props or {}).items():
        ob[k] = v
    return ob


def join(name, objs):
    objs = [o for o in objs if o]
    for o in objs:
        for mod in list(o.modifiers):
            if mod.type == "WEIGHTED_NORMAL":
                bpy.context.view_layer.objects.active = o
                bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.ops.object.select_all(action="DESELECT")
    for o in objs:
        o.select_set(True)
    bpy.context.view_layer.objects.active = objs[0]
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name
    ob.data.name = name
    return ob


def collider(ob):
    ob["collider"] = True
    return ob


# ---------------------------------------------------------------- rig_studverse_master
BONES = [  # name, parent, offset from parent (Three.js, metres at s=1)
    ("Hips", None, (0, 0.80, 0)), ("Spine", "Hips", (0, 0.08, 0)), ("Spine1", "Spine", (0, 0.12, 0)),
    ("Spine2", "Spine1", (0, 0.12, 0)), ("Neck", "Spine2", (0, 0.16, 0)), ("Head", "Neck", (0, 0.06, 0)),
]
for S, x in (("Left", 1), ("Right", -1)):
    BONES += [
        (f"{S}Shoulder", "Spine2", (0.06 * x, 0.11, 0)), (f"{S}Arm", f"{S}Shoulder", (0.15 * x, 0, 0)),
        (f"{S}ForeArm", f"{S}Arm", (0, -0.27, 0)), (f"{S}Hand", f"{S}ForeArm", (0, -0.25, 0)),
        (f"{S}UpLeg", "Hips", (0.1 * x, -0.04, 0)), (f"{S}Leg", f"{S}UpLeg", (0, -0.36, 0)),
        (f"{S}Foot", f"{S}Leg", (0, -0.34, 0)), (f"{S}ToeBase", f"{S}Foot", (0, -0.04, 0.1)),
    ]
BONES += [("CoatHem", "Hips", (0, 0.0, -0.125)), ("BagStrap", "Spine2", (-0.12, 0.08, -0.13))]
SOCKETS = [("HandSocketR", "RightHand", (0, -0.06, 0)), ("HandSocketL", "LeftHand", (0, -0.06, 0)),
           ("HeadSocket", "Head", (0, 0.34, 0)), ("BackSocket", "Spine2", (0, 0, -0.14))]


def joint_positions(s):
    pos = {}
    for name, parent, off in BONES + SOCKETS:
        base = pos[parent] if parent else (0, 0, 0)
        pos[name] = tuple(b + o * s for b, o in zip(base, off))
    return pos


def build_armature(s, name="rig_studverse_master", pos=None):
    arm = bpy.data.armatures.new(name)
    ob = link(bpy.data.objects.new(name, arm))
    bpy.context.view_layer.objects.active = ob
    bpy.ops.object.mode_set(mode="EDIT")
    pos = pos or joint_positions(s)
    eb = {}
    for n, parent, _ in BONES + SOCKETS:
        b = arm.edit_bones.new(n)
        b.head = T(*pos[n])
        b.tail = b.head + Vector((0, 0, 0.05 * s))  # straight up, roll 0 -> identity glTF rest rotation
        b.roll = 0
        if parent:
            b.parent = eb[parent]
        b.use_deform = n not in [x[0] for x in SOCKETS]
        eb[n] = b
    bpy.ops.object.mode_set(mode="OBJECT")
    return ob, pos


def skin(ob, bone, rig):
    vg = ob.vertex_groups.new(name=bone)
    vg.add(list(range(len(ob.data.vertices))), 1.0, "REPLACE")
    return ob


# Characters: see build_roblox_cast.py (authentic Roblox Starter Rigs + custom_parts drop-ins).


# ---------------------------------------------------------------- animation bank
TAU = 2 * math.pi
BANK_HIP_Y = 0.80


def relaxed(sw=0):
    return {"LeftArm": (0.04 + sw, 0, 0.13), "RightArm": (0.04 - sw, 0, -0.13), "LeftForeArm": (-0.28, 0, 0.02), "RightForeArm": (-0.28, 0, -0.02)}


def walk(ph, stride, knee, arm, bounce, lean=0.04):
    a, b = math.sin(ph * TAU), math.sin(ph * TAU + math.pi)
    return {
        "hipY": -bounce + abs(math.cos(ph * TAU)) * bounce,
        "Spine": (lean, 0, 0), "Spine1": (0, 0.07 * a, 0), "Head": (-0.03, -0.05 * a, 0),
        "LeftUpLeg": (-stride * a, 0, 0.02), "RightUpLeg": (-stride * b, 0, -0.02),
        "LeftLeg": (knee * max(0, math.sin(ph * TAU - 0.9)) + 0.08, 0, 0), "RightLeg": (knee * max(0, math.sin(ph * TAU + math.pi - 0.9)) + 0.08, 0, 0),
        "LeftFoot": (0.15 * a, 0, 0), "RightFoot": (0.15 * b, 0, 0),
        "LeftArm": (arm * b, 0, 0.16), "RightArm": (arm * a, 0, -0.16),
        "LeftForeArm": (-0.45 - 0.2 * max(0, b), 0, 0), "RightForeArm": (-0.45 - 0.2 * max(0, a), 0, 0),
        "Spine2": (0, -0.04 * a, 0),
    }


def smooth(t, a, b):
    x = min(1, max(0, (t - a) / (b - a)))
    return x * x * (3 - 2 * x)


def clip_relaxed_idle(t, ph):
    s = math.sin(ph * TAU)
    d = {"hipX": 0.012 * s, "Spine": (0.02, 0, 0.015 * s), "Spine1": (0.01 * math.sin(ph * TAU * 2), 0.02 * s, 0), "Head": (0.02 * math.sin(ph * TAU * 2), 0.04 * s, 0),
         "LeftUpLeg": (0, 0, 0.03 + 0.01 * s), "RightUpLeg": (0, 0, -0.03 + 0.01 * s), "LeftLeg": (0.03 + 0.03 * max(0, -s), 0, 0), "RightLeg": (0.03 + 0.03 * max(0, s), 0, 0)}
    d.update(relaxed(0.03 * s))
    return d


def clip_casual_talk(t, ph):
    s, s2 = math.sin(ph * TAU), math.sin(ph * TAU * 2)
    return {"hipX": 0.008 * s, "Spine1": (0.02, 0.08 * s, 0), "Head": (0.05 * s2, 0.06 * s, 0.02 * s),
            "RightArm": (-0.32 - 0.06 * s, 0, -0.62 - 0.05 * s2), "RightForeArm": (-0.45, 0, -1.05 - 0.22 * s2), "RightHand": (0, 0, -0.2),
            "LeftArm": (0.02, 0, 0.2 + 0.05 * s), "LeftForeArm": (-0.4 - 0.15 * max(0, s), 0, 0.15),
            "LeftUpLeg": (0, 0, 0.03), "RightUpLeg": (0, 0, -0.03)}


def clip_stir_pot(t, ph):
    c, s = math.cos(ph * TAU), math.sin(ph * TAU)
    return {"Spine": (0.1, 0, 0), "Spine1": (0.04, 0.05 * s, 0), "Head": (0.12, 0.03 * s, 0),
            "RightArm": (-0.75 + 0.1 * s, 0.1, -0.32 + 0.1 * c), "RightForeArm": (-0.55 + 0.12 * c, 0, -0.5), "RightHand": (0.2, 0, 0),
            "LeftArm": (-0.4, 0, 0.42), "LeftForeArm": (-0.75, 0, 0.6), "LeftUpLeg": (0, 0, 0.03), "RightUpLeg": (0, 0, -0.03)}


def clip_hand_over_mug(t, ph):
    k = smooth(t, 0.8, 2.0) * (1 - smooth(t, 4.0, 5.2))
    s = math.sin(t * TAU / 2.4)
    return {"Spine": (0.03 + 0.08 * k, 0, 0), "Spine1": (0, 0.06 * s * (1 - k), 0), "Head": (0.04 * k, 0.04 * s, 0),
            "RightArm": (-1.05 * k, 0, -0.14 - 0.1 * k), "RightForeArm": (-0.3 + 0.1 * k, 0, -0.05), "RightHand": (-0.2 * k, 0, 0),
            "LeftArm": (0.04, 0, 0.14 + 0.04 * s), "LeftForeArm": (-0.3, 0, 0), "LeftUpLeg": (0, 0, 0.03), "RightUpLeg": (0, 0, -0.03)}


def clip_crouch_sneak(t, ph):
    a = math.sin(ph * TAU)
    return {"hipY": -0.28 + 0.015 * abs(a), "Spine": (0.32, 0, 0), "Spine1": (0.12, 0.05 * a, 0), "Neck": (-0.2, 0, 0), "Head": (-0.25, -0.04 * a, 0),
            "LeftUpLeg": (-1.0 - 0.15 * a, 0, 0.12), "RightUpLeg": (-1.0 + 0.15 * a, 0, -0.12),
            "LeftLeg": (1.65 + 0.1 * a, 0, 0), "RightLeg": (1.65 - 0.1 * a, 0, 0), "LeftFoot": (-0.6, 0, 0), "RightFoot": (-0.6, 0, 0),
            "LeftArm": (-0.55, 0, 0.22), "RightArm": (-0.55, 0, -0.22), "LeftForeArm": (-0.25, 0, 0.05), "RightForeArm": (-0.25, 0, -0.05)}


def clip_freeze_lookback(t, ph):
    tr = math.sin(t * TAU * 2) * 0.01
    return {"Spine": (0.05, -0.12, 0), "Spine1": (0, -0.28 + tr, 0), "Spine2": (0, -0.22, 0), "Neck": (0, -0.1, 0),
            "LeftArm": (-0.25, 0, 0.42), "RightArm": (-0.15, 0, -0.38), "LeftForeArm": (-0.85, 0, 0.5 + tr), "RightForeArm": (-0.7, 0, -0.45),
            "LeftUpLeg": (-0.1, 0, 0.06), "RightUpLeg": (0.12, 0, -0.06), "LeftLeg": (0.2, 0, 0), "RightLeg": (0.1, 0, 0)}


CLIPS = [
    ("relaxed_idle", 4.0, clip_relaxed_idle), ("casual_talk", 2.4, clip_casual_talk), ("stir_pot", 1.6, clip_stir_pot),
    ("hand_over_mug", 12.0, clip_hand_over_mug), ("crouch_sneak", 2.0, clip_crouch_sneak),
    ("kid_bounce_walk", 0.9, lambda t, ph: walk(ph, 0.5, 0.75, 0.45, 0.035)),
    ("adult_stride", 1.1, lambda t, ph: walk(ph, 0.42, 0.6, 0.3, 0.02, 0.02)),
    ("freeze_lookback", 3.0, clip_freeze_lookback),
]
ANIM_BONES = [b[0] for b in BONES if b[0] not in ("CoatHem", "BagStrap")]


def build_bank(extra_actions=None):
    """Starter clips; `extra_actions(rig)` may add or override actions (retarget_mixamo.py) before export."""
    reset()
    rig, _ = build_armature(1.0)
    rig.animation_data_create()
    fps = 30
    for name, dur, fn in CLIPS:
        act = bpy.data.actions.new(name)
        act.use_fake_user = True
        rig.animation_data.action = act
        n = int(round(dur * fps))
        for f in range(n + 1):
            t = f / fps
            pose = fn(t, t / dur)
            for b in ANIM_BONES:
                pb = rig.pose.bones[b]
                pb.rotation_mode = "QUATERNION"
                r = pose.get(b, (0, 0, 0))
                pb.rotation_quaternion = Euler(r, "ZYX").to_quaternion()  # three 'XYZ' == blender 'ZYX'
                pb.keyframe_insert("rotation_quaternion", frame=f)
            hips = rig.pose.bones["Hips"]
            hips.location = (pose.get("hipX", 0.0), pose.get("hipY", 0.0), 0.0)  # bone axes: X, Y(up), Z(front)
            hips.keyframe_insert("location", frame=f)
        for fc in act.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "BEZIER"
                kp.handle_left_type = kp.handle_right_type = "AUTO_CLAMPED"
        track = rig.animation_data.nla_tracks.new()
        track.name = name
        track.strips.new(name, 0, act)
        rig.animation_data.action = None
    if extra_actions:
        extra_actions(rig)
    for pb in rig.pose.bones:
        pb.rotation_quaternion = (1, 0, 0, 0)
        pb.location = (0, 0, 0)
    export("animations/animations_bank.glb", animations=True)


# ---------------------------------------------------------------- hub
def build_hub():
    reset()
    wood = mat("wood", "#8A5A36", 0.6, normal="wood", nstrength=0.6, cmap=color_map("wood_c", "#8A5A36", 0.3, "wood"))
    floor_wood = mat("floor_wood", "#6E4A2E", 0.55, normal="wood", nstrength=0.7, cmap=color_map("floor_c", "#6E4A2E", 0.3, "wood"), uv_scale=4)
    wall_in = mat("wall_in", "#C9B08C", 0.9, normal="fabric", nstrength=0.15)
    clap = mat("clapboard", "#7FA79A", 0.75, normal="wood", nstrength=0.4)
    trim = mat("trim", "#F1E7D3", 0.6)
    asphalt = mat("asphalt", "#3A3A3D", 0.92, normal="asphalt", nstrength=0.8, cmap=color_map("asph_c", "#3A3A3D", 0.4, "noise"), uv_scale=8)
    concrete = mat("concrete", "#9C968C", 0.9, normal="rock", nstrength=0.4, cmap=color_map("conc_c", "#9C968C", 0.25, "noise"), uv_scale=4)
    metal = mat("post_metal", "#8D9196", 0.38, 0.9, normal="metal", nstrength=0.3)
    dark = mat("dark_wood", "#4A3020", 0.7, normal="wood", nstrength=0.5)
    glass = mat("glass", "#CFE6F0", 0.05, 0.0, blend="BLEND")
    glass.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.18
    objs = []
    add = objs.append

    # Store shell (x -5..5, z -4..4).
    floor = rbox("store_floor", (10, 0.1, 8), (0, -0.05, 0), floor_wood, 0.01)
    add(floor)
    add(rbox("store_ceiling", (10, 0.15, 8.4), (0, 3.3, 0), mat("ceiling", "#D8CBB4", 0.9), 0.01))
    add(collider(rbox("COL_wall_back", (10.4, 3.4, 0.2), (0, 1.65, -4.1), wall_in, 0.02)))
    add(collider(rbox("COL_wall_left", (0.2, 3.4, 8.2), (-5.1, 1.65, 0), wall_in, 0.02)))
    add(collider(rbox("COL_wall_right", (0.2, 3.4, 8.2), (5.1, 1.65, 0), wall_in, 0.02)))
    add(rbox("wainscot", (10.0, 0.9, 0.04), (0, 0.45, -3.98), dark, 0.01))

    def front(x0, x1, y0, y1, name):
        add(collider(rbox(name, (x1 - x0, y1 - y0, 0.2), ((x0 + x1) / 2, (y0 + y1) / 2, 4.1), wall_in, 0.02)))
        # clapboard siding on the street side
        n = max(1, int((y1 - y0) / 0.18))
        for i in range(n):
            add(rbox(f"{name}_clap{i}", (x1 - x0, 0.19, 0.03), ((x0 + x1) / 2, y0 + 0.09 + i * (y1 - y0) / n, 4.215), clap, 0.006, rot=(-0.08, 0, 0)))

    front(-5.2, -3.5, 0, 3.4, "COL_front_a"); front(-3.5, 0.5, 0, 0.9, "COL_front_sill"); front(-3.5, 0.5, 2.4, 3.4, "COL_front_head")
    front(0.5, 1.3, 0, 3.4, "COL_front_b"); front(1.3, 2.7, 2.3, 3.4, "COL_front_door_head"); front(2.7, 5.2, 0, 3.4, "COL_front_c")
    for x in (-3.5, 0.5, 1.3, 2.7):
        add(rbox(f"trim_{x}", (0.1, 2.4 if x < 1 else 2.3, 0.08), (x, 1.2, 4.25), trim, 0.01))
    win = rbox("window_glass", (4.0, 1.5, 0.02), (-1.5, 1.65, 4.1), glass, 0.0)
    win["noOcclude"] = True
    door = rbox("glass_door", (1.3, 2.25, 0.05), (2.6, 1.14, 4.5), glass, 0.01, rot=(0, -1.1, 0))
    door["noOcclude"] = True
    add(rbox("door_frame", (0.06, 2.25, 0.06), (2.0, 1.14, 4.15), dark, 0.01))
    add(sphere("door_bell", 0.07, (1.45, 2.2, 3.9), mat("brass", "#C9A34A", 0.3, 1.0), top_half=True, rot=(math.pi, 0, 0)))
    # Sign: 3D letters on a teal board.
    add(rbox("sign_board", (3.4, 0.75, 0.08), (0.6, 2.85, 4.26), mat("sign", "#1F5E57", 0.5), 0.03))
    add(text_mesh("sign_text", "SORA'S 24H", 0.42, (0.6, 2.82, 4.31), mat("sign_letters", "#FFE7B0", 0.4, emission="#FFD38A", estrength=1.5), extrude=0.02))

    # Counter: planked top + panelled front.
    add(collider(rbox("COL_counter", (4.0, 0.74, 0.7), (-1.2, 0.37, -1.0), dark, 0.03)))
    for i in range(6):
        add(rbox(f"counter_plank{i}", (4.1, 0.05, 0.13), (-1.2, 0.785, -1.33 + i * 0.132), wood, 0.012))
    for i in range(8):
        add(rbox(f"counter_panel{i}", (0.44, 0.5, 0.02), (-3.0 + i * 0.5, 0.38, -0.64), wood, 0.02))
    for x, n in ((0.55, "COL_stool_a"), (-3.0, "COL_stool_b")):
        add(collider(join(n, [cyl(n + "_seat", 0.2, 0.06, (x, 0.66, -0.15), wood, 24), cyl(n + "_leg", 0.04, 0.64, (x, 0.32, -0.15), metal, 12, r2=0.03),
                               torus(n + "_ring", 0.13, 0.012, (x, 0.25, -0.15), metal, rot=(math.pi / 2, 0, 0))])))
    # Shelves with cans and boxes.
    shelf = [rbox(f"shelf_{i}", (3.4, 0.04, 0.45), (2.7, 0.4 + i * 0.55, -3.72), wood, 0.01) for i in range(4)]
    shelf += [rbox("shelf_side_l", (0.05, 2.2, 0.45), (1.0, 1.1, -3.72), wood, 0.01), rbox("shelf_side_r", (0.05, 2.2, 0.45), (4.4, 1.1, -3.72), wood, 0.01)]
    add(collider(join("COL_shelves", shelf)))
    can_cols = ["#C0392B", "#E6B422", "#2E86C1", "#27AE60", "#F0F0F0", "#8E44AD"]
    groups = {c: [] for c in can_cols}
    for i in range(4):
        for j in range(24):
            c = can_cols[int(RNG.random() * len(can_cols))]
            x = 1.15 + j * 0.135
            if RNG.random() < 0.3:
                groups[c].append(rbox(f"box_{i}_{j}", (0.11, 0.2, 0.13), (x, 0.52 + i * 0.55, -3.72), None, 0.008))
            else:
                groups[c].append(cyl(f"can_{i}_{j}", 0.05, 0.14, (x, 0.49 + i * 0.55, -3.72 + (RNG.random() - 0.5) * 0.1), None, 16))
    for c, g in groups.items():
        ob = join(f"cans_{c[1:]}", g)
        ob.data.materials.append(mat(f"can_{c[1:]}", c, 0.35, 0.5))
        add(ob)
    # Kitchen doorway + painted height marks.
    add(rbox("kitchen_doorway", (1.0, 2.2, 0.05), (-3.6, 1.1, -3.98), mat("doorway_dark", "#1C1612", 0.95), 0.01))
    for x in (-4.17, -3.03):
        add(rbox(f"door_jamb_{x}", (0.14, 2.3, 0.12), (x, 1.15, -3.95), trim, 0.015))
    add(rbox("door_lintel", (1.28, 0.12, 0.12), (-3.6, 2.3, -3.95), trim, 0.015))
    ink = mat("pencil", "#3A2A1C", 0.8)
    for i, (label, y) in enumerate((("Niko 9", 1.02), ("10", 1.1), ("11", 1.18))):
        add(rbox(f"height_tick_{i}", (0.1, 0.008, 0.005), (-4.17, y, -3.885), ink, 0.0))
        add(text_mesh(f"height_txt_{i}", label, 0.035, (-4.1, y + 0.012, -3.887), ink, extrude=0.001, align="LEFT"))
    # Pendant lights + warm string lights (emissive bulbs read as bokeh balls).
    bulb = mat("bulb", "#FFD49A", 1.0, emission="#FFC47A", estrength=12)
    for x in (-2.0, 1.5):
        add(cyl(f"pendant_cord_{x}", 0.006, 0.5, (x, 3.0, -0.8), metal, 6))
        add(cyl(f"pendant_shade_{x}", 0.05, 0.25, (x, 2.75, -0.8), mat("shade", "#2E2A26", 0.45, 0.6), 24, r2=0.28, caps=False))
        add(sphere(f"pendant_bulb_{x}", 0.07, (x, 2.66, -0.8), bulb))
    wire = mat("wire", "#1E1B18", 0.6)
    for run, (x0, x1, z, y) in enumerate(((-4.8, 4.8, -3.85, 2.55), (-4.8, 4.8, 3.85, 2.55))):
        pts = [(x0 + (x1 - x0) * t, y - 0.18 * math.sin(math.pi * ((t * 3) % 1)), z) for t in np.linspace(0, 1, 61)]
        add(tube(f"string_wire_{run}", pts, 0.004, 0.004, wire, sides=5))
        for i in range(0, 61, 3):
            add(sphere(f"string_bulb_{run}_{i}", 0.022, (pts[i][0], pts[i][1] - 0.03, z), bulb, segs=10, rings=6))

    # Street.
    add(rbox("town_road_mesh", (8, 0.06, 18.6), (0, -0.03, 13.1), asphalt, 0.005))
    for sx in (1, -1):
        add(rbox(f"sidewalk_{sx}", (2.2, 0.16, 18.6), (5.1 * sx, 0.0, 13.1), concrete, 0.02))
        add(rbox(f"curb_{sx}", (0.15, 0.18, 18.6), (4.0 * sx, 0.0, 13.1), concrete, 0.03))
    for z in range(6, 22, 3):
        add(rbox(f"lane_{z}", (0.15, 0.005, 1.4), (0, 0.005, z), mat("lane", "#E8D9A0", 0.6), 0.002))
    add(rbox("town_ground", (80, 0.04, 30), (0, -0.07, 10), mat("ground", "#7C6E4E", 0.95, normal="rock", nstrength=0.4, cmap=color_map("ground_c", "#7C6E4E", 0.3, "noise"), uv_scale=20), 0.005))

    # Seam checkpoint.
    wire = mat("chainlink_wire", "#AEB4B9", 0.38, 0.9, normal="metal", nstrength=0.2)
    fence = chainlink("chainlink", -8.0, 8.0, 0.06, 2.38, 22.0, 0.11, 0.0045, wire)
    fence["noOcclude"] = True
    add(fence)
    for x in range(-8, 9, 2):
        add(cyl(f"fence_post_{x}", 0.035, 2.5, (x, 1.25, 22.0), metal, 12))
    add(cyl("fence_rail", 0.02, 16, (0, 2.45, 22.0), metal, 10, rot=(0, 0, math.pi / 2)))
    add(collider(rbox("COL_fence_curb", (16.2, 0.16, 0.24), (0, 0.06, 22.0), concrete, 0.03)))
    add(rbox("road_shear", (8, 0.12, 0.5), (0, -0.02, 22.45), mat("asphalt_dark", "#2F2F31", 0.95, normal="asphalt"), 0.01, rot=(0, 0, 0.03)))
    booth = [rbox("booth_body", (2, 2.4, 2), (-5.4, 1.2, 19.2), mat("booth", "#D7D2C4", 0.8, normal="rock", nstrength=0.2), 0.05),
             rbox("booth_roof", (2.2, 0.15, 2.2), (-5.4, 2.47, 19.2), mat("booth_roof", "#5B6B4B", 0.7), 0.04),
             rbox("booth_window", (1.4, 0.7, 0.02), (-5.4, 1.5, 20.2), mat("booth_glass", "#2A3540", 0.1, 0.3), 0.0)]
    add(collider(join("COL_guard_booth", booth)))
    lamp = [cyl("lamp_pole", 0.07, 5, (4.2, 2.5, 20.2), metal, 12, r2=0.05), rbox("lamp_arm", (0.9, 0.08, 0.08), (3.8, 4.95, 20.2), metal, 0.01),
            rbox("lamp_head", (0.4, 0.12, 0.25), (3.4, 4.88, 20.2), mat("sodium", "#FFB45A", 1.0, emission="#FF9A2E", estrength=8), 0.03)]
    add(collider(join("COL_sodium_lamp", lamp)))

    # Named nodes.
    for name, (eye, target, fov) in LAYOUT["cams"].items():
        d = T(*target) - T(*eye)
        empty(name, eye, quat=d.to_track_quat("Y", "Z"), props={"fov": float(fov)})  # glTF -Z looks at target
    for name, (x, z, yaw) in LAYOUT["marks"].items():
        empty(name, (x, 0, z), yaw=yaw)
    for name, (x, y, z, yaw) in LAYOUT["props"].items():
        empty(name, (x, y, z), yaw=yaw)
    for name, p in LAYOUT["nodes"].items():
        empty(name, p)
    for name, (x, y, z, color, inten, dist) in LAYOUT["lights"].items():
        empty(name, (x, y, z), props={"color": color, "intensity": float(inten), "distance": float(dist)})
    export("hubs/hub_anchor4_ep01.glb", draco=True)


# ---------------------------------------------------------------- parcel: layered red-rock canyon
def build_parcel():
    reset()
    floor = mat("canyon_floor", "#A4603A", 0.96, normal="rock", nstrength=0.6, cmap=color_map("cfloor", "#A4603A", 0.3, "noise"), uv_scale=12)
    rbox("canyon_floor", (90, 0.05, 45), (0, -0.04, 22), floor, 0.01)

    tint = np.array(srgb_to_lin("#C2643F"))

    def red_sandstone(ob):
        """Re-tint the scan's albedo to warm red sandstone (keeps its real normal/roughness maps)."""
        for slot in ob.material_slots:
            m = slot.material
            nt = m.node_tree
            bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
            link = bsdf.inputs["Base Color"].links
            if not link:
                continue
            tex = link[0].from_node
            img = tex.image
            px = np.array(img.pixels[:], dtype=np.float32).reshape(img.size[1], img.size[0], 4)
            lum = px[..., :3] @ np.array([0.2126, 0.7152, 0.0722], dtype=np.float32)
            rgb = np.clip(lum[..., None] * tint[None, None, :] * 2.2, 0, 1)
            tex.image = _image(f"{img.name}_redsandstone", np.ascontiguousarray(rgb))
            tex.image.colorspace_settings.name = "sRGB"

    def place(src, name, loc, yaw, scale):
        ob = src.copy()
        ob.name = name
        link(ob)
        ob.location = T(*loc)
        ob.rotation_euler = (0, 0, yaw)
        ob.scale = (scale, scale, scale)
        return ob

    scans = {}
    for cid in ("namaqualand_cliff_01", "namaqualand_cliff_02"):
        before = set(bpy.data.objects)
        bpy.ops.import_scene.gltf(filepath=os.path.join(ASSETS, "raw_parts", "rocks", cid, f"{cid}.gltf"))
        mesh = next(o for o in bpy.data.objects if o not in before and o.type == "MESH")
        mw = mesh.matrix_world.copy(); mesh.parent = None; mesh.data.transform(mw); mesh.matrix_world = Matrix.Identity(4)
        for o in [o for o in bpy.data.objects if o not in before and o is not mesh]:
            bpy.data.objects.remove(o)
        red_sandstone(mesh)
        bpy.context.scene.collection.objects.unlink(mesh)
        scans[cid] = mesh
    # Scans face -Y (Blender); the town looks from Blender +Y, so turn them 180 degrees. Near row + taller far row.
    for i, (cid, x, z, yaw, sc) in enumerate([
        ("namaqualand_cliff_02", -24, 12.5, 0.15, 2.4), ("namaqualand_cliff_01", 0, 11.5, -0.05, 3.6),
        ("namaqualand_cliff_02", 24, 12.5, -0.2, 2.4), ("namaqualand_cliff_02", -10, 24, 0.4, 3.6),
        ("namaqualand_cliff_02", 30, 26, -0.3, 3.8), ("namaqualand_cliff_01", -40, 20, 0.6, 4.2),
    ]):
        place(scans[cid], f"canyon_rock_{i}", (x, 0, z), math.pi + yaw, sc)
    for i in range(16):
        r = 0.4 + RNG.random() * 1.5
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r)
        for v in bm.verts:
            v.co *= 0.8 + RNG.random() * 0.4
        _place(bm, ((RNG.random() - 0.5) * 26, r * 0.35, 3 + RNG.random() * 9), (RNG.random() * 3, RNG.random() * 3, 0))
        _obj(f"boulder_{i}", bm, mat("boulder", "#A4553A", 0.92, normal="rock", nstrength=0.9))
    export("parcels/parcel_canyon.glb", draco=True)


# ---------------------------------------------------------------- props
def build_props():
    reset()
    steel = mat("pot_steel", "#A9AEB5", 0.45, 0.85, normal="metal", nstrength=0.5)
    cyl("pot_body", 0.17, 0.2, (0, 0.1, 0), steel, 40, r2=0.15)
    cyl("stew", 0.162, 0.01, (0, 0.17, 0), mat("stew", "#8C4A22", 0.55, normal="rock", nstrength=0.6), 40)
    torus("pot_rim", 0.17, 0.012, (0, 0.2, 0), steel)
    for sx in (1, -1):
        torus(f"pot_handle_{sx}", 0.035, 0.009, (0.175 * sx, 0.15, 0), steel, rot=(math.pi / 2, 0, 0), arc=math.pi, start=-math.pi / 2 if sx > 0 else math.pi / 2)
    cyl("ladle_handle", 0.008, 0.36, (-0.05, 0.3, 0.05), mat("ladle_wood", "#5C3A22", 0.6, normal="wood"), 8, rot=(0, 0, 0.45))
    export("props/stew_pot.glb", draco=True)

    reset()
    blue = mat("mug_blue", "#2E6FB7", 0.28)
    bm = bmesh.new()
    _uv(bm)
    bmesh.ops.create_cone(bm, cap_ends=True, segments=32, radius1=0.04, radius2=0.045, depth=0.1, calc_uvs=True)
    top = max(v.co.z for v in bm.verts)
    chip = [v for v in bm.verts if v.co.z > top - 1e-4 and v.co.x > 0.03 and abs(v.co.y) < 0.015]
    for v in chip:
        v.co.z -= 0.012  # the signature chip in the rim
    _place(bm, (0, 0.05, 0))
    _obj("mug_body", bm, blue)
    torus("mug_handle", 0.028, 0.008, (0.04, 0.05, 0), blue, rot=(math.pi / 2, 0, 0), arc=math.pi, start=-math.pi / 2)
    cyl("coffee", 0.04, 0.004, (0, 0.085, 0), mat("coffee", "#3A2216", 0.15), 32)
    export("props/chipped_mug.glb", draco=True)

    reset()
    cork = mat("cork", "#B98A55", 0.9, normal="rock", nstrength=0.5, cmap=color_map("cork_c", "#B98A55", 0.35, "noise"))
    paper = mat("paper", "#FBF6EA", 0.85)
    rbox("board_frame", (1.1, 0.8, 0.04), (0, 0, 0.02), mat("frame_wood", "#5A3B26", 0.6, normal="wood"), 0.01)
    rbox("cork", (1.0, 0.7, 0.01), (0, 0, 0.045), cork, 0.002)
    rbox("notice_paper", (0.5, 0.28, 0.004), (-0.2, 0.15, 0.052), paper, 0.0)
    text_mesh("next_shift", "NEXT SHIFT:", 0.06, (-0.2, 0.2, 0.056), mat("red_ink", "#B22222", 0.6), extrude=0.0015)
    text_mesh("eleven_days", "11 DAYS", 0.085, (-0.2, 0.11, 0.056), mat("black_ink", "#1A1A1A", 0.6), extrude=0.0015)
    rbox("photo", (0.26, 0.31, 0.004), (0.3, -0.12, 0.052), mat("photo_border", "#EEE6D2", 0.8), 0.0, rot=(0, 0, 0.06))
    rbox("photo_img", (0.22, 0.2, 0.002), (0.3, -0.09, 0.055), mat("photo_sepia", "#9C8E78", 0.8, cmap=color_map("photo_c", "#9C8E78", 0.5, "noise")), 0.0, rot=(0, 0, 0.06))
    rbox("sticky", (0.3, 0.2, 0.003), (-0.28, -0.18, 0.052), mat("sticky", "#F2D45C", 0.8), 0.0)
    text_mesh("sticky_txt", "STAY BEHIND\nTHE LINE", 0.032, (-0.28, -0.18, 0.055), mat("black_ink", "#1A1A1A", 0.6), extrude=0.001)
    for i, (x, y) in enumerate(((0.02, 0.27), (0.3, 0.02), (-0.28, -0.09))):
        sphere(f"pin_{i}", 0.012, (x, y, 0.06), mat("pin", "#C0392B", 0.35), segs=10, rings=6)
    export("props/notice_board.glb", draco=True)

    reset()
    scuff = mat("toy_metal", "#9AA3AA", 0.45, 0.85, normal="metal", nstrength=0.8, cmap=color_map("toy_c", "#9AA3AA", 0.5, "noise"))
    red = mat("toy_red", "#B03A2E", 0.4, 0.7, normal="metal", nstrength=0.5)
    rbox("toy_body", (0.16, 0.07, 0.09), (0, 0.055, 0), scuff, 0.015)
    rbox("toy_cab", (0.08, 0.055, 0.08), (-0.01, 0.11, 0), red, 0.012)
    cyl("toy_antenna", 0.003, 0.06, (0.03, 0.16, 0), scuff, 6)
    sphere("toy_antenna_tip", 0.008, (0.03, 0.19, 0), red, segs=8, rings=4)
    for x, z in ((-0.05, -0.05), (0.05, -0.05), (-0.05, 0.05), (0.05, 0.05)):
        cyl(f"wheel_{x}_{z}", 0.022, 0.016, (x, 0.022, z), mat("rubber", "#222222", 0.7), 16, rot=(math.pi / 2, 0, 0))
    export("props/metal_toy.glb", draco=True)


if __name__ == "__main__":
    only = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []  # e.g. -- hub characters
    if not only or "props" in only: build_props()
    if not only or "parcel" in only: build_parcel()
    if not only or "hub" in only: build_hub()
    if not only or "bank" in only: build_bank()
    if not only or "characters" in only:
        import build_roblox_cast
        build_roblox_cast.build_all([c for c in ("niko", "sora", "hale")])
    log("done")
