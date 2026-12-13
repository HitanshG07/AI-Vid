"""Sets and props: floor, linked shared assets, scale normalisation, Sketchfab token."""
import os

import bpy

from .bl52_compat import fcurves_of, find_fcurve
from mathutils import Matrix, Vector

from . import ROOT


def floor(size=60.0, color=(0.35, 0.55, 0.3), name="Floor"):
    me = bpy.data.meshes.new(name)
    s = size / 2
    me.from_pydata([(-s, -s, 0), (s, -s, 0), (s, s, 0), (-s, s, 0)], [], [(0, 1, 2, 3)])
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    m.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (*color, 1)
    m.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.85
    me.materials.append(m)
    return ob


def link_asset(path, collections=(), objects=()):
    """LINK (not append, never pack) collections/objects from a shared .blend in assets_cache/.
    The episode scene.blend only stores a reference, so it stays ~5-15 MB.
    Returns the new instance empties (collections) + linked objects."""
    path = os.path.abspath(path)
    with bpy.data.libraries.load(path, link=True) as (src, dst):
        dst.collections = [c for c in collections if c in src.collections]
        dst.objects = [o for o in objects if o in src.objects]
    out = []
    for c in dst.collections:
        inst = bpy.data.objects.new(c.name, None)
        inst.instance_type = "COLLECTION"
        inst.instance_collection = c
        bpy.context.scene.collection.objects.link(inst)
        out.append(inst)
    for o in dst.objects:
        bpy.context.scene.collection.objects.link(o)
        out.append(o)
    return out


def assert_nothing_packed():
    """Shared assets (assets_cache/ images, linked libraries) must stay external. The ~1 MB textures
    that ship packed inside the vendor Starter Rig .blend files are allowed (they belong to the rig)."""
    cache = str(ROOT / "blender_v7" / "assets_cache").lower()
    packed = [i.name for i in bpy.data.images if i.packed_file and bpy.path.abspath(i.filepath).lower().startswith(cache)]
    packed += [l.name for l in bpy.data.libraries if l.packed_file]
    if packed:
        raise AssertionError(f"packed data found (use links/paths instead): {packed}")


def _bbox(meshes):
    bpy.context.view_layer.update()
    pts = [o.matrix_world @ Vector(c) for o in meshes for c in o.bound_box]
    if not pts:
        raise ValueError("no mesh geometry")
    return (Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))),
            Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts))))


def normalize_asset(obj, target_height, place_on_z0=True):
    """Fix imported/AI meshes (giant/tiny scale, off-centre origin, floating/sunk base):
    uniform scale to target_height studs, origin to bottom-centre (single mesh), base on Z=0.
    obj is the root (unparented); its mesh children are measured with it."""
    meshes = [o for o in [obj, *obj.children_recursive] if o.type == "MESH"]
    lo, hi = _bbox(meshes)
    if hi.z - lo.z <= 1e-6:
        raise ValueError(f"{obj.name}: zero height")
    obj.scale = obj.scale * (target_height / (hi.z - lo.z))
    if obj.type == "MESH" and not obj.children:
        bb = obj.bound_box
        pivot = Vector(((min(c[0] for c in bb) + max(c[0] for c in bb)) / 2,
                        (min(c[1] for c in bb) + max(c[1] for c in bb)) / 2, min(c[2] for c in bb)))
        obj.data.transform(Matrix.Translation(-pivot))
        bpy.context.view_layer.update()
        obj.location = obj.location + obj.matrix_world.to_3x3() @ pivot
    if place_on_z0:
        lo, _ = _bbox(meshes)
        obj.location.z -= lo.z
    bpy.context.view_layer.update()
    return obj


def sketchfab_token():
    """Token from secrets/sketchfab_token.txt, or None. Never print it."""
    p = ROOT / "secrets" / "sketchfab_token.txt"
    return p.read_text(encoding="utf-8").strip() if p.exists() else None


# ---------------------------------------------------------------- CC0 kits / vehicles (assets_cache/v38_pack)
V38 = ROOT / "blender_v7" / "assets_cache" / "v38_pack"
STUDS_PER_M = 1 / 0.28   # Roblox convention: 1 stud = 0.28 m (a 5.1-stud rig ~ 1.43 m kid scale)


def _kit_path(rel_path):
    """'kk-armchair' (kits/index.json key) | 'kits/kaykit-furniture/armchair.gltf' | '/vehicles/car.glb'.
    Returns (path, index entry or None)."""
    import json
    idx = V38 / "kits" / "index.json"
    index = json.loads(idx.read_text(encoding="utf-8")) if idx.exists() else {}
    entry = index.get(rel_path)
    if entry:
        rel_path = entry["file"]
    else:
        want = "/" + rel_path.lstrip("/")
        entry = next((e for e in index.values() if e.get("file") == want), None)
    p = V38 / rel_path.lstrip("/")
    if not p.exists():
        raise FileNotFoundError(p)
    return p, entry


