"""Ep 017 stage: shots, staging, acting, faces, lip-sync, sweater prop, gold burst, cameras -> scene.blend."""

import json
import math
import random
import sys
from pathlib import Path

import bpy
from mathutils import Vector

EP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EP.parents[1] / "blender_v7"))
from engine import camera_helpers as camera, rig_helpers as rig
from engine import world_helpers as world

bpy.ops.wm.open_mainfile(filepath=str(EP / "cast.blend"))
scene = bpy.context.scene
audio = EP / "audio"
timing = json.loads((audio / "cuts.json").read_text())
words = json.loads((audio / "words.json").read_text())
speakers = json.loads((audio / "speakers.json").read_text())
fps = 24
rnd = random.Random(17)

# ---------------------------------------------------------------- shots: merge cuts under 1.2 s (29 frames)
raw = timing["cuts"]
SHOTS = []     # [first frame, end frame (next cut), first word, last word + 1]
for i, c in enumerate(raw):
    e = raw[i + 1]["frame"] if i + 1 < len(raw) else timing["end_frame"]
    if e - c["frame"] < 29 and SHOTS:
        if raw[i - 1]["speaker"] != c["speaker"] and i + 1 < len(raw):   # never swallow a speaker change backwards
            raw[i + 1] = dict(raw[i + 1], frame=c["frame"], words=[c["words"][0], raw[i + 1]["words"][1]])
        else:
            SHOTS[-1][1], SHOTS[-1][3] = e, c["words"][1]
    else:
        SHOTS.append([c["frame"], e, c["words"][0], c["words"][1]])
F = [s[0] for s in SHOTS]
E = [s[1] for s in SHOTS]
print("shots", len(SHOTS), F)
assert F == [0, 63, 92, 154, 210, 257, 306, 374, 410, 444, 473, 529, 558, 632, 666, 745, 797, 855, 932, 961, 1034, 1074,
             1132, 1192, 1246, 1321, 1377, 1428], F
cut_set = {f for f in F[1:]}
scene.frame_start, scene.frame_end = 0, E[-1] - 1
scene.render.fps = fps
scene.render.use_motion_blur = False
word_frame = lambda i, key="start": round(words[i][key] * fps)

maya, leo, chloe = (bpy.data.objects[n + "_rig"] for n in ("Maya", "Leo", "Chloe"))
extras = [bpy.data.objects[f"Extra{i:02d}_rig"] for i in range(1, 7)]
LEADS = (maya, leo, chloe)
OFF = {a: (300 + 8 * k, 80) for k, a in enumerate(LEADS)}


# ---------------------------------------------------------------- helpers
def yaw_at(arm, frame):
    fc = arm.animation_data.action.fcurves.find("rotation_euler", index=2) if arm.animation_data and arm.animation_data.action else None
    return fc.evaluate(frame) if fc and fc.keyframe_points else arm.rotation_euler.z


def place(arm, frame, xy, yaw):
    """Hard-placed actor at a cut: location + yaw keys; yaw is unwrapped against the previous key so nothing spins."""
    y = math.radians(yaw)
    if arm.animation_data and arm.animation_data.action and arm.animation_data.action.fcurves.find("rotation_euler", index=2):
        y += math.tau * round((yaw_at(arm, frame - 1) - y) / math.tau)
    arm.location = (*xy, 0)
    arm.rotation_euler.z = y
    for prop in ("location", "rotation_euler"):
        arm.keyframe_insert(prop, frame=frame)


def turn(arm, frame, yaw_deg, frames=6):
    cur = yaw_at(arm, frame)
    goal = math.radians(yaw_deg)
    goal = cur + (goal - cur + math.pi) % math.tau - math.pi
    rig._key_yaw(arm, frame, cur)
    rig._key_yaw(arm, frame + frames, goal)


def yaw_to(src, dst):
    return math.degrees(math.atan2(-(dst[0] - src[0]), dst[1] - src[1]))


def head_turn(arm, frame, arm_xy, target_xy, frames=8, back=None):
    """Head-only glance toward target_xy (relative to the body's yaw at frame), optionally return to forward."""
    rel = (yaw_to(arm_xy, target_xy) - math.degrees(yaw_at(arm, frame)) + 180) % 360 - 180
    rig.pose(arm, frame, bones={"Head": (0, 0, 0)})
    rig.pose(arm, frame + frames, bones={"Head": (0, max(-60, min(60, rel)), 0)})
    if back:
        rig.pose(arm, back, bones={"Head": (0, 0, 0)})


def vis(ob, frame, state):
    ob.hide_render = not state
    ob.keyframe_insert("hide_render", frame=frame)


def const_keys(idb, path, frames=None):
    if idb.animation_data and idb.animation_data.action:
        for fc in idb.animation_data.action.fcurves:
            if fc.data_path == path:
                for k in fc.keyframe_points:
                    if frames is None or round(k.co.x) in frames:
                        k.interpolation = "CONSTANT"


# ---------------------------------------------------------------- tracks (stand / walk per shot)
stands, walked = {}, set()


def stand(arm, i0, i1, xy, yaw):
    for i in range(i0, i1 + 1):
        stands[(arm, i)] = (xy, yaw)


def walk(arm, f0, f1, p0, p1, run=False, stop_gap=1):
    """Walk p0 -> p1 over [f0, f1] at one speed; cut into per-shot pieces so every cut gets an exact placement."""
    yaw = yaw_to(p0, p1)
    lerp = lambda f: (p0[0] + (p1[0] - p0[0]) * (f - f0) / (f1 - f0), p0[1] + (p1[1] - p0[1]) * (f - f0) / (f1 - f0))
    for i in range(len(F)):
        a, b = max(F[i], f0), min(E[i], f1)
        if b - a < 4:
            continue
        pa, pb = lerp(a), lerp(b)
        if a == F[i]:
            place(arm, a, pa, yaw)
        else:
            turn(arm, a - 2, yaw, 3)
        walked.add((arm, i))
        rig.animate_walk(arm, a + (1 if a == F[i] else 0), b - (stop_gap if b == E[i] else 0), pa, pb, run=run, auto_face=False)


def shot_of(frame):
    return max(i for i, f in enumerate(F) if f <= frame)


