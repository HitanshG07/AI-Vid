"""Stage 1 - asset preflight on scene.blend (inside Blender; fails closed with exit 3):
    blender -b stories/<dir>/scene.blend --python pipeline/stage1_asset_preflight.py -- stories/<dir>/qa
Every LEAD rig (Starter rig with a cached head box, not an Extra): Starter bone set (no Mixamo), real rounded Starter
Head (>= 200 verts), UGC hair mesh >= 300 verts, non-empty 585x559 shirt + pants textures on torso/arms/legs, body
Roughness <= 0.45, layered-face keys CONSTANT. Scene: use_motion_blur == False, exposure >= -0.05, zero Bezier keys
on cut frames on any light or camera. Also: no '+' emblem names, no packed libraries, texture memory < 1.5 GB."""
import json
import os
import sys

import bpy
import numpy as np

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from engine.bl52_compat import fcurves_of  # noqa: E402

STARTER_BONES = {"Master", "Lowertorso", "Uppertorso", "Head", "Upperarm.R", "Lowerarm.R", "Hand.R", "Upperarm.L",
                 "Lowerarm.L", "Hand.L", "Upperleg.R", "Lowerleg.R", "Foot.R", "Upperleg.L", "Lowerleg.L", "Foot.L"}
HEAD_MIN_VERTS, HAIR_MIN_VERTS, ROUGH_MAX = 200, 300, 0.45


def _bsdf(m):
    return next((n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED"), None) if m and m.node_tree else None


def _template_ok(m):
    for n in (m.node_tree.nodes if m and m.node_tree else []):
        if n.type == "TEX_IMAGE" and n.image and tuple(n.image.size) == (585, 559):
            px = np.array(n.image.pixels[:]).reshape(-1, 4)
            vis = px[px[:, 3] > 0.5]
            return len(vis) > 1000 and vis[:, :3].std() * 255 >= 4.0
    return False


def check():
    sc = bpy.context.scene
    issues = []
    leads = [o for o in bpy.data.objects if o.type == "ARMATURE" and "head_lo" in o and not o.name.startswith("Extra")]
    if not leads:
        issues.append("no lead Starter rigs in scene")
    for arm in leads:
        names = {b.name for b in arm.data.bones}
        if any("mixamorig" in n.lower() for n in names):
            issues.append(f"{arm.name}: Mixamo rig not allowed")
        if not STARTER_BONES <= names:
            issues.append(f"{arm.name}: not a Starter rig (missing {sorted(STARTER_BONES - names)[:4]})")
        kids = [c for c in arm.children_recursive if c.type == "MESH" and not c.hide_render]
        head = next((c for c in kids if c.name.endswith("_Head")), None)
        if head is None or len(head.data.vertices) < HEAD_MIN_VERTS:
            issues.append(f"{arm.name}: no real rounded Starter Head ({len(head.data.vertices) if head else 0} verts)")
        hair = [c for c in kids if "Hair" in c.name and not c.name.endswith("_Fill")]
        if not hair or max(len(h.data.vertices) for h in hair) < HAIR_MIN_VERTS:
            issues.append(f"{arm.name}: UGC hair missing or < {HAIR_MIN_VERTS} verts")
        for part in ("Torso", "Right Arm", "Left Arm", "Right Leg", "Left Leg"):
            ob = next((c for c in kids if c.name.endswith(part)), None)
            m = ob.material_slots[0].material if ob and ob.material_slots else None
            if not _template_ok(m):
                issues.append(f"{arm.name}: {part} has no non-empty 585x559 outfit texture")
        for c in kids:
            for ms in c.material_slots:
                b = _bsdf(ms.material)
                if b and "Hair" not in c.name and b.inputs["Roughness"].default_value > ROUGH_MAX + 1e-6 \
                        and not b.inputs["Roughness"].is_linked:
                    issues.append(f"{arm.name}: {ms.material.name} roughness {b.inputs['Roughness'].default_value:.2f} > {ROUGH_MAX}")
        if head:
            fm = head.material_slots[0].material
            ad = fm.node_tree.animation_data if fm and fm.node_tree else None
            if not (ad and ad.action):
                issues.append(f"{arm.name}: face layers never keyed (no lip-sync / expressions)")
            else:
                bad = sum(k.interpolation != "CONSTANT" for fc in fcurves_of(ad.action) for k in fc.keyframe_points)
                if bad:
                    issues.append(f"{arm.name}: {bad} face keys not CONSTANT")
    if sc.render.use_motion_blur:
        issues.append("render.use_motion_blur is on (ghosting across cuts)")
    if sc.view_settings.exposure < -0.05:
        issues.append(f"exposure {sc.view_settings.exposure} < -0.05 (muddy)")
    cuts = sorted(m.frame for m in sc.timeline_markers if m.camera)[1:]
    for o in bpy.data.objects:
        if o.type not in ("LIGHT", "CAMERA"):
            continue
        for idb in (o, o.data):
            ad = idb.animation_data
            if ad and ad.action:
                for fc in fcurves_of(ad.action):
                    for k in fc.keyframe_points:
                        if int(round(k.co.x)) in cuts and k.interpolation == "BEZIER":
                            issues.append(f"{o.name}: Bezier key on cut frame {int(k.co.x)} ({fc.data_path})")
    for m in bpy.data.materials:
        if "+" in m.name:
            issues.append(f"material {m.name}: '+' emblem names are banned")
    for im in bpy.data.images:
        if "+" in im.name:
            issues.append(f"image {im.name}: '+' emblem banned")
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
