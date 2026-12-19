"""V12V2 acting: poses, eased transitions (anticipation + overshoot), living idle, walk, eyeline gaze.

Pure Python. An ActorPlan is sampled per frame -> {joint: euler deg (Starter convention)} + root (x, y, yaw).
layer_rig_anim bakes samples onto joint quaternions. Tests import this without Blender.
"""
from __future__ import annotations

import math
from dataclasses import dataclass, field

from .gltf_r6_rig_v12 import HEAD_CENTER, JOINTS

REST_ABDUCT = 7.0                                   # natural resting arms: 6-8 deg off the torso
REST = {"ArmR": (3.0, 0.0, -REST_ABDUCT), "ArmL": (3.0, 0.0, REST_ABDUCT), "LegR": (0, 0, 0), "LegL": (0, 0, 0),
        "Head": (0, 0, 0), "Torso": (0, 0, 0)}


def _p(**kw):
    out = dict(REST)
    out.update(kw)
    return out


POSES = {
    "rest": _p(),
    "sad": _p(Torso=(-6, 0, 0), Head=(-14, 0, 0), ArmR=(2, 0, -6), ArmL=(2, 0, 6)),
    "hold_umbrella_R": _p(ArmR=(72, 0, 4)),
    "share_umbrella_R": _p(ArmR=(80, 0, -34)),
    "hold_low_R": _p(ArmR=(28, 0, -4)),
    "sad_hold_low_R": _p(Torso=(-7, 0, 0), Head=(-12, 0, 0), ArmR=(26, 0, -4), ArmL=(2, 0, 6)),
    "shrug": _p(ArmR=(20, 0, -24), ArmL=(20, 0, 24), Head=(0, 0, 6)),
    "point_R": _p(ArmR=(88, 0, -6)),
    "wave_R": _p(ArmR=(0, 0, -150)),
    "hands_chest": _p(ArmR=(62, 0, 40), ArmL=(62, 0, -40)),
    "recoil": _p(Torso=(8, 0, 0), Head=(10, 0, 0), ArmR=(40, 0, -30), ArmL=(40, 0, 30)),
    "sit": _p(LegR=(88, 0, 0), LegL=(88, 0, 0), ArmR=(22, 0, -6), ArmL=(22, 0, 6)),
    "kneel": _p(LegR=(-86, 0, 0), LegL=(-86, 0, 0), ArmR=(24, 0, -8), ArmL=(24, 0, 8)),
    "kneel_bow": _p(LegR=(-86, 0, 0), LegL=(-86, 0, 0), Torso=(-8, 0, 0), Head=(-4, 0, 0),
                    ArmR=(42, 0, 14), ArmL=(42, 0, -14)),
    "kneel_hold_L": _p(LegR=(-86, 0, 0), LegL=(-86, 0, 0), Torso=(-8, 0, 0), Head=(-10, 0, 0),
                       ArmR=(22, 0, -8), ArmL=(48, 0, 32)),
    "kneel_hold_R": _p(LegR=(-86, 0, 0), LegL=(-86, 0, 0), Torso=(-6, 0, 0), Head=(-6, 0, 0),
                       ArmR=(45.0, 0, -32), ArmL=(20, 0, 8)),
    "cast_R": _p(Torso=(6, 0, 0), ArmR=(92, 0, -4), ArmL=(14, 0, 8)),
    "cast_both": _p(Torso=(6, 0, 0), ArmR=(84, 0, 10), ArmL=(84, 0, -10)),
    "shield_eyes": _p(Head=(-8, 0, 0), ArmR=(108, 0, 36), ArmL=(108, 0, -36)),
    "reach_R": _p(ArmR=(78, 0, 0), ArmL=(8, 0, 8)),
}
POSE_ROOT_DZ = {"kneel": -0.95, "kneel_bow": -0.95, "kneel_hold_L": -0.95, "kneel_hold_R": -0.95}
HOLD_LOCK_POSES = {"kneel_hold_L", "kneel_hold_R"}
TRANSITION = 8          # frames for a pose change (default)
JOINT_DUR = {"Head": 6, "ArmR": 10, "ArmL": 10, "LegR": 10, "LegL": 10, "Torso": 14}
JOINT_DELAY = {"Torso": 2}
STRIDE = 2.6            # studs per full walk cycle (two steps)
LEG_LEN = 2.0
WALK_AMP = math.degrees(math.asin(STRIDE / (4 * LEG_LEN)))   # stance foot stays planted: 4 L sin A = stride
ANTIC = 0.15            # anticipation dip fraction
GAZE_YAW_MAX, GAZE_PITCH_MAX = 60.0, 40.0
TORSO_SHARE = 0.3       # share of a big head turn the torso takes


def smooth(t):
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def back_out(t, s=1.4):
    """Ease-out with overshoot (cartoon settle)."""
    t = min(1.0, max(0.0, t)) - 1
    return t * t * ((s + 1) * t + s) + 1


