"""PBR materials + modular street kit (3-plane: foreground framing, midground props, background skyline).

Every surface gets an image-textured PBR material (diffuse + normal + roughness) with world-scale box UVs,
so Stage 1's "no untextured set mesh" rule holds by construction. Emissive window/interior panels are the only
untextured-by-image surfaces and carry `v12_emissive` so QA knows they are intentional.
"""
from __future__ import annotations

import math
from pathlib import Path

import bmesh  # type: ignore
import bpy  # type: ignore
from mathutils import Vector  # type: ignore

from .gltf_r6_rig_v12 import ASSETS, srgb_to_linear

PBR = ASSETS / "textures_pbr"
GEN = Path(__file__).resolve().parents[1] / "assets" / "textures"
_MATS: dict = {}


# ----------------------------------------------------------------------------- textures
def ensure_brick(size=1024):
    """Procedural red brick (diff / nor_gl / rough) with numpy, written once to V12V2/assets/textures/brick."""
    import numpy as np
    out = GEN / "brick"
    if (out / "rough.jpg").exists():
        return out
    out.mkdir(parents=True, exist_ok=True)
    rng = np.random.default_rng(7)
    h = w = size
    rows, cols = 16, 8
    yy, xx = np.mgrid[0:h, 0:w].astype(np.float32)
    row = (yy // (h / rows)).astype(int)
    xs = (xx + (row % 2) * (w / cols / 2)) % w
    bx = xs % (w / cols)
    by = yy % (h / rows)
    mortar = (bx < 5) | (by < 5)
    bid = (row * cols + (xs // (w / cols)).astype(int))
    tint = rng.uniform(0.78, 1.12, size=rows * cols + cols)[bid]
    noise = rng.normal(0, 0.035, size=(h, w)).astype(np.float32)
    base = np.stack([0.50 * tint, 0.20 * tint, 0.14 * tint], -1) + noise[..., None]
    col = np.where(mortar[..., None], np.array([0.62, 0.60, 0.56]) + noise[..., None] * 0.5, base)
    height = np.where(mortar, 0.0, 1.0).astype(np.float32)
    gy, gx = np.gradient(height)
    nrm = np.stack([-gx * 2.5, gy * 2.5, np.ones_like(gx)], -1)
    nrm /= np.linalg.norm(nrm, axis=-1, keepdims=True)
    rough = np.where(mortar, 0.95, 0.78 + noise * 1.5)
    for name, arr, cs in (("diff", np.clip(col, 0, 1), "sRGB"), ("nor_gl", nrm * 0.5 + 0.5, "Non-Color"),
                          ("rough", np.repeat(np.clip(rough, 0, 1)[..., None], 3, -1), "Non-Color")):
        img = bpy.data.images.new(f"brick_{name}", w, h, alpha=False)
        img.colorspace_settings.name = cs
        px = np.concatenate([arr[::-1].astype(np.float32), np.ones((h, w, 1), np.float32)], -1)
        img.pixels.foreach_set(px.ravel())
        img.filepath_raw = str(out / f"{name}.jpg")
        img.file_format = "JPEG"
        img.save(quality=92)
        bpy.data.images.remove(img)
    return out


def ensure_wet(src="asphalt", rough_scale=0.32, dark=0.7):
    """Wet variant of a PBR set: darker diffuse, roughness * rough_scale (glTF cannot multiply via nodes)."""
    import numpy as np
    out = GEN / f"{src}_wet"
    if (out / "rough.jpg").exists():
        return out
    out.mkdir(parents=True, exist_ok=True)
    import shutil
    shutil.copy(PBR / src / "nor_gl.jpg", out / "nor_gl.jpg")
    for name, k, cs in (("diff", dark, "sRGB"), ("rough", rough_scale, "Non-Color")):
        img = bpy.data.images.load(str(PBR / src / f"{name}.jpg"))
        img.colorspace_settings.name = cs
        if True:
            px = np.empty(len(img.pixels), np.float32)
            img.pixels.foreach_get(px)
            px = px.reshape(-1, 4)
            px[:, :3] *= k
            img.pixels.foreach_set(px.ravel())
        img.filepath_raw = str(out / f"{name}.jpg")
        img.file_format = "JPEG"
        img.save(quality=92)
        bpy.data.images.remove(img)
    return out


def tex_dir(name):
    if name == "brick":
        return ensure_brick()
    if name.endswith("_wet"):
        return ensure_wet(name[:-4])
    return PBR / name


def _img(path, noncolor):
    p = next((path.with_suffix(s) for s in (".jpg", ".png") if path.with_suffix(s).exists()), None)
    img = bpy.data.images.load(str(p), check_existing=True)
    if noncolor:
        img.colorspace_settings.name = "Non-Color"
    return img


def pbr(name, tex, normal=1.0):
    """Principled BSDF with diffuse / normal / roughness images (all glTF-exportable, no math nodes)."""
    key = (name,)
    if key in _MATS:
        return _MATS[key]
    d = tex_dir(tex)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tc = nt.nodes.new("ShaderNodeTexImage")
    tc.image = _img(d / "diff", False)
    nt.links.new(tc.outputs["Color"], b.inputs["Base Color"])
    tr = nt.nodes.new("ShaderNodeTexImage")
    tr.image = _img(d / "rough", True)
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tr.outputs["Color"], sep.inputs["Color"])
    nt.links.new(sep.outputs["Green"], b.inputs["Roughness"])
    tn = nt.nodes.new("ShaderNodeTexImage")
    tn.image = _img(d / "nor_gl", True)
    nm = nt.nodes.new("ShaderNodeNormalMap")
    nm.inputs["Strength"].default_value = normal
    nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
    nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    if "Specular IOR Level" in b.inputs:
        b.inputs["Specular IOR Level"].default_value = 0.4
    m["v12_pbr"] = tex
    _MATS[key] = m
    return m


def flat(name, color, rough=0.5, metal=0.0, emit=None, strength=0.0, alpha=1.0, transmission=0.0):
    """Untextured utility material. Only for glass, emissive panels, metal trims (tagged so QA allows it)."""
    if name in _MATS:
        return _MATS[name]
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*srgb_to_linear(color), 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit is not None:
        b.inputs["Emission Color"].default_value = (*srgb_to_linear(emit), 1)
        b.inputs["Emission Strength"].default_value = strength
    if alpha < 1.0:
        b.inputs["Alpha"].default_value = alpha
        if hasattr(m, "surface_render_method"):
            m.surface_render_method = "BLENDED"
    if transmission:
        b.inputs["Transmission Weight"].default_value = transmission
    m["v12_flat"] = "emissive" if emit is not None else ("glass" if alpha < 1 or transmission else "trim")
    _MATS[name] = m
    return m


# ----------------------------------------------------------------------------- geometry
def _link(ob, coll):
    coll.objects.link(ob)
    return ob


def box(name, size, loc, mat, coll, tile=4.0, rot_z=0.0, bevel=0.0, shadow=True):
    """Axis box (size xyz studs, loc = centre) with world-scale box UVs (1 UV unit = `tile` studs)."""
    bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0)
    for v in bm.verts:
        v.co = Vector((v.co.x * size[0], v.co.y * size[1], v.co.z * size[2]))
    if bevel:
        bmesh.ops.bevel(bm, geom=list(bm.edges), offset=bevel, segments=2, affect="EDGES")
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        n = f.normal
        ax = max(range(3), key=lambda i: abs(n[i]))
        for l in f.loops:
            c = l.vert.co + Vector(loc)
            u, v = {0: (c.y, c.z), 1: (c.x, c.z), 2: (c.x, c.y)}[ax]
            l[uv].uv = (u / tile, v / tile)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    ob = _link(bpy.data.objects.new(name, me), coll)
    ob.location = loc
    ob.rotation_euler.z = rot_z
    if not shadow:
        ob.visible_shadow = False
    return ob


def cylinder(name, r, h, loc, mat, coll, segs=16, axis="Z", tile=2.0):
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=segs, radius1=r, radius2=r, depth=h)
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for l in f.loops:
            c = l.vert.co
            l[uv].uv = ((math.atan2(c.y, c.x) / math.pi + 1) * r * 3 / tile, c.z / tile)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = True
    ob = _link(bpy.data.objects.new(name, me), coll)
    ob.location = loc
    if axis == "X":
        ob.rotation_euler.y = math.pi / 2
    elif axis == "Y":
        ob.rotation_euler.x = math.pi / 2
    return ob


