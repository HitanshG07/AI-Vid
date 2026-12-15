"""ep021 scene assembly: cast + world + 36 word-locked shots -> renders/ep021.blend (+ compiled.json for engine/qa_gate).

    tools/blender-5.2.5/blender.exe --gpu-backend opengl -b --factory-startup --python-exit-code 1 \
        --python stories/ep021_never_let_the_ring_go_dark/blender/animate_shots.py

Shot frames come verbatim from story.json (start_frame..end_frame inclusive). Every camera / root key sits inside its
own shot, so the last key of a shot is 1 frame before the next cut. Faces: CONSTANT atlas snaps from face_cues_constant.
Cameras sit on the +Y (face) side of the reacting character: actors are yawed toward their shot camera.
"""
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

HERE = Path(__file__).resolve().parent
EP = HERE.parent
ROOT = EP.parents[1]
sys.path[:0] = [str(HERE), str(ROOT)]
import build_hero_r6 as H          # noqa: E402
import build_world as W            # noqa: E402
from engine import rig_helpers as rig                      # noqa: E402
from engine.bl52_compat import setup_scene, setup_compositor_nodes, fcurves_of   # noqa: E402
from engine import anim_library_v11 as AL                  # noqa: E402  V11 acting / locomotion / spline cameras
from engine import hero_props_v11 as HP                    # noqa: E402  V11 zero-placeholder hero props

STORY = json.loads((EP / "story.json").read_text(encoding="utf-8"))
SHOTS = {s["shot_id"]: s for s in STORY["shots"]}
# V11 cut sync: shot 28's cut (story 2904, mid-"every") snaps to the nearest words.json word start.
# story.json stays verbatim; the override lives only here and flows into compiled.json.
_WS = [w["start_frame"] for w in json.loads((EP / "words.json").read_text(encoding="utf-8"))["words"]]
_C28 = min(_WS, key=lambda f: abs(f - SHOTS[28]["start_frame"]))
SHOTS[28] = {**SHOTS[28], "start_frame": _C28}
SHOTS[27] = {**SHOTS[27], "end_frame": _C28 - 1}
PARK = Vector((5000, 5000, 0))
KNEEL_DROP = 0.32   # POSE_V11 bent kneel on these Starter rigs: AL.KNEEL_DROP 0.65 sank shins 0.33 under the floor
                    # (Stage 2); 0.32 measured = rear knee on the floor (+0.005). V10 used 1.45 (floor split).
KD = 1.45 - KNEEL_DROP              # kneeling heads now sit this much higher: close-up cameras rise with them
BASE_BONES = ("Upperarm.R", "Upperarm.L", "Lowerarm.R", "Lowerarm.L", "Upperleg.R", "Upperleg.L",
              "Lowerleg.R", "Lowerleg.L", "Uppertorso", "Head")
# FK degrees (Starter rig: arm/leg +X = swing forward; torso/head -X = lean/nod forward; arm Z R- / L+ = raise sideways)
P = {
    "idle": {"Upperarm.R": (4, 0, -3), "Upperarm.L": (4, 0, 3), "Lowerarm.R": (-10, 0, 0), "Lowerarm.L": (-10, 0, 0)},
    "look_up": {"Head": (18, 0, 0), "Upperarm.R": (4, 0, -3), "Upperarm.L": (4, 0, 3)},
    "arms_up": {"Upperarm.R": (20, 0, -161), "Upperarm.L": (20, 0, 161), "Head": (12, 0, 0)},
    "lantern_up": {"Upperarm.R": (150, 0, -12), "Upperarm.L": (150, 0, 12), "Head": (14, 0, 0)},
    "point": {"Upperarm.R": (88, 0, -6), "Lowerarm.R": (-8, 0, 0), "Upperarm.L": (4, 0, 3), "Head": (0, -8, 6)},
    "shield": {"Upperarm.R": (115, 0, 6), "Lowerarm.R": (-60, 0, 0), "Upperarm.L": (110, 0, -6), "Lowerarm.L": (-60, 0, 0),
               "Uppertorso": (8, 0, 0), "Head": (-8, 0, 0)},
    "scared": {"Upperarm.R": (60, 0, -18), "Upperarm.L": (60, 0, 12), "Lowerarm.R": (-25, 0, 0), "Lowerarm.L": (-25, 0, 0),
               "Uppertorso": (10, 0, 0), "Head": (10, 0, 0)},
    "scratch": {"Upperarm.R": (150, 0, -12), "Lowerarm.R": (-95, 0, 0), "Upperarm.L": (40, 0, 8), "Head": (0, 12, 8)},
    "collar": {"Upperarm.R": (120, 0, 6), "Lowerarm.R": (-110, 0, 0), "Upperarm.L": (4, 0, 3), "Head": (0, 38, 0)},
    "cup": {"Upperarm.R": (52, 0, 8), "Upperarm.L": (52, 0, -8), "Lowerarm.R": (-48, 0, 0), "Lowerarm.L": (-48, 0, 0),
            "Head": (-22, 0, 0), "Uppertorso": (-6, 0, 0)},
    "sad": {"Upperarm.R": (6, 0, -3), "Upperarm.L": (6, 0, 3), "Head": (-20, 0, 0), "Uppertorso": (-6, 0, 0)},
    "give": {"Upperarm.R": (70, 0, 4), "Upperarm.L": (70, 0, -4), "Lowerarm.R": (-25, 0, 0), "Lowerarm.L": (-25, 0, 0),
             "Head": (-10, 0, 0)},
    "kneel_cup": {"Upperarm.R": (74, 0, 10), "Upperarm.L": (74, 0, -10), "Lowerarm.R": (-35, 0, 0), "Lowerarm.L": (-35, 0, 0),
                  "Head": (-24, 0, 0), "Uppertorso": (-8, 0, 0)},
    "kneel": {"Upperleg.L": (90, 0, 0), "Upperleg.R": (-90, 0, 0), "Uppertorso": (-12, 0, 0)},   # rigid R6 kneel, hips -KNEEL_DROP
    "torch_up": {"Upperarm.R": (165, 0, -10), "Lowerarm.R": (0, 0, 0), "Upperarm.L": (30, 0, 10), "Head": (14, 0, 0)},
    "hold_prism": {"Upperarm.R": (135, 0, 6), "Upperarm.L": (135, 0, -6), "Lowerarm.R": (-15, 0, 0), "Lowerarm.L": (-15, 0, 0),
                   "Head": (10, 0, 0), "Uppertorso": (-8, 0, 0)},
    "cheer": {"Upperarm.R": (30, 0, -164), "Upperarm.L": (30, 0, 164), "Head": (10, 0, 0)},
    "hug": {"Upperarm.R": (80, 0, 14), "Upperarm.L": (80, 0, -14), "Lowerarm.R": (-70, 0, 0), "Lowerarm.L": (-70, 0, 0)},
}
# V11 anatomically valid replacements: bent-knee kneel (no floor split), chest-height cup, clean hand-off, face-clear wave
P["kneel"] = dict(AL.POSE_V11["kneel"])
P["cup"] = dict(AL.POSE_V11["cup_chest"])
P["kneel_cup"] = dict(AL.POSE_V11["cup_chest"])
P["give"] = dict(AL.POSE_V11["give_prop"])
# Stage 2 (gate collisions() on the real scene): wave_3q's -138 deg arm + -8 deg twist clips Kova's torso -> -170, no twist
P["wave"] = {**AL.POSE_V11["wave_3q"], "Upperarm.R": (28, 0, -170), "Uppertorso": (2, 0, 0)}
P["arms_up"] = {**P["arms_up"], "Upperarm.R": (20, 0, -165), "Upperarm.L": (20, 0, 165)}   # 161 + breath clips torso


def full(p, extra=None):
    d = dict(P[p]) if isinstance(p, str) else dict(p)
    d.update(extra or {})
    for b in BASE_BONES:
        d.setdefault(b, (0, 0, 0))
    return d


def antic(a, f_hit, pose, extra=None, base="idle", base_extra=None):
    """Expressive verb hit with 4-6 f anticipation + overshoot + settle (anim_library_v11.pose_with_anticipation)."""
    AL.pose_with_anticipation(a, full(pose, extra), f_hit, base_pose=full(base, base_extra), apply_root_drop=False)


def yaw_to(src, dst):
    dx, dy = dst[0] - src[0], dst[1] - src[1]
    return math.atan2(-dx, dy)


# ---------------------------------------------------------------- keying primitives
def place(a, f, xyz, yaw):
    a.location = Vector(xyz) + Vector((0, 0, a["z0"]))
    a.rotation_euler = (0, 0, yaw)
    a.keyframe_insert("location", frame=f)
    a.keyframe_insert("rotation_euler", index=2, frame=f)


