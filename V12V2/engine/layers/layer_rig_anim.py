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


def _shot_kit(ctx, shot):
    return shot.spec.get("kit") or ctx.story["set"]["kit"]


def _marks_for(ctx, kit_name):
    if "kits" in ctx.set and kit_name in ctx.set["kits"]:
        return ctx.set["kits"][kit_name]["marks"]
    return ctx.set["marks"]


def plans_from_story(ctx) -> dict:
    plans = {}
    for k, (name, spec) in enumerate(ctx.story["cast"].items()):
        p = anim.ActorPlan(name, seed=k + 1)
        p.face_keys, p.presence = [], []
        last_xy, last_yaw, last_present = None, None, False
        for shot in ctx.timeline.shots:
            marks = _marks_for(ctx, _shot_kit(ctx, shot))
            a = shot.spec.get("actors", {}).get(name, {})
            present = bool(a.get("present", True)) if a else last_present
            last_present = present
            p.presence.append((shot.f0, shot.f1, present))
            if not a or not present:
                continue
            if "mark" in a or "at" in a:
                if "at" in a:
                    ox, _oy, _oz = ctx.set.get("kit_offsets", {}).get(_shot_kit(ctx, shot), (0.0, 0.0, 0.0))
                    mx, my, myaw = a["at"][0] + ox, a["at"][1] + _oy, a["at"][2]
                else:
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


def _resolve_outfit(ep_dir, fname):
    if not fname:
        return None
    local = ep_dir / "outfits" / fname
    return local if local.exists() else ASSETS / "outfits" / fname


def build(ctx):
    coll = ctx.collection("L2_rigs")
    z = ctx.set["ground_z"]
    actors = {}
    for name, c in ctx.story["cast"].items():
        actors[name] = rig.build_actor(
            name, coll, (0, 0, z), 0.0, skin=tuple(c.get("skin", (0.96, 0.8, 0.69))),
            shirt=_resolve_outfit(ctx.ep_dir, c.get("shirt")),
            pants=_resolve_outfit(ctx.ep_dir, c.get("pants")),
            shirt_color=tuple(c.get("shirt_color", (0.3, 0.4, 0.7))), pants_color=tuple(c.get("pants_color", (0.15, 0.15, 0.2))),
            hair=c.get("hair"), hair_tint=c.get("hair_tint"), out_dir=ctx.out_dir / "textures")
    plans = plans_from_story(ctx)
    crowd = []
    crowd_specs = ctx.story.get("crowd")
    if isinstance(crowd_specs, dict):
        crowd_specs = [crowd_specs]
    if crowd_specs:
        from ..crowd_v12 import plan_crowd
        for ci, cspec in enumerate(crowd_specs):
            ckit = cspec.get("kit") or ctx.story["set"]["kit"]
            kmarks = _marks_for(ctx, ckit)
            ox, oy, _oz = ctx.set.get("kit_offsets", {}).get(ckit, (0.0, 0.0, 0.0))
            used = {sh.spec.get("actors", {}).get(n, {}).get("mark")
                    for sh in ctx.timeline.shots if _shot_kit(ctx, sh) == ckit for n in ctx.story["cast"]}
            cast_marks = [kmarks[m] for m in used if m and m in kmarks]
            shifted = dict(cspec)
            a = cspec["area"]
            shifted["area"] = [a[0] + ox, a[1] + ox, a[2] + oy, a[3] + oy]
            shifted["keep_clear"] = [[c[0] + ox, c[1] + oy, c[2]] for c in cspec.get("keep_clear", [])]
            if "walk_lane_y" in cspec:
                shifted["walk_lane_y"] = [ly + oy for ly in cspec["walk_lane_y"]]
            prefix = f"x{ci}_" if len(crowd_specs) > 1 else "x"
            for k, e in enumerate(plan_crowd(shifted, cast_marks, ctx.timeline.total_frames)):
                ename = f"{prefix}{e['name'][1:]}" if len(crowd_specs) > 1 else e["name"]
                e["name"] = ename
                actors[ename] = rig.build_actor(
                    ename, coll, (0, 0, z), 0.0, skin=e["skin"], shirt=ASSETS / "outfits" / e["shirt"],
                    pants=ASSETS / "outfits" / e["pants"], hair=e["hair"], out_dir=ctx.out_dir / "textures")
                p = anim.ActorPlan(ename, seed=20 + ci * 30 + k)
                p.face_keys = [(0, e["face"])]
                p.presence = [(sh.f0, sh.f1, _shot_kit(ctx, sh) == ckit) for sh in ctx.timeline.shots] if len(crowd_specs) > 1 or "kits" in ctx.set else []
                pose = "hold_umbrella_R" if e["umbrella"] else "rest"
                p.pose(0, pose, "snap")
                p.gaze(0, ["forward", "left", "right", "down"][k % 4] if not e["walk"] else "forward")
                if e["walk"]:
                    (a0, a1, f0, f1) = e["walk"]
                    p.at(0, a0, e["yaw"]).at(f0, a0, e["yaw"]).at(f1, a1, e["yaw"])
                else:
                    p.at(0, e["xy"], e["yaw"])
                plans[ename] = p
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


def _visible_frames(plan, total):
    spans = plan.presence
    if not spans or all(v for _a, _b, v in spans):
        return None
    vis = {0}
    for f0, f1, v in spans:
        if v:
            vis.update(range(max(0, f0 - 1), f1 + 1))
        else:
            vis.add(f0)
    return vis


def bake(ctx, samples):
    z = ctx.rigs["ground_z"]
    actors = ctx.rigs["actors"]
    total = ctx.timeline.total_frames
    crowd_names = {e["name"] for e in ctx.rigs.get("crowd", [])}
    stander_names = {e["name"] for e in ctx.rigs.get("crowd", []) if not e.get("walk")}
    vis_by_actor = {n: _visible_frames(ctx.rigs["plans"][n], total) for n in actors}
    face_tracks = {}
    for f, s in samples.items():
        for name, a in actors.items():
            vf = vis_by_actor[name]
            if vf is not None and f not in vf:
                continue
            if name in stander_names and f > 0 and f < total - 1 and f % 3 != 0:
                continue
            r = s[name]["root"]
            dz = s[name].get("dz", 0.0)
            a["root"].location = (r[0], r[1], z + dz)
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
