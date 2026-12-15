"""Compiled story -> scene.blend in native stud space (1 BU = 1 stud, characters face +Y). Run in Blender 5.2.5:
    blender -b --factory-startup --python engine/scene_builder.py -- stories/<dir>/compiled.json stories/<dir>/scene.blend

Hub appended from assets/hubs (built in metres) and scaled 1/0.28 at load; leads = Roblox Starter "Blocky" rigs with real
585x559 shirt/pants (assets/outfits), pre-aligned UGC hair (assets/hair) and 3-layer faces (assets/faces_layered:
eyes + mouth + decal, CONSTANT swaps, blinks every 70-90 f, Rhubarb visemes with the J-cut viseme keyed at the cut);
NLA tracks idle -> locomotion -> acting -> prop; walks translate the root with a Z bob; listeners nod; 4-6 extras.
Lighting: lighting_helpers.mood (camera-sky split) + 450 W ceiling panel grid indoors + rig-parented 45 deg fill and
cool rim per lead. No motion blur, exposure 0. One camera per shot (solved on the posed head), every shot moves.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Matrix, Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from engine import anim_library as al  # noqa: E402
from engine import camera_helpers as ch  # noqa: E402
from engine import lighting_helpers as lh  # noqa: E402
from engine import rig_helpers as rig  # noqa: E402
from engine import vfx_v10 as vfx  # noqa: E402
from engine import world_helpers as wh  # noqa: E402
from engine.bl52_compat import fcurves_of, setup_scene  # noqa: E402

K = 1 / 0.28                         # hubs are authored in metres; 1 stud = 0.28 m
FACING_MIN = 0.5                     # cos 60 deg between face normal and camera direction (same gate as Stage 2)
# vertical studs covered by the frame at the subject, per shot type
FRAME_H = {k: v * K for k, v in {"close_up": 1.0, "insert": 0.9, "medium": 1.55, "medium_ots": 1.75,
                                 "wide_environmental": 4.2, "wide_establishing": 6.5}.items()}
V_EYE_BY = {"close_up": 0.37, "insert": 0.37, "medium": 0.345, "medium_ots": 0.345}
TRACKS = ("idle", "locomotion", "acting", "prop")           # NLA evaluation order, bottom -> top
EXPR = {"neutral": "neutral", "happy_excited": "happy", "angry_tense": "angry"}
VISEME = {"A": "closed", "B": "s", "C": "e", "D": "a", "E": "o", "F": "o", "G": "s", "H": "e"}   # Rhubarb -> pack
WALKS = {"walk_confident": 0.25, "tiptoe_sneak": 0.12, "panic_run": 0.45, "crawl": 0.08}       # studs / frame
DEFAULT_LOOK = {"m": ("017_Leo", "spiky_blonde"), "f": ("017_Maya", "ponytail_black")}


# ---------------------------------------------------------------- world
def load_world(hub):
    path = os.path.join(ROOT, "assets", "hubs", f"{hub}.blend")
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.worlds = list(src.worlds)
        dst.objects = list(src.objects)
        dst.collections = list(src.collections)
    if dst.worlds:
        bpy.context.scene.world = dst.worlds[0]
    sc = bpy.context.scene
    for c in dst.collections:
        if c and c.name not in sc.collection.children and not any(c.name in p.children for p in dst.collections if p):
            sc.collection.children.link(c)
    objs = [o for o in dst.objects if o]
    for o in objs:
        if not o.users_collection:
            sc.collection.objects.link(o)
    S = Matrix.Diagonal((K, K, K, 1.0))
    for o in objs:
        if o.parent:
            continue
        if o.type == "LIGHT":                               # lights: move, never scale (keeps size/energy explicit)
            o.location = o.location * K
            d = o.data
            if d.type != "SUN":
                d.energy *= K * K                           # same irradiance at K x the distance
                if hasattr(d, "shadow_soft_size"):
                    d.shadow_soft_size *= K
                if d.type == "AREA":
                    d.size *= K; d.size_y *= K
                if getattr(d, "use_custom_distance", False):
                    d.cutoff_distance *= K
        else:
            o.matrix_basis = S @ o.matrix_basis           # basis: matrix_world is stale right after append
    return objs


def light_world(objs):
    """Hub sun/room lights out; mood sun + camera-sky split + 450 W ceiling panel grid in every room."""
    for o in [o for o in objs if o.type == "LIGHT" and (o.data.type == "SUN" or o.name.endswith("_ceiling_light"))]:
        bpy.data.objects.remove(o, do_unlink=True)
    lh.mood("day_bright")
    bg = bpy.context.scene.world.node_tree.nodes["Background"]
    bg.inputs["Strength"].default_value = max(0.75, bg.inputs["Strength"].default_value)
    indoor = bpy.data.collections.get(vfx.INDOOR)
    for room in (indoor.objects if indoor else []):
        bb = [room.matrix_world @ Vector(c) for c in room.bound_box]
        lo = Vector([min(v[i] for v in bb) for i in range(3)]); hi = Vector([max(v[i] for v in bb) for i in range(3)])
        lights = wh.add_ceiling_lights(((lo.x + hi.x) / 2, (lo.y + hi.y) / 2), (hi.x - lo.x, hi.y - lo.y),
                                       hi.z - 0.4, spacing=9.0, energy=450.0, name=f"{room.name}_panel")
        for L in lights:
            for c in L.users_collection:
                c.objects.unlink(L)
            vfx.collection("Col_CeilingPanels").objects.link(L)


def mark_pos(name):
    o = bpy.data.objects.get(f"MK_{name}")
    if not o:
        raise RuntimeError(f"missing mark MK_{name}")
    return o.matrix_world.translation.copy(), o.rotation_euler.z + math.pi   # hub marks face -Y; rigs face +Y


def yaw_to(v):
    return math.atan2(-v.x, v.y)                            # rig local +Y onto v


# ---------------------------------------------------------------- characters
def add_character(name, spec):
    arm = rig.spawn_rig(name, "Blocky")
    rig.store_head_rest(arm)
    outfit, hair = DEFAULT_LOOK[spec.get("gender", "m")]
    outfit, hair = spec.get("outfit", outfit), spec.get("hair_glb", hair)
    O = os.path.join(ROOT, "assets", "outfits")
    rig.apply_outfit_template(arm, os.path.join(O, f"{outfit}_shirt.png"), os.path.join(O, f"{outfit}_pants.png"),
                              skin=tuple(spec.get("skin", (0.96, 0.80, 0.69))))
    h = rig.attach_glb_hair(arm, os.path.join(ROOT, "assets", "hair", f"{hair}.glb"))
    rig.hair_chest_clear(arm, h)
    rig.layered_face(arm, "neutral")
    lh.attach_character_fill_light(arm)
    lh.attach_rim_light(arm)
    ad = arm.animation_data or arm.animation_data_create()
    for t in TRACKS:                                        # fixed NLA order; later tracks evaluate on top
        ad.nla_tracks.new().name = t
    return arm


def add_extras(n_class=2, n_yard=3, end=None):
    """Background extras via world_helpers.spawn_background_crowd, re-dressed in real 585x559 outfits + UGC hair."""
    spots = [(-3.0, 5.2, 0), (3.0, 5.2, 0)][:n_class] + [(-6.5, -3.0, 160), (6.5, -2.6, 200), (-0.5, -12.8, 10)][:n_yard]
    pos = [(x * K, y * K, f) for x, y, f in spots]
    rigs = wh.spawn_background_crowd(pos, end=end)
    O = os.path.join(ROOT, "assets", "outfits")
    hairs = ("messy_brown", "brown_bun", "short_wavy_brown", "curly_hair_a", "beanie_hat", "vintage_50s_brown")
    looks = ("plain_tee", "polo", "band_tee", "jacket_open", "striped_hoodie", "plain_tee")
    for i, a in enumerate(rigs):
        rig.store_head_rest(a)
        rig.apply_outfit_template(a, os.path.join(O, f"018_extra{i + 1:02d}_shirt_{looks[i]}.png"),
                                  os.path.join(O, f"018_extra{i + 1:02d}_pants_{looks[i]}.png"))
        rig.attach_glb_hair(a, os.path.join(ROOT, "assets", "hair", f"{hairs[i]}.glb"))
        rig.layered_face(a, ("neutral", "happy")[i % 2])
    return rigs


def add_prop(kind, arm):
    if kind == "phone":
        bpy.ops.mesh.primitive_cube_add(size=1); p = bpy.context.object; p.scale = (0.25, 0.05, 0.5)
        col = (0.05, 0.05, 0.08)
    elif kind == "umbrella":                                # handle (origin = bottom, z 0) + canopy child: 2 tight boxes
        bpy.ops.mesh.primitive_cylinder_add(radius=0.07, depth=3.6, location=(0, 0, 1.8)); p = bpy.context.object
        bpy.context.scene.cursor.location = (0, 0, 0); bpy.ops.object.origin_set(type="ORIGIN_CURSOR")
        bpy.ops.mesh.primitive_cone_add(radius1=2.0, depth=1.0, vertices=16, location=(0, 0, 3.6)); canopy = bpy.context.object
        canopy.name = f"Prop_umbrella_canopy_{arm.name}"; canopy.parent = p
        col = (0.95, 0.75, 0.1)
    else:
        return None
    p.name = f"Prop_{kind}_{arm.name}"
    m = bpy.data.materials.new(p.name)
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*rig.srgb_to_linear(col), 1); rig.toy_plastic(b)
    for o in [p, *p.children]:
        o.data.materials.append(m)
    c = p.constraints.new("CHILD_OF"); c.target, c.subtarget = arm, "Hand.R"
    c.set_inverse_pending = False
    p.location = (0, 0, 0)
    if kind == "umbrella":
        p.location = (0, 0.5, 0)                            # handle bottom in the fist (bone Y runs out of the hand)
        p.rotation_euler = (math.radians(-90), 0, 0)        # prop +Z (handle -> canopy) onto bone +Y
        for o in [p, *p.children]:
            for col_ in list(o.users_collection):
                col_.objects.unlink(o)
            vfx.collection(vfx.OCCLUDERS).objects.link(o)   # umbrella blocks rain on its holder
            o.visible_shadow = False
    for o in [p, *p.children]:
        o.hide_render = True; o.keyframe_insert("hide_render", frame=0)
    return p


# ---------------------------------------------------------------- animation
def push_trimmed(arm, clip, c0, c1):
    """Push `clip` at c0 on its NLA track; strips still running are cut to end at c0 - 1. Loop clips fill [c0, c1]."""
    spec = al.CLIPS[clip]
    track = spec.get("track", "acting")
    if track == "idle":                                     # the living idle runs once over the whole timeline
        return None
    tr = arm.animation_data.nla_tracks.get(track)
    for st in list(tr.strips):
        if st.frame_start >= c0:
            tr.strips.remove(st)
        elif st.frame_end > c0 - 1:
            one = (st.action_frame_end - st.action_frame_start) * st.scale      # frames of ONE cycle on the timeline
            want = c0 - st.frame_start                                          # frames this strip may still cover
            if st.repeat > 1.0:
                st.repeat = max(want / one, 0.01)
            else:
                st.action_frame_end = st.action_frame_start + want / st.scale
    strip = al.push_clip(arm, clip, c0)
    strip.extrapolation = "NOTHING"                         # never hold a pose past the clip
    if "loop" in spec:
        strip.repeat = max(1.0, (c1 - c0 + 1) / spec["loop"])
    return strip


def key_root(arm, frame, loc, yaw, interp="CONSTANT"):
    arm.location = loc; arm.rotation_euler = (0, 0, yaw)
    for path in ("location", "rotation_euler"):
        arm.keyframe_insert(path, frame=frame)
    for fc in fcurves_of(arm.animation_data.action, arm):
        if fc.data_path in ("location", "rotation_euler"):
            for k in fc.keyframe_points:
                if int(round(k.co.x)) == frame:
                    k.interpolation = interp


def walk_root(arm, f0, f1, start, yaw, speed):
    """Real XY translation along the facing, LINEAR inside the shot (the Z bob comes from ground_pass: the body
    drops as the stride opens, exactly as far as the legs demand)."""
    fwd = Vector((-math.sin(yaw), math.cos(yaw), 0))
    for f in range(f0, f1 + 1, 2):
        key_root(arm, f, start + fwd * speed * (f - f0), yaw, "LINEAR")
    return start + fwd * speed * (f1 - f0)


def _low_z(arm):
    dg = bpy.context.evaluated_depsgraph_get()
    z = math.inf
    for o in rig.body_parts(arm):
        if "Hair" in o.name:
            continue
        ev = o.evaluated_get(dg); me = ev.to_mesh()
        z = min([z] + [(ev.matrix_world @ v.co).z for v in me.vertices])
        ev.to_mesh_clear()
    return z


def ground_pass(actors, shots):
    """Keep the lowest body point on Z=0 inside every shot where a clip lifts or sinks it (runs, falls, crouches):
    root Z keyed every frame, LINEAR. Shots already on the ground get no keys."""
    sc = bpy.context.scene
    for s in shots:
        frames = list(range(s["start"], s["end"] + 1))
        for arm in actors.values():
            off = []
            for f in frames:
                sc.frame_set(f)
                off.append((arm.location.z, _low_z(arm)))
            if max(abs(z) for _, z in off) <= 0.04:
                continue
            for f, (cur, z) in zip(frames, off):
                arm.location.z = cur - z
                arm.keyframe_insert("location", index=2, frame=f)
            for fc in fcurves_of(arm.animation_data.action, arm):
                if fc.data_path == "location" and fc.array_index == 2:
                    for k in fc.keyframe_points:
                        if s["start"] < k.co.x <= s["end"]:
                            k.interpolation = "LINEAR"


def face_tracks(cast_arms, shots, frames, pack):
    """Per actor: eyes (expression + blinks 70-90 f), mouth (rest / visemes, J-cut viseme keyed at the cut), decal."""
    for name, arm in cast_arms.items():
        eyes_k, mouth_k, decal_k = [], [], []
        for s in shots:
            f0, f1 = s["start"], s["end"]
            mood = EXPR.get(s["emotion"], "neutral") if name == s["speaker"] else "neutral"
            e, m, d = pack["faces"][mood]
            rest = pack["talk"]["rest"].get(mood, "closed")
            eyes_k.append((f0, e)); decal_k.append((f0, d))
            au = s.get("audio") or {}
            ls = au.get("lipsync") if s.get("lip_sync_character_id") == name else None
            if not ls:
                mouth_k.append((f0, rest)); continue
            a0, cues = au["start"], ls["cues"]
            live = [VISEME.get(v, rest) for fr, v in cues if a0 + fr <= f0]            # J-cut: line already running
            mouth_k.append((f0, live[-1] if live and f0 < a0 + ls["frames"] else rest))
            mouth_k += [(a0 + fr, VISEME.get(v, rest)) for fr, v in cues if f0 < a0 + fr <= f1]
            if a0 + ls["frames"] <= f1:
                mouth_k.append((a0 + ls["frames"], rest))
        blinks, fr, i = [], 40 + 7 * len(name), 0
        while fr + 4 < frames:
            blinks.append(fr)
            i += 1; fr += 70 + (i * 37 + len(name) * 11) % 21                    # 70-90 f, irregular
        def eyes_at(f):
            return [e for k, e in eyes_k if k <= f][-1]
        cut_set = {s["start"] for s in shots}
        for b in blinks:
            if not any(b <= c < b + 4 for c in cut_set):                         # never blink across a cut
                eyes_k += [(b, "blink"), (b + 3, eyes_at(b + 3))]
        eyes_k.sort(key=lambda x: x[0])
        rig._key_layer(arm, "eyes", _dedupe(eyes_k))
        rig._key_layer(arm, "mouth", _dedupe(sorted(mouth_k, key=lambda x: x[0])))
        if any(d for _, d in decal_k):
            rig._key_layer(arm, "decal", _dedupe(decal_k))


def _dedupe(keys):
    out = {}
    for f, v in keys:
        out[f] = v                                          # last key on a frame wins
    res, last = [], object()
    for f in sorted(out):
        if out[f] != last:
            res.append((f, out[f])); last = out[f]
    return res


# ---------------------------------------------------------------- cameras
def scene_bvh(skip):
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    verts, polys = [], []
    for o in bpy.context.scene.objects:
        if o.type != "MESH" or o.hide_render or any(o.name.startswith(p) for p in skip):
            continue
        if "glass" in o.name.lower() or any(c.name == vfx.INDOOR for c in o.users_collection) or o.name.startswith("SV_Rain"):
            continue
        ev = o.evaluated_get(dg); me = ev.to_mesh()
        base = len(verts); verts += [ev.matrix_world @ v.co for v in me.vertices]
        polys += [[base + i for i in p.vertices] for p in me.polygons]
        ev.to_mesh_clear()
    return BVHTree.FromPolygons(verts, polys) if polys else None


def solve_camera(shot, arm, other_arm, bvh):
    from bpy_extras.object_utils import world_to_camera_view
    sc = bpy.context.scene
    typ, lens = shot["type"], shot["camera"]["lens_mm"]
    vfov, H = 2 * math.atan(18.0 / lens), FRAME_H[typ]
    hf = rig.head_frame(arm)
    eye, up, top, fwd = hf["eye"], hf["up"], hf["top"], hf["fwd"].copy()
    fwd.z = 0; fwd.normalize()
    if other_arm is not None and typ in ("medium_ots", "medium", "close_up"):
        v = rig.head_frame(other_arm)["eye"] - eye; v.z = 0
        if 1.0 < v.length < 30:
            fwd = (fwd + v.normalized()).normalized()       # between the face normal and the partner: 3/4 view
    upright = abs(up.z) > 0.7
    aim_up = Vector((0, 0, 1)) if upright else up
    wide = typ.startswith("wide")
    aim = (arm.matrix_world.translation + Vector((0, 0, 3.2))) if wide else eye - aim_up * (0.5 - V_EYE_BY[typ]) * H
    cd = bpy.data.cameras.new(f"Cam{shot['index']:02d}"); cd.lens = lens; cd.sensor_fit = "VERTICAL"; cd.sensor_height = 36
    cd.clip_start, cd.clip_end = 0.2, 600
    cam = bpy.data.objects.new(f"Cam{shot['index']:02d}", cd); sc.collection.objects.link(cam)
    cam["aim"] = list(aim)
    face_pts = [hf["face_pt"](u, v) for u, v in ((0.36, 0.37), (0.64, 0.37), (0.5, 0.71), (0.3, 0.71), (0.7, 0.71))]

    def place(pos):
        cam.matrix_world = Matrix.Translation(pos) @ (aim - pos).to_track_quat("-Z", "Y").to_matrix().to_4x4()
        bpy.context.view_layer.update()
        if not wide:                                        # NDC correction on the posed head
            for _ in range(8):
                v_eye = 1 - world_to_camera_view(sc, cam, eye).y
                v_top = 1 - world_to_camera_view(sc, cam, top).y
                lo = max(v_top - 0.26, v_eye - 0.41); hi = min(v_top - 0.18, v_eye - 0.31)
                want = v_eye - V_EYE_BY[typ]
                err = min(max(want, lo), hi) if lo <= hi else (lo + hi) / 2
                if abs(err) < 0.004:
                    break
                cu = (cam.matrix_world.to_3x3() @ Vector((0, 1, 0))).normalized()
                cam.matrix_world = Matrix.Translation(-cu * err * H) @ cam.matrix_world
                bpy.context.view_layer.update()
        p = cam.matrix_world.translation
        if rig.facing_dot(arm, p) < FACING_MIN + 0.05:
            return False
        if bvh:
            n = bvh.find_nearest(p)
            if n[0] is not None and n[3] < 0.3 * K:
                return False
            for tgt in face_pts:                            # same 5-ray face LOS as Stage 2 (all shot types)
                dv = tgt - p
                if bvh.ray_cast(p, dv.normalized(), dv.length - 0.1)[0] is not None:
                    return False
        return True

    axis = Vector((0, 0, 1)) if upright else up
    for dyaw in (0, 10, -10, 20, -20, 30, -30, 40, -40):
        for dscale in (1.0, 0.85, 0.72, 1.2):
            d = (H / 2) / math.tan(vfov / 2) * dscale
            dirv = (Matrix.Rotation(math.radians(shot["camera"]["yaw_deg"] + dyaw), 3, axis) @ fwd).normalized()
            pos = aim + dirv * d
            if wide:
                pos.z = max(pos.z, aim.z + 2.0)
            elif upright:
                pos.z = eye.z + 0.15
            if place(pos):
                if shot["camera"]["dof"]:
                    cd.dof.use_dof = True; cd.dof.focus_distance = (cam.matrix_world.translation - eye).length
                    cd.dof.aperture_fstop = 8.0
                return cam
    print(f"CAMERA_WARN shot {shot['index']}: no clear position; Stage 2 will judge")
    return cam


def move_camera(cam, s, walk_delta):
    """Every shot moves: push-in on close-ups, lateral drift on mediums/OTS, follow-track or push on wides,
    a decaying bump on impact clips. Keys stay strictly inside the shot (assert_no_key_on_cuts)."""
    f0, f1 = s["start"], s["end"]
    d = (cam.matrix_world.translation - Vector(cam.get("aim", (0, 0, 0)))).length or 10.0
    right = cam.matrix_world.to_3x3() @ Vector((1, 0, 0))
    typ = s["type"]
    view = cam.matrix_world.to_3x3() @ Vector((0, 0, -1))
    dolly = False
    if walk_delta is not None and walk_delta.length > 0.5:
        move = Vector((walk_delta.x, walk_delta.y, 0))           # follow the walker 1:1 (solved at mid-walk)
    elif typ in ("close_up", "insert") or typ.startswith("wide"):
        move, dolly = view * (0.06 if typ in ("close_up", "insert") else 0.05) * d, True     # slow push-in
    else:
        move = right * 0.05 * d * (1 if s["index"] % 2 else -1)   # lateral drift
        move.z = 0
    cam.location = cam.location - move / 2                       # centred on the solved framing at mid-shot
    if dolly:
        ch.add_dolly(cam, f0, f1, delta_dist=move.length, mode="in")
    else:
        ch.add_track(cam, f0, f1, delta_xy=(move.x, move.y))
    for clip in s["acting"]:
        spec = al.CLIPS.get(clip, {})
        if spec.get("impact") or clip == "slam_table":
            hit = f0 + al.ANTIC + al.ACTION
            if hit + 8 < f1:
                ch.add_impact_bump(cam, hit, amplitude=0.012 * d)
            break


# ---------------------------------------------------------------- build
def build(compiled_path, out_blend):
    C = json.loads(open(compiled_path, encoding="utf-8").read())
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = setup_scene(bpy.context.scene)
    sc.frame_start, sc.frame_end = 0, C["frames"] - 1
    sc.render.use_motion_blur = False                       # no smeared cut frames / ghosting
    sc.view_settings.exposure = 0.0
    lh.setup_compositor(sc)
    objs = load_world(C["defaults"]["location"])
    light_world(objs)
    pack = json.load(open(os.path.join(ROOT, "assets", "faces_layered", "pack.json"), encoding="utf-8"))
    actors = {n: add_character(n, spec) for n, spec in C["cast"].items()}
    add_extras(end=C["frames"] - 1)
    if any(s["weather"] == "rain" for s in C["shots"]):
        r = vfx.add_weather("rain", location=(0, -6, 0), size=(30, 18), height=9)
        r.location = r.location * K; r.scale = (K, K, K)    # GN rain is authored in metres
    props, walk = {}, {}
    pos = {n: None for n in actors}
    for s in C["shots"]:                                    # everyone starts on their own first mark
        lead = s["speaker"] or s.get("target")
        if lead in pos and pos[lead] is None and s.get("mark"):
            pos[lead] = mark_pos(s["mark"])
    for s in C["shots"]:
        f0, f1, speaker = s["start"], s["end"], s["speaker"]
        mk_loc, mk_yaw = mark_pos(s["mark"]) if s.get("mark") else (None, 0.0)
        lead = speaker or s.get("target") or next(iter(actors))
        if mk_loc is not None:
            pos[lead] = (mk_loc, mk_yaw)
            for n in actors:                                # never stack two actors on one mark
                if n != lead and (pos[n] is None or (pos[n][0] - mk_loc).length < 3.0):
                    pos[n] = (mk_loc + Vector((5.5, 3.0, 0)), mk_yaw)
        for n in actors:
            if pos[n] is None:
                pos[n] = ((mk_loc or Vector()) + (Vector((5.5, 3.0, 0)) if n != lead else Vector()), mk_yaw)
        for n, arm in actors.items():
            loc, yaw = pos[n]
            other = [pos[o][0] for o in actors if o != n]
            if other and 1.0 < (other[0] - loc).length < 40:
                yaw = yaw_to(other[0] - loc)
            pos[n] = (loc, yaw)
            key_root(arm, f0, loc, yaw)
        clips = [c for c in s["acting"] if c in al.CLIPS]
        who = actors[lead]
        for k, clip in enumerate(clips):
            c0 = f0 + k * s["frames"] // max(1, len(clips))
            c1 = f0 + (k + 1) * s["frames"] // max(1, len(clips)) - 1
            push_trimmed(who, clip, c0, c1)
            if clip in WALKS:                               # the walker leaves the mark for real
                loc, yaw = pos[lead]
                yaw = mark_pos(s["mark"])[1] if s.get("mark") else yaw
                end = walk_root(who, c0, c1, loc, yaw, WALKS[clip])
                walk[s["index"]] = end - loc
                pos[lead] = (end, yaw)
        for n, arm in actors.items():                       # listeners react
            if n != lead and speaker:
                push_trimmed(arm, "listen_nod", f0, f1)
        if s.get("prop"):
            key = (s["prop"], who.name)
            if key not in props:
                props[key] = add_prop(s["prop"], who)
            p = props[key]
            if p:
                if s["prop"] == "umbrella":
                    push_trimmed(who, "hold_umbrella", f0, f1)
                for o in [p, *p.children]:
                    o.hide_render = False; o.keyframe_insert("hide_render", frame=f0)
                    o.hide_render = True; o.keyframe_insert("hide_render", frame=f1 + 1)
        s["_lead"] = lead
    for arm in actors.values():
        st = al.push_clip(arm, "idle_living_base", 0)
        st.repeat = max(1.0, C["frames"] / al.CLIPS["idle_living_base"]["loop"])
    face_tracks(actors, C["shots"], C["frames"], pack)
    ground_pass(actors, C["shots"])
    for s in C["shots"]:                                    # cameras from the posed head at each shot's middle
        sc.frame_set((s["start"] + s["end"]) // 2)
        lead = s["_lead"]
        other = next((actors[o] for o in actors if o != lead), None) if s.get("target") else None
        cam = solve_camera(s, actors[lead], other, scene_bvh([f"{lead}_", f"{lead}"]))
        m = sc.timeline_markers.new(f"S{s['index']:02d}", frame=s["start"]); m.camera = cam
        move_camera(cam, s, walk.get(s["index"]))
        s["_cam"] = cam.name
        tight_in = (s.get("mark") or "").startswith(("class_", "hall_")) and s["type"] in ("close_up", "insert", "medium_ots")
        for nm in ("SV_Rain", "SV_PuddleProbe"):
            ob = bpy.data.objects.get(nm)
            if ob:
                ob.hide_render = tight_in; ob.keyframe_insert("hide_render", frame=s["start"])
    ch.assert_no_key_on_cuts()
    sc.camera = bpy.data.objects[C["shots"][0]["_cam"]]
    for s in C["shots"]:
        s.pop("_cam", None); s.pop("_lead", None)
    bpy.ops.wm.save_as_mainfile(filepath=out_blend, compress=True)
    print(f"SCENE_OK {out_blend} shots={len(C['shots'])} frames={C['frames']} actors={len(actors)}")


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]
    build(a[0], a[1])
    sys.stdout.flush()
