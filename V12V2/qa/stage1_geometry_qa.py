"""Stage 1 geometry QA (inside Blender, on <ep>/build/scene.blend + a fresh re-import of scene.glb):

  blender -b <ep>/build/scene.blend --python V12V2/qa/stage1_geometry_qa.py -- <ep>

 1/11 camera-ray occlusion of the subject vs ALL meshes (set, furniture, other actors, props) at START/MID/END
 2    presence + teleport: named actors visible during their shot, root speed <= 0.6 studs/frame inside a shot
 3    resting arms not flared (A-pose) + arm AABB clearance >= 0.1 stud (3 cm) to other actors
 5    rain falls (layer z decreasing), rain casts no shadow; every L3 set mesh textured or tagged emissive/glass/trim
 6/10 post-export grip: GLB re-import, prop root vs hand socket <= 0.035 stud on sampled frames (authored + exported)
 7    V12 decals: one FaceDecal_<actor> per actor, distinct materials, browser texture uuids distinct
 9    exactly one head per actor, no stray meshes outside the layer collections
      GLB <= 25 MB, hair >= 300 verts
Writes <ep>/qa/stage1.json. Exit code 1 on failure (when run with --exit).
"""
from __future__ import annotations

import json
import math
import sys
from pathlib import Path

import bpy  # type: ignore
from mathutils import Vector  # type: ignore

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))
from engine import camera_presets as cp  # noqa: E402
from engine.layers.layer_timing_camera import blocked_fraction, scene_bvh  # noqa: E402

MAX_STEP = 0.6           # studs per frame inside a shot
ARM_GAP = 0.1            # studs (~3 cm)
GRIP_TOL = 0.035         # studs (~1 cm)
FLARE_MAX = 14.0         # deg: resting arm abduction above this = A-pose
GLB_LIMIT = 25 * 1024 * 1024


def world_box(ob):
    pts = [ob.matrix_world @ Vector(c) for c in ob.bound_box]
    return (Vector((min(p.x for p in pts), min(p.y for p in pts), min(p.z for p in pts))),
            Vector((max(p.x for p in pts), max(p.y for p in pts), max(p.z for p in pts))))


def box_gap(a, b):
    d = [max(a[0][i] - b[1][i], b[0][i] - a[1][i], 0.0) for i in range(3)]
    return math.sqrt(sum(x * x for x in d))


def _bvh_and_verts(obs, dg):
    from mathutils.bvhtree import BVHTree  # type: ignore
    verts, polys, pts = [], [], []
    for ob in obs:
        ev = ob.evaluated_get(dg)
        me = ev.to_mesh()
        base = len(verts)
        w = [ev.matrix_world @ v.co for v in me.vertices]
        verts.extend(w)
        pts.extend(w)
        polys.extend([base + i for i in p.vertices] for p in me.polygons)
        ev.to_mesh_clear()
    return BVHTree.FromPolygons(verts, polys), pts


def arm_gap(a, b, dg, ignore_touch=None):
    """Exact clearance (studs) between actor a's arms and every body part of actor b (0 when intersecting)."""
    side_a, side_b = ignore_touch if ignore_touch else (None, None)
    a_parts = [("RightArm", "R"), ("LeftArm", "L")]
    b_parts = ["Torso", "Head", "RightArm", "LeftArm", "RightLeg", "LeftLeg"]
    # Check non-touching arms against full body; if ignore_touch, exclude only the touching fist-to-fist arm pair
    if side_a and side_b:
        a_other = [p for p, sd in a_parts if sd != side_a]
        b_other = [p for p in b_parts if p != ("RightArm" if side_b == "R" else "LeftArm")]
        gaps = []
        if a_other:
            arms, arm_pts = _bvh_and_verts([bpy.data.objects[f"{a}_{p}"] for p in a_other], dg)
            body, _ = _bvh_and_verts([bpy.data.objects[f"{b}_{p}"] for p in b_parts], dg)
            gaps.append(0.0 if arms.overlap(body) else min((body.find_nearest(p)[3] for p in arm_pts), default=9.0))
        a_touch = "RightArm" if side_a == "R" else "LeftArm"
        arms_t, arm_pts_t = _bvh_and_verts([bpy.data.objects[f"{a}_{a_touch}"]], dg)
        body_nb, _ = _bvh_and_verts([bpy.data.objects[f"{b}_{p}"] for p in b_other], dg)
        gaps.append(0.0 if arms_t.overlap(body_nb) else min((body_nb.find_nearest(p)[3] for p in arm_pts_t), default=9.0))
        return min(gaps)
    arms, arm_pts = _bvh_and_verts([bpy.data.objects[f"{a}_{p}"] for p, _ in a_parts], dg)
    body, _ = _bvh_and_verts([bpy.data.objects[f"{b}_{p}"] for p in b_parts], dg)
    if arms.overlap(body):
        return 0.0
    return min((body.find_nearest(p)[3] for p in arm_pts), default=9.0)