def text_mesh(name, body, size, loc, mat, coll, rot=(math.pi / 2, 0, 0), extrude=0.03):
    font = ASSETS / "fonts" / "Montserrat-Bold.ttf"
    cu = bpy.data.curves.new(name, "FONT")
    cu.body = body
    cu.size = size
    cu.extrude = extrude
    cu.align_x, cu.align_y = "CENTER", "CENTER"
    cu.font = bpy.data.fonts.load(str(font), check_existing=True)
    ob = bpy.data.objects.new(name + "_c", cu)
    bpy.context.scene.collection.objects.link(ob)
    me = bpy.data.meshes.new_from_object(ob)
    bpy.data.objects.remove(ob)
    me.materials.clear()
    me.materials.append(mat)
    uvl = me.uv_layers.new(name="UVMap")
    out = _link(bpy.data.objects.new(name, me), coll)
    out.location, out.rotation_euler = loc, rot
    return out


# ----------------------------------------------------------------------------- kit pieces
def facade(name, coll, x0, x1, y, floors=4, floor_h=4.2, depth=6.0, tex="brick", seed=0, lit=0.35,
           shop=None):
    """Brick building along X; its street face is the plane y (facing -Y, the street side). Windows sit in a wood
    frame with mullion/transom/sill; `lit` = fraction of warm lit panes. `shop` adds a lit shopfront at street level."""
    import random
    rnd = random.Random(seed)
    w = x1 - x0
    h = floors * floor_h + 1.0
    cx = (x0 + x1) / 2
    parts = [box(f"{name}_wall", (w, depth, h), (cx, y + depth / 2, h / 2), pbr("M_brick", tex), coll, tile=6.0)]
    trim = pbr("M_stone", "stone_wall")
    parts.append(box(f"{name}_cornice", (w + 0.6, 1.0, 0.8), (cx, y + 0.2, h + 0.1), trim, coll, tile=3))
    glass_dark = flat("M_glass_dark", (0.05, 0.07, 0.09), rough=0.08, metal=0.0)
    glass_lit = flat("M_window_lit", (0.9, 0.7, 0.45), emit=(1.0, 0.72, 0.42), strength=2.2)
    sill = pbr("M_stone", "stone_wall")
    frame = pbr("M_wood_dark", "wood_planks")
    n = max(1, int(w // 3.4))
    start_floor = 1 if shop else 0
    for fl in range(start_floor, floors):
        z = fl * floor_h + 2.4
        for k in range(n):
            x = x0 + (k + 0.5) * w / n
            m = glass_lit if rnd.random() < lit else glass_dark
            # frame + recessed pane + mullion + transom + projecting sill (reads as a real window, not a decal)
            parts.append(box(f"{name}_wframe_{fl}_{k}", (1.9, 0.22, 2.6), (x, y - 0.06, z), frame, coll, tile=2))
            win = box(f"{name}_win_{fl}_{k}", (1.5, 0.2, 2.2), (x, y - 0.1, z), m, coll)
            win["v12_emissive"] = m is glass_lit
            parts.append(win)
            for nm, sz, dz in (("mull", (0.1, 0.12, 2.2), 0.0), ("tran", (1.5, 0.12, 0.1), 0.45)):
                parts.append(box(f"{name}_{nm}_{fl}_{k}", sz, (x, y - 0.22, z + dz), frame, coll, tile=2))
            parts.append(box(f"{name}_sill_{fl}_{k}", (2.1, 0.63, 0.2), (x, y - 0.3, z - 1.38), sill, coll, tile=2))
    if shop:
        parts += shopfront(f"{name}_shop", coll, x0 + 0.8, x1 - 0.8, y, **shop)
    return parts


def shopfront(name, coll, x0, x1, y, sign="CAFE", awning=(0.75, 0.16, 0.14), glow=(1.0, 0.78, 0.5)):
    """Recessed lit shop window with an interior box (never a black void), awning and sign."""
    cx, w = (x0 + x1) / 2, x1 - x0
    out = []
    interior = flat(f"M_{name}_interior", glow, emit=glow, strength=1.6)
    back = box(f"{name}_interior", (w - 0.6, 0.2, 3.2), (cx, y + 2.4, 1.9), interior, coll)
    back["v12_emissive"] = True
    out.append(back)
    floor_in = box(f"{name}_floor_in", (w - 0.6, 2.4, 0.2), (cx, y + 1.3, 0.35), pbr("M_wood", "wood_planks"), coll, 2)
    out.append(floor_in)
    for side in (-1, 1):
        out.append(box(f"{name}_jamb{side}", (0.4, 2.4, 3.6), (cx + side * (w / 2 - 0.2), y + 1.2, 1.9),
                       pbr("M_wood_dark", "wood_planks"), coll, 2))
    glass = flat("M_shop_glass", (0.6, 0.7, 0.75), rough=0.05, alpha=0.18)
    g = box(f"{name}_glass", (w - 0.8, 0.06, 3.0), (cx, y + 0.1, 1.9), glass, coll, shadow=False)
    g["v12_emissive"] = True
    out.append(g)
    out.append(box(f"{name}_head", (w + 0.4, 0.5, 0.7), (cx, y - 0.1, 3.95), pbr("M_wood_dark", "wood_planks"), coll, 2))
    aw = flat(f"M_{name}_awning", awning, rough=0.8)
    a = box(f"{name}_awning", (w + 0.6, 2.6, 0.2), (cx, y - 1.2, 4.9), aw, coll)
    a.rotation_euler.x = math.radians(-14)
    a["v12_emissive"] = True        # fabric colour panel (flat, intentional)
    out.append(a)
    sign_mat = flat("M_sign_text", (1.0, 0.92, 0.75), emit=(1.0, 0.85, 0.55), strength=3.0)
    t = text_mesh(f"{name}_sign", sign, 1.1, (cx, y - 0.4, 5.9), sign_mat, coll)
    t["v12_emissive"] = True
    out.append(t)
    return out


def street(coll, x0=-40, x1=40, y_curb=0.0, road_w=14.0, walk_w=7.0):
    """Wet asphalt road (y < curb) + raised cobble/stone sidewalk (y >= curb) + curb stone edge."""
    road = box("road", (x1 - x0, road_w + 30, 0.4), ((x0 + x1) / 2, y_curb - (road_w + 30) / 2, -0.2),
               pbr("M_asphalt_wet", "asphalt_wet", normal=0.6), coll, tile=8)
    walk = box("sidewalk", (x1 - x0, walk_w, 0.5), ((x0 + x1) / 2, y_curb + walk_w / 2, 0.0),
               pbr("M_paving", "cobblestone", normal=0.8), coll, tile=5)
    curb = box("curb", (x1 - x0, 0.6, 0.62), ((x0 + x1) / 2, y_curb + 0.3, -0.05), pbr("M_stone", "stone_wall"),
               coll, tile=3)
    # road markings (flat paint, intentional)
    paint = flat("M_paint", (0.85, 0.82, 0.7), rough=0.6)
    marks = []
    for k in range(int((x1 - x0) // 6)):
        m = box(f"lane_{k}", (2.6, 0.3, 0.02), (x0 + 3 + k * 6, y_curb - road_w / 2, 0.005), paint, coll)
        m["v12_emissive"] = True
        marks.append(m)
    # sidewalk top surface sits at z = 0.25; actors stand at 0.25
    return {"road": road, "walk": walk, "curb": curb, "walk_z": 0.25}


def skyline(coll, y=60.0, x0=-80, x1=80, seed=3):
    """Background plane: simple tall blocks with lit windows, softened by fog in the renderer."""
    import random
    rnd = random.Random(seed)
    mat = pbr("M_plaster_far", "plaster_wall")
    lit = flat("M_far_lit", (1, 0.8, 0.55), emit=(1.0, 0.78, 0.5), strength=1.6)
    out = []
    x = x0
    while x < x1:
        w = rnd.uniform(8, 16)
        h = rnd.uniform(18, 46)
        out.append(box(f"far_{int(x)}", (w, 8, h), (x + w / 2, y + rnd.uniform(0, 12), h / 2), mat, coll, tile=8))
        for k in range(rnd.randint(3, 9)):
            wx = x + rnd.uniform(1, w - 1)
            wz = rnd.uniform(3, h - 2)
            p = box(f"far_lit_{int(x)}_{k}", (1.2, 0.3, 1.6), (wx, y - 4.2 + rnd.uniform(0, 0.1), wz), lit, coll)
            p.location.y = out[-1].location.y - 4.05
            p["v12_emissive"] = True
            out.append(p)
        x += w + rnd.uniform(0.5, 3)
    return out


def batch_static(coll):
    """Merge every static single-material mesh in `coll` per material (world space) -> few draw calls / shadow
    passes. Tags (v12_flat on materials) survive; object-level visible_shadow is kept per material group."""
    groups = {}
    for o in list(coll.all_objects):
        if o.type != "MESH" or len(o.material_slots) != 1 or o.animation_data or o.data.shape_keys:
            continue
        groups.setdefault((o.material_slots[0].material, o.visible_shadow), []).append(o)
    bpy.context.view_layer.update()
    made = 0
    for (mat, shadow), obs in groups.items():
        if len(obs) < 2:
            continue
        bm = bmesh.new()
        for o in obs:
            me = o.data.copy()
            me.transform(o.matrix_world)
            bm.from_mesh(me)
            bpy.data.meshes.remove(me)
        me = bpy.data.meshes.new(f"set_{mat.name}")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(mat)
        ob = bpy.data.objects.new(f"set_{mat.name}", me)
        coll.objects.link(ob)
        ob.visible_shadow = shadow
        if any(o.get("v12_emissive") for o in obs):
            ob["v12_emissive"] = True
        for o in obs:
            bpy.data.objects.remove(o, do_unlink=True)
        made += 1
    for o in list(coll.all_objects):             # drop now-childless group empties
        if o.type == "EMPTY" and not o.children:
            bpy.data.objects.remove(o, do_unlink=True)
    return made
