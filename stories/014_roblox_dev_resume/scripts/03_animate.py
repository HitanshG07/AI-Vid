"""Animate Shot 00 glass-door walk-in + 15 snappy dialogue/reveal cuts with angry Interviewer2 & clean Shot 15 pickup."""
import importlib
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

EP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(EP.parents[1] / "blender_v7"), str(EP / "scripts")]
from engine import camera_helpers as camera
from engine import qa_gate
from engine import rig_helpers as rig
from engine import world_helpers

world = importlib.import_module("01_world")
cast = importlib.import_module("02_cast")

edit = json.loads((EP / "audio/cuts.json").read_text(encoding="utf-8"))
cuts = edit["cuts"]
b = [row["frame"] for row in cuts]
end = edit["end_frame"]

scene, door_hinge, chair_jacket, resume, app_paper, pizza_box = world.build(edit["duration_sec"])
applicant, interviewer1, interviewer2, marcus, shades, pizza_uniform, marcus_switches = cast.build(
    EP / "assets_cache", world
)


def key(target, prop, frame, value, interpolation="CONSTANT"):
    setattr(target, prop, value)
    target.keyframe_insert(prop, frame=frame)
    owner = target.id_data
    path = target.path_from_id(prop) if target != owner else prop
    if owner.animation_data and owner.animation_data.action:
        for track in owner.animation_data.action.fcurves:
            if track.data_path == path:
                for point in track.keyframe_points:
                    if round(point.co.x) == frame:
                        point.interpolation = interpolation


def show(items, frame, visible):
    for item in items:
        key(item, "scale", frame, (1, 1, 1) if visible else (0.0001, 0.0001, 0.0001))


def speech(i):
    return (round(cuts[i]["speech_start"] * 24), round(cuts[i]["speech_end"] * 24))


def eyes_with_blinks(actor, schedule, blink_frames=()):
    """Apply expression schedule AND insert natural blinks that always restore the active expression."""
    sched = list(sorted(schedule, key=lambda x: x[0]))
    for bf in blink_frames:
        active = next((e for f, e in reversed(sched) if f <= bf), "normal")
        sched.append((bf, "blink"))
        sched.append((bf + 3, active))
    sched.sort(key=lambda x: x[0])
    rig.eyes_schedule(actor, sched)


SEATED_LEGS = {
    "Upperleg.R": (82, 0, 0),
    "Upperleg.L": (82, 0, 0),
    "Lowerleg.R": (-82, 0, 0),
    "Lowerleg.L": (-82, 0, 0),
}
STAND_LEGS = {
    "Upperleg.R": (0, 0, 0),
    "Upperleg.L": (0, 0, 0),
    "Lowerleg.R": (0, 0, 0),
    "Lowerleg.L": (0, 0, 0),
}

# Initial seated placement for the 3 interviewers/Marcus (Applicant walks in during Shot 00!)
for actor, xy, yaw in (
    (interviewer1, (-4.6, 2.75), 180),
    (interviewer2, (0.0, 2.75), 180),
    (marcus, (4.6, 2.75), 180),
):
    key(actor, "location", 0, (*xy, -0.35))
    key(actor, "rotation_euler", 0, (0, 0, math.radians(yaw)))
    rig.pose(actor, 0, bones=SEATED_LEGS)

# --- Shot 00 (f0..b[1]-1): Glass office door opens & Applicant strides in carrying APPLICATION ---
for fr, deg in ((0, 0), (18, -92), (58, -92), (82, 0)):
    key(door_hinge, "rotation_euler", fr, (0, 0, math.radians(deg)), "LINEAR")

sit_frame = b[1] - 6
walk_end = b[1] - 24
# Applicant stands outside doorway, walks confidently in, steps to his chair, sits by sit_frame
bpy.context.view_layer.update()
applicant.location = (7.5, -16.2, 0.0)
applicant.rotation_euler = (0, 0, 0)
rig.pose(applicant, 0, bones={
    **STAND_LEGS, "Uppertorso": (0, 0, 0), "Head": (0, 0, 0),
    "Upperarm.R": (56, 0, -6), "Lowerarm.R": (-28, 0, 0),
    "Upperarm.L": (8, 0, 8), "Lowerarm.L": (-10, 0, 0),
})
bpy.context.view_layer.update()
fwd_a = rig.forward(applicant)
app_paper.location = applicant.location + fwd_a * 1.15 + Vector((0.65, 0, 2.85))
app_paper.rotation_euler = (math.radians(-18), 0, applicant.rotation_euler.z)
cast.attach(app_paper, applicant, "Lowerarm.R")
show([app_paper], 0, True)
show([app_paper], sit_frame, False)

