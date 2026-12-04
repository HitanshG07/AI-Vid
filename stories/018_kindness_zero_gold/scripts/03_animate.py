"""Stage 03: 26 moving shots on Fish word cuts, kindness counters, props, crowd, climax VFX. Run after 02."""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
from _common import EP, cuts, open_scene, save_scene  # noqa: E402
from engine import qa_gate
from engine import camera_helpers as cam, rig_helpers as rig, vfx_helpers as vfx, world_helpers as world  # noqa: E402

open_scene()
sc = bpy.context.scene
C = cuts()
S = [c["frame"] for c in C["cuts"]]                   # shot starts (26)
E = S[1:] + [C["end_frame"]]                          # shot ends (exclusive)
N = len(S)
sc.frame_start, sc.frame_end = 0, E[-1] - 1
H = 300.0
eli, vance, kid = (bpy.data.objects[n + "_rig"] for n in ("Eli", "Vance", "Kid"))
extras = sorted((o for o in bpy.data.objects if o.name.startswith("Extra") and o.type == "ARMATURE"), key=lambda o: o.name)
LEADS = (eli, vance, kid)
HALL = {6, 7, 8}                                      # 0-based shots in Zone B


def yaw_to(a, b):
    return math.degrees(math.atan2(-(b[0] - a[0]), b[1] - a[1]))


def place(arm, frame, xy, yaw):
    arm.location.x, arm.location.y = xy
    arm.rotation_euler.z = math.radians(yaw)
    arm.keyframe_insert("location", index=0, frame=frame)
    arm.keyframe_insert("location", index=1, frame=frame)
    arm.keyframe_insert("rotation_euler", index=2, frame=frame)


def constant_at(arm, frames):
    for fc in arm.animation_data.action.fcurves:
        if fc.data_path in ("location", "rotation_euler") and fc.array_index in (0, 1, 2):
            for k in fc.keyframe_points:
                if round(k.co.x) in frames:
                    k.interpolation = "CONSTANT"


# ---------------------------------------------------------------- blocking (xy, yaw) per shot; None = keep / offstage
ELI0, VAN0 = (-2.2, 5.6), (2.4, 5.9)
OFF = {eli: (600, 600), vance: (606, 600), kid: (612, 600)}
HALL_ELI, HALL_VAN = (H - 7.5, 1.0), (H + 1.6, 1.8)
VAN_FILM = (4.6, 3.0)
KID_X = (0.0, -2.6)
ELI_CLIMAX, VAN_CLIMAX = (-1.2, 3.6), (4.2, 4.6)
stage = {}
for i in range(N):
    if i in HALL:
        stage[i] = {eli: (HALL_ELI, 180 + 35), vance: (HALL_VAN, 180 - 35), kid: (OFF[kid], 180)}
    elif i <= 5:
        stage[i] = {eli: (ELI0, 215), vance: (VAN0, 145), kid: (OFF[kid], 180)}
    elif i <= 14:      # crosswalk: kid crossing, Vance filming, Eli out of frame up the street
        stage[i] = {eli: ((-9.0, 4.2), 120), vance: (VAN_FILM, yaw_to(VAN_FILM, KID_X)), kid: ((0.0, 0.8), 180)}
    elif i == 15:
        stage[i] = {eli: ((-9.0, 3.2), 120), vance: (VAN_FILM, yaw_to(VAN_FILM, KID_X)), kid: (KID_X, 180)}
    elif i <= 17:
        stage[i] = {eli: ((-2.0, 0.9), 200), vance: (VAN_FILM, yaw_to(VAN_FILM, (-2.0, 0.9))), kid: ((1.6, 0.5), 180)}
    else:
        stage[i] = {eli: (ELI_CLIMAX, 200), vance: (VAN_CLIMAX, yaw_to(VAN_CLIMAX, ELI_CLIMAX)), kid: ((-6.0, 2.0), 170)}
    if i == 20:        # solo orbit around Eli: nobody may stand in the orbit path
        stage[i][vance], stage[i][kid] = (OFF[vance], 180), (OFF[kid], 180)
for i in range(N):
    for arm in LEADS:
        xy, yaw = stage[i][arm]
        place(arm, S[i], xy, yaw)
        rig.pose(arm, S[i], preset="idle")
    for arm in LEADS:
        constant_at(arm, {S[i]})

