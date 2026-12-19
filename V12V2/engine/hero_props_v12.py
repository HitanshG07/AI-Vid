"""Procedural hero props. Hand props have their ORIGIN AT THE GRIP (handle centre) and shaft along +Z,
so parenting the prop root to an R6 grip socket is the whole grip (no constraints -> no export drift).
Each builder returns the root object; all parts are children of it.
"""
from __future__ import annotations

import math

import bmesh  # type: ignore
import bpy  # type: ignore
from mathutils import Matrix, Vector  # type: ignore

from .set_dressing_kit import box, cylinder, flat, pbr, text_mesh


def _root(name, coll):
    r = bpy.data.objects.new(name, None)
    r.empty_display_size = 0.3
    coll.objects.link(r)
    r["v12_prop"] = name
    return r


def _child(ob, parent):
    ob.parent = parent
    return ob


def _mesh_from_bm(name, bm, mat, coll, smooth=True):
    me = bpy.data.meshes.new(name)
    uv = bm.loops.layers.uv.verify()
    for f in bm.faces:
        for l in f.loops:
            l[uv].uv = (l.vert.co.x * 0.5 + 0.5, l.vert.co.y * 0.5 + 0.5)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(mat)
    for p in me.polygons:
        p.use_smooth = smooth
    ob = bpy.data.objects.new(name, me)
    coll.objects.link(ob)
    return ob


def _canopy(name, radius, height, segs, mat, coll, z0):
    """Scalloped umbrella canopy: ribs dip at segment edges, double-sided."""
    bm = bmesh.new()
    apex = bm.verts.new((0, 0, z0 + height))
    ring = []
    rings = 4
    for r in range(1, rings + 1):
        row = []
        t = r / rings
        for k in range(segs * 4):
            a = 2 * math.pi * k / (segs * 4)
            rib = abs(math.cos(a * segs / 2))                        # 1 on ribs, 0 mid-panel
            rr = radius * t * (1 - 0.06 * (1 - rib) * t)
            z = z0 + height * (1 - t ** 1.6) - 0.12 * (1 - rib) * t
            row.append(bm.verts.new((rr * math.cos(a), rr * math.sin(a), z)))
        ring.append(row)
    n = segs * 4
    for k in range(n):
        bm.faces.new((apex, ring[0][k], ring[0][(k + 1) % n]))
    for r in range(rings - 1):
        for k in range(n):
            bm.faces.new((ring[r][k], ring[r + 1][k], ring[r + 1][(k + 1) % n], ring[r][(k + 1) % n]))
    bmesh.ops.recalc_face_normals(bm, faces=list(bm.faces))
    ob = _mesh_from_bm(name, bm, mat, coll)
    mat.use_backface_culling = False
    return ob


def _j_handle(name, mat, coll, r=0.07, bend=0.32):
    """Curved wooden J-handle hanging below the grip (origin)."""
    bm = bmesh.new()
    pts = [(0, 0, 0.45), (0, 0, 0.0), (0, 0, -0.35)]
    for k in range(1, 9):
        a = math.pi * k / 8
        pts.append((0, bend - bend * math.cos(a), -0.35 - bend * math.sin(a)))
    prev = None
    for i, p in enumerate(pts):
        nxt = pts[min(i + 1, len(pts) - 1)]
        prv = pts[max(i - 1, 0)]
        d = Vector(nxt) - Vector(prv)
        d.normalize()
        side = Vector((1, 0, 0))
        up = d.cross(side).normalized()
        ring = [bm.verts.new(Vector(p) + (side * math.cos(t) + up * math.sin(t)) * r)
                for t in (2 * math.pi * j / 10 for j in range(10))]
        if prev:
            for j in range(10):
                bm.faces.new((prev[j], prev[(j + 1) % 10], ring[(j + 1) % 10], ring[j]))
        prev = ring
    return _mesh_from_bm(name, bm, mat, coll)