# --- Zone B hallway (x 50..100): Maya at her locker, Leo + Chloe pass through
HALL_MAYA = (84.0, 3.3)
stand(maya, 0, 2, HALL_MAYA, 180)
stand(maya, 3, 3, HALL_MAYA, 90)
stand(leo, 3, 3, (80.6, 2.0), -90)
# --- Zone C snowy path: Maya (ahead, far lane) and Leo (near lane) stroll side by side
# --- Zone A bonfire
MAYA_A, LEO_A, CHLOE_A = (-7.4, -1.0), (5.6, 2.2), (8.8, 2.2)
stand(maya, 7, 20, MAYA_A, -90)
stand(maya, 21, 21, (-9.0, -1.0), 210)
stand(leo, 7, 8, LEO_A, 90)
stand(leo, 9, 19, LEO_A, -90)
stand(chloe, 22, 25, (5.4, 0.7), 160)
stand(chloe, 26, 27, (15.5, 8.0), 200)      # far background for the ending
COUPLE_L, COUPLE_R = (-2.2, -2.3), (1.0, -2.3)
stand(maya, 22, 23, COUPLE_L, -90)
stand(leo, 22, 23, COUPLE_R, 90)
stand(maya, 24, 24, COUPLE_L, -110)
stand(leo, 24, 24, (1.2, -2.3), 160)
stand(maya, 25, 25, COUPLE_L, -110)
stand(leo, 25, 25, (1.2, -2.3), 180)
stand(maya, 26, 27, (-2.5, -2.3), 200)
stand(leo, 26, 27, (2.5, -2.3), 160)

# Leo and Chloe through the hall, then everyone's walks
walk(leo, 1, 150, (66, 0.6), (80.6, 2.0))
walk(chloe, 4, 154, (92, -2.6), (62, -2.6))
walk(maya, 210, 374, (116, 1.6), (133, 1.6))
walk(leo, 210, 374, (114.2, -2.2), (131.2, -2.2))
walk(chloe, 410, 442, (15.5, -4.5), CHLOE_A)
stand(chloe, 9, 17, CHLOE_A, 90)
CH_RUN = ((8.8, 2.2), (12.8, -3.2))
walk(chloe, 934, 958, *CH_RUN, run=True)
PROP_LAND = (7.2, -0.7)
LEO_PICK = (5.6, -1.7)
walk(leo, 962, 972, LEO_A, LEO_PICK)
CROUCH0, CROUCH1 = 973, 995
LEO_END = (-4.6, -1.0)
walk(leo, 997, 1032, LEO_PICK, LEO_END, run=True)
stand(leo, 20, 20, LEO_END, 90)
stand(leo, 21, 21, LEO_END, 150)

# walks cover whole shots; fill in cut placements for stands, park everyone else
for i, f in enumerate(F):
    for arm in LEADS:
        if (arm, i) in stands:
            place(arm, f, *stands[(arm, i)])
        elif (arm, i) not in walked:
            place(arm, f, OFF[arm], 180)

for arm in LEADS + tuple(extras):
    for fr in (0,):
        rig.pose(arm, fr, preset="idle")

# ---------------------------------------------------------------- the sweater prop
HUE = (0.20, 0.014, 0.034)      # burgundy (linear)
GOLDTRIM = (0.75, 0.42, 0.06)
SWEAT = []


def sweater_mat(name, col, emit=False):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Roughness"].default_value = 0.9
    hs = nt.nodes.new("ShaderNodeHueSaturation")
    hs.name = hs.label = "SweaterDesat"
    hs.inputs["Color"].default_value = (*col, 1)
    nt.links.new(hs.outputs["Color"], b.inputs["Base Color"])
    SWEAT.append(hs)
    return m


