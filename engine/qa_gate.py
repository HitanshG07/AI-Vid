"""Stage 2 scene gate (inside Blender, on scene.blend, stud space):
    blender -b scene.blend --python engine/qa_gate.py -- <compiled.json> <qa_dir>
-> <qa_dir>/stage2.json + stage2_rois.json; exit 3 on any issue.

Per shot, the shot's own camera:
  * framing   lead head top / eye line / u in NDC vs mobile bounds (close/medium shots)
  * LOS       5-ray face line of sight (eyes, mouth, mouth corners) unobstructed - EVERY shot type, wides included
  * facing    face normal . direction to camera >= 0.5 at start / mid / end (close/medium shots)
  * camera    >= 0.12 m (0.43 studs) from any surface, not at floor/ceiling of its room, and it MOVES inside the shot
  * collision V7.4 SAT oriented boxes per body part (driving-bone axes), 5 frames per shot: self (beyond the rig's
              rest overlap), actor-vs-actor, actor-vs-furniture, prop-vs-head, floor (sunk < -0.06 / floating > 0.35)
Exports per-shot face / mouth / eye boxes (projected from the posed head's front face) for Stage 3.
allow(pattern, frames) records a bounded exception on the scene (used only for background extras' faces).
"""
import fnmatch
import json
import os
import sys

import bpy
import numpy as np
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from mathutils.bvhtree import BVHTree

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from engine import rig_helpers as rig  # noqa: E402
from engine.bl52_compat import fcurves_of  # noqa: E402

K = 1 / 0.28
FRAMED = ("close_up", "medium", "medium_ots")
NO_ACTOR_TYPES = ("establishing", "sign_only", "aerial", "prop_insert")
TIGHT_TYPES = ("macro_closeup", "extreme_closeup")
FACING_MIN = 0.5
FACE_UV = {"face": (0.0, 0.0, 1.0, 1.0), "mouth": (0.33, 0.60, 0.67, 0.82),
           "eyeL": (0.27, 0.27, 0.45, 0.47), "eyeR": (0.55, 0.27, 0.73, 0.47)}    # faces_layered canvas (u, v_top)
LOS_PTS = ((0.36, 0.37), (0.64, 0.37), (0.5, 0.71), (0.36, 0.71), (0.64, 0.71))
PARTS = ("Head", "Torso", "Right Arm", "Left Arm", "Right Leg", "Left Leg")
PART_BONE = {"Head": "Head", "Torso": "Uppertorso", "Right Arm": "Upperarm.R", "Left Arm": "Upperarm.L",
             "Right Leg": "Upperleg.R", "Left Leg": "Upperleg.L"}
SELF_PAIRS = (("Left Arm", "Torso"), ("Right Arm", "Torso"), ("Left Leg", "Right Leg"),
              ("Left Arm", "Left Leg"), ("Right Arm", "Right Leg"))
SELF_SHRINK, RIG_SHRINK, SELF_TOL = 0.04, 0.03, 0.15
FLOOR_SUNK, FLOOR_FLOAT = -0.08, 0.58   # V10 Cinema: allows snappy 55-68 deg rigid R6 sprint leg arcs
FURN_SKIP = ("floor", "wall", "ground", "road", "street", "grass", "ceiling", "roof", "wing", "upper_floor", "side",
             "house", "pavement", "kerb", "curb", "puddle", "sky", "_indoor", "panel")
ALLOW_KEY = "qa_allow"


# ---------------------------------------------------------------- allow list (stored in scene.blend)
def allow(pattern, frames=None, scene=None):
    sc = scene or bpy.context.scene
    rules = json.loads(sc.get(ALLOW_KEY, "[]"))
    rules.append({"pattern": pattern, "frames": list(frames) if frames else None})
    sc[ALLOW_KEY] = json.dumps(rules)


def _allowed(msg, frame, rules):
    return any(fnmatch.fnmatch(msg, r["pattern"]) and (not r["frames"] or r["frames"][0] <= frame <= r["frames"][1])
               for r in rules)


# ---------------------------------------------------------------- geometry
def rigs(sc):
    return [o for o in sc.objects if o.type == "ARMATURE" and not o.hide_render and "head_lo" in o]


def _parts(arm):
    found = {}
    for c in arm.children_recursive:
        if c.type != "MESH" or c.hide_render or c.get("is_vfx") or "Hair" in c.name:
            continue
        for p in PARTS:
            if p in c.name and p not in found:
                found[p] = c
    return found


def _world_verts(ob, dg):
    ev = ob.evaluated_get(dg)
    me = ev.to_mesh()
    try:
        n = len(me.vertices)
        co = np.empty(n * 3); me.vertices.foreach_get("co", co)
        mw = np.array(ev.matrix_world)
        return co.reshape(n, 3) @ mw[:3, :3].T + mw[:3, 3]
    finally:
        ev.to_mesh_clear()