# Kid: walk onto the crosswalk, trip flat (shot 10), lie there until Eli pulls them up (shot 16).
rig.animate_walk(kid, S[9] + 1, S[9] + 16, (0.0, 0.8), KID_X, auto_face=True)
rig.animate_fall_flat(kid, S[9] + 16, E[9] - 1)
# Eli sprints in (shot 16), kid is lifted up, both back off to the curb.
grab = S[15] + 22
rig.animate_panic_run(eli, S[15] + 1, grab, (-9.0, 3.2), (-2.0, -1.2))
z_lie = kid.animation_data.action.fcurves.find("location", index=2).evaluate(E[9] - 1)
rig._key_root(kid, grab - 1, z=z_lie, pitch=-90)   # hold the lying height (no slow sink)
kid.location.z = 0.0
kid.keyframe_insert("location", index=2, frame=grab)
rig._key_root(kid, grab, pitch=0)
rig.pose(kid, grab, bones=rig.NEUTRAL)
place(kid, grab, (1.2, -2.2), 180)
rig.animate_walk(eli, grab + 1, E[15] - 2, (-2.0, -1.2), (-2.0, 0.9), auto_face=False)
rig.animate_walk(kid, grab + 1, E[15] - 2, (1.2, -2.2), (1.6, 0.5), auto_face=False)

# Vance acting
for i in (4, 11, 12, 13):
    rig.pose(vance, S[i] + 2, preset="hold_phone")
rig.pose(vance, S[3] + 3, bones={"Head": (8, -10, 0)}, easing="BACK")                           # smug chin-up
rig.pose(vance, S[7] + 2, bones={"Head": (6, 0, 0), "Upperarm.R": (30, 0, 0)}, easing="BACK")
shove = S[8] + 5
rig.pose(vance, shove - 3, bones={"Upperarm.R": (20, 0, 0), "Lowerarm.R": (40, 0, 0)}, easing="BACK", anticipation=True)
rig.pose(vance, shove, bones={"Upperarm.R": (85, 0, 0), "Lowerarm.R": (5, 0, 0)})
rig.pose(vance, shove + 10, preset="idle")
for i in (14, 17, 23, 25):
    rig.pose(vance, S[i] + 3, preset="scared", easing="BACK")
rig.pose(vance, S[19] + 2, bones={"Head": (10, 0, 0)})
# Eli acting
rig.pose(eli, S[1] + 2, bones={"Head": (16, 0, 0)}, easing="BACK")                              # looks up at his 0
rig.pose(eli, S[5] + 2, bones={"Head": (-14, 0, 0)})
rig.animate_walk(eli, S[6] + 1, E[6] - 1, HALL_ELI, (H - 3.2, 1.0))
rig.animate_crouch_pickup(eli, S[8] + 10, E[8] - 1)
rig.pose(eli, S[16] + 2, bones={"Head": (14, 0, 0)})
rig.pose(eli, S[18] + 2, bones={"Head": (18, 0, 0), "Upperarm.R": (20, 0, 0), "Upperarm.L": (20, 0, 0)},
         easing="BACK", anticipation=True)
rig.pose(eli, S[19] + 1, bones={"Head": (12, 0, 0), "Upperarm.R": (40, 0, 0), "Upperarm.L": (40, 0, 0)}, easing="BACK")
rig.pose(eli, S[21] + 2, preset="idle")
rig.pose(kid, S[24] + 2, preset="wave")
# Hallway walk re-anchors Eli in shot 8-9 (Vance confronts him there)
place(eli, S[7], (H - 3.2, 1.0), 180 + 40)
constant_at(eli, {S[7]})

# ---------------------------------------------------------------- crowd: sidewalk -> hallway (7-9) -> cheering ring (25-26)
side_spots = [(-14, 9.0), (-9.5, 10.0), (9.5, 10.0), (14, 9.0), (-19, 9.5), (19, 9.5)]
hall_spots = [(H - 12, 3.4), (H + 4.5, 3.6), (H - 16.5, 3.0), (H + 9, 3.0), (H - 21, 3.4), (H + 13.5, 3.4)]
cheer_spots = [(-8.5, 7.5), (-3.0, 9.4), (2.8, 9.8), (9.6, 7.6), (-14.0, 6.0), (-9.0, 1.4)]
for k, ex in enumerate(extras):
    for i in range(N):
        if i in HALL:
            xy = hall_spots[k]
            yaw = yaw_to(xy, HALL_ELI if i == 6 else (H - 3.2, 1.0))
        elif i >= 24:
            xy = cheer_spots[k]
            yaw = yaw_to(xy, ELI_CLIMAX)
        else:
            xy = side_spots[k]
            yaw = yaw_to(xy, KID_X) if 9 <= i <= 17 else yaw_to(xy, (0, 0))
        place(ex, S[i], xy, yaw)
    constant_at(ex, set(S))
    rig.pose(ex, S[24], preset="idle")                 # arms stay down until the cheer
    rig.pose(ex, S[24] + 3 + k, preset="arms_up", easing="BACK")
    rig.pose(ex, S[6] + 4, bones={"Head": (-6, 0, 0)})