def umbrella(name, coll, color=(1.0, 0.82, 0.08), state="open"):
    """state: open | closed | snapped. Grip at origin, shaft +Z. Canopy rim ~2.9 above the grip."""
    root = _root(name, coll)
    fabric = flat(f"M_{name}_fabric", color, rough=0.55)
    metal = flat("M_umb_metal", (0.55, 0.56, 0.58), rough=0.3, metal=1.0)
    wood = pbr("M_wood_handle", "wood_planks")
    _child(_j_handle(f"{name}_handle", wood, coll), root)
    if state == "snapped":
        _child(cylinder(f"{name}_shaft_lo", 0.045, 1.5, (0, 0, 1.2), metal, coll, 10), root)
        top = _root(f"{name}_top", coll)
        top.location = (0.1, 0.0, 1.9)
        top.rotation_euler = (math.radians(62), 0, math.radians(25))
        _child(top, root)
        _child(cylinder(f"{name}_shaft_hi", 0.045, 1.6, (0, 0, 0.8), metal, coll, 10), top)
        can = _canopy(f"{name}_canopy", 1.9, 0.6, 8, fabric, coll, 1.0)
        can.scale = (1.0, 0.55, 1.0)                                   # crumpled / half-collapsed
        _child(can, top)
    elif state == "closed":
        _child(cylinder(f"{name}_shaft", 0.045, 3.1, (0, 0, 1.55), metal, coll, 10), root)
        bm = bmesh.new()
        bmesh.ops.create_cone(bm, cap_ends=True, segments=12, radius1=0.26, radius2=0.04, depth=2.3)
        c = _mesh_from_bm(f"{name}_furled", bm, fabric, coll)
        c.location = (0, 0, 2.0)
        _child(c, root)
    else:
        _child(cylinder(f"{name}_shaft", 0.045, 3.4, (0, 0, 1.7), metal, coll, 10), root)
        _child(_canopy(f"{name}_canopy", 2.7, 0.95, 8, fabric, coll, 2.75), root)
        _child(cylinder(f"{name}_tip", 0.05, 0.3, (0, 0, 3.8), metal, coll, 8), root)
    root["v12_grip"] = True
    return root


def bench(name, coll, length=5.0):
    root = _root(name, coll)
    wood = pbr("M_wood", "wood_planks")
    iron = flat("M_iron", (0.08, 0.09, 0.1), rough=0.45, metal=0.8)
    for k in range(3):
        _child(box(f"{name}_seat{k}", (length, 0.42, 0.14), (0, -0.5 + k * 0.48, 1.35), wood, coll, 2), root)
    for k in range(2):
        b = box(f"{name}_back{k}", (length, 0.14, 0.4), (0, 0.55, 1.95 + k * 0.5), wood, coll, 2)
        _child(b, root)
    for sx in (-1, 1):
        _child(box(f"{name}_leg{sx}", (0.18, 1.4, 1.3), (sx * (length / 2 - 0.4), 0, 0.65), iron, coll), root)
        _child(box(f"{name}_post{sx}", (0.14, 0.14, 1.3), (sx * (length / 2 - 0.4), 0.6, 2.0), iron, coll), root)
    return root


def bus_shelter(name, coll, length=9.0, depth=3.6, height=7.0):
    """Posts, roof with a warm light strip, frosted glass back, lit ad panel, inner bench, stop sign pole."""
    root = _root(name, coll)
    steel = flat("M_shelter_steel", (0.18, 0.2, 0.22), rough=0.35, metal=0.9)
    glass = flat("M_shelter_glass", (0.75, 0.85, 0.9), rough=0.12, alpha=0.22)
    for sx in (-1, 1):
        for sy in (-1, 1):
            _child(box(f"{name}_post{sx}{sy}", (0.25, 0.25, height), (sx * length / 2, sy * depth / 2, height / 2),
                       steel, coll), root)
    _child(box(f"{name}_roof", (length + 1.0, depth + 1.2, 0.35), (0, 0, height + 0.15), steel, coll), root)
    strip = flat("M_shelter_strip", (1, 0.9, 0.7), emit=(1.0, 0.86, 0.62), strength=6.0)
    s = _child(box(f"{name}_lightstrip", (length - 1, 0.3, 0.08), (0, 0, height - 0.08), strip, coll), root)
    s["v12_emissive"] = True
    g = _child(box(f"{name}_glass_back", (length - 0.3, 0.06, height - 1.0), (0, depth / 2, height / 2 + 0.3), glass,
                   coll, shadow=False), root)
    g["v12_emissive"] = True
    g2 = _child(box(f"{name}_glass_side", (0.06, depth - 0.3, height - 1.0), (length / 2, 0, height / 2 + 0.3),
                    glass, coll, shadow=False), root)
    g2["v12_emissive"] = True
    ad = flat("M_shelter_ad", (0.35, 0.65, 0.9), emit=(0.45, 0.75, 1.0), strength=2.5)
    a = _child(box(f"{name}_ad", (0.1, depth - 1.0, 4.0), (-length / 2, 0, 3.2), ad, coll), root)
    a["v12_emissive"] = True
    b = bench(f"{name}_bench", coll, length - 2.0)
    b.location = (0, depth / 2 - 1.0, 0)
    _child(b, root)
    pole = _child(cylinder(f"{name}_signpole", 0.1, 8.5, (-length / 2 - 1.5, -depth / 2, 4.25), steel, coll), root)
    sign = flat("M_busstop_sign", (0.1, 0.45, 0.25), rough=0.4)
    disc = cylinder(f"{name}_signdisc", 0.9, 0.08, (-length / 2 - 1.5, -depth / 2, 8.0), sign, coll, 24, axis="Y")
    _child(disc, root)
    txt = text_mesh(f"{name}_signtext", "BUS", 0.5, (-length / 2 - 1.5, -depth / 2 - 0.06, 8.0),
                    flat("M_white_emit", (1, 1, 1), emit=(1, 1, 1), strength=1.5), coll)
    _child(txt, root)
    txt["v12_emissive"] = True
    return root


