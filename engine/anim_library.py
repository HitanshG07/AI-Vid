"""StudVerse V10 acting library: 28 clips, authored in R15 bone space, built onto Roblox Starter Rigs (run in Blender).
R15 authoring rig faced -Y with the same bone-local frames as the Starter rig; to_starter() reflects through the XZ
plane: same side, euler (x, y, z) -> (-x, -y, z), root offsets in studs on the Master bone.

    build_clip(arm, name) -> bpy.types.Action          (cached by name; slotted, use_fake_user)
    push_clip(arm, name, frame, track="acting")         NLA strip, COMBINE (locomotion clips go to REPLACE track)
    CLIPS / write_manifest(path)                        -> schema/acting_clips.json

Snap clips use 3 phases: anticipation (3 f, 18% opposite), action (6 f, BACK overshoot 1.55), settle (5 f), with the
forearms 2 f behind and the head 3 f behind the body (drag / follow-through). Loop clips are cyclic oscillations.
Angles are degrees on local X/Y/Z of the bone; elbows stay in [-135, 0], knees in [0, 135] (clamped here and on the rig).
"""
import json
import math

ANTIC, ACTION, SETTLE = 3, 6, 5
ANTIC_FRAC, OVERSHOOT = 0.18, 1.55
LAG = {"forearm.R": 2, "forearm.L": 2, "hand.R": 2, "hand.L": 2, "head": 3}
LIMITS = {"forearm.R": (-135, 0), "forearm.L": (-135, 0), "shin.R": (0, 135), "shin.L": (0, 135)}
REST_ELBOW = -10            # living arms keep an 8-14 deg bend

