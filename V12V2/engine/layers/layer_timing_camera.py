"""L1 timing + camera: word-synced shots -> lens presets, moves, micro-drift, impact shake, rim light, and the
camera-ray occlusion solver that tests ALL set geometry + every other actor + props (not just characters).

build(ctx)   pure: per-frame camera track from the actor plans (rigs need not be baked yet)
solve(ctx)   after rigs are baked: occlusion at START/MID/END of each shot; failing shots try alternative angles
write(ctx)   keys CAM_main + rim_main in Blender (CONSTANT across cuts)
"""
from __future__ import annotations

import math

import bpy  # type: ignore
from mathutils import Vector  # type: ignore
from mathutils.bvhtree import BVHTree  # type: ignore

from .. import anim_library_v12 as anim
from .. import camera_presets as cp
from ..gltf_r6_rig_v12 import HEAD_CENTER

SKIP_TAGS = ("v12_rain", "v12_vcone", "v12_puddle")
DEFAULT_MOVE = "push_in"            # benchmark: SensBloxx 7 % static shots; static must be explicit (Stage 0: <= 1/ep)
CANDIDATES = [(0, 0, 0), (0, -1, 0), (15, 1, 0), (-15, 1, 0), (0, 1, 1.5), (30, 1, 1.0), (-30, 1, 1.0),
              (0, 1, -0.6), (45, 1, 2.0), (-45, 1, 2.0)]     # (extra yaw, side multiplier, extra height)


def _eye(ctx, name, f):
    p = ctx.rigs["plans"][name]
    (x, y), yaw, _ = anim.root_at(p, f)
    dz = anim.root_dz_at(p, f)
    return (x, y, ctx.rigs["ground_z"] + dz + HEAD_CENTER[2] + 0.1), yaw


def _world_base(ctx, sp, variant=(0, 1, 0)):
    """Character-free shot: a named kit view (ctx.set['views']) or explicit pos/aim/focal."""
    k = sp.get("kit") or ctx.story["set"]["kit"]
    kset = ctx.set.get("kits", {}).get(k, ctx.set)
    ox, oy, _oz = ctx.set.get("kit_offsets", {}).get(k, (0.0, 0.0, 0.0))
    v = dict(kset.get("views", {}).get(sp.get("view"), {}))
    if "pos" in sp:
        p = sp["pos"]
        v["pos"] = (p[0] + ox, p[1] + oy, p[2])
    if "aim" in sp:
        a = sp["aim"]
        v["aim"] = (a[0] + ox, a[1] + oy, a[2])
    if "focal" in sp:
        v["focal"] = sp["focal"]
    pos = tuple(v["pos"])
    pos = (pos[0], pos[1], pos[2] + variant[2])
    aim = tuple(v["aim"])
    return {"pos": pos, "aim": aim, "eye": aim, "focal": v.get("focal", 35), "fstop": v.get("fstop")}