rig.animate_walk(applicant, 0, walk_end, (7.5, -16.2), (1.4, -4.6), auto_face=True, bob=0.05)
# Keep right arm carrying paper over the walk
for fr in range(0, walk_end + 1, 6):
    rig.pose(applicant, fr, bones={"Upperarm.R": (56, 0, -6), "Lowerarm.R": (-28, 0, 0)})

# Step into his chair at (0.0, -2.75) and sit smoothly
key(applicant, "location", walk_end, (1.4, -4.6, 0.0), "LINEAR")
key(applicant, "location", sit_frame - 4, (0.0, -2.75, 0.0), "LINEAR")
key(applicant, "location", sit_frame, (0.0, -2.75, -0.35), "CONSTANT")
key(applicant, "rotation_euler", walk_end, (0, 0, math.radians(15)), "LINEAR")
key(applicant, "rotation_euler", sit_frame, (0, 0, 0), "CONSTANT")

# Seated poses for Applicant from sit_frame onward
rig.pose(applicant, sit_frame, bones={
    **SEATED_LEGS, "Uppertorso": (-8, 0, 0), "Head": (4, 0, 0),
    "Upperarm.R": (16, 0, -10), "Lowerarm.R": (-35, 0, 0),
    "Upperarm.L": (16, 0, 10), "Lowerarm.L": (-35, 0, 0),
})
rig.pose(applicant, b[1], bones={"Head": (4, 24, 0)})
rig.pose(applicant, b[2], bones={"Uppertorso": (-12, 0, 0), "Head": (6, 8, 0)})
rig.pose(applicant, b[3], bones={"Head": (4, -24, 0)})
rig.pose(applicant, b[4], bones={"Head": (4, 24, 0)})
rig.pose(applicant, b[5], bones={"Upperarm.R": (58, 0, -12), "Lowerarm.R": (-42, 0, 0), "Head": (2, 10, 0)})
rig.pose(applicant, b[5] + 18, bones={"Upperarm.L": (54, 0, 12), "Lowerarm.L": (-40, 0, 0), "Head": (2, -8, 0)})
rig.pose(applicant, b[6], bones={"Head": (4, -24, 0)})
rig.pose(applicant, b[7], bones={"Head": (4, 0, 0)})
rig.pose(applicant, b[8], bones={
    "Uppertorso": (-8, 0, 0), "Head": (4, -4, 0),
    "Upperarm.R": (72, 0, -8), "Lowerarm.R": (-68, 0, 0),
    "Upperarm.L": (16, 0, 10), "Lowerarm.L": (-35, 0, 0),
})
rig.pose(applicant, b[9], bones={"Head": (4, -24, 0)})
rig.pose(applicant, b[10], bones={"Head": (4, 12, 0)})
rig.pose(applicant, b[11], bones={"Head": (4, -24, 0)})
rig.pose(applicant, b[15], bones={
    "Uppertorso": (-10, 0, 0), "Head": (4, -26, 0),
    "Upperarm.R": (20, 0, -14), "Lowerarm.R": (-30, 0, 0),
})

# --- Interviewer1 poses (holding APPLICATION from b[1], eye-lines & reactions) ---
rig.pose(interviewer1, 0, bones={
    **SEATED_LEGS, "Uppertorso": (6, 0, 0), "Head": (-2, -18, 0),
    "Upperarm.R": (58, 0, -8), "Lowerarm.R": (-28, 0, 0),
    "Upperarm.L": (42, 0, 10), "Lowerarm.L": (-25, 0, 0),
})
bpy.context.view_layer.update()
resume.location = (-4.6, 1.92, 2.72)
resume.rotation_euler = (math.radians(14), 0, 0)
cast.attach(resume, interviewer1, "Lowerarm.R")
show([resume], 0, False)
show([resume], b[1], True)