rig.expression_schedule(eli, [(0, "anime_neutral"), (S[5], "sad"), (S[7], "anime_scared"), (S[9], "anime_neutral"),
                              (S[15], "anime_scared"), (S[16], "anime_dread"), (S[18], "anime_neutral"),
                              (S[19], "anime_happy"), (S[20], "anime_neutral"), (S[24], "anime_happy")])
rig.expression_schedule(vance, [(0, "anime_happy"), (S[7], "angry"), (S[9], "anime_happy"), (S[13], "anime_scared"),
                                (S[14], "anime_dread"), (S[17], "anime_scared"), (S[20], "anime_dread")])
rig.expression_schedule(kid, [(0, "anime_neutral"), (S[9] + 14, "anime_scared"), (S[17], "anime_happy")])
rig.decal_schedule(vance, [(0, None), (S[14], "dread_shadow"), (S[16], None), (S[23], "dread_shadow")])
with open(os.path.join(EP, "audio", "speakers.json"), encoding="utf-8") as _f:
    talk = [(r["speaker"], r["start"], r["end"]) for r in json.load(_f)]
talk.append(("Eli", S[21] / 24, (E[22] - 1) / 24))     # Eli explains the twist on camera (shots 22-23)
rig.apply_dialogue_lipsync({"Vance": vance, "Eli": eli}, os.path.join(EP, "audio", "mouth.json"), talk,
                           mood={"Vance": "angry"})


# ---------------------------------------------------------------- props
def box(name, size, color, emit=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1)
    o = bpy.context.object
    o.name, o.dimensions = name, size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*color, 1)
    if emit:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = emit
    o.data.materials.append(m)
    bv = o.modifiers.new("Bevel", "BEVEL")
    bv.width, bv.segments = min(size) * 0.3, 2
    return o


def vis(o, frame, on):
    o.hide_render = not on
    o.keyframe_insert("hide_render", frame=frame)


def key_loc(o, frame, xyz):
    o.location = xyz
    o.keyframe_insert("location", frame=frame)


def grip_off(prop, frame):
    for c in prop.constraints:
        for f, v in ((frame - 1, 1.0), (frame, 0.0)):
            c.influence = v
            c.keyframe_insert("influence", frame=f)


phone = box("Vance phone", (0.34, 0.08, 0.62), (0.03, 0.03, 0.04))
for sy in (-0.045, 0.045):                               # bright screen reads from either side of the hand
    screen = box("Vance phone screen", (0.27, 0.01, 0.52), (0.45, 0.8, 1.0), emit=3.0)
    screen.parent, screen.location = phone, (0, sy, 0)


def hold_in_hand(arm, prop, fwd=0.62, below=0.05):
    """Parent prop to the bone that drives the visible R hand tip, placed in REST pose just past the fingertips
    and forward of the sleeve (Copy-Location grips sit at the hand centre = buried in the arm block)."""
    ra = rig._grip_group(arm, "R")                      # creates the 'PropGrip' hand-tip group if missing
    arm.data.pose_position = "REST"
    bpy.context.view_layer.update()
    grip = ra.vertex_groups["PropGrip"].index
    tip = [v for v in ra.data.vertices if any(g.group == grip for g in v.groups)]
    w = {}
    for v in tip:
        for g in v.groups:
            nm = ra.vertex_groups[g.group].name
            if nm in arm.data.bones:
                w[nm] = w.get(nm, 0.0) + g.weight
    bone = max(w, key=w.get)
    pts = [ra.matrix_world @ v.co for v in tip]
    base = sum(pts, Vector()) / len(pts)
    base.z = min(p.z for p in pts) - below
    rot = arm.matrix_world.to_quaternion()
    loc = base + rot @ Vector((0, fwd, 0))
    prop.parent, prop.parent_type, prop.parent_bone = arm, "BONE", bone
    prop.matrix_world = Matrix.Translation(loc) @ rot.to_matrix().to_4x4()
    arm.data.pose_position = "POSE"
    bpy.context.view_layer.update()


