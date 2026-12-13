"""
Studverse V9 cast on the authentic Roblox Starter Rigs (Blender 4.2 add-on "Roblox Starter Rigs").

    blender --background --python studverse_v9/blender/build_roblox_cast.py            # cast + animation bank
    blender --background --python studverse_v9/blender/build_roblox_cast.py -- niko     # one character

  Niko -> Starter_Boy_Rig.blend, Sora -> Starter_Girl_Rig.blend, Hale -> Starter_Man_Rig.blend
  Writes assets/characters/niko_11.glb, sora.glb, hale.glb (+ assets/animations/animations_bank.glb).

The rig's own meshes (classic Roblox head, torso, arms, legs; subdivision + weighted normals applied) are re-skinned onto
rig_studverse_master: the Starter Rig's deform groups are renamed to our bones (BONE_MAP) and our joints are placed on
the Starter Rig's own joints, so the shared animation bank, rig_controller.js and retarget_mixamo.py work unchanged.
The rig's IK/driver controls (Torso Bendiness, Subdivs sliders) do not survive glTF; smooth bending comes from the
applied subdivision plus weights blended across Spine1/Spine2.

Drop-ins (see CUSTOM_PARTS_README.md): assets/custom_parts/hair/<id>_hair.{glb,vrm}, clothes/<id>_outfit.{glb,vrm}.
Without them: painted 2048x2048 clothing on the rig's own UVs and procedural Bezier multi-strand hair.
Licence note (rig README): rigs are free for personal and commercial use; redistributing modified rigs is prohibited.
"""
import bpy, bmesh, math, os, re, shutil, sys, tempfile
import numpy as np
from mathutils import Vector, Matrix
from mathutils.bvhtree import BVHTree

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_starter_kit as kit  # noqa: E402

RIG_DIR = os.path.join(os.environ.get("APPDATA", ""), "Blender Foundation", "Blender", "4.2", "scripts", "addons", "Roblox Starter Rigs", "Rigs")
CUSTOM = os.path.join(kit.ASSETS, "custom_parts")
TEX = 2048

# h = final height (m, matches marks/cameras); colours are sRGB hex.
CAST = {
    "niko": dict(rig="Starter_Boy_Rig.blend", h=1.30, skin="#E8B48C", eye="#6B3B1F", hair="#3B2416", style="messy"),
    "sora": dict(rig="Starter_Girl_Rig.blend", h=1.62, skin="#D9A07A", eye="#3A2418", hair="#1C1311", style="ponytail"),
    "hale": dict(rig="Starter_Man_Rig.blend", h=1.85, skin="#B9805C", eye="#2F3A44", hair="#8E8E8E", style="short"),
}
OUT = {"niko": "niko_11", "sora": "sora", "hale": "hale"}
# Drop-in look: hair tint, outfit main colour, outfit accent (bright details: drawstrings/trim/buttons) -> recoloured textures.
LOOK = {
    "niko": dict(hair="#3B2820", main="#C4572D", accent="#EDE3D2"),
    "sora": dict(hair="#1E1B1A", main="#236B70", accent="#EDE3D2"),
    "hale": dict(hair="#5A5C62", main="#252D3A", accent="#B8975A"),
}
# Chosen sources (copied to the canonical names): see CUSTOM_PARTS_README.md.
PICKS = {"niko_hair": "hair (2).glb", "sora_hair": "hair (5).glb", "hale_hair": "hair.glb",
         }  # outfits: Roblox-native 3D shells (build_outerwear); clothes/<id>_outfit.glb still overrides if dropped in
HELPERS = r"mannequin|dummy|stand|hanger|floor|ground|plane|backdrop|base_?mesh|icosphere|body_?base|^head$"
MAX_TRIS = 15000

# Starter Rig deform group -> rig_studverse_master bone ({S} = Left/Right). "Uppertorso" is split Spine1/Spine2 by height.
BONE_MAP = [
    (r"^Hips$", "Hips"), (r"^Lowertorso$", "Spine1"), (r"^Uppertorso$", "*spine"), (r"^Neck$", "Neck"),
    (r"^Head", "Head"), (r"^Upperarm\.([LR])$", "{S}Arm"), (r"^Lowerarm\.([LR])", "{S}ForeArm"),
    (r"^(Hand|Thumb\d|Pointer\d|Middle\d|Pinkie\d|Finger\d)\.([LR])$", "{S}Hand"),
    (r"^Upperleg\.([LR])$", "{S}UpLeg"), (r"^Lowerleg\.([LR])$", "{S}Leg"), (r"^Foot\.([LR])$", "{S}Foot"), (r"^Toe\.([LR])$", "{S}ToeBase"),
]
PARTS = {"head": r"^Head$", "torso": r"Torso", "arm": r"Arm$", "leg": r"Leg$"}  # meshes kept (classic head only)


def log(m):
    print(f"[cast] {m}", flush=True)


def hexrgb(h):
    return np.array([int(h[i:i + 2], 16) / 255 for i in (1, 3, 5)], dtype=np.float32)


def map_group(name):
    for pat, tgt in BONE_MAP:
        m = re.search(pat, name)
        if m:
            side = next((g for g in m.groups() if g in ("L", "R")), None)
            return tgt.replace("{S}", {"L": "Left", "R": "Right"}.get(side, ""))
    return None


# ---------------------------------------------------------------- rig import
def append_rig(blend):
    path = os.path.join(RIG_DIR, blend)
    if not os.path.exists(path):
        raise SystemExit(f"Roblox Starter Rigs add-on not found: {path}")
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.objects = src.objects
    arm = next(o for o in dst.objects if o.type == "ARMATURE")
    keep = [o for o in dst.objects if o.type == "MESH" and o.parent == arm and any(re.search(p, o.name) for p in PARTS.values())]
    for o in [arm] + keep:
        bpy.context.scene.collection.objects.link(o)
    arm.data.pose_position = "REST"
    bpy.context.view_layer.update()
    return arm, keep