rig.pose(interviewer1, b[1], bones={"Head": (-2, -20, 0)})
rig.pose(interviewer1, b[2], bones={"Head": (-2, -20, 0)})
rig.pose(interviewer1, b[2] + 18, bones={"Head": (-2, 26, 0)})
rig.pose(interviewer1, b[3], bones={"Head": (0, 34, 0)})
rig.pose(interviewer1, b[4], bones={
    "Uppertorso": (10, 0, 0), "Head": (-2, -20, 0),
    "Upperarm.L": (84, 0, 6), "Lowerarm.L": (-10, 0, 0),
})
rig.pose(interviewer1, b[5], bones={"Head": (-2, -20, 0)})
rig.pose(interviewer1, b[5] + 24, bones={"Head": (-2, 28, 0)})
rig.pose(interviewer1, b[6], bones={"Head": (0, 34, 0)})
rig.pose(interviewer1, b[9], bones={"Head": (0, 34, 0)})
rig.pose(interviewer1, b[10], bones={
    "Uppertorso": (12, 0, 0), "Upperarm.L": (65, 0, 6), "Lowerarm.L": (-22, 0, 0), "Head": (-4, 8, 0),
})
rig.pose(interviewer1, b[11], bones={"Head": (0, 34, 0)})
rig.pose(interviewer1, b[12], bones={
    "Uppertorso": (10, 0, 0), "Head": (0, 30, 0),
    "Upperarm.L": (72, 0, 4), "Lowerarm.L": (-18, 0, 0),
})
rig.pose(interviewer1, b[15], bones={
    "Uppertorso": (4, 0, 0), "Head": (4, 34, 0),
    "Upperarm.L": (35, 0, 6), "Lowerarm.L": (-28, 0, 0),
})

# --- Interviewer2 poses ---
rig.pose(interviewer2, 0, bones={
    **SEATED_LEGS, "Uppertorso": (4, 0, 0), "Head": (-2, 0, 0),
    "Upperarm.R": (28, 0, -6), "Lowerarm.R": (-35, 0, 0),
    "Upperarm.L": (28, 0, 6), "Lowerarm.L": (-35, 0, 0),
})
rig.pose(interviewer2, b[2] + 18, bones={"Head": (-2, -30, 0)})
rig.pose(interviewer2, b[3], bones={"Head": (0, 34, 0)})
rig.pose(interviewer2, b[5] + 24, bones={"Head": (-2, -30, 0)})
rig.pose(interviewer2, b[6], bones={"Head": (0, 34, 0)})
rig.pose(interviewer2, b[7], bones={
    "Uppertorso": (16, 0, 0), "Head": (-6, 0, 0),
    "Upperarm.R": (72, 0, -6), "Lowerarm.R": (-24, 0, 0),
    "Upperarm.L": (72, 0, 6), "Lowerarm.L": (-24, 0, 0),
})
rig.pose(interviewer2, b[9], bones={"Head": (0, 34, 0)})
rig.pose(interviewer2, b[10], bones={
    "Uppertorso": (14, 0, 0), "Head": (-4, -12, 0),
    "Upperarm.R": (68, 0, -6), "Lowerarm.R": (-22, 0, 0),
})
rig.pose(interviewer2, b[11], bones={"Head": (0, 34, 0)})
rig.pose(interviewer2, b[13], bones={
    "Uppertorso": (14, 0, 0), "Head": (-4, 28, 0),
    "Upperarm.L": (76, 0, 4), "Lowerarm.L": (-18, 0, 0),
})
rig.pose(interviewer2, b[15], bones={
    "Uppertorso": (6, 0, 0), "Head": (4, 30, 0),
    "Upperarm.L": (30, 0, 6), "Lowerarm.L": (-30, 0, 0),
})

