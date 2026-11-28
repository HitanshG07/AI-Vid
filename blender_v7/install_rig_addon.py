"""Install every add-on zip in addons/ and auto-write RIG_FACTS.md from a live probe.
One command, any AI or human:
    blender --background --factory-startup --python blender_v7/install_rig_addon.py

Probes every rig .blend found under the installed "Roblox Starter Rigs" add-on
(falls back to RobloxRigVault BASE RIG). Also unpacks roblox_hd_faces.zip into
assets_cache/faces/ for 2D face swaps.
"""
import datetime
import math
import os
import sys
import zipfile

import bpy
from mathutils import Vector

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import setup_blender  # noqa: E402

FACES_ZIP = os.path.join(HERE, "addons", "roblox_hd_faces.zip")
FACES_DIR = os.path.join(HERE, "assets_cache", "faces")
OUT = os.path.join(HERE, "RIG_FACTS.md")


def rig_blends():
    root = bpy.utils.user_resource("SCRIPTS", path="addons")
    sr = os.path.join(root, "Roblox Starter Rigs", "Rigs")
    if os.path.isdir(sr):
        return [os.path.join(sr, f) for f in sorted(os.listdir(sr)) if f.endswith(".blend")]
    base = os.path.join(root, "RobloxRigVault_Free_Release", "devContent", "BASE RIG.blend")
    return [base] if os.path.isfile(base) else []


def body_meshes(objs):
    """Renderable body parts only (skips bone-widget 'Shapes' and hidden alt heads)."""
    return [o for o in objs if o.type == "MESH" and not o.hide_render and o.parent]


def world_bbox(meshes):
    bpy.context.view_layer.update()
    dg = bpy.context.evaluated_depsgraph_get()
    pts = []
    for o in meshes:
        e = o.evaluated_get(dg)
        pts += [e.matrix_world @ v.co for v in e.to_mesh().vertices]
        e.to_mesh_clear()
    lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
    hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
    return lo, hi


def facing_axis(arm):
    """Roblox convention: character's right = '.R' bones. right=+X => faces +Y.
    (Verified by render on Starter_Blocky_Rig 2026-11-27: face visible from +Y.)"""
    xs = [b.head_local.x for b in arm.data.bones if b.name.endswith(".R")]
    if not xs:
        return "UNKNOWN"
    return "+Y" if sum(xs) > 0 else "-Y"


def material_wiring(m):
    nt = m.node_tree
    imgs = [f"`{n.name}`: {n.image.name if n.image else None}" for n in nt.nodes if n.type == "TEX_IMAGE"]
    links = [f"{l.from_node.name}.{l.from_socket.name} -> {l.to_node.name}.{l.to_socket.name}" for l in nt.links]
    return f"  - images: {imgs}\n  - links: {links}"


def probe(path):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.collections = list(src.collections)
    cols = [c for c in dst.collections if c]
    for c in cols:
        if not any(c.name in p.children for p in cols):
            bpy.context.scene.collection.children.link(c)
    objs = list(bpy.context.scene.objects)
    body = body_meshes(objs)
    lo, hi = world_bbox(body)
    L = [f"## {os.path.basename(path)}",
         f"- append collection: `{cols[0].name}` (others are bone widgets)",
         f"- body meshes: {[(o.name, o.parent_type, o.parent_bone or '-', [u.name for u in o.data.uv_layers]) for o in body]}",
         f"- hidden alt parts: {[o.name for o in objs if o.type == 'MESH' and o.hide_render and o.parent]}",
         f"- height: {hi.z - lo.z:.3f} BU (1 BU = 1 stud) | feet min Z: {lo.z:.4f} (offset to plant on Z=0: {-lo.z:+.4f})",
         f"- bbox X {lo.x:.3f}..{hi.x:.3f} | Y {lo.y:.3f}..{hi.y:.3f} | Z {lo.z:.3f}..{hi.z:.3f}"]
    for m in {s.material for o in body for s in o.material_slots if s.material}:
        L.append(f"- material `{m.name}` used by {[o.name for o in body if m.name in o.material_slots]}")
        L.append(material_wiring(m))
    for a in [o for o in objs if o.type == "ARMATURE"]:
        L.append(f"- armature `{a.name}` | **facing axis: {facing_axis(a)}** | loc {tuple(round(v, 3) for v in a.location)} "
                 f"rot {tuple(round(v, 3) for v in a.rotation_euler)} scale {tuple(round(v, 3) for v in a.scale)}")
        L.append("  | bone | parent | head | tail | rest rot (deg XYZ) | deform |" + chr(10) + "  |---|---|---|---|---|---|")
        for b in a.data.bones:
            L.append(f"  | {b.name} | {b.parent.name if b.parent else '-'} | "
                     f"{tuple(round(v, 3) for v in b.head_local)} | {tuple(round(v, 3) for v in b.tail_local)} | "
                     f"{tuple(round(math.degrees(v)) for v in b.matrix_local.to_euler())} | {b.use_deform} |")
        cprops = {b.name: {k: round(b[k], 3) for k in b.keys() if isinstance(b[k], (int, float))}
                  for b in a.pose.bones}
        cprops = {k: v for k, v in cprops.items() if v}
        if cprops:
            L.append(f"  - custom pose-bone props: {cprops}")
    L.append("")
    return chr(10).join(L)