def _kit_library(src):
    """Import a .gltf/.glb ONCE into v38_pack/_blend/<stem>.blend as collection 'Kit_<stem>':
    metres -> studs, centred on X/Y, base on Z=0. Returns (blend_path, collection_name, height_studs)."""
    import json
    cache = V38 / "_blend"
    cache.mkdir(exist_ok=True)
    stem = src.parent.name + "__" + src.stem
    lib, meta = cache / f"{stem}.blend", cache / f"{stem}.json"
    cname = f"Kit_{stem}"
    if lib.exists() and meta.exists() and lib.stat().st_mtime >= src.stat().st_mtime:
        return lib, cname, json.loads(meta.read_text())["height"]
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(src))
    new = [o for o in bpy.data.objects if o not in before]
    meshes = [o for o in new if o.type == "MESH"]
    if not meshes:
        raise ValueError(f"no mesh in {src}")
    bpy.context.view_layer.update()
    for o in meshes:                                   # bake world transform + metre->stud scale into the mesh
        me = o.data.copy()
        me.transform(Matrix.Scale(STUDS_PER_M, 4) @ o.matrix_world)
        o.data = me
    for o in new:
        o.parent = None
        o.matrix_world = Matrix()
    lo, hi = _bbox(meshes)
    shift = Matrix.Translation((-(lo.x + hi.x) / 2, -(lo.y + hi.y) / 2, -lo.z))
    for o in meshes:
        o.data.transform(shift)
    col = bpy.data.collections.new(cname)
    for o in meshes:
        col.objects.link(o)
    tex_dir = cache / "textures"                       # glTF textures arrive packed: write them out, keep paths
    tex_dir.mkdir(exist_ok=True)
    for img in {n.image for o in meshes for ms in o.material_slots if ms.material and ms.material.use_nodes
                for n in ms.material.node_tree.nodes if n.type == "TEX_IMAGE" and n.image}:
        if img.packed_file:
            ext = ".jpg" if img.file_format == "JPEG" else ".png"
            out = tex_dir / f"{stem}__{bpy.path.clean_name(img.name)}{ext}"
            out.write_bytes(img.packed_file.data)
            img.unpack(method="REMOVE")
            img.filepath = str(out)
            img.reload()
    bpy.data.libraries.write(str(lib), {col}, fake_user=True, path_remap="ABSOLUTE")
    meta.write_text(json.dumps({"src": str(src), "height": hi.z - lo.z}))
    for o in new:
        bpy.data.objects.remove(o, do_unlink=True)
    bpy.data.collections.remove(col)
    return lib, cname, hi.z - lo.z


def load_kit_asset(rel_path, loc=(0, 0, 0), rot_z=0.0, target_height=None, name=None):
    """Place a CC0 kit prop / vehicle as a LINKED collection instance (never packed).
    rel_path: kits/index.json key ('kk-armchair'), or a path inside v38_pack. rot_z in degrees.
    Size: target_height (studs) if given, else the kit index's real-world height (size_m) in studs,
    else the model's own units read as metres. Always a uniform scale."""
    import math
    path, entry = _kit_path(rel_path)
    lib, cname, h = _kit_library(path)
    if target_height is None and entry and entry.get("size_m"):
        target_height = entry["size_m"]["y"] * STUDS_PER_M     # glTF Y = up
    inst = link_asset(lib, collections=[cname])[0]
    if name:
        inst.name = name
    inst.location = loc
    inst.rotation_euler = (0, 0, math.radians(rot_z))
    if target_height and h > 1e-6:
        inst.scale = (target_height / h,) * 3
    return inst


# ---------------------------------------------------------------- V7.3 lived-in set dressing (primitives / linked kits only)
def _mat(name, color, emit=0.0, rough=0.7):
    m = bpy.data.materials.get(name)
    if m:
        return m
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*color[:3], 1)
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*color[:3], 1)
        b.inputs["Emission Strength"].default_value = emit
    return m


def _box(name, loc, size, mat, rot_z=0.0, parent=None):
    import math
    me = bpy.data.meshes.new(name)
    x, y, z = (s / 2 for s in size)
    v = [(-x, -y, -z), (x, -y, -z), (x, y, -z), (-x, y, -z), (-x, -y, z), (x, -y, z), (x, y, z), (-x, y, z)]
    f = [(0, 3, 2, 1), (4, 5, 6, 7), (0, 1, 5, 4), (1, 2, 6, 5), (2, 3, 7, 6), (3, 0, 4, 7)]
    me.from_pydata(v, [], f)
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.location, ob.rotation_euler.z = loc, math.radians(rot_z)
    if parent:
        ob.parent = parent
    return ob


def _group(name):
    g = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(g)
    return g


PALETTE = [(0.95, 0.30, 0.35), (0.20, 0.60, 0.95), (1.0, 0.78, 0.15), (0.35, 0.85, 0.45), (0.70, 0.40, 0.95),
           (1.0, 0.55, 0.20), (0.15, 0.80, 0.80), (0.95, 0.45, 0.75)]


