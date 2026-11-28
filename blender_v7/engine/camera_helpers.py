"""Vertical cameras, framing presets and hard cuts.
Cuts = timeline markers bound to cameras (Blender switches the active camera exactly on the marker
frame), so cameras never interpolate across a cut. A camera may move inside its own shot, but
assert_no_key_on_cuts() rejects any camera key placed on a cut frame.
"""
import math

import bpy
from mathutils import Vector

from . import RES
from .rig_helpers import forward, head_world

# kind: (distance in studs, height offset from head, lens mm, side angle deg from facing)
FRAMING = {
    "wide": (16.0, -1.5, 28, 0),
    "medium": (8.0, -0.6, 35, 15),
    "closeup": (7.0, -0.5, 50, 10),     # head + shoulders in 9:16
    "ots": (5.5, 0.4, 40, 160),         # over the subject's shoulder, looking where they look
    "reverse_ots": (5.5, 0.4, 40, -20),  # from in front, slightly past the partner
    "high_angle": (9.0, 6.0, 32, 20),
    "low_hero": (6.0, -3.6, 24, 15),
}


def make_camera(name, lens=35):
    cam = bpy.data.objects.new(name, bpy.data.cameras.new(name))
    bpy.context.scene.collection.objects.link(cam)
    cam.data.lens = lens
    cam.data.sensor_fit = "VERTICAL"
    cam.data.clip_end = 500
    return cam


def look_at(cam, target):
    cam.rotation_euler = (Vector(target) - cam.location).to_track_quat("-Z", "Y").to_euler()


def frame_shot(cam, rig, kind="medium", side_deg=None, dist_scale=1.0):
    """Place cam relative to rig's facing. side_deg overrides the preset's orbit angle
    (0 = straight in front, 90 = rig's left, 180 = behind)."""
    dist, dz, lens, side = FRAMING[kind]
    side = side if side_deg is None else side_deg
    fwd = forward(rig)
    a = math.radians(side)
    d = Vector((fwd.x * math.cos(a) - fwd.y * math.sin(a), fwd.x * math.sin(a) + fwd.y * math.cos(a), 0))
    head = head_world(rig)
    hair = next((c for c in rig.children if c.name.endswith("_Hair") and c.type == "MESH"), None)
    if hair:  # aim between head centre and hair top so tall hair keeps its headroom in tight shots
        top = max((hair.matrix_world @ Vector(c)).z for c in hair.bound_box)
        head = Vector((head.x, head.y, head.z + max(0.0, top - head.z - 0.35 * rig.scale.z)))
    cam.location = head + d * dist * dist_scale + Vector((0, 0, dz))
    cam.data.lens = lens
    aim = head - Vector((0, 0, 1.2)) if kind == "wide" else head
    if kind == "closeup":  # aim below the head so the face rides high, leaving the bottom third for captions
        aim = head - Vector((0, 0, 0.9 * rig.scale.z))
    look_at(cam, aim)
    return cam


def frame_group(cam, rigs, lens=28, margin=1.3, height=2.6, side_deg=0.0):
    """Fit several rigs side by side in the narrow 9:16 frame (two-shots, wides).
    Camera sits on the group's average facing side, distance solved from horizontal FOV."""
    heads = [head_world(r) for r in rigs]
    centre = sum(heads, Vector()) / len(heads)
    fwd = sum((forward(r) for r in rigs), Vector()).normalized()
    a = math.radians(side_deg)
    d = Vector((fwd.x * math.cos(a) - fwd.y * math.sin(a), fwd.x * math.sin(a) + fwd.y * math.cos(a), 0))
    across = Vector((-d.y, d.x, 0))
    half_w = max(abs((h - centre).dot(across)) for h in heads) + 2.2   # + arm span / 2
    cam.data.lens = lens
    half_fov_v = math.atan(cam.data.sensor_height / 2 / lens)
    half_fov_h = math.atan(math.tan(half_fov_v) * RES[0] / RES[1])
    dist = half_w * margin / math.tan(half_fov_h)
    aim = Vector((centre.x, centre.y, height))
    cam.location = aim + d * dist + Vector((0, 0, 0.6))
    look_at(cam, aim)
    return cam