# snap clips: {"pose": {bone: (x, y, z)}, "hold": frames held before release, "root": (dx, dy, dz) studs}
# loop clips: {"loop": period frames, "osc": {bone: ((x, y, z) amplitude, phase 0..1)}, "base": {bone: (x,y,z)}}
CLIPS = {
    "continuous_talk_gestures": {"loop": 36, "track": "acting",
                                 "base": {"forearm.R": (-40, 0, 0), "forearm.L": (-30, 0, 0)},
                                 "osc": {"upperarm.R": ((-25, 0, 10), 0), "forearm.R": ((-20, 0, 0), .15),
                                         "upperarm.L": ((-15, 0, -8), .5), "head": ((4, 6, 0), .3)}},
    "drink_prop":        {"pose": {"upperarm.R": (-70, 0, 10), "forearm.R": (-125, 0, 0), "head": (-15, 0, 0)}, "hold": 24},
    "fall_flat":         {"pose": {"hips": (-90, 0, 0), "upperarm.R": (-160, 0, 0), "upperarm.L": (-160, 0, 0)},
                          "root": (0, 0, -1.6), "hold": 30},
    "stumble_back":      {"pose": {"chest": (-25, 0, 0), "upperarm.R": (-60, 0, -40), "upperarm.L": (-60, 0, 40),
                                   "thigh.R": (-30, 0, 0)}, "root": (0, 1.2, 0), "hold": 8},
    "cross_arms":        {"pose": {"upperarm.R": (-40, 70, 0), "forearm.R": (-90, 0, 0), "upperarm.L": (-40, -70, 0),
                                   "forearm.L": (-90, 0, 0), "head": (-5, 0, 0)}, "hold": 40},
    "grab_arm":          {"pose": {"upperarm.R": (-80, 0, -32), "forearm.R": (-20, 0, 0), "chest": (10, -5, 0)}, "hold": 18},
    "head_on_desk":      {"pose": {"chest": (35, 0, 0), "head": (28, 0, 0), "upperarm.R": (-50, 0, 0),
                                   "upperarm.L": (-50, 0, 0), "forearm.R": (-100, 0, 0), "forearm.L": (-100, 0, 0)}, "hold": 40},
    "peek_window":       {"pose": {"chest": (5, 0, 9), "head": (0, 0, 18), "thigh.R": (-10, 0, 0)}, "hold": 30},
    "crouch_pickup":     {"pose": {"thigh.R": (-90, 0, 0), "shin.R": (110, 0, 0), "thigh.L": (-90, 0, 0),
                                   "shin.L": (110, 0, 0), "chest": (30, 0, 0), "upperarm.R": (-45, 0, 0)},
                          "root": (0, 0, -0.9), "hold": 12},
    "slam_table":        {"antic": {"upperarm.R": (-150, 0, 0), "forearm.R": (-60, 0, 0), "upperarm.L": (-150, 0, 0),
                                    "forearm.L": (-60, 0, 0), "chest": (-10, 0, 0)},
                          "pose": {"upperarm.R": (-45, 0, 0), "forearm.R": (-40, 0, 0), "upperarm.L": (-45, 0, 0),
                                   "forearm.L": (-40, 0, 0), "chest": (20, 0, 0)}, "hold": 6, "impact": True},
    "point_accuse":      {"pose": {"upperarm.R": (-90, 0, -5), "forearm.R": (-5, 0, 0), "chest": (8, 8, 0),
                                   "head": (5, 5, 0)}, "hold": 20},
    "double_take":       {"pose": {"head": (0, 0, 35), "chest": (0, 0, 10)}, "hold": 6, "repeat": True},
    "shiver_cold":       {"loop": 6, "track": "acting", "base": {"upperarm.R": (-55, 0, -15), "forearm.R": (-80, 0, 0),
                                                                  "upperarm.L": (-55, 0, 15), "forearm.L": (-80, 0, 0)},
                          "osc": {"chest": ((0, 0, 3), 0), "head": ((0, 0, -3), .5)}},
    "shield_rain":       {"pose": {"upperarm.R": (-160, 0, -20), "forearm.R": (-70, 0, 0), "upperarm.L": (-160, 0, 20),
                                   "forearm.L": (-70, 0, 0), "head": (15, 0, 0)}, "hold": 40},
    "facepalm":          {"pose": {"upperarm.R": (-120, 0, -15), "forearm.R": (-130, 0, 0), "head": (20, 0, 0)}, "hold": 24},
    "freeze_shock":      {"pose": {"upperarm.R": (-30, 0, -35), "upperarm.L": (-30, 0, 35), "chest": (-10, 0, 0),
                                   "head": (-8, 0, 0)}, "hold": 30},
    "whisper_lean":      {"pose": {"chest": (15, 0, 9), "head": (5, 0, 20), "upperarm.R": (-75, 0, -20),
                                   "forearm.R": (-120, 0, 0)}, "hold": 30},
    "climb_window":      {"loop": 30, "track": "locomotion", "base": {"chest": (20, 0, 0)},
                          "osc": {"upperarm.R": ((-60, 0, 0), 0), "upperarm.L": ((-60, 0, 0), .5),
                                  "thigh.R": ((-50, 0, 0), .5), "thigh.L": ((-50, 0, 0), 0)}},
    "laugh_bend":        {"loop": 10, "track": "acting", "base": {"chest": (25, 0, 0), "upperarm.R": (-20, 0, 0),
                                                                   "forearm.R": (-60, 0, 0), "head": (-18, 0, 0)},   # head counters the bend: face stays up
                          "osc": {"chest": ((6, 0, 0), 0), "head": ((-8, 0, 0), .2)}},
    "panic_run":         {"loop": 14, "track": "locomotion", "base": {"chest": (12, 0, 0), "upperarm.R": (-140, 0, 0),
                                                                       "upperarm.L": (-140, 0, 0)},
                          "osc": {"thigh.R": ((-60, 0, 0), 0), "thigh.L": ((-60, 0, 0), .5),
                                  "upperarm.R": ((25, 0, 15), 0), "upperarm.L": ((25, 0, -15), .5)}},
    "crawl":             {"loop": 40, "track": "locomotion", "base": {"hips": (-80, 0, 0), "thigh.R": (-10, 0, 0),
                                                                       "thigh.L": (-10, 0, 0)},
                          "osc": {"upperarm.R": ((-35, 0, 0), 0), "upperarm.L": ((-35, 0, 0), .5),
                                  "thigh.R": ((-25, 0, 0), .5), "thigh.L": ((-25, 0, 0), 0)}},
    "tiptoe_sneak":      {"loop": 40, "track": "locomotion", "base": {"chest": (15, 0, 0), "upperarm.R": (-50, 0, 0),
                                                                       "forearm.R": (-100, 0, 0), "upperarm.L": (-50, 0, 0),
                                                                       "forearm.L": (-100, 0, 0)},
                          "osc": {"thigh.R": ((-35, 0, 0), 0), "thigh.L": ((-35, 0, 0), .5), "head": ((0, 0, 10), .25)}},
    "sit_chair_fidget":  {"loop": 60, "track": "locomotion", "base": {"thigh.R": (-90, 0, 0), "thigh.L": (-90, 0, 0),
                                                                        "shin.R": (90, 0, 0), "shin.L": (90, 0, 0)},
                          "osc": {"shin.R": ((15, 0, 0), 0), "head": ((0, 0, 8), .3), "upperarm.R": ((-10, 0, 0), .6)}},
    "push_door_open":    {"pose": {"upperarm.R": (-85, 0, 0), "forearm.R": (-15, 0, 0), "chest": (15, 0, 0),
                                   "thigh.R": (-30, 0, 0)}, "root": (0, -0.6, 0), "hold": 14},
    "hold_phone_scroll": {"loop": 48, "track": "acting", "base": {"upperarm.R": (-35, 0, -10), "forearm.R": (-105, 0, 0),
                                                                   "head": (18, 0, 0)},
                          "osc": {"hand.R": ((6, 0, 0), 0), "head": ((2, 3, 0), .4)}},
    "walk_confident":    {"loop": 30, "track": "locomotion", "base": {"chest": (-4, 0, 0)},
                          "osc": {"thigh.R": ((-32, 0, 0), 0), "thigh.L": ((-32, 0, 0), .5),
                                  "upperarm.R": ((28, 0, 0), .5), "upperarm.L": ((28, 0, 0), 0), "chest": ((0, 4, 0), 0)}},
    "idle_living_base":  {"loop": 108, "track": "idle",                  # 0.28 Hz breathing at 30 fps
                          "base": {"forearm.R": (REST_ELBOW, 0, 0), "forearm.L": (REST_ELBOW, 0, 0)},
                          "osc": {"chest": ((1.5, 0, 0), 0), "hips": ((0, 0, 1.2), .5), "head": ((1, 1.5, 0), .25)}},
    "slapstick_recoil":  {"pose": {"chest": (-35, 0, 12), "head": (-25, 0, 0), "upperarm.R": (-40, 0, -60),
                                   "upperarm.L": (-40, 0, 60)}, "root": (0, 0.8, 0.3), "hold": 6, "impact": True},
}
# prop-driven helper pose (not one of the 28 catalog clips): umbrella held overhead
EXTRA = {"hold_umbrella": {"loop": 60, "track": "acting", "base": {"upperarm.R": (-165, 0, -12), "forearm.R": (-15, 0, 0)},
                           "osc": {"upperarm.R": ((2, 0, 0), 0)}},
         # listener reaction: slow nods + a little weight shift (never a static mannequin)
         "listen_nod": {"loop": 54, "track": "acting", "osc": {"head": ((-5, 0, 0), 0), "chest": ((1.2, 0, 2), .2)}}}