@dataclass
class ActorPlan:
    name: str
    pose_keys: list = field(default_factory=list)      # (frame, pose name or dict, style: smooth|back|snap)
    gaze_keys: list = field(default_factory=list)      # (frame, target) camera|forward|down|up|left|right|actor:<id>|(x,y,z)
    root_keys: list = field(default_factory=list)      # (frame, (x, y), yaw_deg)
    seed: int = 0

    def pose(self, frame, pose, style="smooth"):
        self.pose_keys.append((int(frame), pose, style))
        self.pose_keys.sort(key=lambda k: k[0])
        return self

    def gaze(self, frame, target):
        self.gaze_keys.append((int(frame), target))
        self.gaze_keys.sort(key=lambda k: k[0])
        return self

    def at(self, frame, xy, yaw):
        self.root_keys.append((int(frame), tuple(xy), float(yaw)))
        self.root_keys.sort(key=lambda k: k[0])
        return self


def _pose_dict(p):
    return POSES[p] if isinstance(p, str) else _p(**p)


def _lerp3(a, b, t):
    return tuple(x + (y - x) * t for x, y in zip(a, b))


def base_pose(plan: ActorPlan, f: float) -> dict:
    keys = plan.pose_keys or [(0, "rest", "snap")]
    prev = keys[0]
    for k in keys:
        if k[0] <= f:
            prev = k
    i = keys.index(prev)
    cur = _pose_dict(prev[1])
    if f < prev[0] or i == 0:
        return dict(cur)
    before = _pose_dict(keys[i - 1][1])
    if prev[2] == "snap" or f - prev[0] >= max(JOINT_DUR.values()) + max(JOINT_DELAY.values()):
        return dict(cur)
    out = {}
    for j in cur:
        a, b = before.get(j, REST[j]), cur[j]
        # overlapping action: head leads, arms follow, torso settles last
        t = (f - prev[0] - JOINT_DELAY.get(j, 0)) / JOINT_DUR.get(j, TRANSITION)
        if t <= 0:
            out[j] = a
            continue
        if t >= 1:
            out[j] = b
            continue
        if prev[2] == "back":
            # anticipation: first 30 % dips away from the target, then overshoots and settles
            if t < 0.3:
                e = -ANTIC * smooth(t / 0.3)
            else:
                e = -ANTIC + (1 + ANTIC) * back_out((t - 0.3) / 0.7)
        else:
            e = smooth(t)
        out[j] = _lerp3(a, b, e)
    return out


def root_at(plan: ActorPlan, f: float):
    keys = plan.root_keys or [(0, (0.0, 0.0), 0.0)]
    if f <= keys[0][0]:
        return keys[0][1], keys[0][2], 0.0
    for a, b in zip(keys, keys[1:]):
        if a[0] <= f <= b[0]:
            t = smooth((f - a[0]) / max(1, b[0] - a[0]))
            xy = (a[1][0] + (b[1][0] - a[1][0]) * t, a[1][1] + (b[1][1] - a[1][1]) * t)
            dist = math.hypot(b[1][0] - a[1][0], b[1][1] - a[1][1])
            speed = dist / max(1, b[0] - a[0]) * (6 * t * (1 - t) * 1.0)       # d(smooth)/dt scaling
            return xy, a[2] + (b[2] - a[2]) * t, speed
    return keys[-1][1], keys[-1][2], 0.0


def head_world(plan: ActorPlan, f: float):
    (x, y), yaw, _ = root_at(plan, f)
    return (x, y, HEAD_CENTER[2])


def _gaze_target(plan, f, others, camera_at):
    keys = plan.gaze_keys
    tgt = "forward"
    for k in keys:
        if k[0] <= f:
            tgt = k[1]
    return tgt


def gaze_angles(plan: ActorPlan, f: float, others: dict, camera_at) -> tuple:
    """(head yaw deg, head pitch deg) relative to the body for the active gaze target."""
    tgt = _gaze_target(plan, f, others, camera_at)
    fixed = {"forward": (0, 0), "down": (0, -34), "up": (0, 18), "left": (40, 0), "right": (-40, 0)}
    if isinstance(tgt, str) and tgt in fixed:
        return fixed[tgt]
    if isinstance(tgt, str) and tgt.startswith("actor:"):
        point = head_world(others[tgt[6:]], f)
    elif tgt == "camera":
        point = camera_at(f)
    else:
        point = tuple(tgt)
    (x, y), yaw, _ = root_at(plan, f)
    dx, dy, dz = point[0] - x, point[1] - y, point[2] - HEAD_CENTER[2]
    world = math.degrees(math.atan2(-dx, dy))                 # 0 = +Y
    rel = (world - yaw + 180) % 360 - 180
    pitch = math.degrees(math.atan2(dz, math.hypot(dx, dy)))
    return (max(-GAZE_YAW_MAX, min(GAZE_YAW_MAX, rel)), max(-GAZE_PITCH_MAX, min(GAZE_PITCH_MAX, pitch)))


