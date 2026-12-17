"""L2 rigs + acting: rigid R6 actors on set marks, per-shot poses/faces/gaze/walks, living idle, baked keys.

build(ctx)  -> actors + ActorPlans (pure; L1 and L4 read plans before anything is baked)
bake(ctx)   -> joint/root keyframes + face tracks (after L1 so 'camera' gaze knows where the lens is)
"""
from __future__ import annotations

import math

import bpy  # type: ignore
from mathutils import Matrix, Quaternion  # type: ignore

from .. import anim_library_v12 as anim
from .. import gltf_r6_rig_v12 as rig
from ..faces import cell
from ..gltf_r6_rig_v12 import ASSETS, JOINTS

WALK_SPEED = 3.6 / 30          # studs per frame


def _frame_of_word(ctx, i):
    return int(round(ctx.timeline.words[i].start * ctx.timeline.fps))


def plans_from_story(ctx) -> dict:
    marks = ctx.set["marks"]
    plans = {}
    for k, (name, spec) in enumerate(ctx.story["cast"].items()):
        p = anim.ActorPlan(name, seed=k + 1)
        p.face_keys, p.presence = [], []
        last_xy, last_yaw = None, None
        for shot in ctx.timeline.shots:
            a = shot.spec.get("actors", {}).get(name, {})
            present = a.get("present", True) if a else (last_xy is not None)
            p.presence.append((shot.f0, shot.f1, bool(present)))
            if not a:
                continue
            if "mark" in a:
                mx, my, _mz, myaw = marks[a["mark"]]
                yaw = a.get("yaw", myaw)
                if last_xy is not None and shot.f0 > 0:
                    p.at(shot.f0 - 1, last_xy, last_yaw)            # hold through the previous shot (no slide)
                p.at(shot.f0, (mx, my), yaw)
                last_xy, last_yaw = (mx, my), yaw
            p.pose(shot.f0, a.get("pose", "rest"), "snap")
            p.gaze(shot.f0, a.get("gaze", "forward"))
            p.face_keys.append((shot.f0, a.get("face", "neutral")))
            for ev in shot.spec.get("events", []):
                if ev.get("actor") != name:
                    continue
                f = max(shot.f0, min(shot.anim_end, _frame_of_word(ctx, ev["word"])))
                if "pose" in ev:
                    p.pose(f, ev["pose"], ev.get("style", "back"))
                if "face" in ev:
                    p.face_keys.append((f, ev["face"]))
                if "gaze" in ev:
                    p.gaze(f, ev["gaze"])
                if "walk_to" in ev:
                    tx, ty, _tz, tyaw = marks[ev["walk_to"]]
                    dist = math.hypot(tx - last_xy[0], ty - last_xy[1])
                    f1 = min(shot.anim_end, f + max(6, int(dist / WALK_SPEED)))
                    p.at(f, last_xy, last_yaw)
                    p.at(f1, (tx, ty), ev.get("yaw", tyaw))
                    last_xy, last_yaw = (tx, ty), ev.get("yaw", tyaw)
        plans[name] = p
    return plans