def bake_meshes(arm, meshes, height):
    """World-space rest meshes, turned to face -Y, scaled to `height`, feet on z=0, modifiers applied, groups renamed."""
    mws = {o: o.matrix_world.copy() for o in meshes}
    hb = arm.matrix_world @ arm.data.bones["Head"].head_local
    for o in meshes:  # some rigs (Man) bone-parent the head to a control bone that does not resolve: seat it on Head
        if re.search(PARTS["head"], o.name):
            vs = [mws[o] @ v.co for v in o.data.vertices]
            mn = Vector([min(v[i] for v in vs) for i in range(3)])
            mx = Vector([max(v[i] for v in vs) for i in range(3)])
            if ((mn + mx) / 2 - hb).length > (mx.z - mn.z):
                off = Vector((hb.x - (mn.x + mx.x) / 2, hb.y - (mn.y + mx.y) / 2, hb.z - mn.z))
                mws[o] = Matrix.Translation(off) @ mws[o]
                log(f"seated {o.name} on the Head bone (offset {tuple(round(x, 2) for x in off)})")
    zs = [(mws[o] @ v.co).z for o in meshes for v in o.data.vertices]
    k = height / (max(zs) - min(zs))
    G = Matrix.Translation((0, 0, -min(zs) * k)) @ Matrix.Diagonal((k, k, k, 1)) @ Matrix.Rotation(math.pi, 4, "Z")
    joints = {b.name: G @ (arm.matrix_world @ b.head_local) for b in arm.data.bones}
    for o in meshes:
        o.parent = None
        if o.data.shape_keys:
            o.shape_key_clear()  # corrective keys are driver-only
        o.data = o.data.copy()
        o.data.transform(G @ mws[o])
        o.matrix_world = Matrix.Identity(4)
        for mod in list(o.modifiers):
            if mod.type == "ARMATURE":
                o.modifiers.remove(mod)
        bpy.context.view_layer.objects.active = o
        for mod in list(o.modifiers):
            if mod.type == "SUBSURF":
                mod.levels = max(mod.levels, 2)
            bpy.ops.object.modifier_apply(modifier=mod.name)
    bpy.data.objects.remove(arm)
    return joints, k


def joints_from_rig(rj):
    """rig_studverse_master joint positions (Three.js coords) placed on the Starter Rig's own joints."""
    three = lambda v: (v.x, v.z, -v.y)  # noqa: E731
    g = lambda n: rj[n] if n in rj else None  # noqa: E731
    hipz = (g("Upperleg.L").z + g("Hips").z) / 2
    neck, waist = g("Head"), g("Uppertorso")
    J = {"Hips": (0, hipz, 0), "Spine1": (0, waist.z, 0), "Neck": (0, neck.z, 0)}
    J["Spine"] = (0, (hipz + waist.z) / 2, 0)
    J["Spine2"] = (0, waist.z + 0.5 * (neck.z - waist.z), 0)
    J["Head"] = (0, neck.z + 0.02 * (neck.z - waist.z), 0)
    for S, s in (("Left", "L"), ("Right", "R")):
        lower = g(f"Lowerarm.{s}") or g(f"Lowerarm.{s}.002")
        J[f"{S}Arm"], J[f"{S}ForeArm"], J[f"{S}Hand"] = three(g(f"Upperarm.{s}")), three(lower), three(g(f"Hand.{s}"))
        a = J[f"{S}Arm"]
        J[f"{S}Shoulder"] = (a[0] * 0.45, a[1], 0)
        J[f"{S}UpLeg"], J[f"{S}Leg"], J[f"{S}Foot"], J[f"{S}ToeBase"] = (three(g(f"{n}.{s}")) for n in ("Upperleg", "Lowerleg", "Foot", "Toe"))
    h = J["Neck"][1] - J["Spine1"][1]
    sp2 = J["Spine2"]
    J["CoatHem"] = (0, J["Hips"][1], -0.5 * h)
    J["BagStrap"] = (-0.3 * h, sp2[1] + 0.2 * h, -0.4 * h)
    for S in ("Left", "Right"):
        hd = J[f"{S}Hand"]
        J[f"HandSocket{S[0]}"] = (hd[0], hd[1] - 0.2 * h, hd[2])
    J["HeadSocket"] = (0, J["Head"][1] + 1.0 * h, 0)
    J["BackSocket"] = (0, sp2[1], -0.45 * h)
    return J


def reskin(o, J, part):
    """Rename/merge Starter Rig groups onto our bones; heads (bone-parented, no groups) go fully to Head."""
    n = len(o.data.vertices)
    acc = {}
    for g in o.vertex_groups:
        tgt = map_group(g.name)
        if not tgt:
            continue
        for v in o.data.vertices:
            for e in v.groups:
                if e.group == g.index and e.weight > 0:
                    acc.setdefault(tgt, np.zeros(n))[v.index] += e.weight
    if part == "head" or not acc:
        acc = {"Head": np.ones(n)} if part == "head" else acc
    if "*spine" in acc:  # blend the upper torso across Spine1 -> Spine2 so the chest bends smoothly
        w = acc.pop("*spine")
        z = np.array([v.co.z for v in o.data.vertices])
        s2, s1 = J["Spine2"][1], J["Spine1"][1]
        t = np.clip((z - s1) / max(1e-6, s2 - s1) - 0.3, 0, 1)
        t = t * t * (3 - 2 * t)
        acc["Spine1"] = acc.get("Spine1", np.zeros(n)) + w * (1 - t)
        acc["Spine2"] = acc.get("Spine2", np.zeros(n)) + w * t
    tot = sum(acc.values())
    tot[tot == 0] = 1
    o.vertex_groups.clear()
    for tgt, w in acc.items():
        vg = o.vertex_groups.new(name=tgt)
        for i in np.nonzero(w > 1e-4)[0]:
            vg.add([int(i)], float(w[i] / tot[i]), "REPLACE")


# ---------------------------------------------------------------- painted clothing (2048, by 3D position on the rig's UVs)
def keep_uv(o, name):
    """Make `name` the only UV layer (exported as TEXCOORD_0)."""
    uvs = o.data.uv_layers
    keep = name if uvs.get(name) else uvs[0].name
    for n in [l.name for l in uvs if l.name != keep]:
        if uvs.get(n):
            uvs.remove(uvs[n])
    uvs[0].name = "UVMap"