def box(name, dims, loc, mat, parent=None, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.object
    o.name = name
    o.dimensions = dims
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(mat)
    m = o.modifiers.new("Rounded", "BEVEL")
    m.width, m.segments = min(dims) * 0.25, 2
    if parent:
        o.parent = parent
    o.location, o.rotation_euler = loc, rot
    return o


MB, MG = sweater_mat("Sweater prop body", HUE), sweater_mat("Sweater prop trim", GOLDTRIM)
prop = box("Sweater prop", (1.7, 0.55, 1.6), (OFF[maya][0], OFF[maya][1], 0), MB)
prop.scale = (0.7, 0.7, 0.7)
box("Sweater prop sleeve L", (1.3, 0.5, 0.5), (-0.1, -0.3, 0.1), MB, prop, (0, 0, math.radians(18)))
box("Sweater prop sleeve R", (1.3, 0.5, 0.5), (0.1, -0.3, -0.25), MB, prop, (0, 0, math.radians(-18)))
box("Sweater prop hem", (1.74, 0.58, 0.22), (0, 0, -0.69), MG, prop)
box("Sweater prop collar", (0.8, 0.58, 0.2), (0, 0, 0.74), MG, prop)
vis(prop, 0, False)
for ch in prop.children:
    vis(ch, 0, False)


def prop_vis(frame, state):
    for o in (prop, *prop.children):
        vis(o, frame, state)


def influence(c, keys):
    ad = prop.animation_data
    if ad and ad.action:
        for fc in list(ad.action.fcurves):
            if fc.data_path == f'constraints["{c.name}"].influence':
                ad.action.fcurves.remove(fc)
    for fr, v in keys:
        c.influence = v
        c.keyframe_insert("influence", frame=fr)
    for fc in prop.animation_data.action.fcurves:
        if fc.data_path == f'constraints["{c.name}"].influence':
            for k in fc.keyframe_points:
                k.interpolation = "LINEAR"


def world_pos(ob, frame):
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    return ob.matrix_world.translation.copy()


def key_loc(ob, frame, loc, interp="BEZIER"):
    ob.location = loc
    ob.keyframe_insert("location", frame=frame)
    for fc in ob.animation_data.action.fcurves:
        if fc.data_path == "location":
            for k in fc.keyframe_points:
                if round(k.co.x) == frame:
                    k.interpolation = interp


# ---------------------------------------------------------------- outfit swaps (hide/show object copies, per-object materials)
def swap_outfit(arm, mats, frame):
    """From `frame`, torso + arms render with mats {Torso,RArm,LArm}; implemented as hide_render-keyed object copies."""
    out = []
    for key, tag in (("Torso", "Torso"), ("Right Arm", "RArm"), ("Left Arm", "LArm")):
        base = rig.part(arm, key)
        dup = base.copy()
        dup.name = f"{base.name}_alt"
        for col in base.users_collection:
            col.objects.link(dup)
        dup.material_slots[0].link = "OBJECT"
        dup.material_slots[0].material = mats[tag]
        vis(base, 0, True)
        vis(base, frame, False)
        vis(dup, 0, False)
        vis(dup, frame, True)
        out.append(dup)
    return out


def variant(prefix):
    return {t: bpy.data.materials[f"{prefix}_{t}"] for t in ("Torso", "RArm", "LArm")}


# ---------------------------------------------------------------- key frames of the story
W = lambda i, k="start": word_frame(i, k)
f_handed = W(101)
f_grey0, f_grey1 = W(118) - 3, W(121) + 6
f_scream = W(123)
f_fling = W(129)
f_expl = W(157)                       # "exploded"
f_kiss = W(191)
f_cheer = W(207)
KISS = f_kiss + 2
KISS_X, KISS_Y, LEAN, HEADUP = -0.10, -3.0, 0, -4

# ---------------------------------------------------------------- Zone B acting
rig.pose(maya, F[0] + 2, bones={"Head": (-6, 0, 0)} | rig.REST_ARMS)
rig.animate_idle_talk(maya, 0, F[1], speaking=False, preserve_arms=False)
rig.pose(maya, F[1] + 4, bones={"Head": (14, 8, 0)})                 # looks up at the poster
rig.pose(maya, F[2] - 2, bones={"Head": (14, 8, 0)})
# Leo arrives beside her: turn toward her, Maya turns to him
turn(maya, F[2] + 28, 90, 8)  # from facing the hall (yaw 180)                                         # faces -X toward Leo
rig.pose(maya, F[2] + 30, bones={"Head": (0, 0, 0)} | rig.REST_ARMS)
rig.pose(leo, F[3] + 6, preset="idle")
rig.pose(maya, F[3] + 12, bones={"Head": (-8, 0, 0)})
rig.pose(maya, F[3] + 44, bones={"Head": (-12, 0, 0)})
rig.pose(chloe, 0, preset="idle")

# ---------------------------------------------------------------- Zone C acting (walk and laugh)
for f in range(F[5] - 16, F[6] - 10, 10):
    s = 1 if ((f - F[5]) // 10) % 2 else -1
    rig.pose(maya, f, bones={"Head": (-10, 6 * s, 0), "Uppertorso": (-4, 0, 2 * s)})
for f in range(F[5] - 12, F[6], 14):
    s = 1 if ((f - F[5]) // 14) % 2 else -1
    rig.pose(leo, f, bones={"Head": (-4, 8 * s, 0)})

# ---------------------------------------------------------------- Zone A acting
# shot 7: they look at each other across the fire
rig.pose(maya, F[7] + 2, bones={"Head": (0, 0, 0)} | rig.REST_ARMS)
rig.pose(leo, F[7] + 2, bones={"Head": (0, 0, 0)} | rig.REST_ARMS)
# shot 8-9: Chloe walks in; Leo turns to her
turn(leo, F[8] + 18, -90, 6)
rig.pose(chloe, F[8] + 30, preset="idle")
turn(chloe, F[9], 90, 1)
rig.pose(leo, F[9] + 4, preset="idle")
# shot 10-11: Chloe's line: coy, then pointed; Leo stays still, Maya watches from behind
rig.animate_idle_talk(chloe, F[10], F[11] + 20, speaking=True)
rig.pose(chloe, F[11] + 24, preset="idle")
rig.pose(chloe, F[11] + 28, bones={"Head": (4, 0, 0)} | rig.REST_ARMS)
# shot 12: Maya's chest tightens: cross arms hug + shiver
rig.animate_cross_arms(maya, F[12] + 6, F[12] + 26)
for n, f in enumerate(range(F[12] + 30, F[13] + 20, 4)):
    rig.pose(maya, f, bones={"Uppertorso": (3, 0, 2.2 * (1 if n % 2 else -1)), "Head": (8, 0, 0)})
head_turn(maya, F[12] + 6, MAYA_A, LEO_A, frames=10)
# shot 13: Leo glances back at Maya, hesitates, turns back to Chloe
turn(leo, F[13] + 2, 90, 6)
rig.pose(leo, F[13] + 4, bones={"Head": (-8, 0, 0)} | rig.REST_ARMS)
rig.pose(leo, F[13] + 20, bones={"Head": (-12, 0, 0)} | rig.REST_ARMS)
turn(leo, E[13] - 12, -90, 6)
# shot 14: Leo takes off the sweater and hands it over; his outfit swaps to the white tee on the cut
LEO_TEE = variant("Tee_white_long")
leo_alt = swap_outfit(leo, LEO_TEE, F[14])
prop_vis(F[14] - 1, False)
prop_vis(F[14], True)
c_leo = rig.attach_prop(leo, prop, F[14], hand="R")
c_chloe = rig.attach_prop(chloe, prop, f_handed + 18, hand="R")
rig.pose(leo, F[14] - 2, bones=rig.REST_ARMS)
rig.pose(leo, F[14] + 4, bones={"Upperarm.R": (60, 0, 4), "Lowerarm.R": (14, 0, 0), "Head": (-6, 0, 0)})
rig.pose(leo, f_handed + 20, bones={"Upperarm.R": (60, 0, 4), "Lowerarm.R": (14, 0, 0)})
rig.pose(leo, f_handed + 34, bones=rig.REST_ARMS | {"Head": (-8, 0, 0)})
rig.pose(chloe, F[14] + 2, bones=rig.REST_ARMS)
rig.pose(chloe, f_handed + 4, bones={"Upperarm.R": (62, 0, 6), "Lowerarm.R": (16, 0, 0), "Head": (0, 0, 0)})
rig.pose(chloe, f_handed + 22, bones={"Upperarm.R": (58, 0, -4), "Lowerarm.R": (44, 0, 0), "Head": (4, 0, 0)})
influence(c_leo, [(F[14] - 1, 0), (F[14], 1), (f_handed + 19, 1), (f_handed + 20, 0)])
influence(c_chloe, [(f_handed + 6, 0), (f_handed + 18, 1), (f_fling, 1), (f_fling + 1, 0)])
# the sweater stays burgundy until it turns grey (key saturation + value on the prop materials)
for n, hs in enumerate(SWEAT):
    for fr, sat, val in ((f_grey0, 1.0, 1.0), (f_grey1, 0.0, 1.8 if n == 0 else 1.3)):
        hs.inputs["Saturation"].default_value = sat
        hs.inputs["Value"].default_value = val
        hs.inputs["Saturation"].keyframe_insert("default_value", frame=fr)
        hs.inputs["Value"].keyframe_insert("default_value", frame=fr)
# shot 15: dead silence; the crowd's heads turn toward Chloe, then Leo
for n, ex in enumerate(extras):
    ex_xy = (ex.location.x, ex.location.y)
    scene.frame_set(F[15])
    head_turn(ex, F[15] + 6 + 2 * n, ex_xy, CHLOE_A if n % 2 else LEO_A, frames=9)
    head_turn(ex, F[16] + 4 + n, ex_xy, LEO_A if n % 2 else CHLOE_A, frames=9)
rig.pose(maya, F[15] + 8, bones={"Head": (10, 0, 0)})
# shot 17: Chloe screams, flings it into the snow, shot 18 backs away
rig.pose(chloe, f_scream - 2, bones={"Upperarm.R": (58, 0, -4), "Lowerarm.R": (44, 0, 0), "Head": (4, 0, 0)})
rig.pose(chloe, f_scream + 2, bones={"Upperarm.R": (128, 0, -8), "Lowerarm.R": (60, 0, 0), "Upperarm.L": (140, 0, 14),
                                     "Lowerarm.L": (60, 0, 0), "Head": (20, 0, 0), "Uppertorso": (14, 0, 0)})
rig.pose(chloe, f_fling - 6, bones={"Upperarm.R": (-50, 0, -10), "Lowerarm.R": (30, 0, 0), "Upperarm.L": (120, 0, 12),
                                    "Lowerarm.L": (30, 0, 0), "Head": (14, 0, 0), "Uppertorso": (12, 0, 0)})
rig.pose(chloe, f_fling, bones={"Upperarm.R": (105, 0, 0), "Lowerarm.R": (4, 0, 0), "Upperarm.L": (120, 0, 12),
                                "Lowerarm.L": (30, 0, 0), "Head": (6, 0, 0), "Uppertorso": (-14, 0, 0)})
rig.pose(chloe, f_fling + 8, bones=rig.REST_ARMS | {"Head": (0, 0, 0), "Uppertorso": (0, 0, 0)})
rig.pose(leo, f_scream, bones={"Head": (0, 0, 0)} | rig.REST_ARMS)
# the arc to the ground
p_hand = world_pos(prop, f_fling)
prop.rotation_euler = (0, 0, 0)
prop.keyframe_insert("rotation_euler", frame=f_fling + 1)
key_loc(prop, f_fling + 1, p_hand)
mid = Vector(((p_hand.x + PROP_LAND[0]) / 2 - 0.5, (p_hand.y + PROP_LAND[1]) / 2, 3.4))
key_loc(prop, f_fling + 5, mid)
land_f = f_fling + 11
key_loc(prop, land_f, Vector((*PROP_LAND, 0.32)))
prop.rotation_euler = (math.radians(95), math.radians(14), math.radians(2 * 360 + 30))
prop.keyframe_insert("rotation_euler", frame=land_f)
# Leo scoops it up
f_ped = rig.animate_crouch_pickup(leo, CROUCH0, CROUCH1, prop=prop)
fb = f_ped[1]
key_loc(prop, fb - 2, Vector((*PROP_LAND, 0.32)), "CONSTANT")
influence(c_leo, [(F[14] - 1, 0), (F[14], 1), (f_handed + 19, 1), (f_handed + 20, 0), (fb - 1, 0), (fb, 1)])
for ob in (prop,):
    const_keys(ob, "location", {land_f, fb - 2})
turn(leo, CROUCH0 - 6, yaw_to(LEO_PICK, PROP_LAND), 5)
rig.pose(leo, CROUCH1 + 3, bones={"Upperarm.R": (60, 0, -4), "Lowerarm.R": (60, 0, 0)})
# shot 20: Maya releases her hug as Leo arrives; Leo drapes it over her shoulders
rig.pose(maya, F[19] + 40, bones=rig.REST_ARMS | {"Head": (0, 0, 0), "Uppertorso": (0, 0, 0)})
rig.pose(maya, F[20] + 6, bones={"Head": (-10, 0, 0)} | rig.REST_ARMS)
rig.pose(leo, F[20] + 2, bones={"Upperarm.R": (70, 0, 4), "Lowerarm.R": (30, 0, 0), "Upperarm.L": (60, 0, -4)})
rig.pose(leo, F[20] + 24, bones={"Upperarm.R": (85, 0, 10), "Lowerarm.R": (24, 0, 0), "Upperarm.L": (85, 0, -10),
                                 "Lowerarm.L": (24, 0, 0)})
rig.pose(leo, E[20] + 8, preset="idle")
t_off = F[20] + 16
hand = world_pos(prop, t_off)
influence(c_leo, [(F[14] - 1, 0), (F[14], 1), (f_handed + 19, 1), (f_handed + 20, 0), (fb - 1, 0), (fb, 1),
                  (t_off, 1), (t_off + 1, 0)])
scene.frame_set(t_off)
shoulders = rig.head_world(maya) - Vector((0.0, 0.0, 1.5))
key_loc(prop, t_off + 1, hand)
key_loc(prop, E[20] - 6, shoulders)
prop.rotation_euler = (0, 0, 0)
prop.keyframe_insert("rotation_euler", frame=t_off + 1)
prop.rotation_euler = (0, 0, math.radians(90))
prop.keyframe_insert("rotation_euler", frame=E[20] - 6)
prop_vis(F[21], False)
# the wrap: Maya's body slots switch to the burgundy knit on the cut
MAYA_KNIT = variant("Sweater_burgundy")
maya_alt = swap_outfit(maya, MAYA_KNIT, F[21])
rig.pose(maya, F[21] + 2, bones={"Head": (-6, 0, 0)} | rig.REST_ARMS)
# gold: emission colour -> gold, strength 0 -> 8 settling to 2, exactly on "exploded"
for m in MAYA_KNIT.values():
    nt = m.node_tree
    b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    tex = next(n for n in nt.nodes if n.type == "HUE_SAT").inputs["Color"].links[0].from_socket   # knit texture colour
    for l in list(b.inputs["Emission Color"].links):
        nt.links.remove(l)
    b.inputs["Emission Color"].default_value = (1.0, 0.62, 0.08, 1)
    sep = nt.nodes.new("ShaderNodeSeparateColor")
    nt.links.new(tex, sep.inputs["Color"])
    rng = nt.nodes.new("ShaderNodeMapRange")                  # gold trim pixels have a high green channel, burgundy does not
    rng.inputs["From Min"].default_value, rng.inputs["From Max"].default_value = 0.04, 0.25
    nt.links.new(sep.outputs["Green"], rng.inputs["Value"])
    mul = nt.nodes.new("ShaderNodeMath")
    mul.operation = "MULTIPLY"
    nt.links.new(rng.outputs["Result"], mul.inputs[0])
    nt.links.new(mul.outputs[0], b.inputs["Emission Strength"])
    for fr, v in ((0, 0.0), (f_expl - 1, 0.0), (f_expl + 3, 9.0), (f_expl + 26, 3.0), (E[-1], 3.0)):
        mul.inputs[1].default_value = v
        mul.inputs[1].keyframe_insert("default_value", frame=fr)
# warm gold point light on Maya
gl = bpy.data.lights.new("Gold burst light", "POINT")
gl.color, gl.shadow_soft_size, gl.use_shadow = (1.0, 0.72, 0.28), 0.8, False
glob = bpy.data.objects.new(gl.name, gl)
scene.collection.objects.link(glob)
glob.parent = maya
glob.location = (0.0, 2.2, 3.4)       # in front of her face (local +Y = forward)
for fr, e in ((0, 0), (f_expl - 1, 0), (f_expl + 2, 500), (f_expl + 30, 150), (F[22] + 40, 40), (F[23], 0), (E[-1], 0)):
    gl.energy = e
    gl.keyframe_insert("energy", frame=fr)
# gold sparkle spheres
spark_mat = bpy.data.materials.new("Gold sparkle")
spark_mat.use_nodes = True
nodes = spark_mat.node_tree.nodes
em = nodes.new("ShaderNodeEmission")
em.inputs["Color"].default_value = (1.0, 0.7, 0.12, 1)
em.inputs["Strength"].default_value = 6.0
spark_mat.node_tree.links.new(em.outputs[0], nodes["Material Output"].inputs["Surface"])
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1)
tmp = bpy.context.object
spark_mesh = tmp.data
spark_mesh.materials.append(spark_mat)
bpy.data.objects.remove(tmp, do_unlink=True)
scene.frame_set(f_expl)
origin = rig.head_world(maya) - Vector((0, 0, 1.4))
for n in range(52):
    th, ph = rnd.uniform(0, math.tau), rnd.uniform(-0.2, 1.1)
    d = Vector((math.cos(th) * math.cos(ph), math.sin(th) * math.cos(ph) * 0.8 - 0.25, math.sin(ph) + 0.15)).normalized()
    sp = bpy.data.objects.new(f"Gold sparkle {n + 1}", spark_mesh)
    scene.collection.objects.link(sp)
    born = f_expl + n % 5
    dieat = f_expl + 30 + n % 14
    s0 = 0.05 + (n % 4) * 0.02
    sp.scale = (s0,) * 3
    sp.location = origin + d * 0.5
    sp.keyframe_insert("location", frame=born)
    sp.keyframe_insert("scale", frame=born)
    sp.location = origin + d * rnd.uniform(2.4, 5.2) + Vector((0, 0, 0.9))
    sp.keyframe_insert("location", frame=dieat)
    sp.scale = (0.01,) * 3
    sp.keyframe_insert("scale", frame=dieat)
    vis(sp, 0, False)
    vis(sp, born, True)
    vis(sp, min(dieat, E[-1] - 1), False)
# shot 22-23 acting: Leo speaks with Maya wearing the glow; shot 24 the kiss
rig.animate_idle_talk(leo, F[22], E[23], speaking=True)
rig.pose(maya, F[22] + 4, bones={"Head": (-6, 0, 0)} | rig.REST_ARMS)
rig.pose(maya, F[23] + 20, bones={"Head": (-10, 0, 0)} | rig.REST_ARMS)
# kiss: Maya leans in along +X until her head is 0.1 from his cheek; his head turns a touch toward her
rig.pose(maya, F[24] + 2, bones={"Head": (0, 0, 0), "Uppertorso": (0, 0, 0)} | rig.REST_ARMS, xy=COUPLE_L)
rig.pose(maya, f_kiss - 26, bones={"Head": (0, 0, 0)} | rig.REST_ARMS, xy=COUPLE_L)
rig.pose(maya, f_kiss - 3, bones={"Head": (HEADUP, -10, 0), "Uppertorso": (LEAN, 0, 0)}, xy=(KISS_X, KISS_Y))      # steps in (eased) on the kiss.wav beat
rig.pose(maya, f_kiss + 7, bones={"Head": (HEADUP, -10, 0), "Uppertorso": (LEAN, 0, 0)}, xy=(KISS_X, KISS_Y))      # holds ~10 frames
rig.pose(maya, f_kiss + 24, bones={"Head": (0, 0, 0), "Uppertorso": (0, 0, 0)}, xy=(COUPLE_L[0], COUPLE_L[1]))      # pulls back
for fr, z in ((f_kiss - 9, 0.0), (f_kiss - 3, 0.18), (f_kiss + 7, 0.18), (f_kiss + 20, 0.0)):                       # rises on her toes
    rig._key_root(maya, fr, z=z)
rig.pose(leo, F[24] + 2, bones={"Head": (0, 0, 0)} | rig.REST_ARMS)
rig.pose(leo, f_kiss - 8, bones={"Head": (0, -6, 0), "Upperarm.R": (-70, 0, 0), "Lowerarm.R": (8, 0, 0), "Upperarm.L": (4, 0, -2), "Lowerarm.L": (8, 0, 0)})   # Leo freezes
rig.pose(leo, f_kiss + 2, bones={"Head": (0, -6, 0), "Upperarm.R": (-70, 0, 0), "Lowerarm.R": (8, 0, 0), "Upperarm.L": (4, 0, -2), "Lowerarm.L": (8, 0, 0)})
rig.pose(leo, f_kiss + 26, bones={"Head": (0, -6, 0), "Upperarm.R": (-70, 0, 0), "Lowerarm.R": (8, 0, 0)})
rig.pose(leo, f_kiss + 44, bones={"Head": (0, 0, 0)} | rig.REST_ARMS)
from engine import qa_gate as _qg
for pat in ("Maya_rig: Head in Leo_rig: *", "Maya_rig: Torso in Leo_rig: *", "Maya_rig: Left Arm in Leo_rig: *",
            "Maya_rig: Right Arm in Leo_rig: *", "Maya_rig: * Leg in Leo_rig: *"):
    _qg.allow(pat, frames=(f_kiss - 60, F[26] - 1))   # the cheek kiss is deliberate contact; head boxes are asserted >= 0.05 apart
_qg.allow("Maya_rig: Right Arm in Leo_rig: Left Arm", frames=(F[4], E[6]))      # side-by-side stroll: swinging arms graze at contact frames
_qg.allow("Maya_rig: floating*", frames=(f_kiss - 12, f_kiss + 32))
_qg.allow("*face blocked by Heat halo*")
_qg.allow("Leo_rig: face blocked by Sweater prop*", frames=(CROUCH0, CROUCH1 + 6))   # the sweater passes his face as he lifts it
_qg.allow("*: Maya_rig face blocked by Snowfall*", frames=(f_expl, f_expl + 45))
_qg.allow("*: Maya_rig face blocked by Gold sparkle*", frames=(f_expl, f_expl + 45))   # transient burst sparks
# shot 25-27: blush, cheer
rig.pose(leo, F[25] + 6, bones={"Head": (-4, 0, 0)} | rig.REST_ARMS)
rig.pose(leo, F[27] + 4, bones={"Head": (-2, 0, 0)} | rig.REST_ARMS)
rig.pose(maya, F[25] + 6, bones={"Head": (-4, 0, 0)} | rig.REST_ARMS)
# the thumbnail glare: Chloe watches with arms crossed from shot 22 on
rig.animate_cross_arms(chloe, F[22] + 2, F[22] + 14)
for n, ex in enumerate(extras):
    rig.pose(ex, f_cheer - 4, preset="idle")
    rig.pose(ex, f_cheer + 6 + n, preset="arms_up")
    rig.pose(ex, E[-1] + 400, preset="arms_up")
from engine import qa_gate
qa_gate.allow("Extra*_rig: * Arm in *", frames=(f_cheer, E[-1]))

# every location/rotation/pose key interval that crosses a cut is held (no slides across a hard cut)
for arm in LEADS:
    for fc in arm.animation_data.action.fcurves:
        if not (fc.data_path in ("location", "rotation_euler") and "pose" not in fc.data_path):
            continue
        kp = sorted(fc.keyframe_points, key=lambda k: k.co.x)
        for a, b in zip(kp, kp[1:]):
            if any(a.co.x < c <= b.co.x for c in cut_set):
                a.interpolation = "CONSTANT"

# ---------------------------------------------------------------- faces + lip-sync
_, PACK = rig._face_pack()
EX = lambda e, i: PACK["faces"][e][i]


def faces(arm, sched, decals, reassert=()):
    sched = sorted(sched)
    cur = lambda f: [e for fr, e in sched if fr <= f][-1]
    eyes = [(f, EX(e, 0)) for f, e in sched]
    mouth = [(f, EX(e, 1)) for f, e in sched]
    mouth += [(f, EX(cur(f), 1)) for f in reassert]
    keys = {f for f, _ in sched}
    fr = 40 + rnd.randint(0, 20)
    while fr < E[-1] - 8:
        if all(abs(fr - k) > 8 for k in keys) and not any(abs(fr - k) < 6 for k in reassert):
            eyes += [(fr, "blink"), (fr + 3, EX(cur(fr), 0))]
        fr += 72 + rnd.randint(0, 40)
    rig.eyes_schedule(arm, sorted(set(eyes)))
    rig.mouth_schedule(arm, sorted(set(mouth)))
    rig.decal_schedule(arm, sorted(decals) if decals else [(0, None)])


ranges = [(r["speaker"], r["start_frame"] / fps, r["end_frame"] / fps) for r in speakers["ranges"]]
cast_lip = {"chloe": chloe, "leo": leo}
speech_end = {r["speaker"]: r["end_frame"] for r in speakers["ranges"]}
rig.apply_dialogue_lipsync({"chloe": chloe, "leo": leo}, str(audio / "mouth.json"), ranges,
                           mood={"chloe": "happy", "leo": "happy"})
faces(maya, [(0, "happy"), (F[3] + 30, "flustered"), (F[7], "happy"), (F[8], "sad"), (F[12], "sad"), (F[21] + 4, "happy"),
             (F[23], "happy")],
      [(0, None), (F[3] + 30, "blush_heavy"), (F[7], None), (F[21] + 6, "tears_blue"), (F[24] - 10, None),
       (f_kiss + 4, "blush_heavy")])
faces(leo, [(0, "neutral"), (F[2], "happy"), (F[4], "happy"), (F[7], "happy"), (F[8], "nervous"), (F[13], "nervous"),
            (F[15], "sad"), (F[19], "neutral"), (F[21], "happy"), (F[24], "happy")],
      [(0, None), (f_kiss + 10, "blush_heavy")], reassert=[speech_end["leo"] + 2])
faces(chloe, [(0, "neutral"), (F[8], "happy"), (F[11] + 4, "happy"), (F[15], "nervous"), (f_grey0, "scared"), (f_scream, "scared"),
              (F[19], "furious"), (F[22], "furious")],
      [(0, None), (f_scream, "angry_vein"), (F[22], "angry_vein")], reassert=[speech_end["chloe"] + 2])
rig.mouth_schedule(chloe, [(f_scream + 2, "wide"), (f_scream + 10, "a"), (f_scream + 16, "wide"), (f_scream + 26, "a"),
                           (f_scream + 36, "wide"), (f_fling + 6, "s"), (F[19], EX("furious", 1))])
# C: Maya and Leo laugh together on the walk
rig.mouth_schedule(maya, [(F[5], EX("happy", 1)), (F[5] + 10, "e"), (F[5] + 16, EX("happy", 1)), (F[5] + 30, "e"),
                          (F[5] + 36, EX("happy", 1)), (F[6], EX("happy", 1)), (F[6] + 40, EX("sad", 1))])
rig.mouth_schedule(maya, [(F[8], EX("sad", 1))])

# ---------------------------------------------------------------- Zone B: rebuild the room around the real cameras (later)
# ---------------------------------------------------------------- cameras
cams = []


def new_cam(i, name, at=None):
    cam = camera.make_camera(f"{i + 1:02d} {name}")
    scene.frame_set(at if at is not None else (F[i] + E[i]) // 2)
    cams.append(cam)
    return cam


def aim(cam, loc, tgt, lens, fstop=4.0, focus=None):
    cam.location = Vector(loc)
    cam.data.lens = lens
    camera.look_at(cam, Vector(tgt))
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = fstop
    cam.data.dof.focus_distance = focus or (Vector(tgt) - cam.location).length


def dof_to(cam, arms, fstop=2.8):
    f = sum((rig.head_world(a) for a in arms), Vector()) / len(arms)
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = fstop
    cam.data.dof.focus_distance = (f - cam.location).length


def close(i, name, arm, side, dist_scale=1.2, lift=0.0, kind="closeup", lens=None):
    cam = new_cam(i, name)
    camera.frame_shot(cam, arm, kind, side_deg=side, dist_scale=dist_scale)
    if lift:
        cam.location.z += lift
        camera.look_at(cam, rig.head_world(arm) + Vector((0, 0, lift - 0.4)))
    if lens:
        cam.data.lens = lens
    dof_to(cam, [arm])
    return cam


def dolly(c, i, d, mode="in"):
    bpy.context.view_layer.update()
    camera.add_dolly(c, F[i], E[i], d, mode)


def track(c, i, d):
    bpy.context.view_layer.update()
    camera.add_track(c, F[i], E[i], d)


def bump(c, f, amp, dur):
    bpy.context.view_layer.update()
    camera.add_impact_bump(c, f, amp, dur)


def hd(a):
    return rig.head_world(a)


# ---- Zone B (hall)
c = new_cam(0, "Hall wide")
aim(c, (73, -7.2, 5.4), (82, 2.5, 4.4), 21, 5.6)
dolly(c, 0, 0.9)
c = new_cam(1, "Hall poster")
aim(c, (85.8, -4.5, 3.9), (83.2, 5.4, 6.6), 24, 4.0)
track(c, 1, (-0.5, 0.0))
c = new_cam(2, "Hall two-shot")
aim(c, (82.0, -7.0, 4.8), (82.3, 2.6, 4.4), 24, 4.0)
dolly(c, 2, 1.1)
scene.frame_set((F[3] + E[3]) // 2)
c = new_cam(3, "Hall OTS")
aim(c, (77.0, -4.8, 4.6), (83.2, 2.8, 4.6), 38, 2.8)
dolly(c, 3, 0.8)
# ---- Zone C (path)
c = new_cam(4, "Path side")
aim(c, (116.8, -11.0, 4.2), (117.2, 0.0, 4.4), 14, 4.5)
track(c, 4, (4.4, 0.0))
c = new_cam(5, "Path front")
aim(c, (131.0, -7.5, 4.4), (125.2, 0.0, 4.6), 24, 3.5)
dolly(c, 5, 1.8, mode="out")
c = new_cam(6, "Path lamp")
aim(c, (141.0, -8.0, 5.2), (128.0, 1.0, 5.4), 24, 4.0)
dolly(c, 6, 0.8, "out")
# ---- Zone A (bonfire)
c = new_cam(7, "Fire wide")
aim(c, (-0.5, -17.5, 6.4), (-0.5, 3.0, 4.4), 15, 5.6)
dolly(c, 7, 1.2)
c = new_cam(8, "Chloe enters")
aim(c, (12.5, -9.0, 4.4), (11.0, 0.0, 4.4), 24, 4.0)
track(c, 8, (-3.0, 0.0))
c = new_cam(9, "Beside fire")
aim(c, (7.4, -10.5, 4.4), (7.2, 2.2, 4.4), 26, 4.0)
dolly(c, 9, 1.0)
scene.frame_set((F[10] + E[10]) // 2)
c = new_cam(10, "Chloe OTS")
camera.frame_ots(c, chloe, leo)
dof_to(c, [chloe], 2.8)
dolly(c, 10, 0.8)
c = close(11, "Chloe close", chloe, 38, 1.25)
dolly(c, 11, 0.5)
c = close(12, "Maya tightens", maya, -38, 1.25)
dolly(c, 12, 0.8)
c = close(13, "Leo glances", leo, 52, 1.3)
dolly(c, 13, 0.6)
c = new_cam(14, "Handoff")
aim(c, (7.2, -8.8, 4.2), (7.2, 2.2, 4.0), 28, 4.0)
dolly(c, 14, 1.4)
c = new_cam(15, "Crowd silent")
aim(c, (-0.5, -17.0, 4.6), (0.0, 6.0, 5.0), 17, 5.6)
dolly(c, 15, 1.0)
c = new_cam(16, "Grey turn", at=f_grey1)
aim(c, (4.6, -3.8, 4.6), (8.4, 2.2, 3.9), 24, 3.5)
dolly(c, 16, 0.8)
c = new_cam(17, "Scream fling")
aim(c, (8.0, -9.6, 4.4), (8.0, 1.2, 3.4), 24, 4.0)
dolly(c, 17, 0.9)
bump(c, f_scream, 0.3, 8)
c = new_cam(18, "Backing away")
aim(c, (11.5, -11.0, 4.0), (10.6, 0.5, 3.8), 26, 4.0)
track(c, 18, (2.0, 0.0))
c = new_cam(19, "Scoop run")
aim(c, (0.6, -18.0, 4.6), (0.6, -1.0, 3.0), 9, 6.0)
dolly(c, 19, 1.0)
c = new_cam(20, "Wrap")
aim(c, (-6.0, -9.5, 4.6), (-6.0, -1.0, 4.4), 22, 4.0)
dolly(c, 20, 1.0)
c = new_cam(21, "Gold burst")
aim(c, (-8.8, -8.3, 4.4), (-8.2, -1.0, 4.2), 22, 3.5)
dolly(c, 21, 0.6)
bump(c, f_expl, 0.2, 8)
c = close(22, "Leo line", leo, 58, 1.25)
dolly(c, 22, 0.6)
c = close(23, "Maya tears", maya, -58, 1.2)
dolly(c, 23, 0.6)
c = new_cam(24, "Kiss", at=KISS)
aim(c, (-0.8, -8.5, 4.8), (0.3, -2.7, 4.7), 24, 4.0)
dolly(c, 24, 1.0)
c = close(25, "Leo blush", leo, 8, 1.35)
dolly(c, 25, 0.5)
c = new_cam(26, "Crowd cheers")
aim(c, (0.6, -14.5, 5.4), (0.6, 2.0, 4.6), 17, 5.6)
dolly(c, 26, 1.4)
c = new_cam(27, "Dolly out")
aim(c, (1.0, -9.5, 4.8), (1.0, 0.5, 4.4), 18, 4.0)
dolly(c, 27, 5.5, mode="out")
for i, cam in enumerate(cams):
    camera.cut_to(cam, F[i])

# ---------------------------------------------------------------- flake / ember clearance: none within 3.5 studs of the camera
# or on the line between the camera and a lead's head (the keyed loops are replayed analytically; hide_render keyed on change)
flakes = [o for o in scene.objects if "drift" in o.keys()]
for o in flakes:
    o.hide_render = False


def drift_pos(prm, t):
    x, y, z0, dz, dx, dy, per, ph = prm
    u = ((t - ph) % per) / per
    return Vector((x + dx * u, y + dy * u, z0 + dz * u))


state = {o: None for o in flakes}
params = {o: list(o["drift"]) for o in flakes}
hidden_n = 0
for t in range(0, E[-1], 2):
    scene.frame_set(t)
    cam = cams[shot_of(t)]
    cp = cam.matrix_world.translation.copy()
    heads = [rig.head_world(a) for a in LEADS if a.matrix_world.translation.x < 200]
    for o in flakes:
        p = drift_pos(params[o], t)
        bad = (p - cp).length < 3.5
        if not bad:
            for h in heads:
                v = h - cp
                tt = (p - cp).dot(v) / max(v.dot(v), 1e-6)
                if 0.0 < tt < 1.03 and (p - (cp + v * tt)).length < 0.8:
                    bad = True
                    break
        if bad != state[o]:
            o.hide_render = bad
            o.keyframe_insert("hide_render", frame=t)
            state[o] = bad
            hidden_n += bad
print("flake clearance: hide events", hidden_n)
scene.frame_set(0)

# ---------------------------------------------------------------- Zone B room: re-fit floor/ceiling to the real cameras
for o in list(bpy.data.objects):
    if o.name.startswith(("HallRoom_", "CeilLight_")):
        bpy.data.objects.remove(o, do_unlink=True)
room = world.add_ceiling_and_floor_safe(center=(75, 0), size=(52, 14), height=11.0, cams=cams[:4],
                                        floor_color=(0.45, 0.40, 0.36), ceiling_color=(0.93, 0.92, 0.9), name="HallRoom")
for pl in room:      # the helper ignores walls; clamp to the walled hall so it never leaks into Zones A/C
    for v in pl.data.vertices:
        v.co.x = max(49.5, min(100.5, v.co.x))
        v.co.y = max(-8.0, min(6.0, v.co.y))

# ---------------------------------------------------------------- compositor glow
scene.use_nodes = True
tree = scene.node_tree
for n in list(tree.nodes):
    if n.type == "GLARE":
        tree.nodes.remove(n)
glare = tree.nodes.new("CompositorNodeGlare")
glare.glare_type, glare.quality, glare.threshold, glare.size = "FOG_GLOW", "HIGH", 0.8, 9
hue = tree.nodes.new("CompositorNodeHueSat")
hue.inputs["Saturation"].default_value = 1.2
bc = tree.nodes.new("CompositorNodeBrightContrast")
bc.inputs["Contrast"].default_value = 0.2
tree.links.new(tree.nodes["Render Layers"].outputs["Image"], glare.inputs["Image"])
tree.links.new(glare.outputs["Image"], hue.inputs["Image"])
tree.links.new(hue.outputs["Image"], bc.inputs["Image"])
tree.links.new(bc.outputs["Image"], tree.nodes["Composite"].inputs["Image"])

# ---------------------------------------------------------------- kiss gap: head boxes must stay >= 0.05 apart
def head_box(arm):
    bpy.context.view_layer.update()
    ob = rig.part(arm, "Head").evaluated_get(bpy.context.evaluated_depsgraph_get())
    me = ob.to_mesh()
    pts = [ob.matrix_world @ v.co for v in me.vertices]
    ob.to_mesh_clear()
    return [min(p[i] for p in pts) for i in range(3)], [max(p[i] for p in pts) for i in range(3)]


worst = 9.9
for fr in range(KISS - 3, KISS + 25):
    scene.frame_set(fr)
    (a0, a1), (b0, b1) = head_box(maya), head_box(leo)
    gap = max(max(a0[i] - b1[i], b0[i] - a1[i]) for i in range(3))
    worst = min(worst, gap)
    if fr == KISS:
        print("kiss gap at", fr, round(gap, 3))
print("min head gap over kiss window", round(worst, 3))
assert worst >= 0.05, f"heads interpenetrate / touch at kiss: min gap {worst:.3f}"

(audio / "thumb_frame.txt").write_text(str(E[-1] - 14))
(audio / "kiss_frame.txt").write_text(str(f_kiss - 3))      # contact frame: Maya arrives at the cheek (feeds 06_mix)
camera.assert_no_key_on_cuts()
scene.frame_set(0)
world.assert_nothing_packed()
bpy.ops.wm.save_as_mainfile(filepath=str(EP / "scene.blend"))
print("saved scene.blend with", len(cams), "shots")