def build(ctx):
    coll = ctx.collection("L2_rigs")
    z = ctx.set["ground_z"]
    actors = {}
    for name, c in ctx.story["cast"].items():
        outfit = ASSETS / "outfits"
        actors[name] = rig.build_actor(
            name, coll, (0, 0, z), 0.0, skin=tuple(c.get("skin", (0.96, 0.8, 0.69))),
            shirt=outfit / c["shirt"] if c.get("shirt") else None,
            pants=outfit / c["pants"] if c.get("pants") else None,
            shirt_color=tuple(c.get("shirt_color", (0.3, 0.4, 0.7))), pants_color=tuple(c.get("pants_color", (0.15, 0.15, 0.2))),
            hair=c.get("hair"), hair_tint=c.get("hair_tint"), out_dir=ctx.out_dir / "textures")
    plans = plans_from_story(ctx)
    crowd = []
    if ctx.story.get("crowd"):
        # background extras: same rigid R6 builder (all gates apply), living idles, optional walkers/umbrellas
        from ..crowd_v12 import plan_crowd
        used = {sh.spec.get("actors", {}).get(n, {}).get("mark") for sh in ctx.timeline.shots for n in ctx.story["cast"]}
        cast_marks = [ctx.set["marks"][m] for m in used if m]
        for k, e in enumerate(plan_crowd(ctx.story["crowd"], cast_marks, ctx.timeline.total_frames)):
            actors[e["name"]] = rig.build_actor(
                e["name"], coll, (0, 0, z), 0.0, skin=e["skin"], shirt=ASSETS / "outfits" / e["shirt"],
                pants=ASSETS / "outfits" / e["pants"], hair=e["hair"], out_dir=ctx.out_dir / "textures")
            p = anim.ActorPlan(e["name"], seed=20 + k)
            p.face_keys, p.presence = [(0, e["face"])], []
            pose = "hold_umbrella_R" if e["umbrella"] else "rest"
            p.pose(0, pose, "snap")
            p.gaze(0, ["forward", "left", "right", "down"][k % 4] if not e["walk"] else "forward")
            if e["walk"]:
                (a0, a1, f0, f1) = e["walk"]
                p.at(0, a0, e["yaw"]).at(f0, a0, e["yaw"]).at(f1, a1, e["yaw"])
            else:
                p.at(0, e["xy"], e["yaw"])
            plans[e["name"]] = p
            crowd.append(e)
    for o in coll.all_objects:
        o["v12_layer"] = "L2"
    ctx.rigs = {"actors": actors, "plans": plans, "ground_z": z, "crowd": crowd}
    return ctx.rigs


def _q(kind, deg):
    m = rig.joint_matrix(kind, deg)
    return Matrix(m).to_quaternion()


def sample_all(ctx, f):
    plans = ctx.rigs["plans"]
    cam_at = ctx.cam.get("eye_at", lambda _f: (0, -20, 5))
    holding = ctx.vfx.get("holding", {})
    return {n: anim.sample(p, f, plans, cam_at, holding.get(n, ())) for n, p in plans.items()}


def sample_timeline(ctx) -> dict:
    return {f: sample_all(ctx, f) for f in range(ctx.timeline.total_frames)}


def bake(ctx, samples):
    z = ctx.rigs["ground_z"]
    actors = ctx.rigs["actors"]
    face_tracks = {}
    for f, s in samples.items():
        for name, a in actors.items():
            r = s[name]["root"]
            a["root"].location = (r[0], r[1], z)
            a["root"].rotation_euler = (0, 0, math.radians(r[2]))
            a["root"].keyframe_insert("location", frame=f)
            a["root"].keyframe_insert("rotation_euler", index=2, frame=f)
            for j, deg in s[name]["joints"].items():
                ob = a["joints"][j]
                ob.rotation_quaternion = _q(JOINTS[j][2], deg)
                ob.keyframe_insert("rotation_quaternion", frame=f)
    for name, a in actors.items():
        p = ctx.rigs["plans"][name]
        keys = []
        for f, face in sorted(p.face_keys):
            col, row = cell(face)
            keys.append([f, col, row, face])
        face_tracks[name] = {"mesh": a["decal"].name, "material": f"FaceDecalMat_{name}", "keys": keys}
        # presence: scale 0 only at cuts (never mid-shot)
        spans = p.presence
        if not all(v for _a, _b, v in spans):
            root = a["root"]
            for f0, _f1, vis in spans:
                root.scale = (1, 1, 1) if vis else (0, 0, 0)
                root.keyframe_insert("scale", frame=f0)
            from ..blender_compat import set_interp
            set_interp(root, "scale", "CONSTANT")
    ctx.rigs["face_tracks"] = face_tracks
    ctx.rigs["footfalls"] = {n: anim.footfalls(p, ctx.timeline.total_frames) for n, p in ctx.rigs["plans"].items()}
    return face_tracks


def face_at(track, f):
    cur = track["keys"][0]
    for k in track["keys"]:
        if k[0] <= f:
            cur = k
    return cur[1], cur[2]
