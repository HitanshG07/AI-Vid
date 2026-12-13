"""Stage 2 scene gate (inside Blender, on scene.blend):
    blender -b scene.blend --python engine/qa_gate.py -- <compiled.json> <qa_dir>
-> <qa_dir>/stage2.json + stage2_rois.json; exit 3 on any issue.

Per shot (mid frame, the shot's camera): lead head top / eye line / horizontal position in NDC vs mobile bounds
(v_top [0.16,0.28], v_eye [0.30,0.42], u [0.08,0.84] - close/medium shots), 5-ray face line of sight (eyes, mouth,
cheeks) unobstructed by any other object, camera not inside geometry (>= 0.12 m from surfaces, not below floor /
above ceiling of its room), props/VFX not covering the face. Exports per-shot face/mouth boxes for Stage 3.
"""
import json
import os
import sys

import bpy
from bpy_extras.object_utils import world_to_camera_view
from mathutils import Vector
from mathutils.bvhtree import BVHTree

S = 0.28
FRAMED = ("close_up", "medium", "medium_ots")
FACING_MIN = 0.5            # cos 60 deg: decal normal vs direction to camera; below = rear / profile camera
MOUTH_UV = (0.26, 0.10, 0.74, 0.37)   # drawn mouth extent on the decal (atlas cell alpha bbox mapped through the layer)


def face_decal(name):
    """World frame of <name>'s face decal quad: (origin at uv 0,0, U edge, V edge, outward normal)."""
    o = bpy.data.objects[f"{name}_Face_Decal_Patch"]
    dg = bpy.context.evaluated_depsgraph_get()
    ev = o.evaluated_get(dg)
    vs = [ev.matrix_world @ v.co for v in ev.data.vertices]
    p0, u, v = vs[0], vs[1] - vs[0], vs[3] - vs[0]
    return p0, u, v, u.cross(v).normalized()


def decal_pt(fr, a, b):
    return fr[0] + fr[1] * a + fr[2] * b


def facing(name, cam_pos):
    fr = face_decal(name)
    centre = decal_pt(fr, 0.5, 0.5)
    return fr[3].dot((cam_pos - centre).normalized())


def world_bvh(exclude_prefix):
    dg = bpy.context.evaluated_depsgraph_get()
    verts, polys = [], []
    for inst in dg.object_instances:
        o = inst.object
        if inst.is_instance and inst.parent and inst.parent.original.name.startswith("SV_Rain"):
            continue                                  # weather particles are not solid geometry
        if o.type != "MESH" or o.name.startswith(exclude_prefix) or o.hide_render:
            continue
        if any(c.name in ("Col_IndoorExclude",) for c in o.original.users_collection):
            continue
        if "glass" in o.name.lower():
            continue
        me = o.evaluated_get(dg).to_mesh() if hasattr(o, "to_mesh") else None
        if me is None:
            continue
        mw = inst.matrix_world.copy()
        base = len(verts)
        verts += [mw @ v.co for v in me.vertices]
        polys += [[base + i for i in p.vertices] for p in me.polygons]
        o.evaluated_get(dg).to_mesh_clear()
    return BVHTree.FromPolygons(verts, polys) if polys else None


def ndc(sc, cam, p):
    c = world_to_camera_view(sc, cam, p)
    return c.x, 1.0 - c.y, c.z                  # u, v-from-top, depth


def head_points(arm):
    pb = arm.pose.bones["head"]
    m = arm.matrix_world @ pb.matrix
    base = m.translation
    up = (m.to_3x3() @ Vector((0, 1, 0))).normalized()          # bone Y = up the head
    fwd = (m.to_3x3() @ Vector((0, 0, -1))).normalized()        # rig faces -Y in rest: bone -Z after Y-up
    fwd = (arm.matrix_world.to_3x3() @ Vector((0, -1, 0))).normalized()
    right = up.cross(fwd).normalized()
    top = base + up * 1.2 * S
    eye = base + up * 0.75 * S + fwd * 0.62 * S
    mouth = base + up * 0.35 * S + fwd * 0.62 * S
    return {"top": top, "eye": eye, "mouth": mouth, "eyeL": eye + right * 0.2 * S, "eyeR": eye - right * 0.2 * S,
            "cheekL": mouth + right * 0.32 * S, "cheekR": mouth - right * 0.32 * S, "chin": base + fwd * 0.6 * S}