def _shot_base(ctx, shot, variant=(0, 1, 0)):
    sp = shot.spec
    if sp["subject"] == "world":
        return _world_base(ctx, sp, variant)
    eye, yaw = _eye(ctx, sp["subject"], shot.f0)
    if sp.get("subject2"):
        e2, _ = _eye(ctx, sp["subject2"], shot.f0)
        eye = tuple((a + b) / 2 for a, b in zip(eye, e2))
    if "camera_yaw" in sp:
        yaw = sp["camera_yaw"]
    elif not sp.get("subject2"):
        # eyeline-aware: frame the face where the head actually points (body yaw + head turn at mid-shot)
        plans = ctx.rigs["plans"]
        hy, _hp = anim.gaze_angles(plans[sp["subject"]], (shot.f0 + shot.f1) // 2, plans, lambda f: (0, -30, 5))
        yaw += 0.8 * hy
    b = cp.place(sp["preset"], eye, yaw + variant[0], side=sp.get("side", 1) * variant[1])
    b["pos"] = (b["pos"][0], b["pos"][1], b["pos"][2] + variant[2] + sp.get("cam_dz", 0.0))
    vf = math.radians(cp.vfov_deg(b["focal"]))
    hf = 2 * math.atan(math.tan(vf / 2) * 9 / 16)
    if sp.get("subject2"):
        # two-shot: back off until both actors (+ arms + a margin) fit the 9:16 width
        e1, _ = _eye(ctx, sp["subject"], shot.f0)
        e2, _ = _eye(ctx, sp["subject2"], shot.f0)
        need = (math.dist(e1[:2], e2[:2]) + 4.0 + 1.6) / (2 * math.tan(hf / 2))
        d0 = math.dist(b["pos"], eye)
        if need > d0:
            k = need / d0
            b["pos"] = tuple(e + (p - e) * k for p, e in zip(b["pos"], eye))
    d = math.dist(b["pos"], eye)
    H = 2 * d * math.tan(vf / 2)
    body = HEAD_CENTER[2] + 0.7
    if body < 0.55 * H:
        # wide: whole body in frame, body centre a little below frame centre (sky/facades above, no empty road)
        ground = eye[2] - HEAD_CENTER[2] - 0.1
        b["aim"] = (eye[0], eye[1], ground + body / 2 + 0.08 * H)
    else:
        # eye on the upper third: aim below the eye by 12 % of the frame height (no wasted headroom)
        b["aim"] = (eye[0], eye[1], eye[2] - 0.12 * H)
    b["eye"] = eye
    return b


def _track_shot(ctx, shot, base):
    sp = shot.spec
    hits = [int(round(ctx.timeline.words[w].start * ctx.timeline.fps)) for w in sp.get("shake_words", [])]
    out = {}
    n = max(1, shot.f1 - shot.f0)
    kind = sp.get("move", DEFAULT_MOVE)
    amount = sp.get("move_amount", 0.10 if "move" not in sp else 0.12)
    for f in range(shot.f0, shot.f1 + 1):
        t = (f - shot.f0) / n
        pos = cp.move(base, kind, t, amount)
        dx, dy, dz, droll = cp.drift(f, shot.id)
        if kind == "handheld":                       # operator handheld: 3x micro-drift, no travel
            dx, dy, dz, droll = 8 * dx, 8 * dy, 8 * dz, 5 * droll
        sx, sy, sz = (0.0, 0.0, 0.0)
        for h in hits:
            a = cp.shake(f, h)
            sx, sy, sz = sx + a[0], sy + a[1], sz + a[2]
        pos = (pos[0] + dx + sx, pos[1] + dy + sy, pos[2] + dz + sz)
        aim = cp.pan_tilt_aim(base, kind, t, amount)
        if kind == "crane_up":            # pedestal: lens and aim rise together (no tilt into the road)
            lift = cp.move(base, "crane_up", t, sp.get("move_amount", 0.12))[2] - base["pos"][2]
            aim = (aim[0], aim[1], aim[2] + lift)
        if sp.get("follow") and sp["subject"] != "world":
            e, _ = _eye(ctx, sp["subject"], f)
            aim = (e[0], e[1], aim[2] + (e[2] - base["eye"][2]))
        out[f] = {"pos": pos, "aim": aim, "roll": droll, "focal": base["focal"], "fstop": base["fstop"],
                  "focus": math.dist(pos, base["eye"]), "shot": shot.id}
    return out


def build(ctx):
    track, bases = {}, {}
    for shot in ctx.timeline.shots:
        bases[shot.id] = _shot_base(ctx, shot)
        track.update(_track_shot(ctx, shot, bases[shot.id]))
    ctx.cam = {"track": track, "bases": bases, "variants": {}, "occlusion": {},
               "eye_at": lambda f: track[min(max(0, int(f)), len(track) - 1)]["pos"]}
    return ctx.cam


# ----------------------------------------------------------------------------- occlusion
def _skip(o, subject):
    if any(o.get(t) for t in SKIP_TAGS):
        return True
    m = o.active_material
    if m is not None and m.get("v12_flat") == "glass":
        return True
    root = o
    while root.parent is not None:
        root = root.parent
    return root.get("v12_actor") == subject


def scene_bvh(subject, dg, near=None, max_dist=120.0):
    verts, polys = [], []
    nv = Vector(near) if near is not None else None
    for o in bpy.context.scene.objects:
        if o.type != "MESH" or _skip(o, subject):
            continue
        if o.matrix_world.to_scale().length < 1e-4:              # scale-0 hidden props / absent actors
            continue
        if nv is not None and (o.matrix_world.translation - nv).length > max_dist:
            # Check world bounding box center for batched static meshes whose origin is at world 0
            pts = [o.matrix_world @ Vector(c) for c in o.bound_box]
            ctr = sum(pts, Vector()) / 8.0
            rad = max((p - ctr).length for p in pts) if pts else 0.0
            if (ctr - nv).length - rad > max_dist:
                continue
        ev = o.evaluated_get(dg)
        me = ev.to_mesh()
        mw = ev.matrix_world
        base = len(verts)
        verts.extend(mw @ v.co for v in me.vertices)
        polys.extend([base + i for i in p.vertices] for p in me.polygons)
        ev.to_mesh_clear()
    return BVHTree.FromPolygons(verts, polys)


def hero_boxes(actor):
    """World (centre, half) boxes of the subject's head and torso at the current frame."""
    out = []
    for key in ("Head", "Torso"):
        ob = actor["meshes"][key]
        pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
        lo = Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts)))
        hi = Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts)))
        out.append((tuple((lo + hi) / 2), tuple((hi - lo) / 2)))
    return out


