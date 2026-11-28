"""hair_fitted.obj (Studio export of Workspace.HairExportFitted) -> pre-aligned hair libraries.
    python blender_v7/tools/import_fitted_hairs.py [path/to/hair_fitted.obj]
(re-runs itself inside Blender 4.2). For every dummy from tools/export_all_story_hairs.lua:
  1 import the OBJ split by object + group
  2 pair each <name>_Hair with its <name>_RefHead (by name, else by x slot: dummy i sits at x = 6*i)
  3 map the reference head's bbox onto a Starter Blocky rig's Head (translation + uniform scale), apply it
    to the hair (so the hair keeps Roblox's own AddAccessory fit), drop the reference head
  4 save assets_cache/hair/<name>.blend (mesh "Hair_<name>") + hair_catalog.json
Scenes then LINK these (rig_helpers.attach_hair); nothing is packed.
"""
import json
import os
import re
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
V7 = os.path.dirname(HERE)
LUA = os.path.join(HERE, "export_all_story_hairs.lua")
SLOT = 6.0


def hair_table():
    """[(name, asset_id)] in the Lua script's order (= x slot order)."""
    src = open(LUA, encoding="utf-8").read()
    return [(n, int(i)) for n, i in re.findall(r'\{"([a-z0-9_]+)",\s*(\d+)\}', src)]


def run_in_blender(obj):
    sys.path.insert(0, V7)
    import bpy
    from mathutils import Matrix, Vector
    from engine import rig_helpers as rig

    out_dir = os.path.dirname(obj)
    bpy.ops.wm.read_factory_settings(use_empty=True)
    ref = rig.spawn_rig("CatalogRef", "Blocky")
    tlo, thi = rig._head_bounds(ref)
    t_c, t_s = (tlo + thi) / 2, thi - tlo

    before = set(bpy.data.objects)
    bpy.ops.wm.obj_import(filepath=obj, use_split_objects=True, use_split_groups=True)
    meshes = [o for o in bpy.data.objects if o not in before and o.type == "MESH"]
    bpy.context.view_layer.update()

    def bbox(o):
        pts = [o.matrix_world @ v.co for v in o.data.vertices]
        lo = Vector([min(p[i] for p in pts) for i in range(3)])
        hi = Vector([max(p[i] for p in pts) for i in range(3)])
        return lo, hi

    table = hair_table()
    names = [n for n, _ in table]
    heads = [o for o in meshes if "refhead" in o.name.lower()]
    hairs = [o for o in meshes if o not in heads]
    if not heads:
        raise SystemExit("no *_RefHead meshes in the OBJ: was HairExportFitted exported from the Lua script?")

    def owner(o, x):
        low = o.name.lower().replace("_", "")             # Studio export: "Ponytailblacklonghair1"
        for n in sorted(names, key=len, reverse=True):     # longest first: ponytail_black_long before ponytail_black
            if low.startswith(n.replace("_", "")):
                return n
        if named_export:                                   # named export: unknown group = removed hair, skip it
            return None
        i = round(x / SLOT)
        return names[i] if 0 <= i < len(names) else None

    named_export = any(o.name.lower().replace("_", "").startswith(n.replace("_", "")) for o in heads for n in names)
    groups = {}
    for o in heads:
        lo, hi = bbox(o)
        n = owner(o, ((lo + hi) / 2).x)
        if n is None:
            continue
        g = groups.setdefault(n, {"head": None, "hair": []})
        if g["head"]:                                      # head exported as several groups: union
            lo = Vector([min(lo[i], g["head"][0][i]) for i in range(3)])
            hi = Vector([max(hi[i], g["head"][1][i]) for i in range(3)])
        g["head"] = (lo, hi)
    for o in hairs:
        lo, hi = bbox(o)
        c = (lo + hi) / 2
        n = owner(o, c.x)
        if n is None and named_export:
            continue
        if n not in groups or groups[n]["head"] is None:      # unnamed: nearest reference head in x
            n = min((g for g in groups if groups[g]["head"]),
                    key=lambda g: abs(((groups[g]["head"][0] + groups[g]["head"][1]) / 2).x - c.x))
        groups[n]["hair"].append(o)

    import bmesh
    cat_path = os.path.join(out_dir, "hair_catalog.json")
    catalog = json.load(open(cat_path, encoding="utf-8")) if os.path.exists(cat_path) else {}
    catalog = {n: e for n, e in catalog.items() if n in names}      # merge; drop hairs no longer in the Lua table
    ids = dict(table)
    for n, g in sorted(groups.items()):
        if not g["head"] or not g["hair"]:
            print(f"[skip] {n}: head={bool(g['head'])} hair parts={len(g['hair'])}")
            continue
        lo, hi = g["head"]
        r_c, r_s = (lo + hi) / 2, hi - lo
        if max(r_s) / min(r_s) > 1.3:
            print(f"[warn] {n}: reference head is not head-shaped {tuple(round(v, 2) for v in r_s)}")
        k = sum(t_s[i] / r_s[i] for i in range(3)) / 3
        to_rig = Matrix.Translation(t_c) @ Matrix.Diagonal((k, k, k, 1.0)) @ Matrix.Translation(-r_c)
        me = bpy.data.meshes.new("Hair_" + n)
        bm = bmesh.new()
        for o in g["hair"]:
            off = len(me.materials)
            for m in o.data.materials:
                me.materials.append(m)
            tmp = o.data.copy()
            tmp.transform(to_rig @ o.matrix_world)
            for poly in tmp.polygons:
                poly.material_index += off
            bm.from_mesh(tmp)
            bpy.data.meshes.remove(tmp)
        bm.to_mesh(me)
        bm.free()
        blend = n + ".blend"
        bpy.data.libraries.write(os.path.join(out_dir, blend), {me}, fake_user=True, path_remap="ABSOLUTE")
        catalog[n] = {"asset_id": ids.get(n), "blend": blend,
                      "head_center": list(t_c), "head_size": list(t_s), "ref_scale": k}
        print(f"[ok] {n}: {len(g['hair'])} part(s), {len(me.vertices)} verts, scale {k:.3f}")
    with open(cat_path, "w", encoding="utf-8") as f:
        json.dump(catalog, f, indent=1)
    missing = [n for n in names if n not in catalog]
    print(f"CATALOG {len(catalog)}/{len(names)} written" + (f"; missing {missing}" if missing else ""))


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else sys.argv[1:]
    obj = os.path.abspath(args[0] if args else os.path.join(V7, "assets_cache", "hair", "hair_fitted.obj"))
    try:
        import bpy  # noqa: F401
        run_in_blender(obj)
    except ImportError:
        if not os.path.exists(obj):
            sys.exit(f"missing {obj}: export Workspace.HairExportFitted from Studio first")
        sys.path.insert(0, V7)
        from engine import BLENDER_EXE
        env = dict(os.environ, AIVID_HAIR_DIR=os.path.dirname(obj))
        p = subprocess.run([BLENDER_EXE, "-b", "--factory-startup", "--python-exit-code", "1", "--python", __file__,
                            "--", obj], capture_output=True, text=True, encoding="utf-8", errors="replace", env=env)
        print("\n".join(l for l in p.stdout.splitlines() if l.startswith(("[ok]", "[skip]", "[warn]", "CATALOG"))))
        if p.returncode:
            sys.exit(p.stdout[-3000:] + p.stderr[-2000:])