assert len(CLIPS) == 28
CLIPS.update(EXTRA)


STARTER = {"hips": "Lowertorso", "chest": "Uppertorso", "head": "Head", "root": "Master",
           **{f"{a}.{s}": f"{b}.{s}" for s in "RL" for a, b in (("upperarm", "Upperarm"), ("forearm", "Lowerarm"),
                                                               ("hand", "Hand"), ("thigh", "Upperleg"),
                                                               ("shin", "Lowerleg"), ("foot", "Foot"))}}


def to_starter(bone, rot):
    """R15 authoring (bone, euler deg) -> Starter Rig (bone, euler deg)."""
    return STARTER[bone], (-rot[0], -rot[1], rot[2])


def _clamp(bone, rot):
    lo, hi = LIMITS.get(bone, (-180, 180))
    return (max(lo, min(hi, rot[0])), rot[1], rot[2])


def snap_curve(target):
    """[(frame, value)] for one channel: rest -> anticipation -> overshoot -> settle -> hold value."""
    a = -ANTIC_FRAC * target
    o = target * (1 + (OVERSHOOT - 1) * 0.2)      # BACK overshoot peak: ~11% past target for s=1.55
    return [(0, 0.0), (ANTIC, a), (ANTIC + ACTION, o), (ANTIC + ACTION + SETTLE, target)]


def snap_length(spec):
    return ANTIC + ACTION + SETTLE + spec.get("hold", 10) + ANTIC + ACTION