def streetlamp(name, coll, height=9.0):
    """Cast-iron lamp; the lantern child 'lamp_head' is where the warm light + light cone attach."""
    root = _root(name, coll)
    iron = flat("M_iron", (0.08, 0.09, 0.1), rough=0.45, metal=0.8)
    _child(cylinder(f"{name}_base", 0.35, 1.0, (0, 0, 0.5), iron, coll, 12), root)
    _child(cylinder(f"{name}_pole", 0.14, height, (0, 0, height / 2), iron, coll, 12), root)
    _child(box(f"{name}_cap", (0.9, 0.9, 0.25), (0, 0, height + 0.9), iron, coll), root)
    glow = flat("M_lamp_glass", (1, 0.85, 0.6), emit=(1.0, 0.78, 0.45), strength=12.0)
    head = box(f"{name}_lamp_head", (0.7, 0.7, 0.9), (0, 0, height + 0.35), glow, coll)
    head["v12_emissive"] = True
    _child(head, root)
    root["v12_lamp_z"] = height + 0.35
    return root


def potted_plant(name, coll):
    root = _root(name, coll)
    pot = pbr("M_terracotta", "roof_tiles")
    _child(cylinder(f"{name}_pot", 0.8, 1.4, (0, 0, 0.7), pot, coll, 16), root)
    leaf = flat("M_leaf", (0.16, 0.42, 0.14), rough=0.7)
    import random
    rnd = random.Random(len(name))
    for k in range(7):
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=2, radius=rnd.uniform(0.5, 0.8))
        o = _mesh_from_bm(f"{name}_leaf{k}", bm, leaf, coll)
        o.location = (rnd.uniform(-0.5, 0.5), rnd.uniform(-0.5, 0.5), 1.7 + rnd.uniform(0, 1.2))
        _child(o, root)
    return root


def folder(name, coll):
    root = _root(name, coll)
    m = flat("M_folder", (0.95, 0.75, 0.3), rough=0.7)
    _child(box(f"{name}_body", (0.9, 0.06, 1.2), (0, 0, 0.3), m, coll), root)
    root["v12_grip"] = True
    return root


def wristwatch(name, coll):
    root = _root(name, coll)
    gold = flat("M_gold", (1.0, 0.78, 0.3), rough=0.25, metal=1.0)
    _child(box(f"{name}_strap", (1.04, 1.04, 0.18), (0, 0, 0), flat("M_strap", (0.15, 0.1, 0.08)), coll), root)
    _child(cylinder(f"{name}_face", 0.22, 0.08, (0.54, 0, 0), gold, coll, 16, axis="X"), root)
    return root