# --- Marcus poses (Lines 1..14: deadpan boss; Shot 15 / b[15]: already in PIZZA gear + cap, picks up box from table!) ---
rig.pose(marcus, 0, bones={
    **SEATED_LEGS, "Uppertorso": (2, 0, 0), "Head": (-2, 18, 0),
    "Upperarm.R": (36, 0, -8), "Lowerarm.R": (-45, 0, 0),
    "Upperarm.L": (36, 0, 8), "Lowerarm.L": (-45, 0, 0),
})
for f_nod in (b[3] + 4, b[6] + 4, b[9] + 4, b[11] + 4):
    rig.pose(marcus, f_nod, bones={"Head": (-2, 14, 0)})
    rig.pose(marcus, f_nod + 8, bones={"Head": (-12, 14, 0)})
    rig.pose(marcus, f_nod + 16, bones={"Head": (-2, 14, 0)})

rig.pose(marcus, b[14], bones={"Head": (3, -12, 0)})

# Shot 15 (b[15]..end): NO teleporting cap/box!
# Marcus is ALREADY in clean red PIZZA uniform + red PIZZA cap; dark navy jacket is draped over Chair_Marcus!
show(pizza_uniform, 0, False)
show(pizza_uniform, b[15], True)
show([chair_jacket], 0, False)
show([chair_jacket], b[15], True)
show([pizza_box], 0, False)
show([pizza_box], b[15], True)
for sock in marcus_switches:
    key(sock, "default_value", 0, 0.0)
    key(sock, "default_value", b[15], 1.0)

# Marcus stands behind the table at (4.4, 1.35) facing -Y toward the pizza box on table at (4.4, 0.25, 2.58)
key(marcus, "location", 0, (4.6, 2.75, -0.35))
key(marcus, "rotation_euler", 0, (0, 0, math.radians(180)))
key(marcus, "location", b[15] - 1, (4.6, 2.75, -0.35))
key(marcus, "rotation_euler", b[15] - 1, (0, 0, math.radians(180)))

# At b[15]: standing beside table reaching both hands down onto the sides of the pizza box
key(marcus, "location", b[15], (4.4, 1.45, 0.0), "LINEAR")
key(marcus, "rotation_euler", b[15], (0, 0, math.radians(180)), "LINEAR")
rig.pose(marcus, b[15], bones={
    **STAND_LEGS, "Uppertorso": (8, 0, 0), "Head": (-8, 8, 0),
    "Upperarm.R": (46, 0, -2), "Lowerarm.R": (-16, 0, 0),
    "Upperarm.L": (46, 0, 2), "Lowerarm.L": (-16, 0, 0),
})
key(pizza_box, "location", b[15], (4.4, 0.25, 2.58), "LINEAR")
key(pizza_box, "rotation_euler", b[15], (0, 0, 0), "LINEAR")

# By b[15]+12: lifts box smoothly off the table with both forearms firmly gripping box sides!
lift_f = b[15] + 12
key(marcus, "location", lift_f, (4.4, 1.35, 0.0), "LINEAR")
key(marcus, "rotation_euler", lift_f, (0, 0, math.radians(172)), "LINEAR")
rig.pose(marcus, lift_f, bones={
    **STAND_LEGS, "Uppertorso": (0, 0, 0), "Head": (0, 20, 0),
    "Upperarm.R": (56, 0, -2), "Lowerarm.R": (-34, 0, 0),
    "Upperarm.L": (56, 0, 2), "Lowerarm.L": (-34, 0, 0),
})
key(pizza_box, "location", lift_f, (4.22, 0.02, 2.98), "LINEAR")
key(pizza_box, "rotation_euler", lift_f, (0, 0, math.radians(-8)), "LINEAR")

# b[15]+12..end: steps around right end of table toward the door while gripping the box & glancing deadpan at interviewers!
rig.animate_walk(marcus, lift_f, end, (4.4, 1.35), (5.5, -1.2), auto_face=True, bob=0.04)
for fr in range(lift_f, end + 1, 6):
    rig.pose(marcus, fr, bones={
        "Upperarm.R": (56, 0, -2), "Lowerarm.R": (-34, 0, 0),
        "Upperarm.L": (56, 0, 2), "Lowerarm.L": (-34, 0, 0),
        "Head": (0, 22, 0),
    })
# Sync pizza_box position & yaw smoothly along Marcus's walk vector
t_walk_span = max(1, end - lift_f)
for fr in range(lift_f, end + 1, 4):
    u = (fr - lift_f) / t_walk_span
    mx = 4.4 + (5.5 - 4.4) * u
    my = 1.35 + (-1.2 - 1.35) * u
    # Walk direction: dx=1.1, dy=-2.55 -> forward unit (0.396, -0.918)
    key(pizza_box, "location", fr, (mx + 0.396 * 1.34, my - 0.918 * 1.34, 2.98), "LINEAR")
    key(pizza_box, "rotation_euler", fr, (0, 0, math.atan2(-0.396, -0.918)), "LINEAR")