def frame_prop(cam, prop_obj, offset=(0.0, -2.6, 0.3), lens=45):
    """Tight cutaway/insert shot aimed directly at an animated prop's world bounding-box centre."""
    bpy.context.view_layer.update()
    center = sum((prop_obj.matrix_world @ Vector(c) for c in prop_obj.bound_box), Vector()) / 8
    cam.data.lens = lens
    cam.location = center + Vector(offset)
    look_at(cam, center)
    return cam


def add_shake(cam, start_frame, end_frame, amplitude=0.09, freq_frames=2):
    """Damped handheld/impact camera jitter keyed strictly from start_frame + 1 onward (never on cut frames)."""
    if end_frame <= start_frame + 2:
        return
    base = cam.location.copy()
    cam.keyframe_insert("location", frame=start_frame + 1)
    span = max(1, end_frame - (start_frame + 1))
    step = 0
    for fr in range(start_frame + 2, end_frame, max(1, freq_frames)):
        decay = max(0.15, 1.0 - (fr - start_frame) / span)
        sx = amplitude * decay * (1.0 if step % 2 == 0 else -1.0)
        sz = amplitude * 0.7 * decay * (1.0 if (step // 2) % 2 == 0 else -1.0)
        cam.location = base + Vector((sx, 0.0, sz))
        cam.keyframe_insert("location", frame=fr)
        step += 1
    cam.location = base
    cam.keyframe_insert("location", frame=end_frame)


def facing_side_ok(cam, rig, kind="medium"):
    """True when the camera sees the rig's face side (ots shots are exempt)."""
    if kind == "ots":
        return True
    to_cam = (cam.location - head_world(rig))
    to_cam.z = 0
    return to_cam.normalized().dot(forward(rig)) > 0.05


def set_dof(cam, rig, fstop=2.8):
    """Subtle depth of field focused on the rig's head."""
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = (cam.location - head_world(rig)).length
    cam.data.dof.aperture_fstop = fstop


def cut_to(cam, frame):
    """Hard cut: cam becomes active exactly at frame."""
    m = bpy.context.scene.timeline_markers.new(f"cut_{frame}_{cam.name}", frame=frame)
    m.camera = cam
    if frame <= bpy.context.scene.frame_start:
        bpy.context.scene.camera = cam
    return m


def cut_frames():
    return sorted(m.frame for m in bpy.context.scene.timeline_markers if m.camera)


def assert_no_key_on_cuts():
    """Raise if any camera (object or data) has a keyframe on a cut frame."""
    cuts = set(cut_frames()[1:])  # first marker is the opening shot, not a cut
    bad = []
    for ob in bpy.context.scene.objects:
        if ob.type != "CAMERA":
            continue
        for idb in (ob, ob.data):
            ad = idb.animation_data
            if ad and ad.action:
                for fc in ad.action.fcurves:
                    bad += [(ob.name, fc.data_path, int(k.co.x)) for k in fc.keyframe_points if int(round(k.co.x)) in cuts]
    if bad:
        raise AssertionError(f"camera keyframes on cut frames: {bad}")
    return True


def shot_plan():
    """[(start, end, camera)] from the markers; end = next cut - 1 or scene end."""
    sc = bpy.context.scene
    ms = sorted((m for m in sc.timeline_markers if m.camera), key=lambda m: m.frame)
    return [(m.frame, (ms[i + 1].frame - 1) if i + 1 < len(ms) else sc.frame_end, m.camera.name)
            for i, m in enumerate(ms)]


def vertical_render(scene=None):
    sc = scene or bpy.context.scene
    sc.render.resolution_x, sc.render.resolution_y = RES
