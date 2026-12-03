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


CLOSEUP_MIN_SCALE = 1.18   # V7.3: tighter than this slices hair tops / floating head counters


def frame_shot(cam, rig, kind="medium", side_deg=None, dist_scale=None):
    """Place cam relative to rig's facing. side_deg overrides the preset's orbit angle
    (0 = straight in front, 90 = rig's left, 180 = behind). Close-ups default to dist_scale 1.18 (never less)
    and get f/2.8 depth of field on the subject."""
    if dist_scale is None:
        dist_scale = CLOSEUP_MIN_SCALE if kind == "closeup" else 1.0
    if kind == "closeup":
        dist_scale = max(dist_scale, CLOSEUP_MIN_SCALE)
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
    if kind == "closeup":
        set_dof(cam, rig, 2.8)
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


# ---------------------------------------------------------------- V7.3 living camera
# Every move keys only inside the shot (f0 + 1 .. f1 - 1), so assert_no_key_on_cuts() still holds when f0/f1 are
# the shot's cut frames. Moves stack: frame the shot first, then add_dolly / add_track / add_impact_bump.
def _span(f0, f1):
    a, b = f0 + 1, f1 - 1
    if b <= a:
        raise ValueError(f"shot {f0}-{f1} too short for a camera move")
    return a, b


def _key_loc(cam, frame, loc, interp="BEZIER"):
    cam.location = loc
    cam.keyframe_insert("location", frame=frame)
    for fc in cam.animation_data.action.fcurves:
        if fc.data_path == "location":
            for k in fc.keyframe_points:
                if int(round(k.co.x)) == frame:
                    k.interpolation = interp


def _loc_at(cam, frame):
    ad = cam.animation_data
    if not (ad and ad.action):
        return cam.location.copy()
    v = cam.location.copy()
    for fc in ad.action.fcurves:
        if fc.data_path == "location":
            v[fc.array_index] = fc.evaluate(frame)
    return v


def add_dolly(cam, f0, f1, delta_dist=0.45, mode="in"):
    """Smooth subtle push-in (mode='in') or pull-out along the camera's view axis across one shot."""
    a, b = _span(f0, f1)
    view = cam.matrix_world.to_3x3() @ Vector((0, 0, -1))
    start = _loc_at(cam, a)
    _key_loc(cam, a, start)
    _key_loc(cam, b, start + view * (delta_dist if mode == "in" else -delta_dist))
    return cam


def add_track(cam, f0, f1, delta_xy=(0.8, 0.0)):
    """Smooth lateral tracking move (world X/Y) following walking/running actors; aim is kept parallel."""
    a, b = _span(f0, f1)
    start = _loc_at(cam, a)
    _key_loc(cam, a, start)
    _key_loc(cam, b, start + Vector((delta_xy[0], delta_xy[1], 0.0)))
    return cam


def add_impact_bump(cam, frame, amplitude=0.10, duration_frames=6):
    """One brief decaying jolt (falls, door slams, twists). Use this, never continuous shake on close-ups."""
    base = _loc_at(cam, frame)
    _key_loc(cam, frame, base)
    for i in range(1, duration_frames + 1):
        decay = 1.0 - i / duration_frames
        sgn = 1.0 if i % 2 else -1.0
        _key_loc(cam, frame + i, base + Vector((0.4 * amplitude * decay * sgn, 0.0, -amplitude * decay * sgn)))
    _key_loc(cam, frame + duration_frames + 1, base)
    return cam


def frame_ots(cam, speaker, listener, f0=None, dist_scale=1.4, lens=55, edge=0.80):
    """Over-the-shoulder: camera behind and above the listener, the speaker's face in the upper third.
    The lateral offset is SOLVED so the listener's head centre sits `edge` (0.80) from screen centre, i.e. well past the frame
    edge on the side opposite the camera offset: only their
    shoulder shows, as a ~15% lower corner, whatever the staging distance. f0 (optional) keys the placement at
    f0 + 1 so it never lands on the cut."""
    from bpy_extras.object_utils import world_to_camera_view
    sc = bpy.context.scene
    hs, hl = head_world(speaker), head_world(listener)
    axis = hs - hl
    axis.z = 0
    axis.normalize()
    side = Vector((-axis.y, axis.x, 0))
    cam.data.lens = lens

    def place(s):
        cam.location = hl - axis * 4.6 * dist_scale + side * s + Vector((0, 0, 2.2))   # far back + long lens = small listener
        look_at(cam, hs - Vector((0, 0, 1.1 * speaker.scale.z)))
        bpy.context.view_layer.update()
        return abs(world_to_camera_view(sc, cam, hl).x - 0.5)

    lo, hi = 0.0, 8.0                                   # bigger offset -> listener slides further from centre
    for _ in range(24):
        mid = (lo + hi) / 2
        if place(mid) < edge:
            lo = mid
        else:
            hi = mid
    place((lo + hi) / 2)
    if f0 is not None:
        cam.keyframe_insert("location", frame=f0 + 1)
        cam.keyframe_insert("rotation_euler", frame=f0 + 1)
    return cam


def frame_prop_insert(cam, prop, f0, f1, spin_deg=0, dist=2.2, lens=60):
    """Tight insert on a hero prop (bottle flip, clock, note) with an optional slow orbit of spin_deg."""
    bpy.context.view_layer.update()
    c = sum((prop.matrix_world @ Vector(v) for v in prop.bound_box), Vector()) / 8
    cam.data.lens = lens
    a, b = _span(f0, f1)
    for fr, ang in ((a, 0.0), (b, math.radians(spin_deg))):
        cam.location = c + Vector((math.sin(ang) * dist, -math.cos(ang) * dist, 0.35))
        look_at(cam, c)
        cam.keyframe_insert("location", frame=fr)
        cam.keyframe_insert("rotation_euler", frame=fr)
        if not spin_deg:
            break
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = dist
    cam.data.dof.aperture_fstop = 2.8
    return cam


def shake_mad(cam, f0, f1):
    """Median absolute frame-to-frame JITTER (cm, 2nd difference of camera position) inside a shot.
    A smooth dolly/track scores ~0; continuous shake scores high. > 2 = banned on close-ups (V7.3 rule: <= 1.5)."""
    p = [_loc_at(cam, f) for f in range(f0, f1 + 1)]
    j = sorted(((p[i + 1] - p[i]) - (p[i] - p[i - 1])).length * 100 for i in range(1, len(p) - 1))
    return j[len(j) // 2] if j else 0.0
