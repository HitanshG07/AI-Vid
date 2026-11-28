"""Sets and props: floor, linked shared assets, scale normalisation, Sketchfab token."""
import os

import bpy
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
