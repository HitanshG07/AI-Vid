"""Cinematic camera grammar: lens presets, moves, micro-drift, impact shake, and the pure occlusion-ray grid.

Pure maths (tuples, no bpy) so layer_timing_camera, QA and tests share one implementation.
Vertical 9:16 frame = a full-frame 36x24 sensor turned upright: sensor_fit VERTICAL, 36 mm tall, so 35/50/85 mm
keep their stills meaning (35 mm vfov 54 deg).
"""
from __future__ import annotations

import math

# name: (focal mm, distance from subject eye in studs, eye-height offset, yaw offset deg from subject front, f-stop)
# f-stop None = no DOF. DOF only on close-ups (owner rule), focused on the eyes.
PRESETS = {
    "establish_35": (35, 30.0, 3.0, 18.0, None),
    "wide_35": (35, 21.0, 0.2, 22.0, None),
    "two_shot_50": (50, 17.0, 0.2, 0.0, None),
    "three_quarter_50": (50, 12.5, 0.4, 35.0, None),
    "over_shoulder_50": (50, 10.0, 0.6, 160.0, None),
    "close_85": (85, 11.0, 0.1, 15.0, 2.0),
    "insert_85": (85, 7.0, -0.8, 10.0, 2.8),
}
SENSOR_MM = 36.0           # vertical sensor height (sensor_fit VERTICAL)
DRIFT_AMP = 0.035          # studs of handheld micro-drift
DRIFT_ROT = 0.25           # degrees
SHAKE_AMP = 0.18           # studs, decays over SHAKE_FRAMES
SHAKE_FRAMES = 10


def vfov_deg(focal_mm: float) -> float:
    return math.degrees(2 * math.atan(SENSOR_MM / (2 * focal_mm)))


def _add(a, b): return tuple(x + y for x, y in zip(a, b))
def _sub(a, b): return tuple(x - y for x, y in zip(a, b))
def _mul(a, k): return tuple(x * k for x in a)
def _dot(a, b): return sum(x * y for x, y in zip(a, b))
def _len(a): return math.sqrt(_dot(a, a))
def _norm(a):
    n = _len(a) or 1.0
    return _mul(a, 1.0 / n)
def _cross(a, b): return (a[1] * b[2] - a[2] * b[1], a[2] * b[0] - a[0] * b[2], a[0] * b[1] - a[1] * b[0])


def place(preset: str, eye, front_yaw_deg: float, side: int = 1):
    """Camera position + aim point for a preset around a subject eye point.
    front_yaw_deg: direction the subject faces (0 = +Y). side flips the 3/4 angle left/right."""
    focal, dist, dz, yaw_off, fstop = PRESETS[preset]
    a = math.radians(front_yaw_deg + side * yaw_off)
    fwd = (-math.sin(a), math.cos(a), 0.0)                    # yaw 0 faces +Y; camera sits in front of the face
    pos = _add(eye, _add(_mul(fwd, dist), (0.0, 0.0, dz)))
    return {"pos": pos, "aim": eye, "focal": focal, "fstop": fstop}


def ease(t: float) -> float:
    t = min(1.0, max(0.0, t))
    return t * t * (3 - 2 * t)


def move(base: dict, kind: str, t: float, amount: float = 0.12) -> tuple:
    """Camera position at normalized shot time t for a move. amount = fraction of subject distance."""
    pos, aim = base["pos"], base["aim"]
    d = _sub(aim, pos)
    dist = _len(d)
    fwd = _norm(d)
    right = _norm(_cross(fwd, (0, 0, 1)))
    k = ease(t) * amount * dist
    if kind == "push_in":
        return _add(pos, _mul(fwd, k))
    if kind == "pull_out":
        return _add(pos, _mul(fwd, -k))
    if kind == "dolly_left":
        return _add(pos, _mul(right, -k))
    if kind == "dolly_right":
        return _add(pos, _mul(right, k))
    if kind == "crane_up":
        return _add(pos, (0, 0, k * 0.5))
    return pos


PAN_DEG = 100.0            # pan/tilt sweep = move_amount * PAN_DEG degrees over the shot (0.12 -> 12 deg)


def pan_tilt_aim(base: dict, kind: str, t: float, amount: float = 0.12) -> tuple:
    """Aim point for pan_left/right (yaw about the lens) and tilt_up/down (pitch); others keep the base aim."""
    if kind not in ("pan_left", "pan_right", "tilt_up", "tilt_down"):
        return base["aim"]
    pos, aim = base["pos"], base["aim"]
    d = _sub(aim, pos)
    a = math.radians(ease(t) * amount * PAN_DEG) * (1 if kind in ("pan_left", "tilt_up") else -1)
    if kind.startswith("pan"):
        x, y = d[0] * math.cos(a) - d[1] * math.sin(a), d[0] * math.sin(a) + d[1] * math.cos(a)
        return (pos[0] + x, pos[1] + y, aim[2])
    h = math.hypot(d[0], d[1])
    pitch = math.atan2(d[2], h) + a
    return (pos[0] + d[0], pos[1] + d[1], pos[2] + math.tan(pitch) * h)


def drift(frame: int, seed: int = 0) -> tuple:
    """Deterministic handheld micro-drift (sum of incommensurate sines): (dx, dy, dz, droll_deg)."""
    f = frame + seed * 97
    s = lambda p, q: math.sin(f * p + q)  # noqa: E731
    return (DRIFT_AMP * (0.6 * s(0.071, 1.3) + 0.4 * s(0.173, 0.2)),
            DRIFT_AMP * (0.6 * s(0.063, 2.1) + 0.4 * s(0.151, 4.0)),
            DRIFT_AMP * 0.7 * (0.6 * s(0.081, 0.7) + 0.4 * s(0.197, 3.3)),
            DRIFT_ROT * s(0.047, 0.9))


def shake(frame: int, hit_frame: int) -> tuple:
    """Impact shake: decaying offset after hit_frame, zero elsewhere."""
    d = frame - hit_frame
    if d < 0 or d >= SHAKE_FRAMES:
        return (0.0, 0.0, 0.0)
    k = SHAKE_AMP * (1 - d / SHAKE_FRAMES) ** 2
    return (k * math.sin(d * 2.3), 0.0, k * math.cos(d * 3.1))


def look_rotation(pos, aim, roll_deg: float = 0.0):
    """Blender camera euler XYZ (radians) looking from pos to aim (camera looks down local -Z, up +Y)."""
    d = _norm(_sub(aim, pos))
    pitch = math.asin(max(-1.0, min(1.0, d[2])))
    yaw = math.atan2(-d[0], d[1])
    return (math.pi / 2 + pitch, math.radians(roll_deg), yaw)


def ray_grid(cam_pos, targets, n: int = 5):
    """Ray end-points for an occlusion test: an n x n grid over each target box (centre, half-extents)."""
    rays = []
    for c, h in targets:
        for i in range(n):
            for j in range(n):
                u, v = (i / (n - 1) - 0.5) * 1.6, (j / (n - 1) - 0.5) * 1.6
                rays.append((cam_pos, (c[0] + u * h[0], c[1] + u * h[1] * 0.3, c[2] + v * h[2])))
    return rays


OCCLUSION_LIMIT = 0.15     # a shot fails if > 15 % of hero rays are blocked