def key_pose(a, f, name_or_bones, extra=None):
    want = dict(P[name_or_bones]) if isinstance(name_or_bones, str) else dict(name_or_bones or {})
    want.update(extra or {})
    for b in BASE_BONES:
        want.setdefault(b, (0, 0, 0))
    rig.pose(a, f, bones=want)


def cycle(a, f0, f1, p0, p1, period=12, leg=50, arm=55, lean=-14, bob=0.25, extra=None, path=None, stairs=0):
    """Run/walk via anim_library_v11.r6_locomotion_cycle: double-frequency stride bounce, 4-key passing poses,
    +-10 deg torso counter-twist, dynamic forearm swing, tread-locked stairs (`stairs` = riser count).
    Leg arc stays <= 58 deg and bounce <= 0.22 studs (cinema gate FLOOR_FLOAT 0.58)."""
    pts = [tuple(p) for p in (path or (p0, p1))]
    AL.r6_locomotion_cycle(a, pts, f0, f1, period=period, leg_deg=min(leg, 58), arm_deg=arm, bob_amp=min(bob, 0.22),
                           lean_deg=abs(lean), stair_steps=stairs, extra=extra)


def living(sc, a, f0, f1, min_hold=30):
    """add_living_idle over every held stretch (> min_hold frames, same pose at both ends) of a in [f0, f1],
    so nobody freezes > 1 s. Moving stretches (pose A -> B) are left untouched: the idle layer would flatten them."""
    ad = a.animation_data
    if not (ad and ad.action):
        return
    keys = sorted({int(k.co.x) for fc in fcurves_of(ad.action, a) if fc.data_path.startswith("pose.bones")
                   for k in fc.keyframe_points if f0 <= k.co.x <= f1} | {f0, f1})
    for ka, kb in zip(keys, keys[1:]):
        if kb - ka <= min_hold:
            continue
        sc.frame_set(ka); pa = [tuple(pb.rotation_euler) for pb in a.pose.bones]
        sc.frame_set(kb); pb_ = [tuple(pb.rotation_euler) for pb in a.pose.bones]
        if max(abs(x - y) for p, q in zip(pa, pb_) for x, y in zip(p, q)) > 1e-3:
            continue
        sc.frame_set(ka)
        AL.add_living_idle(a, ka + 1, kb - 1)


def faces(owner, f0, f1, cues, at=None):
    if not cues:
        return
    times = at or [f0 + round(i * (f1 - f0) / len(cues)) for i in range(len(cues))]
    for c, f in zip(cues, times):
        H.set_face(owner, c, f)


# ---------------------------------------------------------------- cameras
def camera(sid, p0, t0, p1, t1, lens=35, shake=None, mid=None):
    """Shot camera Cam## (+ look-at empty). Keys only at the shot's own first/last frame (+ optional mid key)."""
    s = SHOTS[sid]; f0, f1 = s["start_frame"], s["end_frame"]
    cam = bpy.data.objects.new(f"Cam{sid:02d}", bpy.data.cameras.new(f"Cam{sid:02d}"))
    tgt = bpy.data.objects.new(f"Cam{sid:02d}_tgt", None)
    for o in (cam, tgt):
        bpy.context.scene.collection.objects.link(o)
    cam.data.lens, cam.data.clip_start, cam.data.clip_end = lens, 0.1, 1500
    c = cam.constraints.new("TRACK_TO"); c.target, c.track_axis, c.up_axis = tgt, "TRACK_NEGATIVE_Z", "UP_Y"
    keys = [(f0, p0, t0)] + ([(mid[0], mid[1], mid[2])] if mid else []) + [(f1, p1, t1)]
    for f, p, t in keys:
        cam.location = p; cam.keyframe_insert("location", frame=f)
        tgt.location = t; tgt.keyframe_insert("location", frame=f)
    if shake:                                       # (frame, frames, studs): damped impact shake via fcurve noise
        for fc in fcurves_of(cam.animation_data.action, cam):
            for fr, length, amp in shake:
                m = fc.modifiers.new("NOISE")
                m.scale, m.strength, m.phase = 1.6, amp, fr * 0.37 + fc.array_index * 11
                m.use_restricted_range, m.frame_start, m.frame_end = True, fr, fr + length
                m.blend_in, m.blend_out = 0, length * 0.7
    mk = bpy.context.scene.timeline_markers.new(f"S{sid:02d}", frame=f0)
    mk.camera = cam
    return cam