def rasterize(o, fn, size=TEX):
    """Paint fn(P[n,3], N[n,3]) -> rgb[n,3] (sRGB) into the UV layout of `o` (world-space P/N per texel)."""
    me = o.data
    me.calc_loop_triangles()
    uv = np.zeros(len(me.loops) * 2)
    me.uv_layers[0].data.foreach_get("uv", uv)
    uv = uv.reshape(-1, 2) * size
    co = np.zeros(len(me.vertices) * 3)
    me.vertices.foreach_get("co", co)
    co = co.reshape(-1, 3)
    nr = np.zeros(len(me.vertices) * 3)
    me.vertices.foreach_get("normal", nr)
    nr = nr.reshape(-1, 3)
    img = np.zeros((size, size, 3), np.float32)
    filled = np.zeros((size, size), bool)
    for tri in me.loop_triangles:
        L, V = tri.loops, tri.vertices
        t = uv[list(L)]
        x0, y0 = np.floor(t.min(0)).astype(int)
        x1, y1 = np.ceil(t.max(0)).astype(int)
        x0, y0, x1, y1 = max(x0, 0), max(y0, 0), min(x1, size - 1), min(y1, size - 1)
        if x1 < x0 or y1 < y0:
            continue
        gx, gy = np.meshgrid(np.arange(x0, x1 + 1) + 0.5, np.arange(y0, y1 + 1) + 0.5)
        (ax, ay), (bx, by), (cx, cy) = t
        den = (by - cy) * (ax - cx) + (cx - bx) * (ay - cy)
        if abs(den) < 1e-9:
            continue
        l1 = ((by - cy) * (gx - cx) + (cx - bx) * (gy - cy)) / den
        l2 = ((cy - ay) * (gx - cx) + (ax - cx) * (gy - cy)) / den
        l3 = 1 - l1 - l2
        m = (l1 >= -0.02) & (l2 >= -0.02) & (l3 >= -0.02)
        if not m.any():
            continue
        lam = np.stack([l1[m], l2[m], l3[m]], 1)
        P = lam @ co[list(V)]
        N = lam @ nr[list(V)]
        rgb = fn(P, N)
        ys, xs = gy[m].astype(int), gx[m].astype(int)
        img[ys, xs] = rgb
        filled[ys, xs] = True
    for _ in range(6):  # dilate islands so mip-mapping never pulls in black seams
        for dy, dx in ((0, 1), (0, -1), (1, 0), (-1, 0)):
            sh = np.roll(filled, (dy, dx), (0, 1))
            si = np.roll(img, (dy, dx), (0, 1))
            add = sh & ~filled
            img[add] = si[add]
            filled |= add
    return img


def noise2(P, scale, seed=0):
    """Cheap smooth value noise on world positions (fabric mottling), returns ~[-1, 1]."""
    q = P * scale + seed
    return (np.sin(q[:, 0] * 1.7 + np.sin(q[:, 2] * 2.3)) * np.cos(q[:, 1] * 2.1 + q[:, 2] * 0.7) + np.sin(q[:, 2] * 3.1 + q[:, 0])) * 0.5


def to_image(name, rgb):
    size = rgb.shape[0]
    img = bpy.data.images.new(name, size, size, alpha=False)
    px = np.ones((size, size, 4), np.float32)
    px[..., :3] = np.clip(rgb, 0, 1)
    img.pixels.foreach_set(px.ravel())  # 8-bit sRGB image: values are sRGB
    img.file_format = "JPEG"
    img.pack()
    return img