def unpack_faces():
    if os.path.isfile(FACES_ZIP) and not os.path.isdir(FACES_DIR):
        with zipfile.ZipFile(FACES_ZIP) as z:
            z.extractall(FACES_DIR)
    return len([f for _, _, fs in os.walk(FACES_DIR) for f in fs if f.endswith(".png")]) if os.path.isdir(FACES_DIR) else 0


def main():
    setup_blender.main()
    n_faces = unpack_faces()
    blends = rig_blends()
    head = ["# RIG_FACTS (auto-generated by install_rig_addon.py — do not hand-edit; re-run to refresh)",
            f"Generated {datetime.date.today()} with Blender {bpy.app.version_string}.",
            f"HD face PNGs available: {n_faces} in `blender_v7/assets_cache/faces/`.",
            "Rigs are APPENDED (they get posed); worlds/props/HDRIs are LINKED (see PROJECT_RULES.md).", "",
            "## Key facts (verified by render 2026-11-27; engine/rig_helpers.py relies on these)",
            "- Scale: 1 Blender unit = 1 stud. Every Starter rig is ~5.1 studs tall, feet already at Z=0 at rest.",
            "- **Facing: +Y** (face visible from a camera at +Y). Character's right = '.R' bones = +X.",
            "- Spawn: append collection `Starter <Kind> Rig` from `<addons>/Roblox Starter Rigs/Rigs/Starter_<Kind>_Rig.blend`"
            " (Kind: Blocky, 2.0, Man, Boy, Superhero, Girl, Woman). Other collections are bone widgets.",
            "- One material per rig shared by all 6 body parts; rig_helpers.spawn_rig copies it per character.",
            "- Face: material node `Face Texture` (Image, UV layer `Face`) -> Alpha drives `Mix.001` over `Image Texture`"
            " (body atlas, UV `Faceless`, a blank 1024 grey placeholder, NOT the Roblox 585x559 layout).",
            "  Swap = set `Face Texture`.image; per-frame swaps = rig_helpers.face_schedule (constant keys).",
            "- Clothing: rig_helpers.apply_outfit adds a box-projected UV `RobloxTemplate` per part for 585x559 shirt/pants PNGs.",
            "- Head mesh is parented to bone `Head.001` (no armature modifier); limbs/torso deform via Armature modifier.",
            "- Posing (FK): IK/FK Switch props on `Arm Settings.*`/`Leg Settings.*` default 0 = FK (IK influence 0).",
            "  Key `Upperarm.*`, `Lowerarm.*`, `Upperleg.*`, `Lowerleg.*`, `Uppertorso`, `Head`.",
            "  Head turns/nods go on `Head` (twist = local Y, + = character's left; nod = local X, - = down)."
            " NEVER key `Head.001` (Stretch-To constraint overrides it).",
            "- Arm presets (deg XYZ): wave Upperarm.R (0,0,-150); point Upperarm.R (90,0,0); arms up R (0,0,-160) L (0,0,160).",
            "- Settings bone props: Head Type, Torso Bendiness (10), Less Lag, Flip Bone, Subdivs.",
            "- Vendor bug: the Starter Rigs add-on's unregister() raises 'already registered' at Blender exit. Harmless.",
            ""]
    if not blends:
        head.append("STATUS: PENDING_STARTER_RIGS_ZIP — drop the zip into blender_v7/addons/ and re-run.")
        body = []
    else:
        head.append("STATUS: POPULATED")
        body = [probe(p) for p in blends]
    with open(OUT, "w", encoding="utf-8") as f:
        f.write("\n".join(head + [""] + body))
    print(f"[rig] wrote {OUT} ({len(blends)} rigs)")


if __name__ == "__main__":
    main()