def build_clip(arm, name):
    import bpy
    from engine.bl52_compat import bind_slotted_action, fcurves_of
    act = bpy.data.actions.get(f"SV_{name}")
    if act:
        return act
    spec = CLIPS[name]
    act = bpy.data.actions.new(f"SV_{name}"); act.use_fake_user = True
    ad = arm.animation_data or arm.animation_data_create()
    prev_action, prev_slot = ad.action, ad.action_slot if ad.action else None
    bind_slotted_action(arm, act)
    pbs = arm.pose.bones

    def key(bone, frame, rot):
        sb, srot = to_starter(bone, _clamp(bone, rot))
        pb = pbs[sb]; pb.rotation_mode = "XYZ"
        pb.rotation_euler = [math.radians(d) for d in srot]
        pb.keyframe_insert("rotation_euler", frame=frame + 1)

    if "loop" in spec:
        n, base = spec["loop"], spec.get("base", {})
        bones = set(base) | set(spec["osc"])
        for b in bones:
            b0 = base.get(b, (0, 0, 0)); amp, ph = spec["osc"].get(b, ((0, 0, 0), 0))
            for i in range(9):
                t = i / 8
                s = math.sin(2 * math.pi * (t + ph))
                key(b, round(t * n), tuple(b0[k] + amp[k] * s for k in range(3)))
        for fc in fcurves_of(act, arm):
            fc.modifiers.new("CYCLES")
        act.frame_range = (1, n + 1)
    else:
        pose, hold = spec["pose"], spec.get("hold", 10)
        end_in = ANTIC + ACTION + SETTLE
        if spec.get("repeat"):                                 # double take: look, back, SNAP look, face front to talk
            A = ANTIC + ACTION
            for b, tgt in pose.items():
                lag = LAG.get(b, 0)
                for f, frac in ((0, 0), (ANTIC, -ANTIC_FRAC), (A, 1), (A + 4, 0), (A + 7, 1.1), (A + 13, 0)):
                    key(b, f + (lag if f else 0), tuple(v * frac for v in tgt))
            pose = {}                                          # done; skip the generic snap keys
        for b, tgt in pose.items():
            lag = LAG.get(b, 0)
            if b.startswith("forearm") and tgt[0] <= -60:      # deep elbow fold waits for the upper arm (no chest pierce)
                lag = max(lag, 4)
            antic = spec.get("antic", {}).get(b)             # explicit wind-up pose, else 18% opposite
            for f, frac in ((0, 0), (ANTIC, -ANTIC_FRAC), (ANTIC + ACTION, 1 + (OVERSHOOT - 1) * 0.2), (end_in, 1)):
                rot = antic if (antic and f == ANTIC) else tuple(v * frac for v in tgt)
                if f == ANTIC and not antic and b.startswith("upperarm"):
                    rot = (rot[0], 0.0, 0.0)                   # arms wind up on the swing only: no inward dip
                key(b, f + (lag if f else 0), rot)
            key(b, end_in + hold, tgt)
            key(b, snap_length(spec) + lag, (0, 0, 0))
        root = spec.get("root")
        if root:
            pb = pbs["Master"]                                 # Master bone: Z up in rest; root given in studs
            pb.location = (0, 0, 0); pb.keyframe_insert("location", frame=1)
            pb.location = (-root[0], root[2], -root[1]); pb.keyframe_insert("location", frame=end_in + 1)   # local X=Xw, Y=up, Z=-Yw
        for fc in fcurves_of(act, arm):
            for kp in fc.keyframe_points:
                kp.interpolation = "BACK" if 0 < kp.co.x - 1 <= ANTIC + ACTION + 3 else "BEZIER"
                if kp.interpolation == "BACK":
                    kp.back = OVERSHOOT
                    kp.easing = "EASE_OUT"
        if spec.get("impact"):
            act["impact_frame"] = ANTIC + ACTION
    ad.action = prev_action
    if prev_action:
        ad.action_slot = prev_slot
    return act


def push_clip(arm, name, frame):
    from engine.bl52_compat import bind_slotted_action
    spec = CLIPS[name]
    track = spec.get("track", "acting")
    act = build_clip(arm, name)
    blend = "REPLACE" if track == "locomotion" else "COMBINE"
    return bind_slotted_action(arm, act, track=track, blend=blend, start=frame)


def write_manifest(path):
    out = {n: {"type": "loop" if "loop" in s else "snap", "track": s.get("track", "acting"),
               "frames": s["loop"] if "loop" in s else snap_length(s), "impact": bool(s.get("impact"))}
           for n, s in CLIPS.items() if n not in EXTRA}
    with open(path, "w", encoding="utf-8") as f:
        json.dump({"version": 1, "fps": 30, "clips": out}, f, indent=1)


def _selftest():
    import bpy
    arm = next(o for o in bpy.data.objects if o.type == "ARMATURE")
    for n in CLIPS:
        build_clip(arm, n)
    from engine.bl52_compat import fcurves_of
    for n in CLIPS:
        act = bpy.data.actions[f"SV_{n}"]
        fcs = fcurves_of(act)
        assert fcs, f"{n}: no curves"
        for fc in fcs:
            bone = fc.data_path.split('"')[1]
            if fc.data_path.endswith("rotation_euler") and fc.array_index == 0 and bone in LIMITS:
                lo, hi = LIMITS[bone]
                for kp in fc.keyframe_points:
                    assert math.radians(lo) - 1e-4 <= kp.co.y <= math.radians(hi) + 1e-4, f"{n} {bone} {kp.co.y}"
    strip = push_clip(arm, "point_accuse", 10)
    assert strip.blend_type == "COMBINE"
    assert push_clip(arm, "walk_confident", 1).blend_type == "REPLACE"
    print(f"ANIM_LIBRARY_OK clips={len(CLIPS) - len(EXTRA)} (+{len(EXTRA)} prop poses)")


if __name__ == "__main__":
    import sys
    from pathlib import Path
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
    _selftest()
    write_manifest(str(Path(__file__).resolve().parent.parent / "schema" / "acting_clips.json"))
    print("MANIFEST_OK")