def painted_mat(name, img, rough, normal="fabric", nstrength=0.3, nscale=8.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Roughness"].default_value = rough
    t = nt.nodes.new("ShaderNodeTexImage")
    t.image = img
    nt.links.new(t.outputs["Color"], bsdf.inputs["Base Color"])
    if normal:
        tc, mp = nt.nodes.new("ShaderNodeTexCoord"), nt.nodes.new("ShaderNodeMapping")
        mp.inputs["Scale"].default_value = (nscale, nscale, 1)
        nt.links.new(tc.outputs["UV"], mp.inputs["Vector"])
        nm_t = nt.nodes.new("ShaderNodeTexImage")
        nm_t.image = kit.normal_map(normal)
        nt.links.new(mp.outputs["Vector"], nm_t.inputs["Vector"])
        nm = nt.nodes.new("ShaderNodeNormalMap")
        nm.inputs["Strength"].default_value = nstrength
        nt.links.new(nm_t.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def outfit_rules(cid, c, B):
    """Per-character texel shaders. B = body measurements in Blender metres (front = -Y)."""
    skin = hexrgb(c["skin"])
    zt, zb, hw, H = B["zt"], B["zb"], B["hw"], B["zt"] - B["zb"]

    def base(P, col, var=0.035, sc=40):
        return col[None, :] * (1 + var * noise2(P, sc))[:, None]

    def band(v, a, b):
        return (v >= a) & (v <= b)

    def torso(P, N):  # inner layer under the 3D outerwear shell (Niko's tee shows through the open front)
        under = {"niko": "#EDE3D2", "sora": "#1D5E62", "hale": "#DDE3EA"}[cid]
        return base(P, hexrgb(under), 0.02)

    def arm(P, N):
        z, zh = P[:, 2], B["zhand"]
        L = B["zarm"] - zh
        if cid == "niko":
            col = base(P, hexrgb("#B5532A"))
            col[(z > zh) & (z < zh + 0.1 * L)] = hexrgb("#C9713F")
        elif cid == "sora":
            col = base(P, hexrgb("#1E6E6A"))
            cuff = (z > zh) & (z < zh + 0.12 * L)
            col[cuff] = hexrgb("#EFE6D2") * (0.93 + 0.07 * (np.mod(np.arctan2(P[cuff, 1], P[cuff, 0]) * 20, 1) < 0.5))[:, None]
        else:
            col = base(P, hexrgb("#2C3442"))
            for a in (0.08, 0.13):
                col[(z > zh + a * L) & (z < zh + (a + 0.015) * L)] = hexrgb("#C9A34A")
        col[z <= zh] = base(P[z <= zh], skin, 0.015)
        return col

    def leg(P, N):
        z = P[:, 2]
        pants = {"niko": "#2F3640", "sora": "#24252B", "hale": "#3A3F47"}[cid]
        shoe = {"niko": "#E7E7E2", "sora": "#3B2D24", "hale": "#1E1A17"}[cid]
        sole = {"niko": "#8B8F94", "sora": "#1C1A18", "hale": "#121110"}[cid]
        top = B["zankle"] + (0.18 * (B["zhip"] - B["zankle"]) if cid == "hale" else 0.02 * B["h"])
        col = base(P, hexrgb(pants))
        col[z < top] = base(P[z < top], hexrgb(shoe), 0.02)
        col[z < 0.025 * B["h"]] = hexrgb(sole)
        if cid == "niko":
            col[(z < top) & (z > top - 0.012 * B["h"])] = hexrgb("#C0392B")  # sneaker stripe
        return col

    return {"torso": torso, "arm": arm, "leg": leg}


# ---------------------------------------------------------------- Roblox-native 3D outerwear (shell of the rig's own meshes)
WEAR = {  # main, trim (cuffs/hem/collar), detail
    "niko": dict(main="#C4572D", trim="#8E3A1C", detail="#D8D2C4"),
    "sora": dict(main="#236B70", trim="#EDE3D2", detail="#EDE3D2"),
    "hale": dict(main="#252D3A", trim="#1C222D", detail="#B8934A"),
}


def shell_rules(cid, B):
    w = WEAR[cid]
    zt, zb, hw, H = B["zt"], B["zb"], B["hw"], B["zt"] - B["zb"]

    def base(P, col, var=0.035):
        return hexrgb(col)[None, :] * (1 + var * noise2(P, 40))[:, None]

    def torso(P, N):
        x, v, front = P[:, 0] / hw, (P[:, 2] - zb) / H, P[:, 1] < 0
        ax = np.abs(x)
        col = base(P, w["main"])
        rib = v < 0.08
        col[rib] = base(P[rib], w["trim"]) * (0.92 + 0.08 * (np.mod(P[rib, 0] * 150, 1) < 0.5))[:, None]
        if cid == "niko":
            col[front & (ax < 0.27) & (ax > 0.2)] = hexrgb(w["detail"])  # zipper tape along the open front
            col[front & (ax > 0.2) & (ax < 0.215)] = hexrgb("#9A9A94")
            for lo in (0.5, 0.85):  # welt pocket seams
                col[front & (ax > 0.45) & (ax < 0.8) & (np.abs(v - (0.32 if lo == 0.5 else 0.34)) < 0.008)] = hexrgb(w["trim"])
            col[~front & (np.abs(v - 0.74) < 0.006)] = hexrgb(w["trim"])
        elif cid == "sora":
            col[rib] = base(P[rib], w["main"]) * 0.82  # dark-teal rib waist, cream cuffs on the sleeves
            col[(np.abs(x) > 0.97) & (v > 0.1)] = base(P[(np.abs(x) > 0.97) & (v > 0.1)], w["main"]) * 0.9  # side seams
        else:
            belt = (v > 0.1) & (v < 0.17)
            col[belt] = hexrgb("#1A1715")
            col[front & (ax < 0.012)] = hexrgb(w["trim"])  # front placket seam
        return col

    def arm(P, N):
        z, zh = P[:, 2], B["zhand"]
        L = B["zarm"] - zh
        col = base(P, w["main"])
        cuff = z < zh + 0.11 * L
        cc = w["trim"] if cid != "hale" else w["main"]
        col[cuff] = base(P[cuff], cc) * (0.93 + 0.07 * (np.mod(np.arctan2(P[cuff, 1], P[cuff, 0]) * 18, 1) < 0.5))[:, None]
        if cid == "hale":
            col[(z > zh + 0.08 * L) & (z < zh + 0.095 * L)] = hexrgb(w["detail"])
        return col

    return {"torso": torso, "arm": arm}


def build_outerwear(cid, meshes, part, B, J, h):
    """Duplicate the rig's quad torso + arms (same weights, same UVs), cut at the wrist (and Niko's open front),
    push 6 mm out along the normals and solidify 4 mm: real fabric thickness, zero holes, zero poke-through."""
    rules = shell_rules(cid, B)
    out = []
    for o in meshes:
        p = part[o]
        if p not in ("torso", "arm"):
            continue
        sh = o.copy()
        sh.data = o.data.copy()
        sh.modifiers.clear()
        kit.link(sh)
        sh.name = f"{cid}_wear_{p}_{o.name.strip().replace(' ', '_')}"
        bm = bmesh.new()
        bm.from_mesh(sh.data)
        bm.faces.ensure_lookup_table()
        drop = []
        for f in bm.faces:
            c = f.calc_center_median()
            if p == "arm" and c.z < B["zhand"] + 0.012 * h:
                drop.append(f)  # hands stay bare Roblox skin
            elif p == "torso" and cid == "niko" and c.y < 0 and abs(c.x) < 0.2 * B["hw"] and c.z > B["zb"] + 0.02 * h:
                drop.append(f)  # open front: the cream tee shows down the centre
        bmesh.ops.delete(bm, geom=drop, context="FACES")
        bm.normal_update()
        for v in bm.verts:
            v.co += v.normal * 0.006
        bm.to_mesh(sh.data)
        bm.free()
        sol = sh.modifiers.new("sol", "SOLIDIFY")
        sol.thickness, sol.offset, sol.use_rim = 0.004, 1.0, True
        bpy.context.view_layer.objects.active = sh
        bpy.ops.object.modifier_apply(modifier=sol.name)
        sh.data.materials.clear()
        img = to_image(f"{sh.name}_c", rasterize(sh, rules[p]))
        sh.data.materials.append(painted_mat(f"{sh.name}", img, 0.85, "knit" if cid == "sora" else "fabric", 0.25))
        for poly in sh.data.polygons:
            poly.use_smooth = True
        out.append(sh)
    out += wear_details(cid, B, J, h)
    return out


def wear_details(cid, B, J, h):
    """Sculpted 3D pieces (rigid on one bone). Built in Three.js coords: (x, up, front)."""
    w = WEAR[cid]
    fab = lambda n, col: kit.mat(f"{cid}_{n}", col, 0.85)  # noqa: E731
    main, trim = fab("wear_main", w["main"]), fab("wear_trim", w["trim"])
    zt, zb, hw, hd = B["zt"], B["zb"], B["hw"], B["hd"]
    H = zt - zb
    fr = hd + 0.012  # just in front of the shell
    pieces = []

    def add(ob, bone):
        vg = ob.vertex_groups.new(name=bone)
        vg.add(list(range(len(ob.data.vertices))), 1.0, "REPLACE")
        pieces.append(ob)

    gap = math.radians(70 if cid == "niko" else 40)
    if cid == "hale":  # standing collar ring (Niko/Sora tubes removed in Phase 8), open at the front
        add(kit.torus(f"{cid}_collar", hw * 0.62, 0.045 * hw * (1.4 if cid == "hale" else 1.0), (0, zt + 0.004, 0), trim if cid == "niko" else main,
                      arc=2 * math.pi - 2 * gap, start=-math.pi / 2 + gap, rsegs=12, segs=40), "Spine2")
    if cid == "sora":
        add(kit.rbox("sora_pouch", (hw * 0.95, H * 0.3, 0.022), (0, zb + H * 0.22, fr), main, 0.01), "Spine1")
        add(kit.rbox("sora_pouch_rim", (hw * 0.97, H * 0.025, 0.026), (0, zb + H * 0.37, fr), fab("wear_dark", "#1B5458"), 0.006), "Spine1")
        for sx in (-1, 1):
            x = 0.16 * hw * sx
            add(kit.tube(f"sora_string_{sx}", [(x, zt - 0.01, fr), (x * 1.05, zt - 0.08 * H, fr + 0.004), (x * 1.1, zt - 0.3 * H, fr + 0.002)],
                         0.0065, 0.005, trim, sides=8), "Spine2")
    if cid == "hale":
        for sx in (-1, 1):  # folded lapels, shoulder tabs, brass buttons
            add(kit.rbox(f"hale_lapel_{sx}", (hw * 0.28, H * 0.34, 0.014), (0.2 * hw * sx, zt - H * 0.16, fr), fab("wear_lapel", "#1E2532"), 0.006,
                         rot=(0, 0, -0.32 * sx)), "Spine2")
            add(kit.rbox(f"hale_tab_{sx}", (hw * 0.32, 0.012, hd * 0.55), (0.62 * hw * sx, zt + 0.004, 0), trim, 0.004), "Spine2")
            for bv in (0.3, 0.46, 0.62):
                add(kit.sphere(f"hale_btn_{sx}_{bv}", 0.011, (0.27 * hw * sx, zb + H * bv, fr + 0.002), kit.mat("hale_brass", w["detail"], 0.45, 0.0),
                               scale=(1, 1, 0.5), segs=14, rings=8), "Spine1")
        add(kit.rbox("hale_buckle", (0.06, 0.045, 0.012), (0, zb + H * 0.135, fr + 0.002), kit.mat("hale_brass", w["detail"], 0.45, 0.0), 0.004), "Spine1")
        for zf in (1, -1):  # coat tails: slightly longer hem front and back
            add(kit.rbox(f"hale_tail_{zf}", (hw * 1.95, 0.12 * h * 0.5, 0.014), (0, zb - 0.025 * h, zf * (hd + 0.006)), main, 0.006), "Hips")
    return pieces


# ---------------------------------------------------------------- face decal layer from the rig's native Face UV
def build_face_arc(head, hh):
    me = head.data
    face_uv = me.uv_layers.get("Face")
    bm = bmesh.new()
    bm.from_mesh(me)
    uvl = bm.loops.layers.uv[face_uv.name]
    drop = []
    for f in bm.faces:
        u = sum((l[uvl].uv for l in f.loops), Vector((0, 0))) / len(f.loops)
        if not (0.0 < u.x < 1.0 and 0.0 < u.y < 1.0 and f.normal.y < -0.15):
            drop.append(f)
    bmesh.ops.delete(bm, geom=drop, context="FACES")
    for v in bm.verts:
        v.co += v.normal * 0.004 * hh
    for name in [l.name for l in me.uv_layers if l.name != face_uv.name]:
        bm.loops.layers.uv.remove(bm.loops.layers.uv[name])
    nm = bpy.data.meshes.new("FaceArc")
    bm.to_mesh(nm)
    bm.free()
    nm.uv_layers[0].name = "UVMap"
    for p in nm.polygons:
        p.use_smooth = True
    ob = kit.link(bpy.data.objects.new("FaceArc", nm))
    ob.data.materials.append(kit.mat("face_arc", "#FFFFFF", 0.5, blend="BLEND"))
    vg = ob.vertex_groups.new(name="Head")
    vg.add(list(range(len(nm.vertices))), 1.0, "REPLACE")
    return ob


# ---------------------------------------------------------------- procedural Bezier multi-strand hair (full skull)
STYLE = {  # hairline height (head heights from centre) at front/side/back, strand extra length, count, messiness
    "messy": dict(front=0.30, side=-0.02, back=-0.42, extra=(0.05, 0.10, 0.10), n=170, mess=0.35, thick=0.05),
    "ponytail": dict(front=0.32, side=-0.25, back=-0.20, extra=(0.03, 0.18, 0.05), n=190, mess=0.08, thick=0.035),
    "short": dict(front=0.36, side=0.02, back=-0.36, extra=(0.02, 0.03, 0.02), n=150, mess=0.05, thick=0.025),
}


def bezier(p0, p1, p2, p3, t):
    u = 1 - t
    return p0 * u ** 3 + p1 * 3 * u * u * t + p2 * 3 * u * t * t + p3 * t ** 3


def build_hair(cid, c, head, rng, strands=True, color=None):
    st = dict(STYLE[c["style"]])
    if not strands:  # cap under custom hair: hairline tucked well inside the custom fringe
        st.update(front=0.40, side=0.05, back=-0.30, n=0)
    me = head.data
    mn = Vector([min(v.co[i] for v in me.vertices) for i in range(3)])
    mx = Vector([max(v.co[i] for v in me.vertices) for i in range(3)])
    C, hh = (mn + mx) / 2, mx.z - mn.z
    bm = bmesh.new()
    bm.from_mesh(me)
    bvh = BVHTree.FromBMesh(bm)
    bm.free()

    def surf(d, off):
        hit = bvh.ray_cast(C + d * hh * 2, -d)
        p = hit[0] if hit[0] else C + d * hh * 0.5
        return p + d * off * hh

    def hairline(phi):  # phi = 0 front (-Y), pi back
        wf, wb = max(0.0, math.cos(phi)) ** 2, max(0.0, -math.cos(phi)) ** 2
        return C.z + hh * (wf * st["front"] + wb * st["back"] + (1 - wf - wb) * st["side"])

    def dirn(theta, phi):
        return Vector((math.sin(theta) * math.sin(phi), -math.sin(theta) * math.cos(phi), math.cos(theta)))

    def theta_end(phi):
        lo, hi = 0.05, math.pi * 0.95
        for _ in range(28):  # bisect the polar angle where the surface reaches the hairline
            mid = (lo + hi) / 2
            if surf(dirn(mid, phi), 0).z > hairline(phi):
                lo = mid
            else:
                hi = mid
        return lo

    hb = bmesh.new()
    # 1) Cap: shrink-wrapped shell over 100% of the skull down to the hairline (no gaps from any angle).
    rings, segs = 40, 72
    grid = []
    for i in range(rings + 1):
        row = []
        for j in range(segs):
            phi = 2 * math.pi * j / segs
            th = theta_end(phi) * (i / rings) if i else 0.0
            row.append(hb.verts.new(surf(dirn(th, phi), 0.012)))
        grid.append(row)
    for i in range(rings):
        for j in range(segs):
            a, b = grid[i], grid[i + 1]
            hb.faces.new((a[j], b[j], b[(j + 1) % segs], a[(j + 1) % segs]) if i else (a[0], b[j], b[(j + 1) % segs]))
    # 2) Strands: tapered ribbons on cubic Bezier paths from the crown, hugging the cap, past the hairline.
    golden = math.pi * (3 - math.sqrt(5))
    for k in range(st["n"]):
        phi = (k * golden) % (2 * math.pi) + rng.normal(0, 0.05)
        te = theta_end(phi)
        t0 = te * (0.05 + 0.25 * rng.random())
        side = abs(math.sin(phi))
        extra = (st["extra"][0] * max(0, math.cos(phi)) ** 2 + st["extra"][2] * max(0, -math.cos(phi)) ** 2 + st["extra"][1] * side ** 2)
        extra *= 0.6 + 0.8 * rng.random()
        lift = 0.02 + st["thick"] * (0.5 + rng.random())
        P = [surf(dirn(t0 + (te - t0) * f, phi), lift * (1 - 0.6 * f) + 0.012) for f in (0, 0.35, 0.7, 1.0)]
        tip_dir = (P[3] - P[2]).normalized()
        tip_dir = (tip_dir + Vector((0, 0, -1.2))).normalized()
        tip = P[3] + tip_dir * extra * hh + Vector(rng.normal(0, st["mess"] * 0.05, 3)) * hh
        if st["mess"] > 0.2 and rng.random() < 0.3:
            tip += Vector((0, 0, 0.06 * hh))  # messy upward flick
        pts = [bezier(P[0], P[1], P[2], P[3], t / 10) for t in range(10)] + [P[3] + (tip - P[3]) * (t / 5) for t in range(1, 6)]
        w0 = hh * (0.07 + 0.04 * rng.random())
        ring_prev = None
        nseg = len(pts)
        for i, p in enumerate(pts):
            f = i / (nseg - 1)
            tan = (pts[min(i + 1, nseg - 1)] - pts[max(i - 1, 0)]).normalized()
            out = (p - C).normalized()
            side_v = tan.cross(out).normalized()
            nrm = side_v.cross(tan).normalized()
            w = w0 * (1 - f) ** 0.7 + hh * 0.004
            t_ = w * 0.28
            ring = [hb.verts.new(p + side_v * math.cos(a) * w + nrm * math.sin(a) * t_) for a in (2 * math.pi * q / 8 for q in range(8))]
            if ring_prev:
                for q in range(8):
                    hb.faces.new((ring_prev[q], ring_prev[(q + 1) % 8], ring[(q + 1) % 8], ring[q]))
            ring_prev = ring
    if strands and c["style"] == "ponytail":  # side-back ponytail with a tie
        root = surf(dirn(1.75, math.pi * 0.85), 0.03)
        p1 = root + Vector((0.08, 0.12, -0.15)) * hh
        p2 = root + Vector((0.12, 0.2, -0.55)) * hh
        p3 = root + Vector((0.05, 0.18, -0.95)) * hh
        prev = None
        for i in range(25):
            t = i / 24
            p = bezier(root, p1, p2, p3, t)
            tan = (bezier(root, p1, p2, p3, min(1, t + 0.04)) - bezier(root, p1, p2, p3, max(0, t - 0.04))).normalized()
            a_ = tan.cross(Vector((1, 0, 0))).normalized()
            b_ = tan.cross(a_).normalized()
            r = hh * (0.11 * math.sin(math.pi * min(1, 0.15 + t)) ** 0.6 + 0.01)
            ring = [hb.verts.new(p + (a_ * math.cos(q * math.pi / 6) + b_ * math.sin(q * math.pi / 6)) * r) for q in range(12)]
            if prev:
                for q in range(12):
                    hb.faces.new((prev[q], prev[(q + 1) % 12], ring[(q + 1) % 12], ring[q]))
            prev = ring
    bmesh.ops.recalc_face_normals(hb, faces=hb.faces)
    hm = bpy.data.meshes.new(f"{cid}_hair")
    hb.to_mesh(hm)
    hb.free()
    for p in hm.polygons:
        p.use_smooth = True
    ob = kit.link(bpy.data.objects.new(f"{cid}_hair", hm))
    col = color or c["hair"]
    ob.data.materials.append(kit.mat(f"{cid}_hair{'' if strands else '_cap'}", col, 0.64, cmap=kit.color_map(f"{cid}_hair_c{strands}", col, 0.3, "noise")))
    vg = ob.vertex_groups.new(name="Head")
    vg.add(list(range(len(hm.vertices))), 1.0, "REPLACE")
    return ob


# ---------------------------------------------------------------- custom drop-ins
def find_part(kind, name):
    for ext in (".glb", ".vrm"):
        p = os.path.join(CUSTOM, kind, name + ext)
        if os.path.exists(p):
            return p
    return None


def import_part(path, keep_re):
    """glTF/.vrm (VRM is a glTF container) -> mesh objects whose name or material matches keep_re. Never edits geometry."""
    src = path
    if path.lower().endswith(".vrm"):
        src = os.path.join(tempfile.mkdtemp(), "part.glb")
        shutil.copyfile(path, src)
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=src, import_shading="SMOOTH")
    new = [o for o in bpy.data.objects if o not in before]
    keep = []
    for o in new:
        if o.type == "MESH" and (keep_re is None or re.search(keep_re, o.name + " " + " ".join(m.name for m in o.data.materials if m), re.I)):
            mw = o.matrix_world.copy()
            o.parent = None
            o.modifiers.clear()
            o.data.transform(mw)
            o.matrix_world = Matrix.Identity(4)
            o.vertex_groups.clear()
            keep.append(o)
    for o in new:
        if o not in keep:
            bpy.data.objects.remove(o)
    out = []
    for o in keep:
        if re.search(HELPERS, o.name, re.I) or not o.data.polygons:
            log(f"  stripped helper mesh {o.name}")
            bpy.data.objects.remove(o)
            continue
        tris = sum(len(p.vertices) - 2 for p in o.data.polygons)
        if tris > MAX_TRIS:
            d = o.modifiers.new("dec", "DECIMATE")
            d.ratio = MAX_TRIS * 0.8 / tris
            bpy.context.view_layer.objects.active = o
            bpy.ops.object.modifier_apply(modifier=d.name)
            log(f"  decimated {o.name}: {tris} -> {sum(len(p.vertices) - 2 for p in o.data.polygons)} tris")
        for poly in o.data.polygons:
            poly.use_smooth = True
        out.append(o)
    return out


def tris_of(objs):
    return sum(len(p.vertices) - 2 for o in objs for p in o.data.polygons)


def recolor_material(o, main, accent, size=1024, rough=0.85, name="outfit"):
    """Fabric pass: source base-colour detail remapped onto `main`; much brighter details (strings/trim/buttons) -> `accent`.
    Keeps the source normal map, drops ORM (matte: roughness `rough`, metalness 0)."""
    for slot in o.material_slots:
        m = slot.material
        if not m or not m.use_nodes:
            continue
        nt = m.node_tree
        bsdf = next((n for n in nt.nodes if n.type == "BSDF_PRINCIPLED"), None)
        if not bsdf:
            continue
        link = bsdf.inputs["Base Color"].links
        src = link[0].from_node if link and link[0].from_node.type == "TEX_IMAGE" else None
        new = bpy.data.materials.new(f"{name}_{m.name}")
        new.use_nodes = True
        n2 = new.node_tree
        b2 = next(n for n in n2.nodes if n.type == "BSDF_PRINCIPLED")
        b2.inputs["Roughness"].default_value, b2.inputs["Metallic"].default_value = rough, 0.0
        b2.inputs["Specular IOR Level"].default_value = 0.25
        if src and src.image:
            img = src.image.copy()
            img.scale(size, size)
            px = np.array(img.pixels[:], np.float32).reshape(size, size, 4)
            L = px[..., :3] @ np.array([0.2126, 0.7152, 0.0722], np.float32)
            med = max(1e-3, float(np.median(L)))
            r = L / med
            shade = np.clip(r, 0.55, 1.45) ** 0.75
            col = hexrgb(main)[None, None, :] * shade[..., None]
            a = np.clip((r - 1.9) / 0.8, 0, 1)[..., None]
            col = col * (1 - a) + hexrgb(accent)[None, None, :] * (0.85 + 0.15 * np.clip(r, 0, 2)[..., None] / 2) * a
            out = to_image(f"{name}_{m.name}_c", col)
            t = n2.nodes.new("ShaderNodeTexImage")
            t.image = out
            n2.links.new(t.outputs["Color"], b2.inputs["Base Color"])
            bpy.data.images.remove(img)
        else:
            b2.inputs["Base Color"].default_value = (*kit.srgb_to_lin(main), 1)
        nl = bsdf.inputs["Normal"].links
        if nl and nl[0].from_node.type == "NORMAL_MAP":
            nmap = nl[0].from_node
            tl = nmap.inputs["Color"].links
            if tl and tl[0].from_node.type == "TEX_IMAGE" and tl[0].from_node.image:
                ni = tl[0].from_node.image.copy()
                ni.scale(size, size)
                ni.colorspace_settings.name = "Non-Color"
                ni.file_format = "JPEG"
                ni.pack()
                t = n2.nodes.new("ShaderNodeTexImage")
                t.image = ni
                nm = n2.nodes.new("ShaderNodeNormalMap")
                nm.inputs["Strength"].default_value = 0.8
                n2.links.new(t.outputs["Color"], nm.inputs["Color"])
                n2.links.new(nm.outputs["Normal"], b2.inputs["Normal"])
        slot.material = new


def push_outside(objs, target, offset):
    """Move only the vertices that sit inside `target` out to its surface + offset (no poke-through, shape kept elsewhere)."""
    for o in objs:
        sw = o.modifiers.new("sw", "SHRINKWRAP")
        sw.target, sw.wrap_method, sw.wrap_mode, sw.offset = target, "NEAREST_SURFACEPOINT", "OUTSIDE", offset
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier=sw.name)