def boss_doors(name, coll, width=5.0, height=7.0):
    """Frosted sliding office doors with 'THE BOSS' lettering (asset pack only; never dressed onto unrelated sets)."""
    root = _root(name, coll)
    frost = flat("M_frosted", (0.85, 0.9, 0.92), rough=0.6, alpha=0.55)
    frame = flat("M_door_frame", (0.2, 0.2, 0.22), rough=0.3, metal=0.9)
    for sx in (-1, 1):
        _child(box(f"{name}_panel{sx}", (width / 2 - 0.1, 0.1, height), (sx * width / 4, 0, height / 2), frost, coll,
                   shadow=False), root)
    _child(box(f"{name}_top", (width + 0.6, 0.4, 0.5), (0, 0, height + 0.25), frame, coll), root)
    _child(text_mesh(f"{name}_text", "THE BOSS", 0.55, (0, -0.08, height * 0.7),
                     flat("M_boss_text", (0.9, 0.75, 0.35), rough=0.3, metal=1.0), coll), root)
    return root


def sign(name, coll, text, width=4.0, style="post"):
    """World-rule sign (benchmark: SensBloxx states the rule on an in-world sign at open and close).
    style 'post' = board on two posts; 'wall' = plaque (origin at the plaque back). Text faces -Y (the street)."""
    root = _root(name, coll)
    wood = pbr("M_wood_dark", "wood_planks")
    paint = flat("M_sign_paint", (0.93, 0.88, 0.74), rough=0.7)
    ink = flat("M_sign_ink", (0.12, 0.1, 0.09), rough=0.6)
    lines = text.split("|") if "|" in text else _wrap(text, 14)   # "|" forces a line break
    h = 0.75 * len(lines) + 0.5
    zc = 4.2 if style == "post" else 0.0
    _child(box(f"{name}_board", (width, 0.18, h), (0, 0, zc), paint, coll), root)
    _child(box(f"{name}_frame", (width + 0.25, 0.12, h + 0.25), (0, 0.06, zc), wood, coll, 2), root)
    if style == "post":
        for sx in (-1, 1):
            _child(box(f"{name}_post{sx}", (0.22, 0.22, zc + h / 2), (sx * (width / 2 - 0.4), 0.15, (zc + h / 2) / 2),
                       wood, coll, 2), root)
    size = min(0.55, 0.92 * width / max(len(l) for l in lines) / 0.62)
    for i, l in enumerate(lines):
        z = zc + (len(lines) - 1) / 2 * 0.75 - i * 0.75
        t = text_mesh(f"{name}_t{i}", l, size, (0, -0.1, z), ink, coll)
        _child(t, root)
    root["v12_sign_text"] = text
    return root


def _wrap(text, n):
    out, cur = [], ""
    for w in text.split():
        if cur and len(cur) + 1 + len(w) > n:
            out.append(cur)
            cur = w
        else:
            cur = (cur + " " + w).strip()
    return out + [cur]


def desk_lamp(name, coll):
    """Brass banker/shop desk lamp with warm glowing shade (for warm_interior lamp shop)."""
    root = _root(name, coll)
    brass = flat("M_brass", (0.78, 0.62, 0.28), rough=0.25, metal=0.9)
    shade_m = flat("M_lamp_shade_warm", (1.0, 0.88, 0.62), emit=(1.0, 0.82, 0.45), strength=6.0)
    _child(cylinder(f"{name}_base", 0.45, 0.14, (0, 0, 0.07), brass, coll, 16), root)
    _child(cylinder(f"{name}_stem", 0.07, 1.25, (0, 0, 0.72), brass, coll, 10), root)
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=True, segments=16, radius1=0.58, radius2=0.24, depth=0.45)
    sh = _mesh_from_bm(f"{name}_shade", bm, shade_m, coll)
    sh.location = (0.0, -0.25, 1.32)
    sh.rotation_euler.x = math.radians(18)
    sh["v12_emissive"] = True
    _child(sh, root)
    return root


BUILDERS = {
    "umbrella_yellow_open": lambda n, c: umbrella(n, c, (1.0, 0.82, 0.08), "open"),
    "umbrella_yellow_closed": lambda n, c: umbrella(n, c, (1.0, 0.82, 0.08), "closed"),
    "umbrella_black_intact": lambda n, c: umbrella(n, c, (0.06, 0.06, 0.07), "open"),
    "umbrella_black_snapped": lambda n, c: umbrella(n, c, (0.06, 0.06, 0.07), "snapped"),
    "bench": bench, "bus_shelter": bus_shelter, "boss_doors": boss_doors, "folder": folder,
    "wristwatch": wristwatch, "streetlamp": streetlamp, "potted_plant": potted_plant, "desk_lamp": desk_lamp,
}