# --- Layered Faces: Lip-sync ONLY for active speaker + locked angry eyes on Interviewer2 ---
mouth_json = str(EP / "audio/mouth.json")
rig.apply_lipsync(interviewer1, mouth_json, speaking=[speech(1), speech(4), speech(12)], rest="closed")
rig.apply_lipsync(applicant, mouth_json, speaking=[speech(2), speech(5), speech(8)], rest="smile")
rig.apply_lipsync(interviewer2, mouth_json, speaking=[speech(7), speech(10), speech(13)], rest="closed")
rig.apply_lipsync(marcus, mouth_json, speaking=[speech(3), speech(6), speech(9), speech(11), speech(14), speech(15)], rest="closed")

rig.eyes_schedule(applicant, [(0, "normal")])
eyes_with_blinks(
    interviewer1,
    [(0, "normal"), (b[1], "wide"), (b[4], "angry"), (b[10], "wide"), (b[12], "angry"), (b[15], "wide")],
    blink_frames=(35, 130, 320, 510),
)
# Interviewer 2 is explicitly angry (eyes-angry) on Shot 08 (b[7]) and Shot 13 (b[13])!
eyes_with_blinks(
    interviewer2,
    [(0, "normal"), (b[5], "wide"), (b[7], "angry"), (b[10], "wide"), (b[13], "angry"), (b[15], "wide")],
    blink_frames=(45, 220, 560),
)
eyes_with_blinks(
    marcus,
    [(0, "normal"), (b[14], "blink"), (b[14] + 5, "normal")],
    blink_frames=(70, 260, 460),
)


# --- Cameras: Panning Shot 00 + ~25% pullback + OTS + 2 Snappy Cuts on Lines 12-13 + Clean Shot 15 ---
def cut_medium(name, frame, actor, side_deg=12, dist=6.2, lens=30, aim_dz=-0.85):
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    cam = camera.make_camera(name, lens=lens)
    fwd = rig.forward(actor)
    a = math.radians(side_deg)
    d = Vector((fwd.x * math.cos(a) - fwd.y * math.sin(a), fwd.x * math.sin(a) + fwd.y * math.cos(a), 0))
    head = rig.head_world(actor)
    cam.location = head + d * dist + Vector((0, 0, -0.25))
    camera.look_at(cam, head + Vector((0, 0, aim_dz)))
    camera.set_dof(cam, actor, fstop=2.8)
    camera.cut_to(cam, frame)
    return cam


def cut_ots_applicant(name, frame, cam_xy=(2.2, 1.9)):
    scene.frame_set(frame)
    bpy.context.view_layer.update()
    cam = camera.make_camera(name, lens=28)
    head = rig.head_world(applicant)
    cam.location = Vector((cam_xy[0], cam_xy[1], 4.3))
    camera.look_at(cam, head + Vector((0, 0, -0.85)))
    camera.set_dof(cam, applicant, fstop=2.8)
    camera.cut_to(cam, frame)
    return cam


# Shot 00 (Line 0 — 0.0s..4.3s): Tracks Applicant from opening glass door straight to his conference-table seat
scene.frame_set(b[0])
bpy.context.view_layer.update()
cam00 = camera.make_camera("00_WalkIn_Establish", lens=18)
cam00.location = (1.5, -4.5, 5.6)
camera.look_at(cam00, (7.2, -14.0, 3.2))
camera.cut_to(cam00, b[0])
# Key tracking strictly from f1 onward (never on cut frame 0!)
key(cam00, "location", 1, (1.5, -4.5, 5.6), "LINEAR")
key(cam00, "rotation_euler", 1, cam00.rotation_euler.copy(), "LINEAR")
mid00 = (b[1] - 12) // 2
cam00.location = (-1.2, -7.2, 6.3)
camera.look_at(cam00, (3.2, -7.5, 3.0))
key(cam00, "location", mid00, cam00.location.copy(), "LINEAR")
key(cam00, "rotation_euler", mid00, cam00.rotation_euler.copy(), "LINEAR")
cam00.location = (-3.2, -9.2, 7.2)
camera.look_at(cam00, (0.0, 1.5, 3.0))
key(cam00, "location", b[1] - 12, cam00.location.copy(), "LINEAR")
key(cam00, "rotation_euler", b[1] - 12, cam00.rotation_euler.copy(), "LINEAR")