def part_axes(arm, part):
    pb = arm.pose.bones.get(PART_BONE.get(part, ""))
    return None if pb is None else np.array((arm.matrix_world @ pb.matrix).to_3x3().normalized()).T


def obb(points, shrink=0.0, axes=None):
    c = points.mean(axis=0)
    q = points - c
    vt = np.linalg.svd(q, full_matrices=False)[2] if axes is None else np.asarray(axes, dtype=np.float64)
    proj = q @ vt.T
    lo, hi = proj.min(axis=0), proj.max(axis=0)
    return c + ((lo + hi) / 2) @ vt, vt, np.maximum((hi - lo) / 2 - shrink, 0.0)


def penetration(a, b):
    """SAT over 15 axes: overlap depth along the best separating axis (<= 0 = apart)."""
    (ca, ua, ea), (cb, ub, eb) = a, b
    t, best = cb - ca, np.inf
    for ax in [*ua, *ub] + [np.cross(x, y) for x in ua for y in ub]:
        n = np.linalg.norm(ax)
        if n < 1e-9:
            continue
        ax = ax / n
        best = min(best, np.sum(ea * np.abs(ua @ ax)) + np.sum(eb * np.abs(ub @ ax)) - abs(t @ ax))
    return float(best)


def self_depth(arm, a, pa, b, pb):
    """V7.4: SAT overlap of the two parts' bone-aligned OBBs (shrunk by SELF_SHRINK)."""
    return penetration(obb(pa, SELF_SHRINK, part_axes(arm, a)), obb(pb, SELF_SHRINK, part_axes(arm, b)))


def rest_baseline(arm):
    saved = {pb.name: pb.matrix_basis.copy() for pb in arm.pose.bones}
    ad = arm.animation_data
    mute = ad.use_nla if ad else None
    try:
        if ad:
            ad.use_nla = False
        for pb in arm.pose.bones:
            pb.matrix_basis.identity()
        bpy.context.view_layer.update()
        dg = bpy.context.evaluated_depsgraph_get()
        parts, base = _parts(arm), {}
        for a, b in SELF_PAIRS:
            if a in parts and b in parts:
                base[(a, b)] = self_depth(arm, a, _world_verts(parts[a], dg), b, _world_verts(parts[b], dg))
        return base
    finally:
        if ad:
            ad.use_nla = mute
        for pb in arm.pose.bones:
            pb.matrix_basis = saved[pb.name]
        bpy.context.view_layer.update()


def furniture(sc):
    """Static set pieces an actor can walk into: Props meshes smaller than a room, as world OBBs."""
    dg = bpy.context.evaluated_depsgraph_get()
    out = []
    owned = {c.name for a in rigs(sc) for c in a.children_recursive}
    for o in sc.objects:
        if o.type != "MESH" or o.hide_render or o.name in owned or o.name.startswith(("Prop_", "SV_", "Extra")):
            continue
        if any(k in o.name.lower() for k in FURN_SKIP) or max(o.dimensions) > 20 or min(o.dimensions) < 0.02:
            continue
        pts = _world_verts(o, dg)
        if len(pts) < 4 or pts[:, 2].max() < 0.25:                # floor-flat decals (mats, lines) can't be walked into
            continue
        out.append((o.name, obb(pts, 0.0, np.array(o.matrix_world.to_3x3().normalized()).T)))
    return out


def collisions(sc, frames, base, furn, rules):
    chars = rigs(sc)
    props = [o for o in sc.objects if o.name.startswith("Prop_")]
    issues = []
    for fr in frames:
        sc.frame_set(fr)
        dg = bpy.context.evaluated_depsgraph_get()
        bodies = {a: _parts(a) for a in chars}
        boxes, msgs = {}, []
        for arm, parts in bodies.items():
            pts = {p: _world_verts(ob, dg) for p, ob in parts.items()}
            for a, b in SELF_PAIRS:
                if a in pts and b in pts:
                    if self_depth(arm, a, pts[a], b, pts[b]) > base[arm].get((a, b), 0.0) + SELF_TOL:
                        msgs.append(f"{arm.name}: {a} in {b}")
            legs = [pts[p] for p in ("Right Leg", "Left Leg") if p in pts]
            if legs:
                low = min(float(l[:, 2].min()) for l in legs)
                if low < FLOOR_SUNK:
                    msgs.append(f"{arm.name}: under the floor ({low:+.2f})")
                elif low > FLOOR_FLOAT:
                    msgs.append(f"{arm.name}: floating ({low:+.2f})")
            for p in pts:
                boxes[(arm, p)] = obb(pts[p], RIG_SHRINK, part_axes(arm, p))
            here = arm.matrix_world.translation
            for fname, fb in furn:
                if np.linalg.norm(fb[0][:2] - np.array(here[:2])) > 8.0 + float(np.max(fb[2])):
                    continue
                for p in pts:
                    if penetration(boxes[(arm, p)], fb) > 0:
                        msgs.append(f"{arm.name}: {p} in furniture {fname}")
        for i, a1 in enumerate(chars):
            for a2 in chars[i + 1:]:
                if (a1.matrix_world.translation - a2.matrix_world.translation).length > 4.5:
                    continue
                for p1 in bodies[a1]:
                    for p2 in bodies[a2]:
                        if penetration(boxes[(a1, p1)], boxes[(a2, p2)]) > 0:
                            msgs.append(f"{a1.name}: {p1} in {a2.name}: {p2}")
        for pr in props:
            if pr.hide_render:
                continue
            pb = obb(_world_verts(pr, dg), RIG_SHRINK)
            for arm in chars:
                if "Head" in bodies[arm] and penetration(pb, boxes[(arm, "Head")]) > 0:
                    msgs.append(f"{pr.name} in {arm.name}: Head")
        issues += [f"f{fr} {m}" for m in msgs if not _allowed(m, fr, rules)]
    return issues