def add_string_lights(p0, p1, count=14, sag=0.6, color=(1.0, 0.82, 0.45), strength=12.0, name="StringLights"):
    """Glowing bulbs hanging on a sagging wire between p0 and p1 (emissive only: no lamps, no flicker)."""
    g = _group(name)
    p0, p1 = Vector(p0), Vector(p1)
    wire = _mat("StringWire", (0.05, 0.05, 0.05))
    bulb = _mat(f"{name}_bulb", color, emit=strength)
    for i in range(count + 1):
        t = i / count
        p = p0.lerp(p1, t) - Vector((0, 0, sag * 4 * t * (1 - t)))
        _box(f"{name}_b{i}", p - Vector((0, 0, 0.18)), (0.16, 0.16, 0.24), bulb, parent=g)
        if i < count:
            q = p0.lerp(p1, (i + 1) / count) - Vector((0, 0, sag * 4 * ((i + 1) / count) * (1 - (i + 1) / count)))
            mid, d = (p + q) / 2, q - p
            w = _box(f"{name}_w{i}", mid, (0.03, 0.03, d.length), wire, parent=g)
            w.rotation_euler = d.to_track_quat("Z", "Y").to_euler()
    return g


POSTER_DIR = ROOT / "blender_v7" / "assets_cache" / "posters"


