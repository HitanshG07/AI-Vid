"""Stage 1 - asset preflight on scene.blend (inside Blender; fails closed with exit 3):
    blender -b stories/<dir>/scene.blend --python pipeline/stage1_asset_preflight.py -- stories/<dir>/qa
Checks: every Face_Decal_Patch has UVs in [0,1]; face atlases non-empty (alpha > 0, RGB std >= 8) with CLIP extension;
mouth/eye animation keys are CONSTANT; every character rig matches RIG_SCHEMA (StudVerse_R15_Blocky_v1 bone set,
blocks Mixamo); outfits/textures carry no '+' emblem names and 585x559 outfit textures if any; no packed libraries;
total unique texture memory < 1.5 GB."""
import json
import os
import sys

import bpy
import numpy as np

RIG_SCHEMA = {"root", "hips", "chest", "head", "upperarm.R", "forearm.R", "hand.R", "upperarm.L", "forearm.L", "hand.L",
              "thigh.R", "shin.R", "foot.R", "thigh.L", "shin.L", "foot.L", "ik_foot.R", "ik_foot.L"}


def fcurves(action):
    try:
        from bpy_extras import anim_utils
        return [fc for sl in action.slots for fc in anim_utils.action_ensure_channelbag_for_slot(action, sl).fcurves]
    except Exception:
        return list(getattr(action, "fcurves", []))


def check():
    issues = []
    for o in bpy.data.objects:
        if o.type == "MESH" and o.name.endswith("Face_Decal_Patch"):
            uv = o.data.uv_layers[0].data if o.data.uv_layers else []
            us = [d.uv.x for d in uv]; vs = [d.uv.y for d in uv]
            if not uv or min(us) < 0 or max(us) > 1 or min(vs) < 0 or max(vs) > 1:
                issues.append(f"{o.name}: decal UVs outside [0,1]")
            for ms in o.material_slots:
                m = ms.material
                texs = [n for n in m.node_tree.nodes if n.type == "TEX_IMAGE"] if m else []
                if not texs:
                    issues.append(f"{o.name}: face material has no atlas")
                for n in texs:
                    if n.extension != "CLIP":
                        issues.append(f"{o.name}: {n.image.name} extension {n.extension} != CLIP")
                    px = np.array(n.image.pixels[:]).reshape(-1, 4)
                    vis = px[px[:, 3] > 0]
                    if not len(vis) or vis[:, :3].std() * 255 < 8.0:
                        issues.append(f"{o.name}: atlas {n.image.name} blank (alpha/RGB std)")
                ad = m.node_tree.animation_data if m else None
                if ad and ad.action:
                    bad = sum(k.interpolation != "CONSTANT" for fc in fcurves(ad.action) for k in fc.keyframe_points)
                    if bad:
                        issues.append(f"{o.name}: {bad} face keys not CONSTANT")
    for o in bpy.data.objects:
        if o.type == "ARMATURE" and o.name.endswith("_Rig"):
            names = {b.name for b in o.data.bones}
            if any("mixamorig" in n.lower() for n in names):
                issues.append(f"{o.name}: Mixamo rig not allowed")
            if names != RIG_SCHEMA:
                issues.append(f"{o.name}: bones != RIG_SCHEMA (missing {sorted(RIG_SCHEMA - names)[:4]}, extra {sorted(names - RIG_SCHEMA)[:4]})")
    for m in bpy.data.materials:
        if "+" in m.name:
            issues.append(f"material {m.name}: '+' emblem names are banned")
    for im in bpy.data.images:
        if "+" in im.name:
            issues.append(f"image {im.name}: '+' emblem banned")
        if ("shirt" in im.name.lower() or "pants" in im.name.lower()) and tuple(im.size) != (585, 559):
            issues.append(f"outfit texture {im.name} is {tuple(im.size)} not 585x559")
    for lib in bpy.data.libraries:
        if lib.packed_file:
            issues.append(f"library {lib.name} is packed")
    tex_bytes = sum(im.size[0] * im.size[1] * 4 for im in bpy.data.images if im.size[0])
    if tex_bytes > 1.5 * 2 ** 30:
        issues.append(f"textures {tex_bytes / 2**30:.2f} GB > 1.5 GB")
    return issues, tex_bytes


if __name__ == "__main__":
    qa = sys.argv[sys.argv.index("--") + 1]
    iss, tb = check()
    os.makedirs(qa, exist_ok=True)
    with open(os.path.join(qa, "stage1.json"), "w") as f:
        json.dump({"issues": iss, "texture_mb": round(tb / 2**20, 1)}, f, indent=1)
    for i in iss:
        print("STAGE1_FAIL", i)
    print("STAGE1_PASS" if not iss else f"STAGE1_REJECT {len(iss)}")
    sys.stdout.flush()
    os._exit(3 if iss else 0)