def idle_offsets(plan: ActorPlan, f: float) -> dict:
    """Breathing + weight shift + tiny arm sway (degrees). Never zero: no talking statues."""
    s = plan.seed * 1.37
    br = math.sin(f / 30 * 2 * math.pi / 3.6 + s)               # 3.6 s breath
    sw = math.sin(f / 30 * 2 * math.pi / 5.3 + s * 2.1)
    return {"Torso": (1.1 * br, 0.0, 0.8 * sw), "Head": (-0.8 * br, 0.0, 1.2 * sw),
            "ArmR": (1.2 * br, 0.0, -0.6 * br), "ArmL": (1.2 * br, 0.0, 0.6 * br)}


def travelled(plan: ActorPlan, f: float) -> float:
    """Ground distance the root has covered by frame f (exact for the eased segments root_at uses)."""
    keys = plan.root_keys
    d = 0.0
    for a, b in zip(keys, keys[1:]):
        seg = math.hypot(b[1][0] - a[1][0], b[1][1] - a[1][1])
        if f >= b[0]:
            d += seg
        elif f > a[0]:
            d += seg * smooth((f - a[0]) / max(1, b[0] - a[0]))
    return d


def walk_offsets(plan: ActorPlan, f: float, speed: float) -> dict:
    """Distance-locked walk: phase = 2 pi * travelled / STRIDE, so legs only swing while the root moves and the
    stance foot does not slide (amplitude from stride geometry). Blends out when the root stops."""
    if speed < 0.004:
        return {}
    ph = math.sin(2 * math.pi * travelled(plan, f) / STRIDE)
    a = min(1.0, speed / 0.06)
    return {"LegR": (WALK_AMP * a * ph, 0, 0), "LegL": (-WALK_AMP * a * ph, 0, 0),
            "ArmR": (-1.2 * WALK_AMP * a * ph, 0, 0), "ArmL": (1.2 * WALK_AMP * a * ph, 0, 0)}


def footfalls(plan: ActorPlan, total: int) -> list:
    """Frames where a foot lands (walk phase crosses a multiple of pi) -> foley + contact QA."""
    out, prev = [], None
    for f in range(total):
        k = int(2 * travelled(plan, f) / STRIDE)
        if prev is not None and k > prev:
            out.append(f)
        prev = k
    return out


def _pose_dz(p) -> float:
    return POSE_ROOT_DZ.get(p, 0.0) if isinstance(p, str) else 0.0


def root_dz_at(plan: ActorPlan, f: float) -> float:
    keys = plan.pose_keys or [(0, "rest", "snap")]
    prev = keys[0]
    for k in keys:
        if k[0] <= f:
            prev = k
    i = keys.index(prev)
    dz1 = _pose_dz(prev[1])
    if f < prev[0] or i == 0 or prev[2] == "snap":
        return dz1
    dz0 = _pose_dz(keys[i - 1][1])
    t = (f - prev[0]) / JOINT_DUR.get("LegR", TRANSITION)
    if t <= 0:
        return dz0
    if t >= 1:
        return dz1
    return dz0 + (dz1 - dz0) * smooth(t)


def active_pose_name(plan: ActorPlan, f: float):
    keys = plan.pose_keys or [(0, "rest", "snap")]
    prev = keys[0]
    for k in keys:
        if k[0] <= f:
            prev = k
    return prev[1] if isinstance(prev[1], str) else ""


def sample(plan: ActorPlan, f: float, others: dict, camera_at, holding=()) -> dict:
    """Full pose at frame f: {'joints': {joint: deg}, 'root': (x, y, yaw), 'dz': float}. holding = arms that grip
    props (walk/idle sway is damped there so the prop does not wobble)."""
    pose = base_pose(plan, f)
    xy, yaw, speed = root_at(plan, f)
    dz = root_dz_at(plan, f)
    pname = active_pose_name(plan, f)
    hy, hp = gaze_angles(plan, f, others, camera_at)
    lock_torso = pname in HOLD_LOCK_POSES
    torso_yaw = 0.0 if lock_torso else (TORSO_SHARE * hy if abs(hy) > 35 else 0.0)
    add = [{} if lock_torso else idle_offsets(plan, f), walk_offsets(plan, f, speed),
           {"Head": (hp, hy - torso_yaw, 0.0), "Torso": (0.0, torso_yaw, 0.0)}]
    out = {}
    for j in JOINTS:
        v = list(pose.get(j, REST[j]))
        for layer in add:
            if j in layer and not (j in holding and layer is not add[2]):
                v = [a + b for a, b in zip(v, layer[j])]
        out[j] = tuple(v)
    return {"joints": out, "root": (xy[0], xy[1], yaw), "dz": dz, "speed": speed}