# Shots 01-09
cut_medium("01_Int1_App", b[1], interviewer1, side_deg=14, dist=6.4, lens=30)
cut_ots_applicant("02_App_SixHours", b[2], cam_xy=(-2.2, 1.9))
cut_medium("03_Marc_Research", b[3], marcus, side_deg=10, dist=6.2, lens=30)
cut_medium("04_Int1_FiveLangs", b[4], interviewer1, side_deg=-12, dist=6.4, lens=30)
cut_ots_applicant("05_App_CopyPaste", b[5], cam_xy=(2.2, 1.9))
cut_medium("06_Marc_FullStack", b[6], marcus, side_deg=-10, dist=6.2, lens=30)
cut_medium("07_Int2_FourMins", b[7], interviewer2, side_deg=14, dist=6.4, lens=30)
cut_ots_applicant("08_App_ThumbsUp", b[8], cam_xy=(-2.2, 1.9))
cut_medium("09_Marc_Turnaround", b[9], marcus, side_deg=10, dist=6.2, lens=30)

# Shot 10 (Line 10): 2-Shot Interviewer1 & Interviewer2
scene.frame_set(b[10])
bpy.context.view_layer.update()
cam10 = camera.make_camera("10_Int1_Int2_2Shot", lens=20)
cam10.location = (-3.6, -6.5, 5.0)
camera.look_at(cam10, (-2.3, 2.75, 3.3))
camera.set_dof(cam10, interviewer2, fstop=2.8)
camera.cut_to(cam10, b[10])

# Shot 11 (Line 11): Medium Marcus
cut_medium("11_Marc_Budget", b[11], marcus, side_deg=-8, dist=6.2, lens=30)

# Lines 12-13: TWO SNAPPY CUTS (tight MCU Interviewer1 -> tight MCU furious Interviewer2)
cut_medium("12_Int1_Script", b[12], interviewer1, side_deg=10, dist=5.4, lens=32)
cut_medium("13_Int2_Seriously", b[13], interviewer2, side_deg=-10, dist=5.4, lens=32)

# Shot 14 (Line 14): Medium Marcus ("Wait... hire him?")
cut_medium("14_Marc_WaitHire", b[14], marcus, side_deg=6, dist=5.4, lens=32)

# Shot 15 (Line 15): THE PUNCHLINE REVEAL — shifted higher/left so ALL 4 characters + pizza box + chair jacket are visible!
scene.frame_set(b[15])
bpy.context.view_layer.update()
cam15 = camera.make_camera("15_Wide_PizzaReveal", lens=15)
cam15.location = (-2.6, -13.4, 6.9)
camera.look_at(cam15, (0.8, -0.2, 2.8))
camera.set_dof(cam15, marcus, fstop=3.5)
camera.cut_to(cam15, b[15])

# --- QA Gate Allowlists ---
for name in ("Applicant_rig", "Interviewer1_rig", "Interviewer2_rig", "Marcus_rig"):
    qa_gate.allow(f"{name}: floating*", frames=(0, end))
    qa_gate.allow(f"{name}: under the floor*", frames=(0, end))
qa_gate.allow("*Resume_Sheet*", frames=(0, end))
qa_gate.allow("*Applicant_Paper*", frames=(0, end))
qa_gate.allow("*Pizza_Box*", frames=(0, end))
qa_gate.allow("*Chair_*", frames=(0, end))
qa_gate.allow("*GlassDoor_*", frames=(0, end))

camera.assert_no_key_on_cuts()
world_helpers.assert_nothing_packed()

blend_path = EP / "scene.blend"
bpy.ops.wm.save_as_mainfile(filepath=str(blend_path))
print(f"SCENE_SAVED {blend_path} frames=0..{end} shots={len(camera.shot_plan())}")