def joined_copy(objs, name):
    cps = []
    for o in objs:
        cp = o.copy()
        cp.data = o.data.copy()
        cp.modifiers.clear()
        kit.link(cp)
        cps.append(cp)
    bpy.ops.object.select_all(action="DESELECT")
    for cp in cps:
        cp.select_set(True)
    bpy.context.view_layer.objects.active = cps[0]
    bpy.ops.object.join()
    ob = bpy.context.view_layer.objects.active
    ob.name = name
    return ob


def bounds(objs):
    vs = [v.co for o in objs for v in o.data.vertices]
    return Vector([min(v[i] for v in vs) for i in range(3)]), Vector([max(v[i] for v in vs) for i in range(3)])


def fit_into(objs, mn_t, mx_t, by="z"):
    mn, mx = bounds(objs)
    i = "xyz".index(by)
    k = (mx_t[i] - mn_t[i]) / max(1e-6, mx[i] - mn[i])
    ct, cs = (mn_t + mx_t) / 2, (mn + mx) / 2
    for o in objs:
        for v in o.data.vertices:
            v.co = ct + (v.co - cs) * k


def custom_hair(cid, head, face):
    path = find_part("hair", f"{cid}_hair")
    if not path:
        return None
    objs = import_part(path, r"hair" if path.lower().endswith(".vrm") else None)
    if not objs:
        return None
    mn, mx = bounds([head])
    hc, w, hh = (mn + mx) / 2, mx.x - mn.x, mx.z - mn.z
    smn, smx = bounds(objs)
    k = w * 1.12 / (smx.x - smn.x)
    sc_ = (smn + smx) / 2
    for o in objs:  # uniform scale to the head width, centred on the head, slightly forward
        for v in o.data.vertices:
            v.co = Vector((hc.x, hc.y - 0.02 * hh, hc.z)) + (v.co - sc_) * k
    # Seat: the fringe (front, centre third) ends just above the eyes (canvas brow/eye-top band, ~36% down the face).
    fmn, fmx = bounds([face])
    brow = fmx.z - 0.36 * (fmx.z - fmn.z)
    front = sorted(v.co.z for o in objs for v in o.data.vertices if v.co.y < hc.y - 0.3 * hh and abs(v.co.x - hc.x) < 0.25 * w)
    top = max(v.co.z for o in objs for v in o.data.vertices)
    dz = (brow - front[len(front) // 50]) if front else 0.0  # lowest strands (2nd percentile) end at the brow line
    dz = min(dz, mx.z + 0.12 * hh - top)  # never float the crown off the head
    for o in objs:
        for v in o.data.vertices:
            v.co.z += dz
    for o in objs:  # drop thin loose islands that float above the crown
        bm = bmesh.new()
        bm.from_mesh(o.data)
        seen, drop = set(), []
        for v0 in bm.verts:
            if v0 in seen:
                continue
            isl, stack = [], [v0]
            while stack:
                v = stack.pop()
                if v in seen:
                    continue
                seen.add(v)
                isl.append(v)
                stack += [e.other_vert(v) for e in v.link_edges]
            zs_ = [v.co.z for v in isl]
            ys_ = [v.co.y for v in isl]
            xs_ = [v.co.x for v in isl]
            small = len(isl) < 0.05 * len(bm.verts)
            crown_loop = small and (min(zs_) + max(zs_)) / 2 > mx.z  # thin loop/ahoge arcing above the crown
            face_spike = (small and max(ys_) < hc.y - 0.25 * hh and abs(sum(xs_) / len(xs_) - hc.x) < 0.3 * w
                          and min(zs_) < fmn.z + 0.45 * (fmx.z - fmn.z))  # strand hanging down the middle of the face
            if crown_loop or face_spike:
                drop += isl
        if drop:
            bmesh.ops.delete(bm, geom=drop, context="VERTS")
            log(f"  {cid}: removed {len(drop)} floating crown verts")
        bm.to_mesh(o.data)
        bm.free()
    push_outside(objs, head, 0.008 * hh)  # zero scalp poke-through
    for o in objs:
        o.data.materials.clear()
        o.data.materials.append(kit.mat(f"{cid}_hair_custom", LOOK[cid]["hair"], 0.64,
                                        cmap=kit.color_map(f"{cid}_hair_custom_c", LOOK[cid]["hair"], 0.25, "noise")))
        vg = o.vertex_groups.new(name="Head")
        vg.add(list(range(len(o.data.vertices))), 1.0, "REPLACE")
    log(f"{cid}: custom hair {os.path.basename(path)} <- {PICKS.get(f'{cid}_hair', '?')} ({tris_of(objs)} tris)")
    return objs


def custom_outfit(cid, body, part, h):
    path = find_part("clothes", f"{cid}_outfit")
    if not path:
        return None
    objs = import_part(path, r"body|cloth|outfit|tops|bottoms|jacket|shirt|pants|shoe" if path.lower().endswith(".vrm") else None)
    if not objs:
        return None
    upper = [o for o in body if part[o] in ("torso", "arm")]
    umn, umx = bounds(upper)
    tmn, tmx = bounds([o for o in body if part[o] == "torso"])
    # Non-uniform fit: sleeves span the Roblox arms, collar just above the shoulders, hem just below the torso.
    tgt_mn = Vector((umn.x, tmn.y - 0.12 * (tmx.y - tmn.y), tmn.z - 0.04 * h))
    tgt_mx = Vector((umx.x, tmx.y + 0.12 * (tmx.y - tmn.y), tmx.z + 0.03 * h))
    smn, smx = bounds(objs)
    ks = Vector([(tgt_mx[i] - tgt_mn[i]) / max(1e-6, smx[i] - smn[i]) for i in range(3)])
    for o in objs:
        for v in o.data.vertices:
            v.co = Vector([tgt_mn[i] + (v.co[i] - smn[i]) * ks[i] for i in range(3)])
    shell = joined_copy([o for o in body if part[o] in ("torso", "arm", "leg")], "body_shell")
    push_outside(objs, shell, 0.005)  # +5 mm shell: the painted shirt never pokes through
    for o in objs:
        recolor_material(o, LOOK[cid]["main"], LOOK[cid]["accent"], name=f"{cid}_outfit")
        o.vertex_groups.clear()
        for g in shell.vertex_groups:
            o.vertex_groups.new(name=g.name)
        dt = o.modifiers.new("dt", "DATA_TRANSFER")
        dt.object, dt.use_vert_data, dt.data_types_verts = shell, True, {"VGROUP_WEIGHTS"}
        dt.vert_mapping, dt.layers_vgroup_select_src, dt.layers_vgroup_select_dst = "POLYINTERP_NEAREST", "ALL", "NAME"
        bpy.context.view_layer.objects.active = o
        bpy.ops.object.modifier_apply(modifier=dt.name)
        o.name = f"{cid}_outfit"
    bpy.data.objects.remove(shell)
    log(f"{cid}: custom outfit {os.path.basename(path)} <- {PICKS.get(f'{cid}_outfit', '?')} ({tris_of(objs)} tris)")
    return objs


# ---------------------------------------------------------------- character
def build_character(cid):
    kit.reset()
    c = CAST[cid]
    rng = np.random.default_rng(abs(hash(cid)) % 2 ** 32)
    arm, meshes = append_rig(c["rig"])
    rj, _ = bake_meshes(arm, meshes, c["h"])
    J = joints_from_rig(rj)
    rig, _ = kit.build_armature(1.0, pos=J)
    part = {o: next(k for k, p in PARTS.items() if re.search(p, o.name)) for o in meshes}
    log(f"{cid} parts: {[(o.name, p) for o, p in part.items()]}")
    head = next(o for o, p in part.items() if p == "head")
    hh = head.dimensions.z
    for o in meshes:
        reskin(o, J, part[o])

    # Body measurements (Blender coords) for the clothing shaders.
    torso = [o for o, p in part.items() if p == "torso"][0]
    tmn, tmx = bounds([torso])
    B = dict(zt=tmx.z, zb=tmn.z, hw=max(abs(tmn.x), tmx.x), hd=max(abs(tmn.y), tmx.y), h=c["h"], zhand=J["LeftHand"][1] + 0.01 * c["h"], zarm=J["LeftArm"][1],
             zankle=J["LeftFoot"][1], zhip=J["LeftUpLeg"][1])
    rules = outfit_rules(cid, c, B)
    face = build_face_arc(head, hh)
    for o in meshes:
        p = part[o]
        o.data.materials.clear()
        keep_uv(o, "Faceless")
        if p == "head":
            o.data.materials.append(kit.mat(f"{cid}_skin", c["skin"], 0.82))
            continue
        img = to_image(f"{cid}_{p}_{o.name}", rasterize(o, rules[p]))
        knit = cid == "sora" and p in ("torso", "arm")
        o.data.materials.append(painted_mat(f"{cid}_{p}_{o.name}", img, 0.85, "knit" if knit else "fabric", 0.22 if knit else 0.3))
    hair = custom_hair(cid, head, face)
    hair = hair + [build_hair(cid, c, head, rng, strands=False, color=LOOK[cid]["hair"])] if hair else [build_hair(cid, c, head, rng)]
    extra = custom_outfit(cid, meshes, part, c["h"]) or build_outerwear(cid, meshes, part, B, J, c["h"])

    objs = meshes + hair + extra + [face]
    for o in objs:
        o.parent = rig
        mod = o.modifiers.new("rig", "ARMATURE")
        mod.object = rig
    sc = bpy.context.scene
    sc["skin"], sc["character"], sc["eye"] = c["skin"], cid, c["eye"]
    fmn, fmx = bounds([face])
    sc["face_y"] = round((fmn.z + fmx.z) / 2 - J["Head"][1], 4)  # face centre above the Head joint (renderer look/focus target)
    log(f"{cid}: {c['rig']} -> {len(meshes)} rig meshes, {sum(len(o.data.vertices) for o in objs)} verts")
    export(f"characters/{OUT[cid]}.glb")


def export(rel):
    path = os.path.join(kit.ASSETS, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    bpy.ops.export_scene.gltf(filepath=path, export_format="GLB", export_yup=True, export_apply=False, export_extras=True,
                              export_skins=True, export_animations=False, export_image_format="JPEG", export_jpeg_quality=88)
    log(f"wrote {rel} ({os.path.getsize(path) / 1e6:.2f} MB)")


def build_all(only=()):
    log(f"Roblox Starter Rigs: {RIG_DIR} ({'found' if os.path.isdir(RIG_DIR) else 'MISSING'})")
    for cid in CAST:
        if not only or cid in only:
            build_character(cid)
    if not only or "bank" in only:
        import retarget_mixamo  # bank + any Mixamo drop-ins
        kit.build_bank(extra_actions=retarget_mixamo.extra)


if __name__ == "__main__":
    build_all(sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else ())