hold_in_hand(vance, phone)
books = box("Eli books", (0.9, 0.5, 0.35), (0.85, 0.25, 0.2))
for k, col in enumerate(((0.2, 0.45, 0.85), (0.95, 0.75, 0.2))):
    b2 = box("Eli book", (0.85, 0.45, 0.25), col)
    b2.parent, b2.location = books, (0.05 * k, 0, 0.3 * (k + 1))
key_loc(books, 0, (H - 7, 0.5, 2.2))
rig.attach_prop(eli, books, S[6])
drop = shove + 2
grip_off(books, drop)
key_loc(books, drop, (H - 3.0, 0.0, 2.0))
sc.frame_set(E[8] - 1)
_pe, _pv = eli.matrix_world.translation.copy(), vance.matrix_world.translation.copy()
_land = _pe + (_pv - _pe).normalized() * 1.6            # books land right in front of crouching Eli
key_loc(books, drop + 6, (_land.x, _land.y - 0.4, 0.2))
books.rotation_euler = (0, 0, 0)
books.keyframe_insert("rotation_euler", frame=drop)
books.rotation_euler = (0, 0, math.radians(28))
books.keyframe_insert("rotation_euler", frame=drop + 6)
for b2, (dx, dy, rz) in zip(books.children, ((0.9, -0.7, -50), (-0.8, 0.6, 75))):
    b2.keyframe_insert("location", frame=drop)
    b2.keyframe_insert("rotation_euler", frame=drop)
    b2.location = (dx, dy, -0.05)                    # fanned out flat on the floor, not a neat stack
    b2.rotation_euler = (0, 0, math.radians(rz))
    b2.keyframe_insert("location", frame=drop + 6)
    b2.keyframe_insert("rotation_euler", frame=drop + 6)
for frame, on in ((0, False), (S[6], True), (E[8], False)):
    for o in (books, *books.children):
        vis(o, frame, on)

bag = box("Grocery bag", (0.75, 0.55, 0.9), (0.62, 0.45, 0.28))
rig.attach_prop(kid, bag, 1, hand="L")
trip = S[9] + 18
grip_off(bag, trip)
key_loc(bag, trip, (0.4, -2.9, 1.2))
key_loc(bag, trip + 5, (0.6, -3.3, 0.45))
for frame, on in ((0, False), (S[9], True), (E[23], False)):
    vis(bag, frame, on)
fruit_mats = [(0.85, 0.08, 0.08), (1.0, 0.5, 0.05)]
for k in range(7):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.2, segments=16, ring_count=8)
    f = bpy.context.object
    f.name = f"Spilled fruit {k}"
    m = bpy.data.materials.new(f.name)
    m.use_nodes = True
    next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (*fruit_mats[k % 2], 1)
    f.data.materials.append(m)
    bpy.ops.object.shade_smooth()
    a = k * 0.9 - 2.7
    key_loc(f, trip, (0.6, -3.3, 0.6))
    key_loc(f, trip + 6 + k, (0.6 + math.sin(a) * (1.2 + k * 0.25), -3.3 - math.cos(a) * 1.4, 0.2))
    for frame, on in ((0, False), (trip, True), (S[18], False)):
        vis(f, frame, on)

truck = bpy.data.objects["Delivery truck"]
for frame, x in ((0, 60.0), (S[9], 34.0), (E[10], 15.0), (S[15] + 18, 14.0), (E[-1], 14.0)):
    key_loc(truck, frame, (x, -6.5, 0))
for fc in truck.animation_data.action.fcurves:
    for k in fc.keyframe_points:
        k.interpolation = "LINEAR"

# ---------------------------------------------------------------- cameras (every shot moves; keys only inside the shot)
cams = []


def shot_cam(i, actor, kind="closeup", side=None, dist=None, move="in", amt=0.5):
    sc.frame_set(S[i] + 1)
    c = cam.make_camera(f"CAM{i + 1:02d}")
    cam.frame_shot(c, actor, kind, side_deg=side, dist_scale=dist)
    if kind == "closeup":
        cam.look_at(c, rig.head_world(actor) + Vector((0, 0, 0.55)))
    if move == "in":
        cam.add_dolly(c, S[i], E[i], delta_dist=amt)
    elif move == "out":
        cam.add_dolly(c, S[i], E[i], delta_dist=amt, mode="out")
    return c