def poster_texture(seed, w=256, h=360):
    """Generate (once) a simple graphic poster PNG with numpy -> bpy image: coloured background, diagonal stripes or
    bold shape (circle / star / triangle / bolt), a dark title bar with white 'text' blocks and a footer strip.
    Cached in assets_cache/posters/ (never packed). Returns the absolute path."""
    import math
    import random

    import numpy as np
    POSTER_DIR.mkdir(parents=True, exist_ok=True)
    path = POSTER_DIR / f"poster_{seed:03d}.png"
    if path.exists():
        return str(path)
    rnd = random.Random(seed)
    bg, fg, ac = (np.array([*PALETTE[(seed + k) % len(PALETTE)], 1.0]) for k in (0, 3, 5))
    ink, white = np.array([0.08, 0.08, 0.12, 1.0]), np.array([0.98, 0.98, 0.96, 1.0])
    img = np.ones((h, w, 4)) * bg
    yy, xx = np.mgrid[0:h, 0:w]                        # row 0 = BOTTOM (Blender pixel order)
    art = (yy > h * 0.22) & (yy < h * 0.74)
    kind = seed % 5
    cx, cy, r = w / 2, h * 0.48, w * 0.30
    if kind == 0:                                      # diagonal stripes
        img[art & (((xx + yy) // 18) % 2 == 0)] = fg
    elif kind == 1:                                    # bold circle with ring
        d = np.hypot(xx - cx, yy - cy)
        img[d < r] = fg
        img[(d > r * 1.15) & (d < r * 1.3)] = ac
    elif kind == 2:                                    # 5-point star
        ang = np.arctan2(yy - cy, xx - cx) + math.pi / 2
        rr = r * (0.55 + 0.45 * np.cos(5 * ang) ** 8)
        img[np.hypot(xx - cx, yy - cy) < rr] = fg
    elif kind == 3:                                    # triangle (mountain) + sun
        img[art & (yy - h * 0.25 < (w * 0.45 - np.abs(xx - cx)) * 1.2)] = fg
        img[np.hypot(xx - w * 0.75, yy - h * 0.66) < w * 0.09] = ac
    else:                                              # lightning bolt
        bolt = (np.abs((xx - cx) - (yy - cy) * 0.35) < w * 0.07) & art
        img[bolt] = fg
        img[(np.abs((xx - cx) + (yy - cy) * 0.35 - w * 0.12) < w * 0.05) & art & (yy > cy)] = fg
    img[yy > h * 0.80] = ink                           # title bar
    for k in range(rnd.randint(2, 4)):                 # big title "letters"
        x0 = int(w * 0.10 + k * w * 0.21)
        img[int(h * 0.84):int(h * 0.94), x0:x0 + int(w * 0.16)] = white if k % 2 == 0 else ac
    img[yy < h * 0.15] = ink                           # footer strip with small text rows
    for row in (0.04, 0.09):
        img[int(h * row):int(h * row) + 6, int(w * 0.12):int(w * rnd.uniform(0.55, 0.88))] = white
    bi = bpy.data.images.new(f"_poster_{seed}", width=w, height=h, alpha=True)
    bi.pixels.foreach_set(img.astype(np.float32).ravel())
    bi.filepath_raw, bi.file_format = str(path), "PNG"
    bi.save()
    bpy.data.images.remove(bi)
    return str(path)


def _poster_plane(name, center, w, h, rot_z, tex_path, parent=None):
    import math
    me = bpy.data.meshes.new(name)
    me.from_pydata([(-w / 2, 0, -h / 2), (w / 2, 0, -h / 2), (w / 2, 0, h / 2), (-w / 2, 0, h / 2)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new()
    for loop, co in zip(uv.data, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop.uv = co
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(tex_path, check_existing=True)
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = 0.55
    nt.links.new(tex.outputs["Color"], b.inputs["Base Color"])
    me.materials.append(m)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.location, ob.rotation_euler.z = center, math.radians(rot_z + 180)   # plane faces -Y; flip to face the room
    if parent:
        ob.parent = parent
    return ob


def add_wall_posters(wall_center, wall_width, count=4, normal_deg=0.0, z=4.2, seed=1, name="Posters"):
    """Graphic posters (stripes / shapes / title bars, generated textures) along a wall. normal_deg = direction the
    wall faces (0 = +Y). Each poster sits on a thin dark backing board so it reads as a real print."""
    import math
    import random
    rnd = random.Random(seed)
    g = _group(name)
    a = math.radians(normal_deg)
    along, out = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
    board = _mat("PosterBoard", (0.12, 0.12, 0.14), rough=0.6)
    for i in range(count):
        t = (i + 0.5) / count - 0.5
        w = rnd.uniform(1.3, 1.8)
        h = w * 1.4
        c = Vector(wall_center) + along * t * wall_width + Vector((0, 0, z - wall_center[2] + rnd.uniform(-0.3, 0.3)))
        _box(f"{name}_{i}_board", c + out * 0.03, (w + 0.12, 0.04, h + 0.12), board, rot_z=normal_deg, parent=g)
        p = _poster_plane(f"{name}_{i}", c + out * 0.06, w, h, normal_deg, poster_texture(seed * 10 + i), parent=g)
        p.rotation_euler.y = math.radians(rnd.uniform(-3, 3))
    return g


def add_bookshelf_row(start, count=3, spacing=2.6, rot_z=0.0, key="kk-shelf_B_large_decorated"):
    """A row of linked decorated KayKit shelves (never packed)."""
    import math
    a = math.radians(rot_z)
    return [load_kit_asset(key, loc=(start[0] + math.cos(a) * spacing * i, start[1] + math.sin(a) * spacing * i, 0),
                           rot_z=rot_z) for i in range(count)]


def add_locker_bank(start, count=6, rot_z=0.0, color=(0.20, 0.45, 0.80), name="Lockers"):
    """School lockers: tall doors with vents + handles, alternating slightly so the row is not one flat slab."""
    import math
    g = _group(name)
    a = math.radians(rot_z)
    along, out = Vector((math.cos(a), math.sin(a), 0)), Vector((-math.sin(a), math.cos(a), 0))
    body, dark = _mat(f"{name}_body", color, rough=0.4), _mat(f"{name}_vent", tuple(c * 0.4 for c in color))
    metal = _mat("LockerHandle", (0.8, 0.8, 0.82), rough=0.25)
    for i in range(count):
        c = Vector(start) + along * 1.25 * i + Vector((0, 0, 3.6))
        _box(f"{name}_{i}", c, (1.2, 1.0, 7.2), body, rot_z=rot_z, parent=g)
        for k in range(3):
            _box(f"{name}_{i}_v{k}", c + out * 0.51 + Vector((0, 0, 2.6 - k * 0.25)), (0.8, 0.02, 0.08), dark, rot_z=rot_z, parent=g)
        _box(f"{name}_{i}_h", c + out * 0.53 + along * 0.4, (0.08, 0.06, 0.5), metal, rot_z=rot_z, parent=g)
    return g


def add_bus_interior(center=(0, 0, 0), rows=5, name="Bus"):
    """School-bus cabin: floor, aisle, two seat columns, side walls with window band, ceiling (faces +Y = front)."""
    g = _group(name)
    cx, cy, cz = center
    L = rows * 3.2 + 4
    floor_m, wall_m = _mat("BusFloor", (0.22, 0.22, 0.25), rough=0.9), _mat("BusWall", (0.95, 0.70, 0.10), rough=0.5)
    seat_m, glass = _mat("BusSeat", (0.15, 0.35, 0.75), rough=0.6), _mat("BusGlass", (0.75, 0.88, 1.0), emit=1.5, rough=0.1)
    roof = _mat("BusRoof", (0.92, 0.92, 0.90))
    _box(f"{name}_floor", (cx, cy, cz - 0.1), (9.0, L, 0.2), floor_m, parent=g)
    _box(f"{name}_roof", (cx, cy, cz + 8.6), (9.0, L, 0.2), roof, parent=g)
    for s in (-1, 1):
        _box(f"{name}_wall{s}", (cx + s * 4.5, cy, cz + 2.0), (0.2, L, 4.0), wall_m, parent=g)
        _box(f"{name}_win{s}", (cx + s * 4.5, cy, cz + 5.4), (0.15, L, 2.8), glass, parent=g)
        _box(f"{name}_top{s}", (cx + s * 4.5, cy, cz + 7.8), (0.2, L, 1.6), wall_m, parent=g)
        for r in range(rows):
            y = cy - L / 2 + 3 + r * 3.2
            _box(f"{name}_seat{s}_{r}", (cx + s * 2.6, y, cz + 1.2), (3.2, 1.4, 0.5), seat_m, parent=g)
            _box(f"{name}_back{s}_{r}", (cx + s * 2.6, y - 0.75, cz + 2.4), (3.2, 0.35, 2.6), seat_m, parent=g)
    return g


def _frustum_rays(cam):
    """World-space (origin, direction) for the 4 corner rays of a camera (sensor_fit VERTICAL, 9:16)."""
    sc = bpy.context.scene
    frame = cam.data.view_frame(scene=sc)
    mw = cam.matrix_world
    o = mw.translation.copy()
    return [(o, (mw @ Vector(c) - o).normalized()) for c in frame]


def add_ceiling_lights(center, size, height, spacing=8.0, energy=600.0, color=(1.0, 0.95, 0.88), name="CeilLight"):
    """Grid of modest (size 3) shadow-casting area panels under the ceiling: the indoor key once a ceiling blocks the
    sun. Static lights on a static set = zero flicker. (Never giant size 10-14 washed-out bounce lights.)"""
    nx, ny = max(1, round(size[0] / spacing)), max(1, round(size[1] / spacing))
    out = []
    for i in range(nx):
        for j in range(ny):
            nm = f"{name}_{i}_{j}"
            lamp = bpy.data.objects.new(nm, bpy.data.lights.new(nm, "AREA"))
            bpy.context.scene.collection.objects.link(lamp)
            lamp.data.energy, lamp.data.color, lamp.data.size = energy, color, 3.0
            lamp.location = (center[0] - size[0] / 2 + (i + 0.5) * size[0] / nx,
                             center[1] - size[1] / 2 + (j + 0.5) * size[1] / ny, height - 0.3)
            panel = _box(nm + "_panel", lamp.location + Vector((0, 0, 0.2)), (3.0, 3.0, 0.08),
                         _mat("CeilPanel", (1.0, 0.97, 0.9), emit=3.0))
            panel.visible_shadow = False
            out.append(lamp)
    return out


def add_ceiling_and_floor_safe(center=(0.0, 0.0), size=(30.0, 30.0), height=11.0, cams=None, margin=1.5,
                               floor_color=(0.55, 0.42, 0.32), ceiling_color=(0.93, 0.92, 0.88), name="Room",
                               lights=True):
    """Floor (Z=0) + ceiling (Z=height) sized so NO camera corner ray can see past their edge (no sky void at the top
    or bottom of 9:16 frames). Extent = max(room size x margin, every camera's corner-ray hits x margin).
    cams defaults to every camera in the scene. lights=True adds add_ceiling_lights() panels. Returns (floor, ceiling)."""
    cams = cams if cams is not None else [o for o in bpy.context.scene.objects if o.type == "CAMERA"]
    bpy.context.view_layer.update()
    hx, hy = size[0] / 2 * margin, size[1] / 2 * margin
    for cam in cams:
        for o, d in _frustum_rays(cam):
            for zp in (0.0, height):
                if abs(d.z) < 1e-6:
                    continue
                t = (zp - o.z) / d.z
                if 0 < t < 400:
                    p = o + d * min(t, 200)
                    hx = max(hx, abs(p.x - center[0]) * margin)
                    hy = max(hy, abs(p.y - center[1]) * margin)
    out = []
    for nm, z, col in ((f"{name}_Floor", 0.0, floor_color), (f"{name}_Ceiling", height, ceiling_color)):
        me = bpy.data.meshes.new(nm)
        cx, cy = center
        me.from_pydata([(cx - hx, cy - hy, z), (cx + hx, cy - hy, z), (cx + hx, cy + hy, z), (cx - hx, cy + hy, z)], [],
                       [(0, 1, 2, 3)])
        me.materials.append(_mat(nm, col, rough=0.85))
        ob = bpy.data.objects.new(nm, me)
        bpy.context.scene.collection.objects.link(ob)
        out.append(ob)
    if lights:                       # the ceiling blocks the sun: light the room from its own ceiling panels
        add_ceiling_lights(center, size, height)
    return tuple(out)


def covers_frustum(plane_ob, cam):
    """True when every corner ray of cam that hits the plane's Z lands inside the plane (test/QA helper)."""
    z = plane_ob.data.vertices[0].co.z
    xs = [v.co.x for v in plane_ob.data.vertices]
    ys = [v.co.y for v in plane_ob.data.vertices]
    for o, d in _frustum_rays(cam):
        if abs(d.z) < 1e-6:
            continue
        t = (z - o.z) / d.z
        if 0 < t < 200:
            p = o + d * t
            if not (min(xs) <= p.x <= max(xs) and min(ys) <= p.y <= max(ys)):
                return False
    return True


CROWD_STYLES = ("plain_tee", "polo", "band_tee", "jacket_open", "striped_hoodie")   # never the "+" graphic_tee


def spawn_background_crowd(positions, hair_pool=(), out_dir=None, start=0, end=None, look_at=None, seed=7, kind="Blocky"):
    """Lightweight background extras: each gets a DIFFERENT outfit (style x colour, no repeats, never the '+' tee),
    hair from hair_pool (cycled, may be empty), and keeps breathing/glancing. positions = [(x, y, facing_deg)], keep them
    >= 4.5 studs apart (an R6 is ~4 wide). Registers a QA allow for EXTRAS' faces being blocked (never the leads').
    Returns the rigs."""
    import random
    import tempfile
    from . import rig_helpers as rig
    rnd = random.Random(seed)
    end = end if end is not None else bpy.context.scene.frame_end
    out_dir = out_dir or tempfile.mkdtemp(prefix="crowd_")
    rigs, used = [], set()
    for i, (x, y, face) in enumerate(positions):
        style = CROWD_STYLES[i % len(CROWD_STYLES)]
        col = PALETTE[(i * 3 + seed) % len(PALETTE)]
        while (style, col) in used:
            col = PALETTE[rnd.randrange(len(PALETTE))]
        used.add((style, col))
        a = rig.spawn_rig(f"Extra{i + 1:02d}", kind, location=(x, y, 0), facing_deg=face)
        d = os.path.join(out_dir, f"extra{i + 1:02d}")
        sh, pa = rig.make_outfit_textures(style, d, primary=col, accent=PALETTE[(i + 4) % len(PALETTE)],
                                          pants_color=rnd.choice(((0.14, 0.16, 0.24), (0.30, 0.22, 0.15), (0.22, 0.22, 0.22),
                                                                  (0.35, 0.40, 0.55))))
        rig.apply_outfit_template(a, sh, pa, skin=rnd.choice(((0.96, 0.80, 0.69), (0.80, 0.60, 0.45), (0.55, 0.38, 0.26),
                                                              (1.0, 0.86, 0.75))))
        if hair_pool:
            rig.attach_hair(a, hair_pool[i % len(hair_pool)])
        if look_at is not None:
            rig.look_at_actor(a, look_at, start, ease_frames=8, head_only=True)
        rig.animate_idle_talk(a, start, end, speaking=False, head_turn_deg=rnd.uniform(-14, 14), preserve_arms=False)
        rigs.append(a)
    from . import qa_gate
    qa_gate.allow("*: Extra*_rig face blocked by *")     # extras may pass behind the leads; leads' faces stay gated
    return rigs


# ---------------------------------------------------------------- V7.4 instanced particles (ONE object, Geometry Nodes)
PARTICLE_LOOK = {   # mode: (prototype kind, colour, emission, fall studs/s, sway)
    "snow": ("ico", (0.96, 0.98, 1.0), 0.6, 0.9, 0.3),
    "leaves": ("leaf", (1.0, 0.50, 0.08), 0.35, 0.7, 0.8),
    "embers": ("ico", (1.0, 0.45, 0.10), 6.0, -0.6, 0.3),     # embers rise
    "petals": ("leaf", (1.0, 0.55, 0.80), 0.35, 0.5, 0.9),
    "rain": ("streak", (0.75, 0.85, 1.0), 0.3, 9.0, 0.0),
}


def _prototype(name, kind, mat):
    me = bpy.data.meshes.new(name)
    if kind == "ico":
        import bmesh
        bm = bmesh.new()
        bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
        bm.to_mesh(me)
        bm.free()
    elif kind == "leaf":                                     # flat diamond leaf/petal, 2x1
        me.from_pydata([(0, -1, 0), (0.5, 0, 0.05), (0, 1, 0), (-0.5, 0, 0.05)], [], [(0, 1, 2, 3)])
    else:                                                    # thin vertical rain streak, 1 x 18 long
        me.from_pydata([(-0.5, 0, -9), (0.5, 0, -9), (0.5, 0, 9), (-0.5, 0, 9)], [], [(0, 1, 2, 3)])
    me.materials.append(mat)
    ob = bpy.data.objects.new(name, me)
    bpy.context.scene.collection.objects.link(ob)
    ob.hide_render = ob.hide_viewport = True                 # only its instances render
    ob.location = (0, 0, -500)
    return ob


def _seg_dist(p, a, b):
    ab = b - a
    t = max(0.0, min(1.0, (p - a).dot(ab) / max(ab.length_squared, 1e-9)))
    return (a + ab * t - p).length


RADIUS_BY_MODE = {"leaves": (0.08, 0.13), "petals": (0.08, 0.13)}    # V7.4.1: readable on a phone; snow/embers stay tiny


def drift_particles_fast(name, bounds, count=200, material=None, radius_range=None, cam_clearance=3.5,
                         mode="snow", freeze_at_frame=None, cams=None, seed=3):
    """ONE emitter object + ONE hidden prototype (Geometry Nodes Instance on Points), never `count` objects.
    bounds = ((xmin, ymin, zmin), (xmax, ymax, zmax)). The whole cloud drifts (keyed emitter offset, LINEAR) for the
    scene length; any particle whose path passes within cam_clearance of a camera, or within 1.2 studs of a camera's
    first 12 studs of view line, is dropped so nothing blocks a face. freeze_at_frame = anime time-stop.
    mode: snow | leaves | embers | petals (| rain, used by vfx_helpers.rain_streaks_fast). Returns the emitter."""
    import random
    sc = bpy.context.scene
    kind, col, emit, fall, sway = PARTICLE_LOOK[mode]
    radius_range = radius_range or RADIUS_BY_MODE.get(mode, (0.025, 0.048))
    rnd = random.Random(seed)
    dur = (sc.frame_end - sc.frame_start + 1) / sc.render.fps
    drift = Vector((sway * dur * 0.5, sway * dur * 0.3, -fall * dur))
    (x0, y0, z0), (x1, y1, z1) = bounds
    lo_z, hi_z = (z0, z1 - drift.z) if drift.z < 0 else (z0 - drift.z, z1)   # pre-fill so the volume stays full
    cams = cams if cams is not None else [o for o in sc.objects if o.type == "CAMERA"]
    bpy.context.view_layer.update()
    guards = []
    for c in cams:
        o = c.matrix_world.translation.copy()
        fwd = (c.matrix_world.to_3x3() @ Vector((0, 0, -1))).normalized()
        guards.append((o, o + fwd * 12.0))
    pts, tries = [], 0
    while len(pts) < count and tries < count * 40:
        tries += 1
        p = Vector((rnd.uniform(x0, x1), rnd.uniform(y0, y1), rnd.uniform(lo_z, hi_z)))
        q = p + drift
        if any(_seg_dist(o, p, q) < cam_clearance for o, _ in guards):
            continue
        if any(min(_seg_dist(p + drift * t, o, e) for t in (0, 0.25, 0.5, 0.75, 1)) < 1.2 for o, e in guards):
            continue
        pts.append(p)
    me = bpy.data.meshes.new(name)
    me.from_pydata([tuple(p) for p in pts], [], [])
    emitter = bpy.data.objects.new(name, me)
    sc.collection.objects.link(emitter)
    emitter["particle_points"] = len(pts)
    mat = material or _mat(f"{name}_mat", col, emit=emit, rough=0.5)
    proto = _prototype(f"{name}_proto", kind, mat)
    # geometry nodes: points -> instance prototype, random rotation + radius
    mod = emitter.modifiers.new("Instances", "NODES")
    ng = bpy.data.node_groups.new(f"{name}_gn", "GeometryNodeTree")
    ng.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
    ng.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
    n = ng.nodes
    gi, go = n.new("NodeGroupInput"), n.new("NodeGroupOutput")
    iop, info = n.new("GeometryNodeInstanceOnPoints"), n.new("GeometryNodeObjectInfo")
    info.inputs["Object"].default_value = proto
    rot = n.new("FunctionNodeRandomValue")
    rot.data_type = "FLOAT_VECTOR"
    rot.inputs["Max"].default_value = (6.283, 6.283, 6.283) if kind != "streak" else (0, 0, 0)
    rot.inputs["Seed"].default_value = seed
    scl = n.new("FunctionNodeRandomValue")
    scl.data_type = "FLOAT"
    scl.inputs[2].default_value, scl.inputs[3].default_value = radius_range      # Min, Max (float sockets)
    scl.inputs["Seed"].default_value = seed + 1
    ng.links.new(gi.outputs[0], iop.inputs["Points"])
    ng.links.new(info.outputs["Geometry"], iop.inputs["Instance"])
    ng.links.new(rot.outputs[0], iop.inputs["Rotation"])
    ng.links.new(scl.outputs[1], iop.inputs["Scale"])
    ng.links.new(iop.outputs[0], go.inputs[0])
    mod.node_group = ng
    # drift: two LINEAR keys on the emitter; freeze holds it mid-air
    f0, f1 = sc.frame_start, sc.frame_end
    emitter.location = (0, 0, 0)
    emitter.keyframe_insert("location", frame=f0)
    emitter.location = drift
    emitter.keyframe_insert("location", frame=f1)
    for fc in fcurves_of(emitter.animation_data.action):
        for k in fc.keyframe_points:
            k.interpolation = "LINEAR"
    if freeze_at_frame is not None:
        emitter.location = drift * ((freeze_at_frame - f0) / max(1, f1 - f0))
        emitter.keyframe_insert("location", frame=freeze_at_frame)
        emitter.keyframe_insert("location", frame=f1)
        for fc in fcurves_of(emitter.animation_data.action):
            for k in fc.keyframe_points:
                k.interpolation = "LINEAR" if k.co.x < freeze_at_frame else "CONSTANT"
    return emitter


def particles_clear_of_cams(emitter, clearance=3.5, cams=None):
    """Test helper: True when no particle comes within clearance of any camera over the drift."""
    sc = bpy.context.scene
    cams = cams if cams is not None else [o for o in sc.objects if o.type == "CAMERA"]
    fc = {i: find_fcurve(emitter.animation_data.action, "location", index=i) for i in range(3)}
    for fr in range(sc.frame_start, sc.frame_end + 1, 4):
        off = Vector(tuple(fc[i].evaluate(fr) for i in range(3)))
        for v in emitter.data.vertices:
            p = v.co + off
            if any((c.matrix_world.translation - p).length < clearance for c in cams):
                return False
    return True


def hide_inactive_zones(zone_collections, shot_zones):
    """Per-shot zone culling. zone_collections = {"street": coll, ...}; shot_zones = [(f0, f1, "street" or
    "street+shop"), ...]. Collection visibility can't be keyframed in Blender, so every object in each zone gets a
    CONSTANT hide_render key at each shot start: off-screen rooms cost zero GPU rays."""
    for f0, _f1, active in shot_zones:
        on = set(active.split("+"))
        for name, coll in zone_collections.items():
            for ob in coll.all_objects:
                ob.hide_render = name not in on
                ob.keyframe_insert("hide_render", frame=f0)
    for coll in zone_collections.values():
        for ob in coll.all_objects:
            for fc in fcurves_of(ob.animation_data.action):
                if fc.data_path == "hide_render":
                    for k in fc.keyframe_points:
                        k.interpolation = "CONSTANT"


# ---------------------------------------------------------------- V7.4 bright outdoor set helpers
def _hex(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


def add_stylized_clouds(bounds, count=8, seed=5, name="Clouds"):
    """Fluffy bright-white stylised clouds: each = 4-6 joined icosphere puffs, flat-ish bottom, soft self-glow so they
    stay white against a blue sky. bounds = ((xmin, ymin, z), (xmax, ymax, z2)). One object per cloud."""
    import random

    import bmesh
    rnd = random.Random(seed)
    (x0, y0, z0), (x1, y1, z1) = bounds
    mat = _mat("CloudWhite", (1.0, 1.0, 1.0), emit=0.6, rough=0.9)
    g = _group(name)
    out = []
    for i in range(count):
        bm = bmesh.new()
        for k in range(rnd.randint(4, 6)):
            r = rnd.uniform(1.4, 2.6)
            m = Matrix.Translation((k * 1.7 - 4 + rnd.uniform(-0.4, 0.4), rnd.uniform(-0.8, 0.8), rnd.uniform(0, 0.9)))
            bmesh.ops.create_icosphere(bm, subdivisions=2, radius=r, matrix=m)
        for v in bm.verts:                                   # flatten the underside like a cartoon cloud
            v.co.z = max(v.co.z, -0.6)
        me = bpy.data.meshes.new(f"{name}_{i}")
        bm.to_mesh(me)
        bm.free()
        for poly in me.polygons:
            poly.use_smooth = True
        me.materials.append(mat)
        ob = bpy.data.objects.new(f"{name}_{i}", me)
        bpy.context.scene.collection.objects.link(ob)
        ob.location = (rnd.uniform(x0, x1), rnd.uniform(y0, y1), rnd.uniform(z0, z1))
        ob.scale = (rnd.uniform(0.9, 1.5),) * 3
        ob.visible_shadow = False
        ob.parent = g
        out.append(ob)
    return out


def add_striped_awning(loc, width=5.0, color_a="#2EC4B6", color_b="#FFFFFF", depth=2.2, rot_z=0.0, stripes=None,
                       name="Awning"):
    """Crisp two-tone striped shop awning (sloped canopy + scalloped front valance). loc = wall-top centre;
    the canopy sticks out along the local +Y (rot_z turns it)."""
    import math
    g = _group(name)
    g.location, g.rotation_euler.z = loc, math.radians(rot_z)
    n = stripes or max(4, round(width / 0.55))
    ma, mb = _mat(f"Awn_{color_a}", _hex(color_a), rough=0.45), _mat(f"Awn_{color_b}", _hex(color_b), rough=0.45)
    w = width / n
    for i in range(n):
        x = -width / 2 + (i + 0.5) * w
        m = ma if i % 2 == 0 else mb
        c = _box(f"{name}_s{i}", (x, depth / 2, -depth * 0.25), (w, depth * 1.03, 0.06), m, parent=g)
        c.rotation_euler.x = math.radians(-26)
        _box(f"{name}_v{i}", (x, depth * 0.95, -depth * 0.52), (w, 0.05, 0.42), m, parent=g)
    return g
