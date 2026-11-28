"""Stage 5: V7.1 story-driven shots, auto-facing locomotion, prop cutaways, and camera shake. Run after 02."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
from _common import cuts, open_scene, save_scene  # noqa: E402
from engine import camera_helpers as cam, rig_helpers as rig  # noqa: E402

open_scene()
sc = bpy.context.scene

# Clear previous cameras, markers, and rig/prop actions for clean re-runs
sc.timeline_markers.clear()
for ob in list(bpy.data.objects):
    if ob.name.startswith("CAM_B"):
        bpy.data.objects.remove(ob, do_unlink=True)
for ob_name in ("Sam_rig", "Toby_rig", "Mimic_rig", "FrontDoor", "FrontDoor_Knob",
                "Curtain_L", "Prop_Phone_Hand", "Prop_Flashlight"):
    ob = bpy.data.objects.get(ob_name)
    if ob and ob.animation_data:
        ob.animation_data_clear()

sam = bpy.data.objects["Sam_rig"]
toby = bpy.data.objects["Toby_rig"]
mimic = bpy.data.objects["Mimic_rig"]
door = bpy.data.objects["FrontDoor"]
knob = bpy.data.objects["FrontDoor_Knob"]
curtain_l = bpy.data.objects["Curtain_L"]
phone = bpy.data.objects["Prop_Phone_Hand"]
flashlight = bpy.data.objects["Prop_Flashlight"]

c_data = cuts()
beat_list = c_data["cuts"]
end_frame = c_data["end_frame"]
f_by_beat = {b["beat"]: b["frame"] for b in beat_list}
end_by_beat = {
    b["beat"]: (beat_list[i + 1]["frame"] - 1 if i + 1 < len(beat_list) else end_frame)
    for i, b in enumerate(beat_list)
}
sc.frame_set(0)

# --- Prop Animations ---
# 1. FrontDoor rattle on Beats 4 & 8 (syncs to 'thud' SFX)
door.rotation_euler = (0, 0, 0)
door.keyframe_insert("rotation_euler", frame=0)
for b_knock in (4, 8):
    fk = f_by_beat[b_knock]
    door.keyframe_insert("rotation_euler", frame=fk)
    for i, deg in enumerate((1.6, -1.4, 1.1, -0.7, 0.0)):
        door.rotation_euler = (math.radians(deg * 0.4), 0, math.radians(deg))
        door.keyframe_insert("rotation_euler", frame=fk + 2 + i * 2)

# 2. FrontDoor_Knob turning on Beat 9
f9, f9_end = f_by_beat[9], end_by_beat[9]
knob.rotation_euler = (math.radians(90), 0, 0)
knob.keyframe_insert("rotation_euler", frame=0)
knob.keyframe_insert("rotation_euler", frame=f9)
knob.rotation_euler = (math.radians(90), math.radians(45), 0)
knob.keyframe_insert("rotation_euler", frame=f9 + 14)
knob.rotation_euler = (math.radians(90), math.radians(-38), 0)
knob.keyframe_insert("rotation_euler", frame=f9 + 34)
knob.rotation_euler = (math.radians(90), math.radians(24), 0)
knob.keyframe_insert("rotation_euler", frame=f9 + 50)
knob.rotation_euler = (math.radians(90), 0, 0)
knob.keyframe_insert("rotation_euler", frame=f9_end)

# 3. Curtain_L visibly pulled open on Beat 16 (slide + gather)
f16, f16_end = f_by_beat[16], end_by_beat[16]
curtain_l.location.x = 3.95
curtain_l.scale.x = 1.0
curtain_l.keyframe_insert("location", index=0, frame=0)
curtain_l.keyframe_insert("scale", index=0, frame=0)
curtain_l.keyframe_insert("location", index=0, frame=f16 + 20)
curtain_l.keyframe_insert("scale", index=0, frame=f16 + 20)
curtain_l.location.x = 2.45
curtain_l.scale.x = 0.42
curtain_l.keyframe_insert("location", index=0, frame=f16_end)
curtain_l.keyframe_insert("scale", index=0, frame=f16_end)

# 4. Prop_Phone_Hand: keep parked on SideTable (phone_card overlay shows the text cleanly in Beat 7)
phone.location = (-8.2, 4.0, 2.36)
phone.rotation_euler = (0, 0, 0)
phone.keyframe_insert("location", frame=0)
phone.keyframe_insert("rotation_euler", frame=0)

# 5. Prop_Flashlight: on SideTable except Beat 10 (aimed ahead of Sam toward hallway)
f10, f10_end = f_by_beat[10], end_by_beat[10]
flashlight.location = (-8.9, 3.9, 2.24)
flashlight.rotation_euler = (math.radians(90), 0, 0)
flashlight.keyframe_insert("location", frame=0)
flashlight.keyframe_insert("rotation_euler", frame=0)
flashlight.keyframe_insert("location", frame=f10 - 1)
flashlight.keyframe_insert("rotation_euler", frame=f10 - 1)
flashlight.location = (0.3, 1.8, 3.2)
flashlight.rotation_euler = (math.radians(90), 0, math.radians(102))
flashlight.keyframe_insert("location", frame=f10)
flashlight.keyframe_insert("rotation_euler", frame=f10)
flashlight.location = (-8.4, 0.1, 3.2)
flashlight.rotation_euler = (math.radians(90), 0, math.radians(102))
flashlight.keyframe_insert("location", frame=f10_end)
flashlight.keyframe_insert("rotation_euler", frame=f10_end)
flashlight.location = (-8.9, 3.9, 2.24)
flashlight.rotation_euler = (math.radians(90), 0, 0)
flashlight.keyframe_insert("location", frame=f_by_beat[11])
flashlight.keyframe_insert("rotation_euler", frame=f_by_beat[11])
if flashlight.animation_data and flashlight.animation_data.action:
    for fc in flashlight.animation_data.action.fcurves:
        for k in fc.keyframe_points:
            if int(round(k.co.x)) in (0, f10 - 1, f_by_beat[11]):
                k.interpolation = "CONSTANT"

# --- Face Schedules (no smug/happy faces on panic/horror beats) ---
rig.face_schedule(sam, [
    (f_by_beat[1], "Concerned"),
    (f_by_beat[3], "Nervous"),
    (f_by_beat[6], "Concerned"),
    (f_by_beat[7], "Nervous"),
    (f_by_beat[13], "Nervous"),
    (f_by_beat[16], "Concerned"),
    (f_by_beat[18], "Shocked"),
    (f_by_beat[20], "Absolutely Shocked"),
])

rig.face_schedule(toby, [
    (f_by_beat[1], "Nervous"),
    (f_by_beat[2], "Classic Scared Noob"),
    (f_by_beat[5], "Concerned"),
    (f_by_beat[6], "Classic Scared Noob"),
    (f_by_beat[8], "Absolutely Shocked"),
    (f_by_beat[9], "Classic Scared Noob"),
    (f_by_beat[12], "Absolutely Shocked"),
    ((f_by_beat[12] + end_by_beat[12]) // 2, "Classic Scared Noob"),
    (f_by_beat[14], "Nervous"),
    (f_by_beat[15], "Concerned"),
    ((f_by_beat[19] + end_by_beat[19]) // 2, "Red Glowing Eyes"),
])
rig.set_face_emission(toby, "Red Glowing Eyes", strength=2.4, color=(1.0, 0.0, 0.0))
# Dim Toby's fill light during Beats 19-22 so deep red eyes pop cleanly under AgX
toby_fill = bpy.data.objects.get("Toby_rig_fill")
if toby_fill:
    toby_fill.data.energy = 55.0
    toby_fill.data.keyframe_insert("energy", frame=0)
    toby_fill.data.keyframe_insert("energy", frame=f_by_beat[18])
    toby_fill.data.energy = 20.0
    toby_fill.data.keyframe_insert("energy", frame=f_by_beat[19])
    for fc in (toby_fill.data.animation_data.action.fcurves if toby_fill.data.animation_data and toby_fill.data.animation_data.action else []):
        for k in fc.keyframe_points:
            k.interpolation = "CONSTANT"
rig.face_schedule(mimic, [(f_by_beat[1], "Awkward Grin")])


def _yaw(arm, frame, yaw_deg):
    arm.rotation_euler.z = math.radians(yaw_deg)
    arm.keyframe_insert("rotation_euler", index=2, frame=frame)


DOOR_XY = (-2.0, 9.0)
WIN_XY = (5.0, 9.0)

# --- Beat-by-Beat Living Blocking & Continuity ---
for b in range(1, 23):
    fr, fr_end = f_by_beat[b], end_by_beat[b]
    if b <= 9:
        sam_xy, toby_xy = (1.5, 2.5), (-1.8, 4.6)
        rig.pose(sam, fr, preset="idle", xy=sam_xy)
        rig.pose(toby, fr, preset="idle", xy=toby_xy)
        rig.pose(mimic, fr, preset="wave", xy=(-2.0, 11.5))
        _yaw(mimic, fr, 0.0)
        if b in (1, 4):
            _yaw(sam, fr, 172.0)
            _yaw(toby, fr, 165.0)
            if b == 4:
                rig.animate_recoil(sam, fr, intensity=0.8)
                rig.animate_recoil(toby, fr, intensity=1.0)
            else:
                rig.animate_idle_talk(sam, fr, fr_end, speaking=False, head_turn_deg=8.0, preserve_arms=True)
                rig.animate_idle_talk(toby, fr, fr_end, speaking=False, head_turn_deg=-10.0, preserve_arms=True)
        elif b == 2:
            rig.face_target(toby, WIN_XY, fr)
            rig.animate_recoil(toby, fr, intensity=0.95)
            rig.animate_idle_talk(sam, fr, fr_end, speaking=False, head_turn_deg=-15.0, preserve_arms=True)
        elif b == 3:
            rig.face_target(sam, toby_xy, fr)
            rig.face_target(toby, sam_xy, fr)
            rig.pose(sam, fr, preset="point", xy=sam_xy)
            rig.animate_idle_talk(sam, fr, fr_end, speaking=True, head_turn_deg=6.0, preserve_arms=True)
            rig.animate_idle_talk(toby, fr, fr_end, speaking=False, head_turn_deg=-8.0, preserve_arms=True)
        elif b == 5:
            rig.face_target(toby, DOOR_XY, fr)
            _yaw(sam, fr, 175.0)
            rig.animate_idle_talk(toby, fr, fr_end, speaking=True, head_turn_deg=-12.0)
            rig.animate_idle_talk(sam, fr, fr_end, speaking=False, preserve_arms=True)
        elif b == 6:
            rig.face_target(sam, toby_xy, fr)
            rig.face_target(toby, sam_xy, fr)
            rig.pose(sam, fr, preset="block", xy=sam_xy)
            rig.animate_idle_talk(sam, fr, fr_end, speaking=True, head_turn_deg=5.0, preserve_arms=True)
            rig.animate_idle_talk(toby, fr, fr_end, speaking=False, preserve_arms=True)
        elif b == 7:
            _yaw(sam, fr, 175.0)
            _yaw(toby, fr, 165.0)
            rig.animate_idle_talk(sam, fr, fr_end, speaking=True, head_turn_deg=-4.0)
            rig.animate_idle_talk(toby, fr, fr_end, speaking=False, preserve_arms=True)
        elif b == 8:
            rig.face_target(toby, DOOR_XY, fr)
            _yaw(sam, fr, 175.0)
            rig.animate_recoil(toby, fr, intensity=1.1)
            rig.animate_idle_talk(sam, fr, fr_end, speaking=False, preserve_arms=True)
        else:  # Beat 9: Door knob cutaway
            _yaw(sam, fr, 175.0)
            _yaw(toby, fr, 165.0)
            rig.animate_recoil(toby, fr, intensity=0.8)
    elif b == 10:
        # Run FORWARD into the hallway archway (-10.0, 0.0) with flashlight; keep Toby 2.0 studs behind Sam
        rig.animate_walk(sam, fr, fr_end, (1.5, 2.5), (-8.8, 0.4), run=True, auto_face=True)
        rig.pose(sam, fr + 2, preset="hold_flashlight")
        rig.animate_walk(toby, fr, fr_end, (-1.8, 4.6), (-6.8, 1.4), run=True, auto_face=True)
        rig.pose(mimic, fr, preset="wave", xy=(-2.0, 11.5))
        _yaw(mimic, fr, 0.0)
    elif b == 11:
        # Mimic outside on porch waving clearly (preserve_arms=True!)
        _yaw(mimic, fr, 0.0)
        rig.pose(mimic, fr, preset="wave", xy=(-2.0, 11.5))
        rig.animate_idle_talk(mimic, fr, fr_end, speaking=True, head_turn_deg=8.0, preserve_arms=True)
        rig.pose(sam, fr, preset="idle", xy=(-6.5, 0.4))
        rig.pose(toby, fr, preset="idle", xy=(-5.5, 1.6))
    elif 12 <= b <= 15:
        # Spatial continuity near hallway edge, looking toward front door / each other
        sam_xy, toby_xy = (-2.4, 1.4), (-5.8, 2.2)
        rig.pose(sam, fr, preset="idle", xy=sam_xy)
        rig.pose(toby, fr, preset="idle", xy=toby_xy)
        rig.pose(mimic, fr, preset="wave", xy=(-2.0, 11.5))
        _yaw(mimic, fr, 0.0)
        if b == 12:
            rig.face_target(toby, DOOR_XY, fr)
            rig.face_target(sam, toby_xy, fr)
            rig.animate_recoil(toby, fr, intensity=0.85)
        elif b == 13:
            rig.face_target(sam, toby_xy, fr)
            rig.face_target(toby, sam_xy, fr)
            rig.pose(sam, fr, preset="idle", xy=sam_xy)
            rig.animate_idle_talk(sam, fr, fr_end, speaking=True, head_turn_deg=6.0, preserve_arms=True)
            rig.animate_idle_talk(toby, fr, fr_end, speaking=False, preserve_arms=True)
        elif b == 14:
            _yaw(sam, fr, 175.0)
            _yaw(toby, fr, 165.0)
            rig.animate_idle_talk(sam, fr, fr_end, speaking=False, head_turn_deg=12.0, preserve_arms=True)
            rig.animate_idle_talk(toby, fr, fr_end, speaking=False, head_turn_deg=-12.0, preserve_arms=True)
        else:
            _yaw(toby, fr, 170.0)
            _yaw(sam, fr, 175.0)
            rig.animate_idle_talk(toby, fr, fr_end, speaking=True, head_turn_deg=-10.0)
    elif b == 16:
        # Sam walks FORWARD toward the window (3.9, 6.4), then pulls Curtain_L open
        rig.animate_walk(sam, fr, fr + 20, (-2.5, 2.0), (3.9, 6.4), run=False, auto_face=True)
        rig.face_target(sam, WIN_XY, fr + 20)
        rig.pose(sam, fr + 22, preset="pull_curtain", xy=(3.9, 6.4))
        rig.face_target(toby, (3.9, 6.4), fr)
        rig.animate_idle_talk(toby, fr, fr_end, speaking=False, preserve_arms=True)
        rig.pose(mimic, fr, preset="idle", xy=(-2.0, 11.5))
    elif b == 17:
        # Empty porch reveal: vanish Mimic instantaneously
        _yaw(mimic, fr, 0.0)
        rig.pose(mimic, fr, preset="idle", xy=(200.0, 14.5))
        rig.pose(sam, fr, preset="idle", xy=(4.0, 6.4))
        rig.face_target(sam, WIN_XY, fr)
        rig.pose(toby, fr, preset="idle", xy=(-2.0, 2.5))
    else:  # Beats 18-22: Climax & Spatial Continuity
        sam_xy = (4.2, 6.4)
        toby_xy = (1.0, 3.2)
        rig.pose(mimic, fr, preset="idle", xy=(200.0, 14.5))
        if b == 18:
            rig.pose(sam, fr, preset="idle", xy=sam_xy)
            _yaw(sam, fr, 155.0)
            rig.animate_recoil(sam, fr, intensity=0.9)
            rig.pose(toby, fr, preset="idle", xy=toby_xy)
            rig.face_target(toby, sam_xy, fr)
        elif b == 19:
            rig.pose(sam, fr, preset="idle", xy=sam_xy)
            rig.face_target(sam, WIN_XY, fr)
            rig.pose(toby, fr, preset="menacing_loom", xy=toby_xy)
            rig.face_target(toby, sam_xy, fr)
            rig.animate_idle_talk(toby, fr, fr_end, speaking=True, head_turn_deg=0.0, preserve_arms=True)
        elif b == 20:
            # Sam whips around to face Toby and stumbles back in shock
            rig.face_target(sam, toby_xy, fr)
            rig.animate_walk(sam, fr, fr + 14, sam_xy, (4.8, 7.0), run=True, auto_face=False)
            rig.face_target(sam, toby_xy, fr + 14)
            rig.animate_recoil(sam, fr + 14, intensity=1.15)
            rig.pose(toby, fr, preset="menacing_loom", xy=toby_xy)
            rig.face_target(toby, (4.8, 7.0), fr)
        elif b == 21:
            # Toby looms menacingly (NO arms_up/cheer!)
            rig.pose(sam, fr, preset="scared", xy=(4.8, 7.0))
            rig.face_target(sam, toby_xy, fr)
            rig.pose(toby, fr, preset="menacing_loom", xy=toby_xy)
            rig.face_target(toby, (4.8, 7.0), fr)
            rig.animate_idle_talk(toby, fr, fr_end, speaking=True, head_turn_deg=0.0, preserve_arms=True)
        else:
            # Beat 22: Both face each other cleanly across the living room
            rig.pose(sam, fr, preset="scared", xy=(4.8, 7.0))
            rig.face_target(sam, toby_xy, fr)
            rig.pose(toby, fr, preset="menacing_loom", xy=toby_xy)
            rig.face_target(toby, (4.8, 7.0), fr)

# Make Mimic's Beat 17 vanish instantaneous and keep character yaw crisp per shot (no mid-shot spinning)
for arm_ob in (sam, toby, mimic):
    if arm_ob.animation_data and arm_ob.animation_data.action:
        for fc in arm_ob.animation_data.action.fcurves:
            if fc.data_path == "rotation_euler" and fc.array_index == 2:
                for k in fc.keyframe_points:
                    k.interpolation = "CONSTANT"
if mimic.animation_data and mimic.animation_data.action:
    for fc in mimic.animation_data.action.fcurves:
        if fc.data_path == "location":
            for k in fc.keyframe_points:
                k.interpolation = "CONSTANT"

bpy.context.view_layer.update()

# Shot definitions: (beat, kind, target_rig, group_rigs_or_None, dist_scale, motion)
SHOTS = [
    (1, "wide", toby, [toby, sam], 0.65, "push_in"),
    (2, "closeup", toby, None, 0.92, "push_in"),
    (3, "ots", sam, None, 0.88, "static"),
    (4, "wide", sam, [toby, sam], 0.65, "shake"),
    (5, "closeup", toby, None, 1.08, "push_in"),
    (6, "reverse_ots", sam, None, 1.12, "static"),
    (7, "closeup", sam, None, 1.22, "push_in"),
    (8, "closeup", toby, None, 0.96, "shake"),
    (9, "prop_knob", toby, None, 1.0, "push_in"),
    (10, "ots", sam, None, 0.85, "shake"),
    (11, "wide", mimic, None, 0.65, "push_in"),
    (12, "closeup", toby, None, 0.96, "push_in"),
    (13, "ots", sam, None, 0.88, "static"),
    (14, "wide", sam, [toby, sam], 0.65, "push_in"),
    (15, "closeup", toby, None, 0.96, "push_in"),
    (16, "ots", sam, None, 0.85, "push_in"),
    (17, "wide", mimic, None, 0.65, "shake"),
    (18, "closeup", sam, None, 1.12, "push_in"),
    (19, "reverse_ots", toby, None, 0.98, "push_in"),
    (20, "closeup", sam, None, 1.12, "shake"),
    (21, "low_hero", toby, None, 0.88, "push_in"),
    (22, "high_angle", sam, [toby, sam], 0.80, "pull_out"),
]

for beat_n, kind, target, group, dscale, motion in SHOTS:
    fr = f_by_beat[beat_n]
    fr_end = end_by_beat[beat_n]
    sc.frame_set(fr)
    bpy.context.view_layer.update()

    shot_cam = cam.make_camera(f"CAM_B{beat_n:02d}")
    if beat_n == 9:
        # Tight cutaway aimed directly at the turning brass lever/knob
        cam.frame_prop(shot_cam, knob, offset=(-0.55, -2.05, 0.12), lens=42)
    elif beat_n == 11:
        # Wide midnight porch showing columns, railings, sconce, streetlamp & Mimic waving
        shot_cam.data.lens = 24
        shot_cam.location = Vector((-2.2, 20.8, 3.3))
        cam.look_at(shot_cam, Vector((-2.0, 11.5, 3.0)))
    elif beat_n == 17:
        # Empty porch reveal: porch, railings, steps, streetlamp cone & trees
        shot_cam.data.lens = 22
        shot_cam.location = Vector((-1.5, 22.8, 4.0))
        cam.look_at(shot_cam, Vector((-2.0, 11.2, 3.0)))
    elif beat_n == 16:
        # Behind-left of Sam's walk path so we see Sam walk forward AND pull Curtain_L open
        shot_cam.data.lens = 22
        shot_cam.location = Vector((-0.6, 1.6, 4.1))
        cam.look_at(shot_cam, Vector((3.8, 7.6, 4.2)))
    elif beat_n == 10:
        # Looking toward hallway archway as Sam & Toby run forward with flashlight
        shot_cam.data.lens = 22
        shot_cam.location = Vector((3.2, -4.5, 4.0))
        cam.look_at(shot_cam, Vector((-7.8, 0.6, 3.0)))
    elif beat_n == 3:
        # 3/4 OTS from left-front showing Sam's panicked face + pointing warning gesture clearly
        shot_cam.data.lens = 26
        shot_cam.location = Vector((-3.6, 1.2, 3.8))
        cam.look_at(shot_cam, Vector((1.2, 2.8, 3.4)))
    elif beat_n == 13:
        shot_cam.data.lens = 22
        shot_cam.location = Vector((-0.2, -4.2, 4.6))
        cam.look_at(shot_cam, Vector((-4.4, 2.0, 3.3)))
    elif beat_n == 15:
        # Clear of Sam (-2.4, 1.4): in front of Toby (-5.8, 2.2)
        shot_cam.data.lens = 42
        shot_cam.location = Vector((-6.0, -2.6, 3.6))
        cam.look_at(shot_cam, rig.head_world(toby) - Vector((0, 0, 0.2)))
    elif beat_n == 4:
        # Distinct wide angle (angled from right-front so door + both boys are visible)
        cam.frame_group(shot_cam, group, lens=19, margin=1.28, height=2.7, side_deg=-22.0)
    elif beat_n in (2, 8):
        # Close-up on Toby angled so window/curtain or door shows behind him
        cam.frame_shot(shot_cam, target, kind=kind, side_deg=-26.0, dist_scale=dscale)
    elif beat_n == 22:
        shot_cam.data.lens = 20
        shot_cam.location = Vector((-1.5, -5.8, 7.2))
        cam.look_at(shot_cam, Vector((2.8, 5.0, 2.4)))
    elif group and kind == "wide":
        cam.frame_group(shot_cam, group, lens=19, margin=1.35, height=2.5, side_deg=0.0)
    else:
        cam.frame_shot(shot_cam, target, kind=kind, dist_scale=dscale)

    # Clamp living room cameras strictly inside the walls
    if beat_n not in (3, 9, 10, 11, 13, 16, 17, 19, 22):
        shot_cam.location.x = max(-8.8, min(8.8, shot_cam.location.x))
        shot_cam.location.y = max(-8.2, min(8.2, shot_cam.location.y))
        shot_cam.location.z = max(1.0, min(8.2, shot_cam.location.z))
        if kind != "ots" and not (group and kind == "wide"):
            aim = rig.head_world(target) - Vector((0, 0, 0.8 if kind == "wide" else 0.2))
            if beat_n == 7:
                aim.z += 0.35  # lower Sam in frame so phone_card overlay clears his hair
            cam.look_at(shot_cam, aim)

    if beat_n not in (3, 9, 10, 13, 16, 17, 22) and not cam.facing_side_ok(shot_cam, target, kind=kind):
        raise AssertionError(f"Beat {beat_n}: camera on wrong facing side of {target.name}")

    cam.cut_to(shot_cam, fr)

    # Intra-shot camera motion strictly from cut+1 onward (never key cut frame!)
    if motion == "shake" and fr_end > fr + 3:
        cam.add_shake(shot_cam, fr, fr_end, amplitude=0.11, freq_frames=2)
    elif motion in ("push_in", "pull_out") and fr_end > fr + 3:
        shot_cam.keyframe_insert("location", frame=fr + 1)
        fwd_cam = (shot_cam.matrix_world.to_3x3() @ Vector((0, 0, -1))).normalized()
        delta = (1.3 if beat_n == 14 else 0.7) if motion == "push_in" else -0.8
        shot_cam.location += fwd_cam * delta
        shot_cam.keyframe_insert("location", frame=fr_end)

cam.assert_no_key_on_cuts()
save_scene()
