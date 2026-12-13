"""
Retarget free Mixamo clips onto rig_studverse_master and bake them into animations_bank.glb.

    blender --background --python studverse_v9/blender/retarget_mixamo.py

Drop .fbx files (Mixamo "FBX Binary", "Without Skin" or "With Skin", 30 fps) into studverse_v9/assets/custom_parts/mixamo/.
The file stem becomes the clip name (e.g. adult_stride.fbx replaces the starter adult_stride clip; any new name adds a clip).
The 8 starter clips are always rebuilt first, so the bank never loses a clip the story needs.

Method: per frame, each Mixamo bone's armature-space rotation delta from its rest pose is applied to the matching master
bone, after a one-off rest alignment (Mixamo rests in a T-pose, the master rig rests with arms down). Hips translation is
scaled by the hip-height ratio. Output keys are quaternion rotations (+ Hips location), the same channels the engine reads.
"""
import glob, os, re, sys
import bpy
from mathutils import Quaternion

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import build_starter_kit as kit  # noqa: E402  (main() only runs under __main__)

RAW_DIR = os.path.join(kit.ASSETS, "custom_parts", "mixamo")
LEGACY_DIR = os.path.join(kit.ASSETS, "mixamo_raw")
PREFIX = re.compile(r"^mixamorig\d*:")  # mixamorig:, mixamorig1:, ... (identical bone names otherwise)
ALIAS = {"child_run": "kid_bounce_walk"}  # drop-in file name -> Episode clip name
LOCOMOTION = {"adult_stride", "kid_bounce_walk", "crouch_sneak"}  # horizontal root motion locked: actors stay on their marks
SOURCES = {}  # clip -> (source, frames, seconds)


def child_dir(arm, name, mapping=None):
    """Rest direction of a bone towards its (mapped) child joint, in armature space; None for end bones."""
    b = arm.data.bones[name]
    kids = [c for c in b.children if mapping is None or c.name in mapping]
    if not kids:
        return None
    return (kids[0].head_local - b.head_local).normalized()


def retarget_file(path, rig, stem):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.fbx(filepath=path, automatic_bone_orientation=False)
    new = [o for o in bpy.data.objects if o not in before]
    src = next((o for o in new if o.type == "ARMATURE"), None)
    if not src or not src.animation_data or not src.animation_data.action:
        print(f"[WARN] {os.path.basename(path)}: no armature animation, skipped")
        for o in new:
            bpy.data.objects.remove(o)
        return
    act_src = src.animation_data.action
    f0, f1 = (int(x) for x in act_src.frame_range)
    sw = src.matrix_world
    sw_rot = sw.to_quaternion()
    pairs = [(b.name, PREFIX.sub("", b.name)) for b in src.data.bones if PREFIX.sub("", b.name) in kit.ANIM_BONES and PREFIX.sub("", b.name) in rig.data.bones]
    hips_src = next(m for m, n in pairs if n == "Hips")

    # One-off rest alignment: rotate master rest directions onto the Mixamo rest directions.
    align = {}
    for m, n in pairs:
        dm = child_dir(rig, n)
        ds = child_dir(src, m, {k for k, _ in pairs})
        align[n] = dm.rotation_difference(sw_rot @ ds) if dm and ds else Quaternion()  # master rest dir -> Mixamo rest dir
    src_rest = {m: (sw @ src.data.bones[m].matrix_local).to_quaternion() for m, _ in pairs}
    hip_ratio = rig.data.bones["Hips"].head_local.z / max(1e-6, (sw @ src.data.bones[hips_src].head_local).z)
    hip_rest = sw @ src.data.bones[hips_src].head_local

    act = bpy.data.actions.new(stem)
    act.use_fake_user = True
    rig.animation_data.action = act
    order = [n for n in kit.ANIM_BONES if n in dict((b, a) for a, b in pairs)]
    by_master = {n: m for m, n in pairs}
    for f in range(f0, f1 + 1):
        bpy.context.scene.frame_set(f)
        target = {}  # armature-space rotation per master bone
        for n in order:
            m = by_master[n]
            pose_q = (sw @ src.pose.bones[m].matrix).to_quaternion()
            delta = pose_q @ src_rest[m].inverted()
            target[n] = delta @ align[n] @ rig.data.bones[n].matrix_local.to_quaternion()
        for n in order:
            b = rig.data.bones[n]
            pb = rig.pose.bones[n]
            parent_t = target.get(b.parent.name) if b.parent else None
            parent_rest = b.parent.matrix_local.to_quaternion() if b.parent else None
            rest_local = (parent_rest.inverted() @ b.matrix_local.to_quaternion()) if b.parent else b.matrix_local.to_quaternion()
            arm_local = (parent_t.inverted() @ target[n]) if parent_t else target[n]
            pb.rotation_mode = "QUATERNION"
            pb.rotation_quaternion = rest_local.inverted() @ arm_local
            pb.keyframe_insert("rotation_quaternion", frame=f - f0)
        hp = sw @ src.pose.bones[hips_src].head
        d = (hp - hip_rest) * hip_ratio
        if stem in LOCOMOTION:
            d.x = d.y = 0.0  # in place: no horizontal drift (Blender X/Y == Three.js X/Z)
        d.z = max(d.z, -0.5 * rig.data.bones["Hips"].head_local.z)  # never sink through the floor
        hips = rig.pose.bones["Hips"]
        hips.location = (d.x, d.z, -d.y)  # armature (x, z-up, -y front) -> bone axes (X, Y up, Z front)
        hips.keyframe_insert("location", frame=f - f0)
    track = rig.animation_data.nla_tracks.new()
    track.name = stem
    track.strips.new(stem, 0, act)
    rig.animation_data.action = None
    for o in new:
        bpy.data.objects.remove(o)
    SOURCES[stem] = (f"mixamo:{os.path.basename(path)}", f1 - f0 + 1, round((f1 - f0) / bpy.context.scene.render.fps, 2))
    print(f"[ok] retargeted {os.path.basename(path)} -> clip '{stem}' ({f1 - f0 + 1} frames, {len(pairs)} bones)")


def extra(rig):
    files = sorted(glob.glob(os.path.join(RAW_DIR, "*.fbx")) + glob.glob(os.path.join(LEGACY_DIR, "*.fbx")))
    print(f"[kit] {len(files)} Mixamo .fbx in {RAW_DIR}")
    known = {name for name, _, _ in kit.CLIPS}
    for path in files:
        stem = os.path.splitext(os.path.basename(path))[0].lower()
        stem = ALIAS.get(stem, stem)
        if stem not in known:
            print(f"[skip] {os.path.basename(path)}: not an Episode clip name ({', '.join(sorted(known))})")
            continue
        old = bpy.data.actions.get(stem)
        if old:  # replace the starter clip of the same name
            for t in list(rig.animation_data.nla_tracks):
                if t.name == stem:
                    rig.animation_data.nla_tracks.remove(t)
            bpy.data.actions.remove(old)
        retarget_file(path, rig, stem)
    for name, dur, _ in kit.CLIPS:  # bank report
        src, frames, secs = SOURCES.get(name, ("procedural_fallback", int(dur * 30) + 1, dur))
        print(f"[bank] {name:<16} {src:<32} {frames:>4} frames {secs:>5.2f}s")


if __name__ == "__main__":
    kit.build_bank(extra_actions=extra)