# ---------------------------------------------------------------- build
def build():
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    sc = setup_scene(bpy.context.scene, samples=10)
    sc.eevee.use_raytracing = False                       # fast-render pass (owner-approved)
    sc.frame_start, sc.frame_end = 0, STORY["render_specs"]["total_frames"] - 1
    sc.render.use_motion_blur = False
    setup_compositor_nodes(sc, glare_threshold=1.8, glare_mix=-0.75, sat=1.18)
    world = W.build(sc)

    names = ["Kova", "Mom", "Mrs_Finch", "Bully", "Cyclist", "Guard", "Mayor", "Torch1", "Torch2", "Torch3",
             "Kid1", "Kid2", "Kid3", "Kid4"] + [f"Town{i}" for i in range(1, 15)]
    A = {}
    for i, n in enumerate(names):
        a = H.make_hero(n, loc=PARK + Vector((i * 6, 0, 0)))
        if a.scale.x != 1:
            rig.plant_on_ground(a)
        a["z0"] = a.location.z
        A[n] = a
    # V11 stylized cat: matte fur (emit 0), Z=0 perch anchor seated flush on the lamp hood
    cat = W.fit(HP.build_stylized_cat("Orange_Cat", location=world["lamp_top"]), 2.4, axis=(2,))
    cat.location.z -= 0.25                                         # seat on the hood, not the finial tip
    CS = cat.scale.x
    cat_head, cat_tail = bpy.data.objects["Orange_Cat_Head"], bpy.data.objects["Orange_Cat_Tail"]
    kova = A["Kova"]
    pebble = H.make_pebble()
    prism = W.fit(HP.build_faceted_prism("Prism"), 0.62)          # beveled transmissive crystal (V10 size)
    kid_prisms = [W.fit(HP.build_faceted_prism(f"KidPrism{i}"), 0.62) for i in range(5)]
    prism_bsdf = next(n for n in bpy.data.materials["Prism_CrystalGlassMat"].node_tree.nodes if n.type == "BSDF_PRINCIPLED")

    def cat_idle(f0, f1):
        """Subtle head tilt + tail curl sway so the cat never freezes on camera."""
        for i, f in enumerate(range(f0, f1 + 1, 18)):
            s = math.sin(i * 1.3)
            cat_head.rotation_euler = (math.radians(3 * s), 0, math.radians(7 * math.sin(i * 0.7)))
            cat_head.keyframe_insert("rotation_euler", frame=f)
            cat_tail.rotation_euler = (0, 0, math.radians(14 * math.sin(i * 1.9)))
            cat_tail.keyframe_insert("rotation_euler", frame=f)
    staged = {}                       # sid -> set of actors used (others parked)

    def stage(sid, n, f, xyz, yaw):
        place(A[n], f, xyz, yaw); staged.setdefault(sid, set()).add(n)

    def fr(sid):
        return SHOTS[sid]["start_frame"], SHOTS[sid]["end_frame"]

    def cue(sid, who):
        return SHOTS[sid]["face_cues_constant"].get(who, [])

    def hand(a, f, side="R"):
        sc.frame_set(f)
        return H.hand_pos(a, side)

    def hold_at(ob, f0, f1, a, side="R", off=(0, 0.25, 0)):
        """Key a loose prop to a hand at f0 and f1 (+ a mid key) so it rides the hand through the shot."""
        for f in (f0, (f0 + f1) // 2, f1):
            p = (hand(a, f, "R") + hand(a, f, "L")) / 2 if side == "RL" else hand(a, f, side)
            ob.location = p + Vector(off); ob.keyframe_insert("location", frame=f)

    # ---------------- ACT 1 ----------------
    # 01 hook: crane pull-back from Kova at the ridge railing out through the lantern ring
    f0, f1 = fr(1); K1 = (-31.0, 8.0, 0)
    camera(1, (-26.0, 10.5, 5.6), (-34, 5, 6.5), (-20.5, 15.5, 6.5), (-48, -2, 10), lens=24)   # ends under the lantern ring
    stage(1, "Kova", f0, K1, math.radians(90)); place(kova, f0 + 30, K1, math.radians(90))
    place(kova, f0 + 45, K1, yaw_to(K1, (-26, 10.5))); place(kova, f1, K1, yaw_to(K1, (-20, 15)))
    key_pose(kova, f0, "idle"); key_pose(kova, f0 + 70, "idle", {"Head": (6, 0, 0)}); key_pose(kova, f1, "idle")
    faces(kova, f0, f1, cue(1, "Kova"))
    for i, n in enumerate(("Town1", "Town2", "Town3", "Town4")):
        p = (-22 + i * 2.6, 2 + (i % 2) * 3, 0)
        stage(1, n, f0, p, math.radians(90)); place(A[n], f1, p, math.radians(90))
        key_pose(A[n], f0, "look_up"); key_pose(A[n], f1, "look_up"); faces(A[n], f0, f1, ["happy_idle"])

    # 02 push past the cliff edge toward the silver fog wall; guard shudders back
    f0, f1 = fr(2)
    camera(2, (-22, 20, 6), (-90, 10, 14), (-27, 16, 5), (-140, 4, 20), lens=24)
    for n, p in (("Guard", (-30.5, 15.0, 0)), ("Kova", (-31.0, 13.2, 0))):
        stage(2, n, f0, p, yaw_to(p, (-22, 20)))
    place(A["Guard"], f1, (-29.0, 15.6, 0), yaw_to((-29.0, 15.6), (-27, 16)))      # shudders back from the fog
    place(kova, f1, (-31.0, 13.2, 0), yaw_to((-31, 13.2), (-27, 16)))
    key_pose(A["Guard"], f0, "idle"); key_pose(A["Guard"], f0 + 70, "scared", {"Uppertorso": (14, 0, 0)}); key_pose(A["Guard"], f1, "scared")
    key_pose(kova, f0, "idle"); key_pose(kova, f1, "idle", {"Head": (-6, 0, 0)})
    faces(A["Guard"], f0, f1, cue(2, "Guard")); faces(kova, f0, f1, cue(2, "Kova"))

    # 03 kids leap chasing ember orbs, low tracking pan right
    f0, f1 = fr(3)
    camera(3, (-9, 29, 1.8), (-4, 44, 4), (11, 29, 1.8), (14, 38, 5), lens=26)
    orb_mat = W.mat_emit("EmberOrb", H.hexc("#FFC24A"), 8)
    for i, n in enumerate(("Kid1", "Kid2", "Kid3", "Kid4")):
        p0, p1 = (-11 + i * 3.4, 49 - i * 1.5, 0), (7 + i * 3.4, 39 - i * 1.5, 0)
        staged.setdefault(3, set()).add(n)
        cycle(A[n], f0, f1, p0, p1, period=10, leg=55, arm=62, lean=-12, bob=0.55)
        faces(A[n], f0, f1, cue(3, "Kids"))
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.3, location=(0, 0, 0)); o = bpy.context.object
        o.name = f"EmberOrb{i}"; o.data.materials.append(orb_mat); o.visible_shadow = False
        for f, p in ((f0, (p0[0] + 3, p0[1] - 2, 5.5)), ((f0 + f1) // 2, (p1[0] - 4, p1[1] + 1, 7.2)), (f1, (p1[0] + 4, p1[1] - 3, 6))):
            o.location = p; o.keyframe_insert("location", frame=f)
        W.vis_window(o, f0, f1 + 1)

    # 04 delivery cyclist with swinging ember jar, side dolly
    f0, f1 = fr(4)
    camera(4, (-8, 38, 3.2), (-12, 47, 3.0), (16, 28, 3.2), (12, 37, 3.0), lens=30)
    # V11 delivery bicycle: spoked wheels + crankset + swinging lantern hook carrying the ember jar (Poly Haven lantern)
    bike = HP.build_delivery_bicycle("Bike")
    wheels = [bpy.data.objects["Bike_WheelFront"], bpy.data.objects["Bike_WheelRear"]]
    crank, hook = bpy.data.objects["Bike_Crankset"], bpy.data.objects["Bike_LanternHook"]
    jar = W.PBR.import_polyhaven_prop("lantern", name="PH_BikeEmberJar", location=(0, 0, 0), scale=3.57 * 0.9)
    jar.parent = hook; jar.location = (0, 0.1, -1.05)
    bpy.ops.object.light_add(type="POINT", location=(0, 0, 0)); jl = bpy.context.object
    jl.name = "BikeJarGlow"; jl.parent = hook; jl.location = (0, 0.1, -0.6)
    jl.data.energy, jl.data.color, jl.data.use_shadow, jl.data.shadow_soft_size = 120, H.lin(H.hexc("#FFB347")), False, 0.3
    cy = A["Cyclist"]; staged.setdefault(4, set()).add("Cyclist")
    p0, p1 = Vector((-12, 47, 0)), Vector((12, 37, 0)); yw = yaw_to(p0, p1)
    for f in (0, f0 - 1, f1 + 1):                              # parked outside the shot
        bike.location = PARK + Vector((0, 40, 0)); bike.rotation_euler = (0, 0, yw)
        bike.keyframe_insert("location", frame=f); bike.keyframe_insert("rotation_euler", index=2, frame=f)
    PED = 10
    AL.r6_cycle_bike(cy, bike, wheels, f0, f1, tuple(p0), tuple(p1), pedal_period=PED, wheel_radius=bike["wheel_radius"],
                     seat_offset=(0.0, -0.35, 1.35 + cy["z0"]))
    crank.rotation_mode = hook.rotation_mode = "XYZ"
    for f, r in ((f0, 0.0), (f1, -2 * math.pi * (f1 - f0) / PED)):         # crank turns once per pedal period
        crank.rotation_euler.x = r; crank.keyframe_insert("rotation_euler", index=0, frame=f)
    for i, f in enumerate(range(f0, f1 + 1, 7)):                          # jar swings on the hook, damped by inertia
        hook.rotation_euler.x = math.radians(16 * math.sin(i * 1.1) * (0.55 + 0.45 * math.exp(-i * 0.08)))
        hook.keyframe_insert("rotation_euler", index=0, frame=f)
    for fc in fcurves_of(crank.animation_data.action, crank):
        for k in fc.keyframe_points:
            k.interpolation = "LINEAR"
    faces(cy, f0, f1, cue(4, "Cyclist"))

    # 05 Mrs. Finch scratching her head, neon paint can + paw prints up the lamp pole
    f0, f1 = fr(5); FP = (13.2, 9.6, 0); cam5 = (11.5, 19.5, 4.4)
    camera(5, cam5, (13.6, 8.6, 3.6), (12.5, 15.8, 4.4), (14.2, 8.2, 3.8), lens=35)
    stage(5, "Mrs_Finch", f0, FP, yaw_to(FP, cam5)); place(A["Mrs_Finch"], f1, FP, yaw_to(FP, cam5))
    key_pose(A["Mrs_Finch"], f0, "idle"); key_pose(A["Mrs_Finch"], f0 + 14, "scratch"); key_pose(A["Mrs_Finch"], f0 + 40, "scratch", {"Lowerarm.R": (-115, 0, 0)})
    key_pose(A["Mrs_Finch"], f1, "scratch")
    faces(A["Mrs_Finch"], f0, f1, cue(5, "Mrs_Finch"))
    neon = H.solid_mat("NeonPaint", H.hexc("#FF6A00"), 0.5, emit=H.hexc("#FF6A00"), strength=0.4, coat=0)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.55, depth=1.1, location=(15.2, 10.8, 0.55)); bpy.context.object.data.materials.append(neon)
    for k in range(9):
        o = H.box("PawPrint", (0.3, 0.05, 0.26), (16 + (0.1 if k % 2 else -0.1), 6 + world["pole_r"] + 0.03, 1.2 + k * 1.1),
                  neon, bevel=0)
        o.visible_shadow = False

    # 06 fast tilt up the lamp pole to the napping neon cat
    f0, f1 = fr(6); LX, LY = W.LAMP_XY; ct = world["lamp_top"]
    camera(6, (ct.x + 1.4, ct.y + 10, ct.z - 1.5), (ct.x, ct.y, ct.z + 1.4), (ct.x + 0.5, ct.y + 7.0, ct.z + 2.2), (ct.x, ct.y, ct.z + 1.5), lens=40)
    cat_idle(f0, f1)

    # 07 crowd launches lanterns, low sweeping dolly (camera between arch and crowd, faces visible)
    f0, f1 = fr(7)
    camera(7, (-15, -15, 1.6), (0, 2, 9), (13, -15, 1.6), (0, 2, 12), lens=24)
    crowd7 = ["Kova", "Mom"][:1] + [f"Town{i}" for i in range(1, 15)] + ["Kid1", "Kid2", "Kid3", "Kid4", "Guard"]
    lan_m = W.mat_emit("HandLantern", H.hexc("#FFB347"), 6)
    for i, n in enumerate(crowd7):
        p = (1.7, -7.0, 0) if n == "Kova" else (-15 + (i % 7) * 5.0 + (i // 7) * 1.6, -3 + (i // 7) * 4.6, 0)
        stage(7, n, f0, p, yaw_to(p, (0, -15))); place(A[n], f1, p, yaw_to(p, (0, -15)))
        key_pose(A[n], f0, "idle"); key_pose(A[n], f0 + 12 + (i % 5) * 3, "lantern_up"); key_pose(A[n], f1, "lantern_up")
        faces(A[n], f0, f1, cue(7, "Kova") if n == "Kova" else cue(7, "Crowd"))
        if i % 2 == 0:
            bpy.ops.mesh.primitive_cylinder_add(vertices=8, radius=0.7, depth=1.3); o = bpy.context.object
            o.name = f"HandLantern{i}"; o.data.materials.append(lan_m); o.visible_shadow = False
            for f, z in ((f0, 7.6), (f0 + 25, 8.5), (f1, 26)):
                o.location = (p[0], p[1] + 0.8, z); o.keyframe_insert("location", frame=f)
            W.vis_window(o, f0, f1 + 1)

    # 08 low-angle tilt revealing the carved archway; townsfolk pause looking up
    f0, f1 = fr(8); K8 = (5.5, -9.0, 0); cam8 = (1.5, 6, 1.4)
    camera(8, cam8, (0, -24, 7), (0.5, 2, 1.6), (0, -24, 22.5), lens=22)
    stage(8, "Kova", f0, K8, yaw_to(K8, cam8)); place(kova, f1, K8, yaw_to(K8, (0, -24)) * 0.5 + yaw_to(K8, cam8) * 0.5)
    key_pose(kova, f0, "idle"); key_pose(kova, f1, "look_up"); faces(kova, f0, f1, cue(8, "Kova"))
    for i, n in enumerate(("Town5", "Town6", "Town7", "Town8")):
        p = (-9 + i * 4.5, -13 - (i % 2) * 2, 0)
        stage(8, n, f0, p, yaw_to(p, (0, -24))); place(A[n], f1, p, yaw_to(p, (0, -24)))
        key_pose(A[n], f0, "look_up"); key_pose(A[n], f1, "look_up")

    # 09 locked slow push-in, full lintel framed with margin (34-stud text in a ~40-stud view)
    f0, f1 = fr(9)
    camera(9, (0, 29.0, 23.0), (0, -24, 23.0), (0, 25.5, 23.0), (0, -24, 23.0), lens=24)

    # 10 eerie orbit around the porch lantern; moths lift off
    f0, f1 = fr(10); c10 = Vector(W.PORCH)
    camera(10, c10 + Vector((math.cos(math.radians(250)) * 7, math.sin(math.radians(250)) * 7, 0.8)), c10,
           c10 + Vector((math.cos(math.radians(290)) * 7, math.sin(math.radians(290)) * 7, 1.4)), c10 + Vector((0, 0, 0.6)),
           lens=30, mid=((f0 + f1) // 2, c10 + Vector((0, -7.2, 1.1)), c10))

    # 11 whip-pan from moth stream to Kova at the balcony railing, worried
    f0, f1 = fr(11); K11 = (-31.5, 18.0, 0); cam11 = (-42, 22, 7)
    camera(11, cam11, (-30, 42, 13), (-40.5, 20.8, 6.4), (-31.5, 18, 4.4), lens=32,
           mid=(f0 + 30, cam11, (-34, 36, 12)))
    stage(11, "Kova", f0, K11, yaw_to(K11, cam11)); place(kova, f1, K11, yaw_to(K11, cam11))
    key_pose(kova, f0, "idle", {"Uppertorso": (-10, 0, 0), "Head": (10, 0, 0)}); key_pose(kova, f1, "sad", {"Head": (6, 0, 0)})
    faces(kova, f0, f1, cue(11, "Kova"))

    # 12 hero medium push-in, plaza kids blasting fire sparks behind him
    f0, f1 = fr(12); K12 = (0, 4, 0); cam12 = (0.8, 15, 4.6)
    camera(12, cam12, (0, 4, 4.0), (0.5, 10.5, 4.6), (0, 4, 4.2), lens=35)
    stage(12, "Kova", f0, K12, yaw_to(K12, cam12)); place(kova, f1, K12, yaw_to(K12, cam12))
    key_pose(kova, f0, "idle"); key_pose(kova, f0 + 30, "collar"); key_pose(kova, f0 + 75, "collar", {"Head": (0, 0, 0)})
    key_pose(kova, f1, "idle")
    faces(kova, f0, f1, cue(12, "Kova"))
    spark_m = W.mat_emit("FireSpark", H.hexc("#FF7A1E"), 10)
    bpy.ops.mesh.primitive_ico_sphere_add(radius=0.12, location=PARK); spark = bpy.context.object; spark.name = "SparkInst"
    spark.data.materials.append(spark_m); spark.visible_shadow = False
    for i, n in enumerate(("Kid1", "Kid2", "Kid3")):
        p = (-5 + i * 5, -5 - (i % 2) * 2, 0)
        stage(12, n, f0, p, yaw_to(p, cam12)); place(A[n], f1, p, yaw_to(p, cam12))
        key_pose(A[n], f0, "torch_up"); key_pose(A[n], f1, "torch_up", {"Upperarm.R": (150, 0, -20)})
        faces(A[n], f0, f1, cue(12, "Plaza_Kids"))
        sc.frame_set(f0)
        me = bpy.data.meshes.new(f"SparkPt{i}"); me.from_pydata([(0, 0, 0)], [], [])     # 1-vert emitter (not a prop)
        em = bpy.data.objects.new(f"SparkEmitter{i}", me); sc.collection.objects.link(em); em.location = H.hand_pos(A[n], "R")
        ps = em.modifiers.new("sparks", "PARTICLE_SYSTEM").particle_system.settings
        ps.emit_from = "VERT"
        ps.count, ps.frame_start, ps.frame_end, ps.lifetime = 260, f0 - 20, f1, 24
        ps.normal_factor, ps.factor_random, ps.effector_weights.gravity = 4.0, 3.0, 0.4
        ps.render_type, ps.instance_object, ps.particle_size, ps.size_random = "OBJECT", spark, 1.0, 0.6
        em.show_instancer_for_render = False

    # 13 tilt down from Kova's face into his cupped hands: tiny cold ice-blue spark
    f0, f1 = fr(13); cam13 = (0.5, 9.0, 6.0)
    camera(13, cam13, (0, 4.2, 4.5), (0.4, 7.6, 5.2), (0, 5.1, 2.7), lens=40)
    stage(13, "Kova", f0, K12, yaw_to(K12, cam13)); place(kova, f1, K12, yaw_to(K12, cam13))
    key_pose(kova, f0, "cup"); key_pose(kova, f1, "cup", {"Head": (-26, 0, 0)})
    faces(kova, f0, f1, cue(13, "Kova"))
    W.vis_window(pebble, f0, f1 + 1)
    hold_at(pebble, f0, f1, kova, "RL", off=(0, 0, 0.12))

    # 14 smug bully points behind Kova
    f0, f1 = fr(14); BP = (-3.2, 0.8, 0); cam14 = (2.8, 13, 4.6)
    camera(14, cam14, (-1, 2.6, 4.2), (2.0, 10.5, 4.6), (-1, 2.6, 4.2), lens=32)
    stage(14, "Kova", f0, K12, yaw_to(K12, cam14)); place(kova, f1, K12, yaw_to(K12, cam14))
    stage(14, "Bully", f0, BP, yaw_to(BP, (1, 6))); place(A["Bully"], f1, BP, yaw_to(BP, (1, 6)))
    key_pose(kova, f0, "sad"); key_pose(kova, f1, "sad", {"Head": (-28, 0, 0)})
    key_pose(A["Bully"], f0, "idle"); antic(A["Bully"], f0 + 10, "point"); key_pose(A["Bully"], f1, "point")
    faces(kova, f0, f1, cue(14, "Kova")); faces(A["Bully"], f0, f1, cue(14, "Bully"))

    # 15 flashback: Mom kneels on the steam-train platform, gives the cracked prism
    TX = W.TRAIN_X; KP, MP = (TX - 2.4, -1.6, 0.0), (TX + 2.3, -2.2, 0.0)     # V11 station canopy deck top = z 0
    f0, f1 = fr(15); cam15a, cam15b = ((TX - 5, -11, 3.6)), ((TX + 4, -11, 3.6))
    camera(15, cam15a, ((TX, -1.8, 3.0)), cam15b, ((TX, -1.8, 3.0)), lens=35)
    stage(15, "Kova", f0, KP, yaw_to(KP, (TX + 1, -7))); place(kova, f1, KP, yaw_to(KP, (TX + 1, -7)))
    stage(15, "Mom", f0, MP, yaw_to(MP, (TX - 1, -7))); place(A["Mom"], f1, MP, yaw_to(MP, (TX - 1, -7)))
    for f in (f0, f1):
        A["Mom"].location = Vector(MP) + Vector((0, 0, A["Mom"]["z0"] - KNEEL_DROP)); A["Mom"].keyframe_insert("location", frame=f)
    key_pose(A["Mom"], f0, "kneel", P["give"]); key_pose(A["Mom"], f1, "kneel", P["give"])
    key_pose(kova, f0, "idle"); antic(kova, f0 + 50, "give"); key_pose(kova, f1, "give")
    faces(A["Mom"], f0, f1, cue(15, "Mom")); faces(kova, f0, f1, cue(15, "Kova"))
    W.vis_tree(prism, f0)
    for f, who in ((f0, A["Mom"]), (f0 + 60, A["Mom"]), (f0 + 75, kova), (f1, kova)):
        prism.location = hand(who, f, "R") + Vector((0, 0, 0.1)); prism.keyframe_insert("location", frame=f)

    # 16 close-up on Mom's face (stepped CONSTANT lip-sync) -> tilt down to the prism glint
    f0, f1 = fr(16); cam16 = ((TX + 0.2, -7.4, 3.9))
    camera(16, cam16, ((TX + 0.6, -2.0, 3.2)), ((TX + 0.1, -6.8, 3.4)), ((TX + 0.2, -1.9, 2.6)), lens=34)
    stage(16, "Mom", f0, MP, yaw_to(MP, cam16)); stage(16, "Kova", f0, KP, yaw_to(KP, (TX + 1.6, -2.2)))
    for f in (f0, f1):
        A["Mom"].location = Vector(MP) + Vector((0, 0, A["Mom"]["z0"] - KNEEL_DROP)); A["Mom"].keyframe_insert("location", frame=f)
        A["Mom"].rotation_euler.z = yaw_to(MP, cam16); A["Mom"].keyframe_insert("rotation_euler", index=2, frame=f)
    place(kova, f1, KP, yaw_to(KP, (TX + 1.6, -2.2)))
    key_pose(A["Mom"], f0, "kneel", P["hug"]); key_pose(A["Mom"], f1, "kneel", P["hug"])
    key_pose(kova, f0, "give"); key_pose(kova, f1, "give")
    # V11 zero narrator lip-sync: the line is narrator-quoted, so no mouth flapping - CONSTANT emotional beats only
    AL.snap_expression_beats(A["Mom"], [(f0, "happy_closed"), (f0 + 62, "happy_idle")], face_setter=H.set_face)
    for f in (f0, f1):
        prism.location = hand(kova, f, "R") + Vector((0, 0, 0.1)); prism.keyframe_insert("location", frame=f)

    # 17 pull-back as the train departs; Kova tucks the prism and stares after the tail-lamp
    f0, f1 = fr(17); cam17a, cam17b = (TX + 6.6, -8.3, 4.3), (TX + 11.5, -15, 7.0)
    cam17a, cam17b = (TX - 1.5, -13.0, 4.6), (TX - 1.0, -14.5, 5.0)     # Kova left third, lit carriage centre-right
    camera(17, cam17a, (TX + 1.5, 2.0, 3.2), cam17b, (TX + 3.5, 3.0, 3.4), lens=22)
    k17 = (TX + 2.0, -8.0)                                                      # 3/4 face toward camera + train
    stage(17, "Kova", f0, KP, yaw_to(KP, k17)); place(kova, f1, KP, yaw_to(KP, k17))
    key_pose(kova, f0, "idle"); antic(kova, f0 + 8, "wave")                    # V11 face-clear 3/4 wave
    for j, f in enumerate(range(f0 + 18, f1 - 4, 10)):                          # small goodbye waves
        key_pose(kova, f, "wave", {"Upperarm.R": (28 + 22 * (j % 2), 0, -170)})
    key_pose(kova, f1, "wave")
    faces(kova, f0, f1, cue(17, "Kova"))
    for o in [prism] + list(prism.children_recursive):
        o.hide_render = True; o.keyframe_insert("hide_render", frame=f0 + 26); W._constant(o)

    # ---------------- ACT 2 (storm flip on the cut at 1806) ----------------
    f0, f1 = fr(18); K18 = (-31.0, 8.0, 0); cam18 = (-25.5, 9.5, 1.5)
    camera(18, cam18, (-33, 6, 16), cam18, (-31, 8, 4.4), lens=24, shake=[(1861, 24, 0.35)],
           mid=(1858, cam18, (-32, 7, 9)))
    stage(18, "Kova", f0, K18, yaw_to(K18, cam18)); place(kova, f1, K18, yaw_to(K18, cam18))
    key_pose(kova, f0, "look_up"); key_pose(kova, 1858, "look_up"); antic(kova, 1864, "shield", base="look_up"); key_pose(kova, f1, "shield")
    faces(kova, f0, f1, cue(18, "Kova"), at=[f0])

    f0, f1 = fr(19)
    camera(19, (-26, 14, 8), (-34, 6, 20), (-4, 52, 58), (-70, -20, 70), lens=24)
    stage(19, "Kova", f0, K18, yaw_to(K18, (-26, 14))); place(kova, f1, K18, yaw_to(K18, (-26, 14)))
    key_pose(kova, f0, "scared"); key_pose(kova, f1, "scared", {"Head": (20, 0, 0)})
    faces(kova, f0, f1, cue(19, "Kova"))

    f0, f1 = fr(20); cam20 = (-24.5, 16, 2.0)
    camera(20, cam20, (-60, 8, 9), (-23, 19, 1.6), (-60, 8, 13), lens=22)
    for i, n in enumerate(("Kova", "Guard", "Town1", "Town2")):
        p0 = (-31.0, 2 + i * 5.2, 0); p1 = (-28.0, 2.6 + i * 5.2, 0)
        stage(20, n, f0, p0, yaw_to(p0, cam20)); place(A[n], f1, p1, yaw_to(p1, cam20))
        key_pose(A[n], f0, "scared"); key_pose(A[n], f0 + 40, "shield"); key_pose(A[n], f1, "scared")
        faces(A[n], f0, f1, cue(20, "Kova") if n == "Kova" else cue(20, "Guards"))

    f0, f1 = fr(21); cam21 = (0.5, 20, 4.4)
    camera(21, cam21, (0, 6, 5.0), (0.3, 14.5, 4.6), (0, 6, 5.6), lens=30, shake=[(2230, 20, 0.22)])
    for i, n in enumerate(("Torch1", "Torch2", "Torch3")):
        p = (-5 + i * 5, 6.0 - (i % 2) * 1.2, 0)
        stage(21, n, f0, p, yaw_to(p, cam21)); place(A[n], f1, p, yaw_to(p, cam21))
        key_pose(A[n], f0, "idle"); key_pose(A[n], f0 + 14 + i * 3, "torch_up"); key_pose(A[n], 2229, "torch_up")
        key_pose(A[n], 2240, "scared"); key_pose(A[n], f1, "scared")
        faces(A[n], f0, f1, cue(21, "Torch_Keepers"), at=[f0, 2230])
    for i in (1, 2, 3):                                     # flames die on HISS (74.32 s)
        fl = bpy.data.objects[A[f"Torch{i}"]["torch_flame"]]
        W.vis_window(fl, 0, 2230)

    f0, f1 = fr(22); MYP = (-1.5, 15.5, 0); cam22b = (2.5, 24, 6.0)
    camera(22, (8, 32, 17), (-4, 12, 5), cam22b, (-3, 13.5, 5), lens=28)
    stage(22, "Mayor", f0, MYP, yaw_to(MYP, cam22b)); place(A["Mayor"], f1, MYP, yaw_to(MYP, cam22b))
    key_pose(A["Mayor"], f0, "idle"); key_pose(A["Mayor"], 2333, "idle"); antic(A["Mayor"], 2340, "arms_up"); key_pose(A["Mayor"], f1, "arms_up")
    faces(A["Mayor"], f0, f1, cue(22, "Mayor"))

    f0, f1 = fr(23)
    camera(23, (-3, 30, 4.6), (2, 44, 4.5), (15, 30, 4.6), (14, 42, 5.0), lens=30)
    for i, n in enumerate(("Town3", "Town4", "Town5", "Town6", "Town7")):
        p = (-1 + i * 4.0, 42.5 + (i % 2) * 1.5, 0)
        stage(23, n, f0, p, yaw_to(p, (p[0], 30))); place(A[n], f1, p, yaw_to(p, (p[0], 30)))
        key_pose(A[n], f0, "idle"); key_pose(A[n], f1, "idle", {"Head": (0, 10 * (1 if i % 2 else -1), 0)})
        faces(A[n], f0, f1, cue(23, "Townsfolk"))

    # 24 front tracking push: Kova sprints to the gate and skids onto his knees, rubbing the river glass
    f0, f1 = fr(24); GK = (0, -10.5, 0)
    camera(24, (0.5, -14.0, 4.2), (0, 6, 3.6), (0.6, -17.5, 2.8 + KD), (0, -10.5, 2.2 + KD), lens=32)
    staged.setdefault(24, set()).add("Kova")
    cycle(kova, f0, f0 + 54, (0, 9, 0), (0, -9.0, 0), period=10, leg=60, arm=65, lean=-20, bob=0.45)
    for f, p in ((f0 + 66, GK), (f1, GK)):
        kova.location = Vector(p) + Vector((0, 0, kova["z0"] - KNEEL_DROP)); kova.keyframe_insert("location", frame=f)
        kova.rotation_euler.z = math.pi; kova.keyframe_insert("rotation_euler", index=2, frame=f)
    for i, f in enumerate(range(f0 + 66, f1 + 1, 4)):
        key_pose(kova, f, "kneel", {**P["kneel_cup"], "Lowerarm.R": (-35 - 16 * (i % 2), 0, 0), "Lowerarm.L": (-35 - 16 * ((i + 1) % 2), 0, 0)})
    faces(kova, f0, f1, cue(24, "Kova"))
    W.vis_window(pebble, f0 + 60, 2745)

    # 25 ultra-tight on cupped hands: one pale-blue spark blinks (88.30 s) and dies
    f0, f1 = fr(25); cam25 = (0.2, -13.0, 2.9)
    camera(25, (0.2, -14.6, 2.7 + KD), (0, -11.9, 1.6 + KD), (0.1, -13.9, 2.3 + KD), (0, -11.9, 1.5 + KD), lens=50, shake=[(2649, 10, 0.05)])
    place(kova, f0, (0, -10.5, -KNEEL_DROP), math.pi); place(kova, f1, (0, -10.5, -KNEEL_DROP), math.pi); staged.setdefault(25, set()).add("Kova")
    key_pose(kova, f0, "kneel", P["kneel_cup"]); key_pose(kova, f1, "kneel", P["kneel_cup"])
    faces(kova, f0, f1, cue(25, "Kova"))
    glow = bpy.data.materials[pebble["glow_mat"]].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    W.sock_keys(glow, ((0, 4.0), (f0, 0.6), (2649, 30.0), (2656, 8.0), (2664, 0.0), (3150, 4.0), (3240, 40.0)))
    hold_at(pebble, f0, f1, kova, "RL", off=(0, 0, 0.12))

    f0, f1 = fr(26)
    camera(26, (1.6, -15.5, 3.6 + KD), (0, -10.5, 3.0 + KD), (1.2, -14.5, 1.6 + KD), (0, -11.5, 0.2), lens=35)
    place(kova, f0, (0, -10.5, -KNEEL_DROP), math.pi); place(kova, f1, (0, -10.5, -KNEEL_DROP), math.pi); staged.setdefault(26, set()).add("Kova")
    kns = {**P["sad"], "Upperarm.R": (10, 0, -16), "Upperarm.L": (10, 0, 16)}      # arms clear the raised thigh
    key_pose(kova, f0, "kneel", kns); key_pose(kova, f1, "kneel", kns)
    faces(kova, f0, f1, cue(26, "Kova"))
    tm, _ = W.mat_volume("TendrilFog", H.hexc("#D5DCE4"), 0.35, emit=0.05)
    td = W.volume_obj("FogTendril", (8, 4.4, 1.4), (0, -11.5, 0.4), tm, noise=0.5, ball=True, res=40)
    for f, x in ((f0, 3.5), (f1, 0.4)):
        td.location.x = x; td.keyframe_insert("location", index=0, frame=f)
    W.vis_window(td, f0, f1 + 1)

    # ---------------- ACT 3 ----------------
    f0, f1 = fr(27); cam27 = (0.3, -15, 3.4 + KD)
    camera(27, cam27, (0, -10.4, 3.6 + KD), (0.2, -14.6, 3.0 + KD), (2.5, -13, 0.1), lens=40, mid=(f0 + 40, cam27, (0, -10.4, 3.5 + KD)))
    place(kova, f0, (0, -10.5, -KNEEL_DROP), math.pi); place(kova, f1, (0, -10.5, -KNEEL_DROP), math.pi); staged.setdefault(27, set()).add("Kova")
    kn = {"Upperarm.R": (10, 0, -16), "Upperarm.L": (10, 0, 16)}
    key_pose(kova, f0, "kneel", {**kn, "Head": (4, 0, 0)}); key_pose(kova, f0 + 40, "kneel", {**kn, "Head": (6, 0, 0)}); key_pose(kova, f1, "kneel", {**kn, "Head": (-22, 0, 0)})
    faces(kova, f0, f1, cue(27, "Kova"))

    f0, f1 = fr(28)
    camera(28, (7, -22, 3.4), (4, -12, 0.0), (4.5, -15.2, 0.9), (4, -12, 0.0), lens=30)
    stage(28, "Kova", f0, (1.0, -9.5, 0), yaw_to((1, -9.5), (7, -22))); place(kova, f1, (1.0, -9.5, 0), yaw_to((1, -9.5), (7, -22)))
    key_pose(kova, f0, "idle", {"Head": (-24, 0, 0)}); key_pose(kova, f1, "idle", {"Head": (-24, 0, 0)})
    faces(kova, f0, f1, cue(28, "Kova"))
    bpy.ops.object.lightprobe_add(type="PLANE", location=(4, -12, 0.03))
    pr = bpy.context.object; pr.name = "PuddleMirrorProbe"; pr.scale = (4, 3, 1)

    # 29 bell-tower sprint up the spiral stair (22 deg lean), camera outside looking in through the open arches
    f0, f1 = fr(29); TXY = W.TOWER_XY; sp = world["stair_path"][:24]
    # STAIR_LIFT: these treads rise 0.83 per 1.15 deep, so R6 legs clip the next riser below a 1.5-stud lift (Stage 2;
    # 1.2 still clips). Floating on the stair is the builder's existing bounded qa_gate.allow for shots 29-30.
    STAIR_LIFT = 1.5
    entry, st = (TXY[0] + 1.5, TXY[1] - 6.5, 0.0), [(x, y, z + STAIR_LIFT) for x, y, z, _ in sp]   # in via the south arch
    staged.setdefault(29, set()).add("Kova")
    # flat run-in, then a tread-locked climb on the steps alone (uniform step spacing <-> stair_tread_z); the split
    # frame is a whole number of strides so the stride phase carries over
    l_in = (Vector(st[0]) - Vector(entry)).length
    l_st = sum((Vector(st[i + 1]) - Vector(st[i])).length for i in range(len(st) - 1))
    fa = f0 + max(10, 10 * round((f1 - f0) * l_in / (l_in + l_st) / 10))
    cycle(kova, f0, fa, None, None, period=10, leg=26, arm=65, lean=-22, bob=0.3, path=[entry, st[0]])
    cycle(kova, fa, f1, None, None, period=10, leg=26, arm=65, lean=-22, bob=0.3, path=st, stairs=len(st) - 1)
    pillars = [Vector((TXY[0] + sx * 6.5, TXY[1] + sy * 6.5)) for sx in (-1, 1) for sy in (-1, 1)]

    def clear_view(c, h):
        """2D clearance from the corner pillars + no crossing of the z13 / z26 stone bands at the wall line."""
        a2, b2 = Vector(c[:2]), Vector(h[:2])
        for pc in pillars:
            t = max(0.0, min(1.0, (pc - a2).dot(b2 - a2) / (b2 - a2).length_squared))
            if (a2 + (b2 - a2) * t - pc).length < 2.8:
                return False
        for t in [i / 40 for i in range(41)]:
            q = Vector(c).lerp(Vector(h), t)
            if max(abs(q.x - TXY[0]), abs(q.y - TXY[1])) > 5.7 and max(abs(q.x - TXY[0]), abs(q.y - TXY[1])) < 7.3 \
                    and (11.9 < q.z < 14.1 or 24.9 < q.z < 27.1):
                return False
        return True
    # V11: sparse clear-view samples -> one continuous spline orbit with f0-1 velocity pre-roll (no 3-frame teleports)
    hidden = set()                                   # render-hidden VFX (rainbow beams) can't block the view
    for f in range(f0, f1 + 1, 5):
        sc.frame_set(f); hidden |= {o.name for o in bpy.data.objects if o.hide_render}
    ign = [kova.name] + [o.name for o in kova.children_recursive] + sorted(hidden)
    from engine import qa_gate
    sc.frame_set((f0 + f1) // 2); bvh29 = qa_gate.world_bvh("Kova_")     # the Stage 2 face-LOS rays, used for picking

    def face_ok(c):
        hf, cp = rig.head_frame(kova), Vector(c)
        for uu, vv in qa_gate.LOS_PTS:
            d = hf["face_pt"](uu, vv) - cp
            if bvh29.ray_cast(cp, d.normalized(), d.length - 0.1)[0] is not None:
                return False
        return True
    for n in (13, 17, 25, 33):                       # densify the clear-view samples until the spline LOS is clean
        cam_pts, look_pts = [], []
        for k in range(n):
            f = f0 + round(k * (f1 - f0) / (n - 1))
            sc.frame_set(f); h = rig.head_world(kova)
            base = math.atan2(h.y - TXY[1], h.x - TXY[0])
            best = None
            for off in sorted(range(25, 86, 5), key=lambda d: abs(d - 55)):     # 3/4 face lead, nearest 55 deg clear
                for dz in (3.4, 2.2, 4.6):                 # above the parapet, looking down onto the treads
                    th = base + math.radians(off)
                    c = (TXY[0] + math.cos(th) * 13, TXY[1] + math.sin(th) * 13, h.z + dz)
                    if clear_view(c, h) and face_ok(c):
                        best = c; break
                if best:
                    break
            cam_pts.append(best or (TXY[0] + math.cos(base + 1.0) * 13, TXY[1] + math.sin(base + 1.0) * 13, h.z + 3.4))
            look_pts.append(tuple(h))
        cam29, tgt29 = AL.build_spline_camera("Cam29", cam_pts, look_pts, f0, f1, lens=26, marker_name="S29")
        occ = AL.check_camera_los(cam29, tgt29, f0, f1, step=5, ignore_names=ign)
        print("CAM29_LOS", n, "samples:", "clear" if not occ else f"{len(occ)} blocked: {occ[:4]}")
        if not occ or n == 33:
            break
        sc.timeline_markers.remove(sc.timeline_markers["S29"])
        for o in (cam29, tgt29):
            bpy.data.objects.remove(o)
    faces(kova, f0, f1, cue(29, "Kova"))

    # 30 heroic push around Kova's outstretched arms: pebble spark pressed into the prism crack
    # Kova faces the open south arch (-Y); the ember hangs at his right; camera arcs outside the arch (pillars at x+-5)
    f0, f1 = fr(30); KT = (TXY[0], TXY[1] - 3.7, 30.3); ang0 = math.pi
    camera(30, (TXY[0] - 3.5, TXY[1] - 10.5, 33.0), (KT[0], KT[1], 34.6), (TXY[0] + 2.5, TXY[1] - 7.4, 34.0),
           (KT[0], KT[1], 35.0), lens=30, mid=((f0 + f1) // 2, (TXY[0] - 0.3, TXY[1] - 9.0, 33.4), (KT[0], KT[1], 34.8)))
    place(kova, f0, KT, ang0); place(kova, f1, KT, ang0); staged.setdefault(30, set()).add("Kova")
    key_pose(kova, f0, "hold_prism"); key_pose(kova, 3238, "hold_prism", {"Uppertorso": (-14, 0, 0)})
    key_pose(kova, 3246, "hold_prism", {"Upperarm.R": (150, 0, 4), "Upperarm.L": (150, 0, -4)}); key_pose(kova, f1, "hold_prism", {"Upperarm.R": (150, 0, 4), "Upperarm.L": (150, 0, -4)})
    faces(kova, f0, f1, cue(30, "Kova"), at=[f0, 3240])
    W.vis_tree(prism, f0, f1 + 1)
    W.vis_window(pebble, f0, f1 + 1)
    hold_at(prism, f0, f1, kova, "R", off=(0.4, 0.3, 0.3))
    hold_at(pebble, f0, f1, kova, "L", off=(-0.4, 0.3, 0.3))
    pm = prism_bsdf.inputs["Emission Strength"]
    W.sock_keys(pm, ((0, 0.6), (f0, 0.6), (3238, 4.0), (3246, 60.0), (3282, 8.0)))

    # 31 FWOOSH: snap zoom-out from the square puddle hub as the lance splits; crowd awe
    f0, f1 = fr(31); hub = (4, -12, 0)
    camera(31, (10, 2, 5), (4, -12, 3), (32, 44, 42), (2, -8, 8), lens=24, shake=[(3282, 20, 0.6)])
    for i, n in enumerate(["Town%d" % k for k in range(1, 9)]):
        a = math.radians(i * 45 + 20); p = (hub[0] + math.cos(a) * 9, hub[1] + math.sin(a) * 9, 0)
        stage(31, n, f0, p, yaw_to(p, (10, 2))); place(A[n], f1, p, yaw_to(p, (10, 2)))
        key_pose(A[n], f0, "shield"); key_pose(A[n], f0 + 18, "look_up"); key_pose(A[n], f1, "look_up")
        faces(A[n], f0, f1, cue(31, "Crowd"))

    f0, f1 = fr(32)
    camera(32, (10, 70, 30), (-20, 0, 20), (40, 150, 150), (-30, -10, 30), lens=22)

    # 33 golden sunrise: crowd hugs and cheers, Kova raises his arms
    f0, f1 = fr(33); K33 = (0, 2, 0)
    camera(33, (-9, 15, 4.4), (0, 2, 4.2), (9, 15, 4.4), (0, 2, 4.4), lens=30)
    stage(33, "Kova", f0, K33, yaw_to(K33, (0, 15))); place(kova, f1, K33, yaw_to(K33, (0, 15)))
    key_pose(kova, f0, "idle"); antic(kova, f0 + 10, "cheer"); key_pose(kova, f1, "cheer", {"Head": (14, 0, 0)})
    faces(kova, f0, f1, cue(33, "Kova"))
    for i, n in enumerate(["Town%d" % k for k in range(1, 13)] + ["Mrs_Finch", "Cyclist"]):
        p = (-15 + (i % 7) * 5.0, -3 - (i // 7) * 5.0, 0)
        stage(33, n, f0, p, yaw_to(p, (0, 15))); place(A[n], f1, p, yaw_to(p, (0, 15)))
        key_pose(A[n], f0, "cheer" if i % 3 else "hug"); key_pose(A[n], f1, "cheer" if i % 3 else "hug", {"Head": (10, 0, 0)})
        faces(A[n], f0, f1, cue(33, "Crowd"))

    # 34 callback: cat stretches and blinks awake on the lamp
    f0, f1 = fr(34)
    camera(34, (ct.x - 1.2, ct.y + 9.5, ct.z - 1.0), (ct.x, ct.y, ct.z + 1.4), (ct.x - 0.4, ct.y + 6.8, ct.z + 2.2), (ct.x, ct.y, ct.z + 1.5), lens=40)
    cat_idle(f0, f1)
    for f, s in ((f0, (1, 1, 1)), (f0 + 30, (1, 1.18, 0.9)), (f0 + 48, (1, 1, 1)), (f1, (1, 1, 1))):   # stretch awake
        cat.scale = [CS * v for v in s]; cat.keyframe_insert("scale", frame=f)
    for f, x in ((f0, -14), (f0 + 30, 10), (f0 + 48, 0)):                                           # head lifts up
        cat_head.rotation_euler.x = math.radians(x); cat_head.keyframe_insert("rotation_euler", index=0, frame=f)

    f0, f1 = fr(35)
    camera(35, (0, 29.0, 23.0), (0, -24, 23.0), (0, 25.5, 23.0), (0, -24, 23.0), lens=24)

    # 36 final pull-back crane: Kova leads laughing kids out of the archway carrying prisms
    f0, f1 = fr(36)
    camera(36, (0.5, 6, 4.2), (0, -14, 4.0), (2, 34, 24), (0, -16, 8), lens=26)
    for i, n in enumerate(("Kova", "Kid1", "Kid2", "Kid3", "Kid4")):
        p0 = ((i - 2) * 4.2, -22 - (i > 0) * 2.5, 0); p1 = ((i - 2) * 4.4, -4 - (i > 0) * 2.5, 0)
        staged.setdefault(36, set()).add(n)
        cycle(A[n], f0, f1, p0, p1, period=12, leg=40, arm=24, lean=-10, bob=0.4,          # gentle carry stroll
              extra={"Upperarm.R": (165, 0, -10), "Lowerarm.R": (0, 0, 0),         # prisms held high; no torso
                     "Uppertorso": (-10, 0, 0)})                                    # counter-twist (clips the raised arm)
        faces(A[n], f0, f1, cue(36, "Kova") if n == "Kova" else cue(36, "Kids"))
        kp = kid_prisms[i]; W.vis_tree(kp, f0)
        for f in range(f0, f1 + 1, 6):
            kp.location = hand(A[n], f, "R") + Vector((0, 0.3, 0.3)); kp.keyframe_insert("location", frame=f)

    # ---------------- V11 living idle: no staged character holds a frozen pose > 1 s ----------------
    for sid, names_ in staged.items():
        for n in names_:
            living(sc, A[n], *fr(sid))

    # ---------------- park + hide everyone not staged (CONSTANT hide_render on rig and all its children) ----------------
    for sid, s in SHOTS.items():
        for n, a in A.items():
            if n not in staged.get(sid, set()):              # parked 5000 studs out (beyond every camera's clip_end)
                for f in (s["start_frame"], s["end_frame"]):
                    a.location = PARK + Vector((list(A).index(n) * 6, 0, a["z0"])); a.keyframe_insert("location", frame=f)
                    key_pose(a, f, "idle")
    from engine import qa_gate
    qa_gate.allow("Cyclist_rig: floating*", frames=fr(4))           # seated on the bike, feet on the pedals
    qa_gate.allow("Kova_rig: floating*", frames=(fr(29)[0], fr(30)[1]))  # on the tower stairs / bell platform
    for o in list(A.values()) + [bike]:
        if o.animation_data and o.animation_data.action:
            for fc in fcurves_of(o.animation_data.action, o):
                if fc.data_path in ("location", "rotation_euler"):
                    for k in fc.keyframe_points:
                        k.interpolation = "LINEAR"
    sc.frame_set(0)
    return sc, A


NO_ACTOR = {6, 9, 10, 32, 34, 35}           # compiled "allow_no_actor": cat / sign / lantern / aerial shots
TIGHT = {13, 16, 25, 26, 27}                # compiled "allow_tight_crop": dramatic macro close-ups
PREFER = {2: ["Guard", "Kova"], 3: ["Kid1", "Kid2", "Kid3", "Kid4"], 4: ["Cyclist"], 5: ["Mrs_Finch"], 6: ["Mrs_Finch"],
          14: ["Bully", "Kova"], 15: ["Mom", "Kova"], 16: ["Mom"], 21: ["Torch2", "Torch1", "Torch3"], 22: ["Mayor"],
          23: ["Town5", "Town3", "Town4", "Town6", "Town7"], 31: ["Town%d" % i for i in range(1, 9)],
          32: ["Town%d" % i for i in range(1, 9)], 34: ["Mrs_Finch"]}


def frame_and_compile(sc, A):
    """Lead + shot type + aim, using engine/qa_gate's own ndc / world_bvh / LOS points (read-only reuse).
    type: visible height at the lead <= 5.6 studs -> close_up (< 4) / medium, else wide (full-body framing).
    close/medium: target re-aimed at every target key (+ mid) so the eye sits at (u 0.5, v 0.36).
    wide: target nudged only if the lead's eye leaves the frame. Prints one FRAME row per shot."""
    from engine import qa_gate
    from engine.story_compiler import NDC
    shots = []
    for sid, s in SHOTS.items():
        f0, f1 = s["start_frame"], s["end_frame"]; mid = (f0 + f1) // 2
        cam, tgt = bpy.data.objects[f"Cam{sid:02d}"], bpy.data.objects[f"Cam{sid:02d}_tgt"]
        vfov = 2 * math.atan(18 / cam.data.lens)
        sc.frame_set(mid)
        if sid in NO_ACTOR:
            print(f"FRAME {sid:02d} no_actor")
            shots.append({"index": sid, "start": f0, "end": f1, "type": "wide", "speaker": None, "allow_no_actor": True,
                          "line": s["spoken_beat"]})
            continue
        staged = [n for n in A if (A[n].matrix_world.translation - PARK).length > 600]
        cands = [n for n in PREFER.get(sid, []) if n in staged] + (["Kova"] if "Kova" in staged else []) + staged
        lead, los = None, None
        for n in dict.fromkeys(cands):
            hf = rig.head_frame(A[n]); u, v, z = qa_gate.ndc(sc, cam, hf["eye"])
            bvh = qa_gate.world_bvh(f"{n}_"); cp = cam.matrix_world.translation
            blocked = [1 for (uu, vv) in qa_gate.LOS_PTS
                       if bvh and bvh.ray_cast(cp, (hf["face_pt"](uu, vv) - cp).normalized(), (hf["face_pt"](uu, vv) - cp).length - 0.1)[0] is not None]
            if lead is None:
                lead, los = n, len(blocked)
            if 0 <= u <= 1 and 0 <= v <= 1 and z > 0 and not blocked:
                lead, los = n, 0
                break
        arm = A[lead]
        d = (rig.head_frame(arm)["eye"] - cam.matrix_world.translation).length
        hvis = 2 * d * math.tan(vfov / 2)
        if hvis < 4.4 and sid not in TIGHT:    # tighter than the head-top band (unless a flagged macro close-up)
            cam.data.lens *= hvis / 4.6
            vfov = 2 * math.atan(18 / cam.data.lens); hvis = 2 * d * math.tan(vfov / 2)
        typ = "close_up" if (hvis <= 4.8 or sid in TIGHT) else "medium" if hvis <= 5.6 else "wide"

        def aim_at(f, wu, wv):
            sc.frame_set(f)
            for _ in range(10):
                bpy.context.view_layer.update()
                u, v, _ = qa_gate.ndc(sc, cam, rig.head_frame(arm)["eye"])
                du, dv = u - wu, v - wv
                if abs(du) < 0.004 and abs(dv) < 0.004:
                    break
                M = cam.matrix_world; dd = (tgt.location - M.translation).length
                hv = 2 * dd * math.tan(vfov / 2)
                tgt.location = tgt.location + M.col[0].xyz * du * hv * 1080 / 1920 - M.col[1].xyz * dv * hv
            tgt.keyframe_insert("location", frame=f)

        if typ != "wide":
            keys = sorted({int(k.co.x) for fc in fcurves_of(tgt.animation_data.action, tgt) for k in fc.keyframe_points} | {mid})
            for f in keys:
                aim_at(f, 0.5, 0.36)
        else:
            sc.frame_set(mid)
            u, v, z = qa_gate.ndc(sc, cam, rig.head_frame(arm)["eye"])
            if not (0.06 <= u <= 0.94 and 0.06 <= v <= 0.9 and z > 0):
                keys = sorted({int(k.co.x) for fc in fcurves_of(tgt.animation_data.action, tgt) for k in fc.keyframe_points})
                for f in keys:
                    sc.frame_set(f)
                    uu, vv, _ = qa_gate.ndc(sc, cam, rig.head_frame(arm)["eye"])
                    aim_at(f, min(max(uu, 0.15), 0.85), min(max(vv, 0.15), 0.82))
        sc.frame_set(mid)
        hf = rig.head_frame(arm)
        u, v, _ = qa_gate.ndc(sc, cam, hf["eye"]); _, vt, _ = qa_gate.ndc(sc, cam, hf["top"])
        print(f"FRAME {sid:02d} {typ:8s} {lead:10s} u={u:.2f} v={v:.2f} vtop={vt:.2f} hvis={hvis:.1f} los_blocked={los}")
        shots.append({"index": sid, "start": f0, "end": f1, "type": typ, "speaker": lead, "line": s["spoken_beat"],
                      **({"allow_tight_crop": True} if sid in TIGHT else {})})
    out = {"episode": "ep021", "cast": {n: {} for n in A}, "ndc_bounds": NDC, "shots": shots}
    (EP / "compiled.json").write_text(json.dumps(out, indent=1), encoding="utf-8")


if __name__ == "__main__":
    sc, A = build()
    frame_and_compile(sc, A)
    # Stage 1: no Bezier key on a cut frame on any camera (the segment leaving a cut key is LINEAR)
    cuts = {s["start_frame"] for s in SHOTS.values()}
    for o in bpy.data.objects:
        if o.name.startswith("Cam") and o.animation_data and o.animation_data.action:
            for fc in fcurves_of(o.animation_data.action, o):
                for k in fc.keyframe_points:
                    if int(round(k.co.x)) in cuts:
                        k.interpolation = "LINEAR"
    sc.frame_set(0)                     # qa_gate takes each rig's baseline from the saved frame: everyone idle here
    out = EP / "renders"; out.mkdir(exist_ok=True)
    bpy.ops.wm.save_as_mainfile(filepath=str(out / "ep021.blend"))
    print("EP021_BUILD_OK", len(sc.timeline_markers), "shots")