def blocked_fraction(cam_pos, actor, bvh) -> float:
    rays = cp.ray_grid(cam_pos, hero_boxes(actor), n=5)
    hit = 0
    for a, b in rays:
        a, b = Vector(a), Vector(b)
        d = b - a
        dist = d.length
        loc, _n, _i, t = bvh.ray_cast(a, d.normalized(), dist - 0.05)
        if loc is not None:
            hit += 1
    return hit / len(rays)


def check_shot(ctx, shot, track=None):
    track = track or ctx.cam["track"]
    actor = ctx.rigs["actors"][shot.spec["subject"]]
    worst = 0.0
    for f in (shot.f0, (shot.f0 + shot.f1) // 2, shot.f1):
        bpy.context.scene.frame_set(f)
        dg = bpy.context.evaluated_depsgraph_get()
        bvh = scene_bvh(shot.spec["subject"], dg, near=track[f]["pos"])
        worst = max(worst, blocked_fraction(track[f]["pos"], actor, bvh))
    return worst


def solve(ctx):
    """Re-angle any shot whose hero is > OCCLUSION_LIMIT blocked. Returns failures that no candidate fixed."""
    failures = []
    for shot in ctx.timeline.shots:
        if shot.spec["subject"] == "world":            # no hero to protect; the view is authored
            ctx.cam["occlusion"][shot.id] = 0.0
            continue
        for v in CANDIDATES:
            base = _shot_base(ctx, shot, v)
            tr = _track_shot(ctx, shot, base)
            frac = check_shot(ctx, shot, tr)
            if frac <= cp.OCCLUSION_LIMIT:
                ctx.cam["track"].update(tr)
                ctx.cam["bases"][shot.id] = base
                ctx.cam["variants"][shot.id] = v
                ctx.cam["occlusion"][shot.id] = frac
                break
        else:
            ctx.cam["occlusion"][shot.id] = frac
            failures.append({"layer": "L1", "shot": shot.id, "check": "occlusion", "value": round(frac, 3)})
    return failures


# ----------------------------------------------------------------------------- Blender objects
def write(ctx):
    coll = ctx.collection("L1_camera")
    cam_data = bpy.data.cameras.new("CAM_main")
    cam_data.sensor_fit = "VERTICAL"
    cam_data.sensor_height = cp.SENSOR_MM
    cam_data.clip_start, cam_data.clip_end = 0.1, 400
    cam = bpy.data.objects.new("CAM_main", cam_data)
    coll.objects.link(cam)
    bpy.context.scene.camera = cam
    rim_d = bpy.data.lights.new("rim_main", "SPOT")
    rim_d.energy = float(ctx.story["set"].get("rim_energy", 900))
    rim_d.color = tuple(ctx.story["set"].get("rim_color", (0.72, 0.82, 1.0)))
    rim_d.spot_size = math.radians(40)
    rim_d.spot_blend = 0.8
    rim_d.use_shadow = False
    rim = bpy.data.objects.new("rim_main", rim_d)
    coll.objects.link(rim)
    rim["v12_shadow"] = False
    for f, c in sorted(ctx.cam["track"].items()):
        cam.location = c["pos"]
        cam.rotation_euler = cp.look_rotation(c["pos"], c["aim"], c["roll"])
        cam.keyframe_insert("location", frame=f)
        cam.keyframe_insert("rotation_euler", frame=f)
        cam_data.lens = c["focal"]
        cam_data.keyframe_insert("lens", frame=f)
    for shot in ctx.timeline.shots:
        base = ctx.cam["bases"][shot.id]
        eye, cpos = Vector(base["eye"]), Vector(base["pos"])
        away = eye - cpos
        away.z = 0
        away.normalize()
        rp = eye + away * 6.0 + Vector((0, 0, 3.5))
        rim.location = rp
        rim.rotation_euler = cp.look_rotation(tuple(rp), tuple(eye))
        rim.keyframe_insert("location", frame=shot.f0)
        rim.keyframe_insert("rotation_euler", frame=shot.f0)
    from ..blender_compat import set_interp
    for p in ("location", "rotation_euler"):
        set_interp(rim, p, "CONSTANT")
    for o in coll.all_objects:
        o["v12_layer"] = "L1"
    ctx.cam["object"] = cam
    return cam