def main(ep: Path):
    F = []
    fail = lambda layer, check, detail: F.append({"layer": layer, "check": check, "detail": detail})  # noqa: E731
    M = json.loads((ep / "build" / "manifest.json").read_text())
    story = json.loads((ep / "story.json").read_text())
    sc = bpy.context.scene
    cast = list(story["cast"])
    actors = {n: bpy.data.objects[n] for n in cast}
    everyone = {o.name: o for o in sc.objects if o.get("v12_actor")}          # cast + background extras
    stats = {}

    # 9: one head per actor, no strays
    for n in cast:
        heads = [o for o in actors[n].children_recursive if o.type == "MESH" and o.name.endswith("_Head")]
        if len(heads) != 1:
            fail("L2", "head_count", f"{n}: {len(heads)} head meshes")
    layer_colls = {c.name for c in bpy.data.collections if c.name.startswith(("L1_", "L2_", "L3_", "L4_"))}
    for o in sc.objects:
        if o.type == "MESH" and not ({c.name for c in o.users_collection} & layer_colls):
            fail("L2", "stray_mesh", o.name)
    # 7: decals
    for n in cast:
        d = bpy.data.objects.get(f"FaceDecal_{n}")
        if d is None or d.active_material is None or d.active_material.name != f"FaceDecalMat_{n}":
            fail("L2", "face_decal", f"{n}: FaceDecal / FaceDecalMat missing")
    rr = sorted((ep / "build").glob("render_report_*.json"))
    if rr:
        uu = json.loads(rr[-1].read_text()).get("faceTexUuids", {})
        if len(set(uu.values())) != len(uu) or len(uu) < len(cast):      # one own texture per actor (cast + extras)
            fail("L2", "face_texture_clone", f"browser face textures not distinct: {uu}")
    else:
        fail("L2", "face_texture_clone", "no render_report_*.json yet (render gate05 first)")
    # hair
    for n in cast:
        h = bpy.data.objects.get(f"{n}_Hair")
        if h is not None and len(h.data.vertices) < 300:
            fail("L2", "hair_verts", f"{n}: {len(h.data.vertices)} verts")
    # 5: set texturing
    untextured = []
    for o in bpy.data.collections["L3_set"].all_objects:
        if o.type != "MESH":
            continue
        for slot in o.material_slots:
            m = slot.material
            has_img = m and m.use_nodes and any(nd.type == "TEX_IMAGE" and nd.image for nd in m.node_tree.nodes)
            if not (has_img or (m and m.get("v12_flat")) or o.get("v12_emissive")):
                untextured.append(o.name)
    if untextured:
        fail("L3", "untextured_set_mesh", f"{len(untextured)}: {untextured[:8]}")
    # 5: rain
    rain = [o for o in sc.objects if o.get("v12_rain")]
    has_rain = bool(story["set"].get("rain")) or any(ke.get("rain") for ke in story["set"].get("kit_envs", {}).values())
    if has_rain:
        if len(rain) < 2:
            fail("L4", "rain_layers", f"{len(rain)} rain layers")
        for o in rain:
            if o.visible_shadow:
                fail("L4", "rain_shadow", o.name)
            sc.frame_set(10)
            z0 = o.matrix_world.translation.z
            sc.frame_set(14)
            if not o.matrix_world.translation.z < z0 - 1e-3:
                fail("L4", "rain_static", f"{o.name} does not fall")

    # per-shot geometry
    hc_specs = story.get("hand_contact", [])
    hc_max_err = 0.0
    occ, min_gap, max_step, flare = {}, 9e9, 0.0, 0.0
    for s in M["shots"]:
        subj = s["subject"]
        if subj == "world":
            occ[s["id"]] = 0.0
            continue
        heads = {"meshes": {"Head": bpy.data.objects[f"{subj}_Head"], "Torso": bpy.data.objects[f"{subj}_Torso"]}}
        worst = 0.0
        for f in (s["f0"], (s["f0"] + s["f1"]) // 2, s["f1"]):
            sc.frame_set(f)
            bvh = scene_bvh(subj, bpy.context.evaluated_depsgraph_get())
            worst = max(worst, blocked_fraction(tuple(sc.camera.matrix_world.translation), heads, bvh))
        occ[s["id"]] = round(worst, 3)
        if worst > cp.OCCLUSION_LIMIT:
            fail("L1", "occlusion", f"shot {s['id']} subject {subj} {worst:.0%} rays blocked")
        named = [n for n in cast if n in s["narration"].lower()]
        prev = {}
        active_hc = [hc for hc in hc_specs if s["id"] in hc.get("shots", [])]
        for f in range(s["f0"], s["f1"] + 1, 2):
            sc.frame_set(f)
            for hc in active_hc:
                (aa, ab), (ha, hb) = hc["actors"], hc["hands"]
                pa = bpy.data.objects[f"{aa}_Grip{ha}"].matrix_world.translation
                pb = bpy.data.objects[f"{ab}_Grip{hb}"].matrix_world.translation
                d_hc = (pa - pb).length
                hc_max_err = max(hc_max_err, d_hc)
                if d_hc > hc.get("max_dist", GRIP_TOL):
                    fail("L2", "hand_contact", f"{aa}_{ha}<->{ab}_{hb} dist {d_hc:.4f} > {hc.get('max_dist', GRIP_TOL)} at f{f}")
            for n in everyone:
                r = everyone[n]
                p = r.matrix_world.translation.copy()
                if n in prev and (p - prev[n]).length / 2 > MAX_STEP:
                    fail("L2", "teleport", f"{n} moved {(p - prev[n]).length:.2f} studs in 2 frames at f{f}")
                if n in prev:
                    max_step = max(max_step, (p - prev[n]).length / 2)
                prev[n] = p
                if n in named and r.matrix_world.to_scale().length < 1e-3:
                    fail("L2", "vanished", f"{n} hidden at f{f} while narration names them (shot {s['id']})")
            if f % 6 == 0:
                dg = bpy.context.evaluated_depsgraph_get()
                vis = [n for n in everyone if everyone[n].matrix_world.to_scale().length > 1e-3]
                for a in vis:
                    for b in vis:
                        if a == b or (everyone[a].matrix_world.translation - everyone[b].matrix_world.translation).length > 6.0:
                            continue
                        ignore_touch = None
                        for hc in active_hc:
                            if hc["actors"] == [a, b]:
                                ignore_touch = tuple(hc["hands"])
                            elif hc["actors"] == [b, a]:
                                ignore_touch = (hc["hands"][1], hc["hands"][0])
                        g = arm_gap(a, b, dg, ignore_touch=ignore_touch)
                        min_gap = min(min_gap, g)
                        if g < ARM_GAP:
                            fail("L2", "arm_clip", f"{a} arm within {g:.3f} studs of {b} at f{f}")
                for n in vis:
                    torso = bpy.data.objects[f"{n}_J_Torso"].matrix_world.to_3x3()
                    for side, j in (("R", "ArmR"), ("L", "ArmL")):
                        down = (bpy.data.objects[f"{n}_J_{j}"].matrix_world.to_3x3() @ Vector((0, 0, -1)))
                        loc = torso.inverted() @ down
                        if abs(math.degrees(math.atan2(loc.y, -loc.z))) < 12:        # arm hanging (not raised fwd)
                            ab = abs(math.degrees(math.atan2(loc.x, -loc.z)))
                            flare = max(flare, ab)
                            if ab > FLARE_MAX:
                                fail("L2", "a_pose", f"{n} arm {side} flared {ab:.0f} deg at f{f}")
    stats.update({"occlusion": occ, "min_arm_gap": round(min_gap, 3), "max_root_step": round(max_step, 3),
                  "max_rest_flare_deg": round(flare, 1), "hand_contact_max_err": round(hc_max_err, 5)})

    # 6/10: grips (authored), then exported GLB re-import
    held = {pid: p for pid, p in story.get("props", {}).items() if "holder" in p}
    sample = list(range(0, M["total_frames"], 37))

    def grip_err(get):
        worst = 0.0
        for f in sample:
            sc.frame_set(f)
            for pid, p in held.items():
                a, b = get(pid), get(f"{p['holder']}_Grip{p.get('hand', 'R')}")
                if a is None or b is None:
                    return None
                if a.matrix_world.to_scale().length < 1e-3:
                    continue
                worst = max(worst, (a.matrix_world.translation - b.matrix_world.translation).length)
        return worst
    authored = grip_err(lambda n: bpy.data.objects.get(n))
    glb = ep / "build" / "scene.glb"
    size = glb.stat().st_size
    if size > GLB_LIMIT:
        fail("export", "glb_size", f"{size / 1e6:.1f} MB > 25 MB")
    bpy.ops.wm.read_factory_settings(use_empty=True)
    bpy.ops.import_scene.gltf(filepath=str(glb))
    sc = bpy.context.scene
    exported = grip_err(lambda n: bpy.data.objects.get(n))
    heads_glb = {n: sum(1 for o in bpy.data.objects if o.type == "MESH" and o.name.startswith(f"{n}_Head")) for n in cast}
    for n, c in heads_glb.items():
        if c != 1:
            fail("export", "glb_head_count", f"{n}: {c}")
    for tag, v in (("authored", authored), ("exported", exported)):
        if v is None:
            fail("L4", f"grip_{tag}", "prop or socket node missing")
        elif v > GRIP_TOL:
            fail("L4", f"grip_{tag}", f"max prop-to-fist {v:.3f} studs > {GRIP_TOL}")
    stats.update({"grip_authored": authored, "grip_exported": exported, "glb_mb": round(size / 1e6, 2)})
    out = {"pass": not F, "failures": F, "stats": stats}
    (ep / "qa").mkdir(exist_ok=True)
    (ep / "qa" / "stage1.json").write_text(json.dumps(out, indent=1), encoding="utf-8")
    print("STAGE1", "PASS" if not F else f"FAIL ({len(F)})", json.dumps(stats))
    for f in F:
        print("  ", f)
    return out


if __name__ == "__main__":
    argv = sys.argv[sys.argv.index("--") + 1:]
    r = main(Path(argv[0]).resolve())
    if "--exit" in argv:
        sys.exit(0 if r["pass"] else 1)