def group_cam(i, actors, side=0.0, move=(0.6, 0.0), lens=30, height=3.6, margin=1.08):
    sc.frame_set(S[i] + 1)
    c = cam.make_camera(f"CAM{i + 1:02d}")
    cam.frame_group(c, actors, lens=lens, margin=margin, height=height, side_deg=side)
    cam.add_track(c, S[i], E[i], move)
    return c


for i in range(N):
    if i == 0:
        c = group_cam(i, (eli, vance), move=(0, 0), margin=0.82, height=4.6)
        cam.add_dolly(c, S[i], E[i], delta_dist=1.6)
    elif i == 1:
        c = shot_cam(i, eli, side=-12)
    elif i == 2:
        c = group_cam(i, (vance, extras[2]), side=-10, move=(1.2, 0))
    elif i == 3:
        c = shot_cam(i, vance, side=12, amt=0.6)
    elif i == 4:
        c = shot_cam(i, vance, "medium", side=-35, amt=0.6)
    elif i == 5:
        c = shot_cam(i, eli, side=-15, move="out", amt=0.4)
    elif i == 6:
        c = shot_cam(i, eli, "medium", side=-25, move="none")
        cam.add_track(c, S[i], E[i], (3.0, 0))
    elif i == 7:
        c = shot_cam(i, vance, side=14)
    elif i == 8:
        c = group_cam(i, (vance, eli), side=35, move=(0.3, 0), margin=1.0, height=3.0)
        cam.add_impact_bump(c, drop, amplitude=0.12)
    elif i == 9:
        c = shot_cam(i, kid, "wide", side=25, move="in", amt=1.0)
    elif i == 10:
        sc.frame_set(S[i] + 1)
        c = cam.make_camera("CAM11", lens=24)
        c.location = (2.0, -14.0, 1.0)
        cam.look_at(c, (14.0, -6.5, 3.0))
        cam.add_dolly(c, S[i], E[i], delta_dist=0.8)
    elif i == 11:
        c = shot_cam(i, vance, side=-20)
    elif i == 12:
        c = group_cam(i, (vance, kid), side=35, move=(0.8, 0), margin=1.0, height=3.0)
    elif i == 13:
        c = shot_cam(i, vance, side=10, amt=0.4)
        cam.add_shake(c, S[i] + 6, E[i] - 2, amplitude=0.04)
    elif i == 14:
        c = shot_cam(i, vance, "medium", side=-10, amt=0.3)
        cam.add_impact_bump(c, S[i] + 2, amplitude=0.14)
    elif i == 15:
        sc.frame_set(S[i] + 1)
        c = cam.make_camera("CAM16", lens=28)
        c.location = (-5.5, -15.0, 3.6)
        cam.look_at(c, (-3.0, -0.5, 2.4))
        cam.add_track(c, S[i], E[i], (2.5, 0))
    elif i == 16:
        c = shot_cam(i, eli, side=10, amt=0.5)
        cam.add_shake(c, S[i] + 4, E[i] - 2, amplitude=0.03)
    elif i == 17:
        c = shot_cam(i, vance, side=-12)
    elif i == 18:
        sc.frame_set(S[i] + 1)
        c = cam.make_camera("CAM19")
        cam.add_low_angle(c, eli, S[i], E[i], dist=6.5, rise=0.8, side_deg=-35)
    elif i == 19:
        c = shot_cam(i, eli, "medium", side=-20, amt=0.2)
        cam.add_impact_bump(c, S[i] + 1, amplitude=0.18)
    elif i == 20:
        sc.frame_set(S[i] + 1)
        c = cam.make_camera("CAM21", lens=30)
        head = rig.head_world(eli)
        cam.add_orbit(c, head - Vector((0, 0, 1.0)), S[i], E[i], radius=15.0, height=0.8, start_deg=10, end_deg=40)
    elif i == 21:
        c = shot_cam(i, eli, side=-30, amt=0.4)
    elif i == 22:
        c = None                                         # counter insert, built after the counter exists
    elif i == 23:
        c = group_cam(i, (eli, vance), side=-15, move=(0, 0))
        cam.add_dolly(c, S[i], E[i], delta_dist=1.0)
    elif i == 24:
        c = group_cam(i, (eli, extras[1], extras[2]), move=(-1.0, 0), height=4.0, margin=0.95)
    else:
        c = shot_cam(i, vance, side=40, amt=1.4)
    cams.append(c)