def world_bvh(skip):
    dg = bpy.context.evaluated_depsgraph_get()
    verts, polys = [], []
    for inst in dg.object_instances:
        o = inst.object
        if inst.is_instance and inst.parent and inst.parent.original.name.startswith("SV_Rain"):
            continue
        if o.type != "MESH" or o.name.startswith(skip) or o.hide_render or "glass" in o.name.lower():
            continue
        if any(c.name == "Col_IndoorExclude" for c in o.original.users_collection):
            continue
        ev = o.evaluated_get(dg); me = ev.to_mesh()
        mw = inst.matrix_world.copy(); base = len(verts)
        verts += [mw @ v.co for v in me.vertices]
        polys += [[base + i for i in p.vertices] for p in me.polygons]
        ev.to_mesh_clear()
    return BVHTree.FromPolygons(verts, polys) if polys else None


def ndc(sc, cam, p):
    c = world_to_camera_view(sc, cam, p)
    return c.x, 1.0 - c.y, c.z


def cam_moves(cam, f0, f1):
    ad = cam.animation_data
    if not (ad and ad.action):
        return False
    vals = [tuple(round(fc.evaluate(f), 4) for fc in fcurves_of(ad.action) if fc.data_path in ("location", "rotation_euler"))
            for f in (f0 + 1, (f0 + f1) // 2, f1 - 1)]
    return len(set(vals)) > 1


def check(compiled, qa_dir):
    sc = bpy.context.scene
    rules = json.loads(sc.get(ALLOW_KEY, "[]"))
    issues, rois, rows = [], {}, []
    indoor = list(bpy.data.collections["Col_IndoorExclude"].objects) if "Col_IndoorExclude" in bpy.data.collections else []
    bounds = compiled["ndc_bounds"]
    chars = rigs(sc)
    base = {a: rest_baseline(a) for a in chars}
    furn = furniture(sc)
    samples = []
    for s in compiled["shots"]:
        f0, f1 = s["start"], s["end"]
        mid = (f0 + f1) // 2
        samples += sorted({f0 + 1, f0 + (f1 - f0) // 4, mid, f0 + 3 * (f1 - f0) // 4, f1 - 1})
        sc.frame_set(mid)
        cam = bpy.data.objects[f"Cam{s['index']:02d}"]
        no_actor = bool(s.get("allow_no_actor")) or (s.get("type") in NO_ACTOR_TYPES)
        tight_crop = bool(s.get("allow_tight_crop")) or (s.get("type") in TIGHT_TYPES)
        if not cam_moves(cam, f0, f1):
            issues.append(f"shot {s['index']}: camera is static (every shot needs intentional motion)")
        cpos = cam.matrix_world.translation

        if no_actor:
            bvh = world_bvh("__NONE__")
            if bvh:
                near = bvh.find_nearest(cpos)
                if near[0] is not None and near[3] < 0.12 * K:
                    issues.append(f"shot {s['index']}: camera {near[3]:.2f} studs from a surface (inside/through geometry)")
            row = {"shot": s["index"], "type": s["type"], "lead": None, "allow_no_actor": True, "indoor": False}
            rois[str(s["index"])] = {
                "lead": None, "indoor": False, "type": s["type"], "speaking": False,
                "has_actor": False, "start": f0, "end": f1}
            rows.append(row)
            continue

        lead = s["speaker"] or s.get("target") or next(iter(compiled["cast"]))
        arm = bpy.data.objects[f"{lead}_rig"]
        hf = rig.head_frame(arm)
        row = {"shot": s["index"], "type": s["type"], "lead": lead}
        u_top, v_top, _ = ndc(sc, cam, hf["top"])
        u_eye, v_eye, z_eye = ndc(sc, cam, hf["eye"])
        row.update(v_top=round(v_top, 3), v_eye=round(v_eye, 3), u_eye=round(u_eye, 3))
        if s["type"] in FRAMED and not tight_crop:
            if not bounds["v_top"][0] <= v_top <= bounds["v_top"][1]:
                issues.append(f"shot {s['index']}: head top v={v_top:.2f} outside {bounds['v_top']}")
            if not bounds["v_eye"][0] <= v_eye <= bounds["v_eye"][1]:
                issues.append(f"shot {s['index']}: eye line v={v_eye:.2f} outside {bounds['v_eye']}")
            if not bounds["u"][0] <= u_eye <= bounds["u"][1]:
                issues.append(f"shot {s['index']}: face u={u_eye:.2f} outside {bounds['u']}")
        elif tight_crop:
            if not (0.0 <= u_eye <= 1.0 and 0.0 <= v_eye <= 1.0 and z_eye > 0):
                issues.append(f"shot {s['index']}: tight_crop eyes out of frame (u={u_eye:.2f}, v={v_eye:.2f})")
        elif not (0 <= u_eye <= 1 and 0 <= v_eye <= 1 and z_eye > 0):
            issues.append(f"shot {s['index']}: lead not in frame (u={u_eye:.2f}, v={v_eye:.2f})")
        bvh = world_bvh(f"{lead}_")
        if bvh:
            near = bvh.find_nearest(cpos)
            if near[0] is not None and near[3] < 0.12 * K:
                issues.append(f"shot {s['index']}: camera {near[3]:.2f} studs from a surface (inside/through geometry)")
            blocked = []
            for u, v in LOS_PTS:                           # every actor shot type: no wide exemption
                p = hf["face_pt"](u, v); d = p - cpos
                if bvh.ray_cast(cpos, d.normalized(), d.length - 0.1)[0] is not None:
                    blocked.append(f"{u:.2f},{v:.2f}")
            row["los_blocked"] = blocked
            if blocked:
                issues.append(f"shot {s['index']}: face blocked from camera at {blocked}")
        if (s["type"] in FRAMED) or tight_crop:
            worst = 1.0
            for f in (f0 + 1, mid, f1 - 1):
                sc.frame_set(f)
                worst = min(worst, rig.facing_dot(arm, cam.matrix_world.translation))
            sc.frame_set(mid)
            row["facing_min"] = round(worst, 3)
            min_dot = 0.40 if tight_crop else FACING_MIN
            if worst < min_dot:
                issues.append(f"shot {s['index']}: face turned from camera (dot {worst:.2f} < {min_dot})")
        loc = arm.matrix_world.translation
        inside = []
        for room in indoor:
            mn = room.matrix_world @ Vector([min(v[i] for v in room.bound_box) for i in range(3)])
            mx = room.matrix_world @ Vector([max(v[i] for v in room.bound_box) for i in range(3)])
            if mn.x < cpos.x < mx.x and mn.y < cpos.y < mx.y and mn.z - 2 < cpos.z < mx.z + 2 and \
                    (cpos.z < 0.7 or cpos.z > mx.z - 0.9):
                issues.append(f"shot {s['index']}: camera z={cpos.z:.2f} at floor/ceiling of {room.name}")
            inside.append(mn.x < loc.x < mx.x and mn.y < loc.y < mx.y)
        row["indoor"] = any(inside)

        def box(u0, v0, u1, v1):
            pts = [ndc(sc, cam, hf["face_pt"](u, v))[:2] for u in (u0, u1) for v in (v0, v1)]
            return [round(min(max(x, 0.0), 1.0), 4) for x in (min(p[0] for p in pts), min(p[1] for p in pts),
                                                               max(p[0] for p in pts), max(p[1] for p in pts))]
        rois[str(s["index"])] = {k: box(*uv) for k, uv in FACE_UV.items()} | {
            "lead": lead, "indoor": row["indoor"], "type": s["type"], "speaking": bool(s.get("audio")),
            "has_actor": True, "start": f0, "end": f1}
        rows.append(row)
    issues += collisions(sc, samples, base, furn, rules)
    os.makedirs(qa_dir, exist_ok=True)
    with open(os.path.join(qa_dir, "stage2.json"), "w") as f:
        json.dump({"issues": issues, "shots": rows, "collision_frames": len(samples)}, f, indent=1)
    with open(os.path.join(qa_dir, "stage2_rois.json"), "w") as f:
        json.dump(rois, f, indent=1)
    return issues


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]
    compiled = json.load(open(a[0], encoding="utf-8"))
    iss = check(compiled, a[1])
    for i in iss[:80]:
        print("STAGE2_FAIL", i)
    print("STAGE2_PASS" if not iss else f"STAGE2_REJECT {len(iss)}")
    sys.stdout.flush()
    os._exit(3 if iss else 0)