def check(compiled, qa_dir):
    sc = bpy.context.scene
    issues, rois, rows = [], {}, []
    indoor = [o for o in bpy.data.collections.get("Col_IndoorExclude").objects] if "Col_IndoorExclude" in bpy.data.collections else []
    bounds = compiled["ndc_bounds"]
    for s in compiled["shots"]:
        mid = (s["start"] + s["end"]) // 2
        sc.frame_set(mid)
        cam = bpy.data.objects[f"Cam{s['index']:02d}"]
        lead = s["speaker"] or s.get("target") or next(iter(compiled["cast"]))
        arm = bpy.data.objects[f"{lead}_Rig"]
        hp = head_points(arm)
        row = {"shot": s["index"], "type": s["type"], "lead": lead}
        u_top, v_top, _ = ndc(sc, cam, hp["top"])
        u_eye, v_eye, z_eye = ndc(sc, cam, hp["eye"])
        row.update(v_top=round(v_top, 3), v_eye=round(v_eye, 3), u_eye=round(u_eye, 3))
        if s["type"] in FRAMED:
            if not bounds["v_top"][0] <= v_top <= bounds["v_top"][1]:
                issues.append(f"shot {s['index']}: head top v={v_top:.2f} outside {bounds['v_top']}")
            if not bounds["v_eye"][0] <= v_eye <= bounds["v_eye"][1]:
                issues.append(f"shot {s['index']}: eye line v={v_eye:.2f} outside {bounds['v_eye']}")
            if not bounds["u"][0] <= u_eye <= bounds["u"][1]:
                issues.append(f"shot {s['index']}: face u={u_eye:.2f} outside {bounds['u']}")
        elif not (0 <= u_eye <= 1 and 0 <= v_eye <= 1 and z_eye > 0):
            issues.append(f"shot {s['index']}: lead not in frame (u={u_eye:.2f}, v={v_eye:.2f})")
        bvh = world_bvh(f"{lead}_")
        cpos = cam.matrix_world.translation
        if bvh:
            near = bvh.find_nearest(cpos)
            if near[0] is not None and near[3] < 0.12:
                issues.append(f"shot {s['index']}: camera {near[3]:.2f} m from a surface (inside/through geometry)")
            blocked = []
            for k in ("eyeL", "eyeR", "mouth", "cheekL", "cheekR"):
                d = hp[k] - cpos
                hit = bvh.ray_cast(cpos, d.normalized(), d.length - 0.02)
                if hit[0] is not None:
                    blocked.append(k)
            row["los_blocked"] = blocked
            if s["type"] in FRAMED and blocked:
                issues.append(f"shot {s['index']}: face blocked from camera at {blocked}")
        if s["type"] in FRAMED:                        # head-forward check at start / mid / end of the shot
            worst = 1.0
            for f in (s["start"] + 1, mid, s["end"] - 1):
                sc.frame_set(f)
                worst = min(worst, facing(lead, cam.matrix_world.translation))
            sc.frame_set(mid)
            row["facing_min"] = round(worst, 3)
            if worst < FACING_MIN:
                issues.append(f"shot {s['index']}: face turned from camera (dot {worst:.2f} < {FACING_MIN}, rear/profile)")
        for room in indoor:
            mn = room.matrix_world @ Vector([min(v[i] for v in room.bound_box) for i in range(3)])
            mx = room.matrix_world @ Vector([max(v[i] for v in room.bound_box) for i in range(3)])
            inside_xy = mn.x < cpos.x < mx.x and mn.y < cpos.y < mx.y
            if inside_xy and (cpos.z < 0.2 or cpos.z > mx.z - 0.25) and mn.z - 0.5 < cpos.z < mx.z + 0.5:
                issues.append(f"shot {s['index']}: camera z={cpos.z:.2f} at floor/ceiling of {room.name}")
        loc = arm.matrix_world.translation
        row["indoor"] = any(
            (r.matrix_world @ Vector([min(v[i] for v in r.bound_box) for i in range(3)])).x < loc.x <
            (r.matrix_world @ Vector([max(v[i] for v in r.bound_box) for i in range(3)])).x and
            (r.matrix_world @ Vector([min(v[i] for v in r.bound_box) for i in range(3)])).y < loc.y <
            (r.matrix_world @ Vector([max(v[i] for v in r.bound_box) for i in range(3)])).y for r in indoor)
        fr = face_decal(lead)                          # ROIs from the decal itself = where the face is actually drawn

        def box(a0, b0, a1, b1):
            pts = [ndc(sc, cam, decal_pt(fr, a, b))[:2] for a in (a0, a1) for b in (b0, b1)]
            return [round(min(max(x, 0.0), 1.0), 4) for x in (min(p[0] for p in pts), min(p[1] for p in pts),
                                                               max(p[0] for p in pts), max(p[1] for p in pts))]
        rois[str(s["index"])] = {"face": box(0, 0, 1, 1), "lead": lead, "indoor": row["indoor"],
                                 "mouth": box(*MOUTH_UV), "speaking": bool(s.get("audio"))}
        rows.append(row)
    os.makedirs(qa_dir, exist_ok=True)
    with open(os.path.join(qa_dir, "stage2.json"), "w") as f:
        json.dump({"issues": issues, "shots": rows}, f, indent=1)
    with open(os.path.join(qa_dir, "stage2_rois.json"), "w") as f:
        json.dump(rois, f, indent=1)
    return issues


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]
    compiled = json.load(open(a[0], encoding="utf-8"))
    iss = check(compiled, a[1])
    for i in iss:
        print("STAGE2_FAIL", i)
    print("STAGE2_PASS" if not iss else f"STAGE2_REJECT {len(iss)}")
    sys.stdout.flush()
    os._exit(3 if iss else 0)