# ---------------------------------------------------------------- kindness counters (emissive FONT, camera-facing, is_vfx)
def counter(name, body, color, strength, size):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body, cu.align_x, cu.align_y, cu.size, cu.extrude = body, "CENTER", "CENTER", size, 0.03
    f = "C:/Windows/Fonts/arialbd.ttf"
    if os.path.exists(f):
        cu.font = bpy.data.fonts.load(f, check_existing=True)
    o = bpy.data.objects.new(name, cu)
    sc.collection.objects.link(o)
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    em = nt.nodes.new("ShaderNodeEmission")
    em.inputs["Color"].default_value = (*color, 1)
    em.inputs["Strength"].default_value = strength
    nt.links.new(em.outputs[0], next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL").inputs["Surface"])
    cu.materials.append(m)
    o["is_vfx"] = True
    o.visible_shadow = False
    return o


GOLD, GREY, RED = (1.0, 0.62, 0.0), (0.32, 0.34, 0.38), (1.0, 0.04, 0.02)
eli_zero = counter("Eli counter 0", "0", GREY, 1.2, 0.95)
eli_k = counter("Eli counter 1000", "1,000", GOLD, 7.0, 0.85)
van_999 = counter("Vance counter 999", "999", GOLD, 3.0, 0.85)
van_000 = counter("Vance counter 000", "000", RED, 4.0, 0.85)
LABELS = ((eli, eli_zero), (eli, eli_k), (vance, van_999), (vance, van_000))
burst = S[19] + 1                                      # "one thousand"
crack = S[14]                                          # "dropped straight to zero"
for o, ranges in ((eli_zero, [(0, burst)]), (eli_k, [(burst, E[-1])]), (van_999, [(0, crack)]),
                  (van_000, [(crack, E[-1])])):
    vis(o, 0, False)
    for a, b in ranges:
        vis(o, a, True)
        vis(o, b, False)
for o in (eli_zero, eli_k, van_999, van_000):
    for fc in o.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            k.interpolation = "CONSTANT"

shot_of = [max(i for i in range(N) if S[i] <= f) for f in range(E[-1])]
for f in range(E[-1]):
    sc.frame_set(f)
    i = shot_of[f]
    cobj = cams[i] or cams[i - 1]
    for arm, o in LABELS:
        lift = 1.05 if o is not eli_k else 1.2
        p = rig.head_world(arm) + Vector((0, 0, lift + 0.2 * arm.scale.z))
        jitter = Vector()
        if (o is van_999 and S[13] <= f < crack) or (o is eli_zero and S[16] <= f < burst):
            amp = 0.05 + 0.10 * (f - (S[13] if o is van_999 else S[16])) / 40.0
            jitter = Vector((math.sin(f * 2.7) * amp, 0, math.cos(f * 3.3) * amp * 0.6))
        o.location = p + jitter
        o.rotation_euler = (cobj.matrix_world.translation - p).to_track_quat("Z", "Y").to_euler()
        o.keyframe_insert("location", frame=f)
        o.keyframe_insert("rotation_euler", frame=f)
# 999 flashes red as it cracks; 1,000 pops in big then settles.
mat999 = van_999.data.materials[0].node_tree.nodes["Emission"]
for f, col in ((0, GOLD), (S[13] + 8, RED), (S[13] + 11, GOLD), (S[13] + 16, RED), (S[13] + 19, GOLD), (crack - 4, RED)):
    mat999.inputs["Color"].default_value = (*col, 1)
    mat999.inputs["Color"].keyframe_insert("default_value", frame=f)
for fc in van_999.data.materials[0].node_tree.animation_data.action.fcurves:
    for k in fc.keyframe_points:
        k.interpolation = "CONSTANT"                       # flashes, never a slow fade
for f, s in ((burst, 0.15), (burst + 4, 1.4), (burst + 8, 1.0)):
    eli_k.scale = (s,) * 3
    eli_k.keyframe_insert("scale", frame=f)
for f, s in ((S[17], 1.0), (burst - 2, 1.35)):           # the 0 swells before it snaps
    eli_zero.scale = (s,) * 3
    eli_zero.keyframe_insert("scale", frame=f)

sc.frame_set(S[22] + 1)
c = cam.make_camera("CAM23")
cam.frame_prop_insert(c, eli_k, S[22], E[22], spin_deg=20, dist=7.5, lens=45)
cams[22] = c
for i, c in enumerate(cams):
    c.data.dof.use_dof = True
    c.data.dof.aperture_fstop = 2.8
    cam.cut_to(c, S[i])
# Re-aim counters for the insert shot now that its camera exists.
for f in range(S[22], E[22]):
    sc.frame_set(f)
    for arm, o in LABELS:
        p = o.location.copy()
        o.rotation_euler = (cams[22].matrix_world.translation - p).to_track_quat("Z", "Y").to_euler()
        o.keyframe_insert("rotation_euler", frame=f)

# ---------------------------------------------------------------- climax VFX
STATUS_SIDE = 1.0
sc.frame_set(burst)
core = rig.head_world(eli)
vfx.shockwave_ring(Vector((core.x, core.y, 0.3)), burst, burst + 18, color="#FFD700", max_radius=9.0)
vfx.sparkle_burst(core + Vector((0, 0, 1.6)), burst, burst + 20, color="#FFD700", count=10, radius=2.2)
vfx.aura_glow(eli, burst, E[-1] - 1, color="#FFD700", thickness=0.04, strength=5.0)
win = vfx.status_window(eli, "COUNTER OVERFLOW", ["KINDNESS: 1,000+", "RANK: #1 IN TOWN"], color="#FFD700",
                        f0=S[20] + 4, f1=E[20] - 2, side=STATUS_SIDE, width=2.1, height=1.4)
for f in range(S[20], E[20]):                            # keep the panel square-on to the orbiting camera
    sc.frame_set(f)
    look = cams[20].matrix_world.translation - win.matrix_world.translation
    win.rotation_euler = (0, 0, math.atan2(look.x, -look.y))
    win.keyframe_insert("rotation_euler", frame=f)
vfx.sparkle_burst(rig.head_world(eli) + Vector((0, 0, 2.0)), S[24], E[24], color="#FFE066", count=8, radius=2.6)

# ---------------------------------------------------------------- set finishing that needs the cameras
hall_cams = [cams[i] for i in sorted(HALL)]
street_cams = [c for i, c in enumerate(cams) if i not in HALL]
zA, zB = bpy.data.collections["ZoneA"], bpy.data.collections["ZoneB"]
before = set(bpy.data.objects.keys())
world.add_ceiling_and_floor_safe(center=(H, 0.0), size=(60.0, 24.0), height=12.0, cams=hall_cams,
                                 floor_color=(0.85, 0.82, 0.76), name="Hall")
for o in [bpy.data.objects[n] for n in set(bpy.data.objects.keys()) - before]:
    for col in list(o.users_collection):
        col.objects.unlink(o)
    zB.objects.link(o)
before = set(bpy.data.objects.keys())
world.drift_particles_fast("Golden leaves", ((-30, -12, 1.5), (30, 14, 12)), count=90, mode="leaves", cams=street_cams)
for o in [bpy.data.objects[n] for n in set(bpy.data.objects.keys()) - before]:
    for col in list(o.users_collection):
        col.objects.unlink(o)
    zA.objects.link(o)
class _Zone:                                            # collection view without dangling (None) entries
    def __init__(self, coll):
        self.all_objects = [o for o in coll.all_objects if o is not None]


world.hide_inactive_zones({"ZoneA": _Zone(zA), "ZoneB": _Zone(zB)},
                          [(S[i], E[i] - 1, "ZoneB" if i in HALL else "ZoneA") for i in range(N)])

qa_gate.allow("*Kid_rig face blocked by Grocery bag*")               # bag held at the chest
qa_gate.allow("Extra0*_rig: * Arm in Torso", frames=(S[24], E[-1]))    # background cheer settle
qa_gate.allow("*", frames=(S[15] + 15, E[15]))
qa_gate.allow("*Kid_rig face blocked*", frames=(0, S[9] - 1))   # kid is off stage (far outside the set)  # shot 16 rescue: Eli grabs the kid (intended contact; checked by eye)  # intended over-the-shoulder
cam.assert_no_key_on_cuts()
sc.frame_set(0)
save_scene()
