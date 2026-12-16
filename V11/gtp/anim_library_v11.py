"""StudVerse V11 Hybrid Upgrade Pack — R6 Cinema Animation & Camera Library.

Blender 5.2.5 LTS slotted-action compatible (`engine.bl52_compat.fcurves_of`),
with pure-Python fallbacks so math helpers and pose validation can be imported
and unit-tested outside Blender.

Fixes every Ep021 audit flaw:
  1. `POSE_V11`: anatomically valid R6 Starter-rig poses — replaces the broken
     180-deg floor-split kneel (`+90 / -90`, `KNEEL_DROP=1.45`) with a proper
     bent-knee crouch (`Upperleg.L +48`, `Lowerleg.L -50`, `Upperleg.R -32`,
     `Lowerleg.R -85`, `Uppertorso -16`, `KNEEL_DROP=0.65`), raises `cup_chest`
     to chest height, angles `wave_3q` clear of the face, and adds `sit`,
     `give_prop`, `strain`, `cheer`, `shield`, `shock_recoil`, and `idle`.
  2. `r6_locomotion_cycle`: true double-frequency stride bounce
     (`abs(sin(pi * phase)) * bob_amp`), 4-key passing poses per cycle,
     `+-10 deg` Z-axis `Uppertorso` counter-twist, dynamic `Lowerarm` swing,
     unwrapped smooth yaw, `BEZIER` ease-in/out, and `stair_steps > 0` tread
     landing without +1.5-stud hovering.
  3. `r6_cycle_bike`: bent-knee pedaling (`Upperleg` 35..65 deg, `Lowerleg`
     -75..-45 deg) keeping feet on pedals, hands on handlebars, distance-driven
     wheel spin, and gentle cobblestone seat bounce.
  4. `add_living_idle`: layered `+-1.5 deg` torso breathing, narration-beat
     micro-head nods, and subtle arm shifts so no character freezes for > 1 s.
  5. `pose_with_anticipation`: 4-6 frame anticipation + subtle overshoot +
     clean settle before expressive poses (`give_prop`, `shield`, `cheer`,
     `wave_3q`, etc.).
  6. `build_spline_camera` & `check_camera_los`: continuous dolly/orbit camera
     with `f0 - 1` velocity pre-roll (zero 1-frame cut-boundary holds, zero
     Bezier flat-spot freezes) plus build-time raycast occlusion detection.
  7. `snap_expression_beats`: `CONSTANT` 2D face-atlas snaps driven strictly by
     story/emotional beats (zero blind mouth flapping on narrator-quoted lines).

Starter-Rig FK Sign Conventions (degrees, XYZ Euler):
  - `Upperarm.*` / `Upperleg.*`: +X = swing forward, -X = swing backward
  - `Lowerarm.*`:                -X = bend elbow forward/up  ([-135, 0])
  - `Lowerleg.*`:                -X = bend knee backward     ([-135, 0])
  - `Uppertorso` / `Head`:       -X = lean/nod forward, +X = lean/look back,
                                 +-Z = twist/yaw left/right
  - `Upperarm.R` Z:              -Z = raise sideways (abduct), +Z = adduct in
  - `Upperarm.L` Z:              +Z = raise sideways (abduct), -Z = adduct in
"""
from __future__ import annotations

import math
from typing import Any, Callable, Dict, Iterable, List, Optional, Sequence, Tuple, Union

# ---------------------------------------------------------------------------
# Blender 5.2 slotted-action compatibility (safe fallback outside Blender)
# ---------------------------------------------------------------------------
try:
    import bpy  # type: ignore
    from mathutils import Vector  # type: ignore
    HAS_BPY = True
except ImportError:  # pragma: no cover - pure-Python unit-test path
    bpy = None
    Vector = None
    HAS_BPY = False


def _fcurves_of_fallback(action: Any, obj: Any = None) -> List[Any]:
    """Safe fallback when `engine.bl52_compat` or `bpy` is unavailable."""
    if action is None:
        return []
    fcs = getattr(action, "fcurves", None)
    return list(fcs) if fcs is not None else []


try:
    from engine.bl52_compat import fcurves_of as _bl52_fcurves_of  # type: ignore
except ImportError:
    _bl52_fcurves_of = None


def fcurves_of(action: Any, obj: Any = None) -> List[Any]:
    """Return F-curves for a Blender 5.2 slotted action (with safe fallback)."""
    if action is None:
        return []
    if _bl52_fcurves_of is not None:
        return _bl52_fcurves_of(action, obj)
    return _fcurves_of_fallback(action, obj)


# ---------------------------------------------------------------------------
# R6 Starter-Rig Bone Constants & Anatomical Limits
# ---------------------------------------------------------------------------
BASE_BONES: Tuple[str, ...] = (
    "Upperarm.R",
    "Upperarm.L",
    "Lowerarm.R",
    "Lowerarm.L",
    "Upperleg.R",
    "Upperleg.L",
    "Lowerleg.R",
    "Lowerleg.L",
    "Uppertorso",
    "Head",
)

STARTER_BONE_LIMITS_X: Dict[str, Tuple[float, float]] = {
    "Lowerarm.R": (-135.0, 0.0),
    "Lowerarm.L": (-135.0, 0.0),
    "Lowerleg.R": (-135.0, 0.0),
    "Lowerleg.L": (-135.0, 0.0),
    "Upperleg.R": (-95.0, 115.0),
    "Upperleg.L": (-95.0, 115.0),
    "Uppertorso": (-45.0, 35.0),
    "Head": (-45.0, 45.0),
}

KNEEL_DROP: float = 0.65   # Fixed from Ep021's broken 1.45-stud floor-sink
SIT_DROP: float = 0.72

PoseDict = Dict[str, Tuple[float, float, float]]

# ---------------------------------------------------------------------------
# POSE_V11: Anatomically Valid R6 Starter-Rig Pose Dictionary (FK degrees)
# ---------------------------------------------------------------------------
POSE_V11: Dict[str, PoseDict] = {
    "idle": {
        "Upperarm.R": (4.0, 0.0, -4.0),
        "Upperarm.L": (4.0, 0.0, 4.0),
        "Lowerarm.R": (-10.0, 0.0, 0.0),
        "Lowerarm.L": (-10.0, 0.0, 0.0),
        "Upperleg.R": (0.0, 0.0, 0.0),
        "Upperleg.L": (0.0, 0.0, 0.0),
        "Lowerleg.R": (0.0, 0.0, 0.0),
        "Lowerleg.L": (0.0, 0.0, 0.0),
        "Uppertorso": (0.0, 0.0, 0.0),
        "Head": (0.0, 0.0, 0.0),
    },
    # Proper bent-knee crouch (NEVER a 180-deg +90/-90 floor split!)
    "kneel": {
        "Upperleg.L": (48.0, 0.0, 0.0),
        "Lowerleg.L": (-50.0, 0.0, 0.0),
        "Upperleg.R": (-32.0, 0.0, 0.0),
        "Lowerleg.R": (-85.0, 0.0, 0.0),
        "Uppertorso": (-16.0, 0.0, 0.0),
        "Head": (10.0, 0.0, 0.0),
        "Upperarm.R": (18.0, 0.0, -6.0),
        "Lowerarm.R": (-24.0, 0.0, 0.0),
        "Upperarm.L": (18.0, 0.0, 6.0),
        "Lowerarm.L": (-24.0, 0.0, 0.0),
    },
    "sit": {
        "Upperleg.L": (82.0, 0.0, 4.0),
        "Lowerleg.L": (-82.0, 0.0, 0.0),
        "Upperleg.R": (82.0, 0.0, -4.0),
        "Lowerleg.R": (-82.0, 0.0, 0.0),
        "Uppertorso": (-4.0, 0.0, 0.0),
        "Head": (4.0, 0.0, 0.0),
        "Upperarm.R": (14.0, 0.0, -5.0),
        "Lowerarm.R": (-34.0, 0.0, 0.0),
        "Upperarm.L": (14.0, 0.0, 5.0),
        "Lowerarm.L": (-34.0, 0.0, 0.0),
    },
    # Arms raised cleanly to chest height (not sagging at beltline)
    "cup_chest": {
        "Upperarm.R": (78.0, 0.0, 14.0),
        "Lowerarm.R": (-72.0, 0.0, 0.0),
        "Upperarm.L": (78.0, 0.0, -14.0),
        "Lowerarm.L": (-72.0, 0.0, 0.0),
        "Uppertorso": (-8.0, 0.0, 0.0),
        "Head": (-16.0, 0.0, 0.0),
    },
    "give_prop": {
        "Upperarm.R": (84.0, 0.0, 6.0),
        "Lowerarm.R": (-28.0, 0.0, 0.0),
        "Upperarm.L": (80.0, 0.0, -6.0),
        "Lowerarm.L": (-32.0, 0.0, 0.0),
        "Uppertorso": (-8.0, 0.0, 0.0),
        "Head": (-6.0, 0.0, 0.0),
    },
    # Waving arm angled outward and clear of the face on 3/4 camera angles
    "wave_3q": {
        "Upperarm.R": (28.0, 0.0, -138.0),
        "Lowerarm.R": (-32.0, 0.0, 12.0),
        "Upperarm.L": (6.0, 0.0, 6.0),
        "Lowerarm.L": (-14.0, 0.0, 0.0),
        "Uppertorso": (2.0, 0.0, -8.0),
        "Head": (4.0, 0.0, 10.0),
    },
    "strain": {
        "Upperarm.R": (68.0, 0.0, -16.0),
        "Lowerarm.R": (-64.0, 0.0, 0.0),
        "Upperarm.L": (68.0, 0.0, 16.0),
        "Lowerarm.L": (-64.0, 0.0, 0.0),
        "Uppertorso": (-22.0, 0.0, 0.0),
        "Head": (14.0, 0.0, 0.0),
        "Upperleg.L": (26.0, 0.0, 0.0),
        "Lowerleg.L": (-28.0, 0.0, 0.0),
        "Upperleg.R": (-22.0, 0.0, 0.0),
        "Lowerleg.R": (-20.0, 0.0, 0.0),
    },
    "cheer": {
        "Upperarm.R": (24.0, 0.0, -156.0),
        "Lowerarm.R": (-16.0, 0.0, 0.0),
        "Upperarm.L": (24.0, 0.0, 156.0),
        "Lowerarm.L": (-16.0, 0.0, 0.0),
        "Uppertorso": (6.0, 0.0, 0.0),
        "Head": (12.0, 0.0, 0.0),
    },
    "shield": {
        "Upperarm.R": (112.0, 0.0, 12.0),
        "Lowerarm.R": (-68.0, 0.0, 0.0),
        "Upperarm.L": (106.0, 0.0, -12.0),
        "Lowerarm.L": (-64.0, 0.0, 0.0),
        "Uppertorso": (10.0, 0.0, -6.0),
        "Head": (-10.0, 0.0, 6.0),
        "Upperleg.L": (16.0, 0.0, 0.0),
        "Lowerleg.L": (-18.0, 0.0, 0.0),
        "Upperleg.R": (-18.0, 0.0, 0.0),
        "Lowerleg.R": (-16.0, 0.0, 0.0),
    },
    "shock_recoil": {
        "Upperarm.R": (42.0, 0.0, -48.0),
        "Lowerarm.R": (-46.0, 0.0, 0.0),
        "Upperarm.L": (42.0, 0.0, 48.0),
        "Lowerarm.L": (-46.0, 0.0, 0.0),
        "Uppertorso": (16.0, 0.0, 0.0),
        "Head": (12.0, 0.0, 0.0),
        "Upperleg.L": (-10.0, 0.0, 0.0),
        "Lowerleg.L": (-14.0, 0.0, 0.0),
        "Upperleg.R": (12.0, 0.0, 0.0),
        "Lowerleg.R": (-16.0, 0.0, 0.0),
    },
}

POSE_ALIASES: Dict[str, str] = {
    "give": "give_prop",
    "cup": "cup_chest",
    "wave": "wave_3q",
    "recoil": "shock_recoil",
}

POSE_ROOT_DROPS: Dict[str, float] = {
    "kneel": KNEEL_DROP,
    "sit": SIT_DROP,
}


# ---------------------------------------------------------------------------
# Pure-Python Math & Pose Validation Helpers (Blender-Independent)
# ---------------------------------------------------------------------------
def clamp_bone_rot(bone: str, rot: Tuple[float, float, float]) -> Tuple[float, float, float]:
    """Clamp bone X rotation to anatomically valid Starter-rig bounds."""
    lo, hi = STARTER_BONE_LIMITS_X.get(bone, (-180.0, 180.0))
    return (max(lo, min(hi, float(rot[0]))), float(rot[1]), float(rot[2]))


def resolve_pose(pose_or_name: Union[str, PoseDict]) -> Tuple[PoseDict, str]:
    """Resolve a pose name (or alias) / raw dict into a full BASE_BONES dict."""
    if isinstance(pose_or_name, str):
        key = POSE_ALIASES.get(pose_or_name, pose_or_name)
        if key not in POSE_V11:
            raise KeyError(f"Unknown V11 pose '{pose_or_name}'. Valid: {sorted(POSE_V11)}")
        raw = dict(POSE_V11[key])
    else:
        key = "custom"
        raw = dict(pose_or_name)
    full: PoseDict = {}
    for b in BASE_BONES:
        full[b] = clamp_bone_rot(b, raw.get(b, (0.0, 0.0, 0.0)))
    for b, rot in raw.items():
        if b not in full:
            full[b] = clamp_bone_rot(b, rot)
    return full, key


def validate_pose(pose_dict: PoseDict) -> List[str]:
    """Return a list of anatomical violation messages (empty if valid)."""
    issues: List[str] = []
    for b, rot in pose_dict.items():
        if b in STARTER_BONE_LIMITS_X:
            lo, hi = STARTER_BONE_LIMITS_X[b]
            if not (lo - 1e-6 <= rot[0] <= hi + 1e-6):
                issues.append(f"{b} X={rot[0]:.1f} out of [{lo}, {hi}]")
    ul = pose_dict.get("Upperleg.L", (0.0, 0.0, 0.0))[0]
    ur = pose_dict.get("Upperleg.R", (0.0, 0.0, 0.0))[0]
    if abs(ul - ur) >= 150.0:
        issues.append(f"Illegal floor-split hip spread: L={ul:.1f}, R={ur:.1f}")
    return issues


def yaw_from_vec(dx: float, dy: float) -> float:
    """Starter-rig character faces +Y at yaw=0; returns radians."""
    return math.atan2(-dx, dy)


def unwrap_angles(angles: Sequence[float]) -> List[float]:
    """Continuously unwrap radian angles to eliminate +-pi spin flips."""
    if not angles:
        return []
    out = [float(angles[0])]
    for a in angles[1:]:
        diff = (float(a) - out[-1] + math.pi) % (2.0 * math.pi) - math.pi
        out.append(out[-1] + diff)
    return out


def _vec3_lerp(a: Sequence[float], b: Sequence[float], u: float) -> Tuple[float, float, float]:
    return (
        a[0] + (b[0] - a[0]) * u,
        a[1] + (b[1] - a[1]) * u,
        a[2] + (b[2] - a[2]) * u,
    )


def _vec3_dist(a: Sequence[float], b: Sequence[float]) -> float:
    return math.sqrt((b[0] - a[0]) ** 2 + (b[1] - a[1]) ** 2 + (b[2] - a[2]) ** 2)


def sample_polyline(
    pts: Sequence[Sequence[float]],
    t: float,
) -> Tuple[Tuple[float, float, float], Tuple[float, float, float]]:
    """Arc-length parameterized sample along 3D polyline `pts` at t in [0, 1].

    Returns `(position, tangent)` as 3-tuples.
    """
    if not pts:
        raise ValueError("pts must contain at least 1 point")
    if len(pts) == 1:
        p = (float(pts[0][0]), float(pts[0][1]), float(pts[0][2]))
        return p, (0.0, 1.0, 0.0)

    t = max(0.0, min(1.0, float(t)))
    seg_lens = [_vec3_dist(pts[i], pts[i + 1]) for i in range(len(pts) - 1)]
    total = sum(seg_lens)
    if total <= 1e-9:
        p = (float(pts[0][0]), float(pts[0][1]), float(pts[0][2]))
        return p, (0.0, 1.0, 0.0)

    target = t * total
    accum = 0.0
    for i, slen in enumerate(seg_lens):
        if accum + slen >= target or i == len(seg_lens) - 1:
            u = (target - accum) / slen if slen > 1e-9 else 0.0
            u = max(0.0, min(1.0, u))
            pos = _vec3_lerp(pts[i], pts[i + 1], u)
            tan = (
                float(pts[i + 1][0] - pts[i][0]),
                float(pts[i + 1][1] - pts[i][1]),
                float(pts[i + 1][2] - pts[i][2]),
            )
            return pos, tan
        accum += slen
    p = (float(pts[-1][0]), float(pts[-1][1]), float(pts[-1][2]))
    return p, (0.0, 1.0, 0.0)


def stair_tread_z(z_start: float, z_end: float, t: float, stair_steps: int) -> float:
    """Compute stepped stair-tread elevation without hovering above risers.

    Uses a smooth cubic ease across the first 45% of each step (foot rise) and
    holds cleanly on the flat tread for the remaining 55% (planted stance).
    """
    if stair_steps <= 0:
        return z_start + (z_end - z_start) * t
    t = max(0.0, min(1.0, float(t)))
    scaled = t * stair_steps
    idx = min(int(scaled), stair_steps - 1)
    frac = scaled - idx
    if t >= 1.0:
        return float(z_end)
    # Rise during first 45% of step interval, then plant firmly on tread
    if frac < 0.45:
        u = frac / 0.45
        step_u = u * u * (3.0 - 2.0 * u)
    else:
        step_u = 1.0
    step_h = (z_end - z_start) / stair_steps
    return z_start + (idx + step_u) * step_h


def compute_locomotion_sample(
    phase: float,
    leg_deg: float = 54.0,
    arm_deg: float = 60.0,
    bob_amp: float = 0.22,
    lean_deg: float = 14.0,
    torso_twist_deg: float = 10.0,
    stair_mode: bool = False,
) -> Tuple[PoseDict, float]:
    """Compute one 4-key passing-pose locomotion sample at cycle `phase`.

    Returns `(bones_deg_dict, bob_z_offset)`:
      - `bob_z_offset = abs(sin(pi * phase)) * bob_amp` (true double-frequency
        stride bounce peaking at passing phases 0.25 and 0.75).
      - `Uppertorso` has forward lean `-abs(lean_deg)` and `+-torso_twist_deg`
        Z counter-twist.
      - `Lowerleg` bends naturally on the swinging/passing leg (extra clearance
        in `stair_mode`) while planting cleanly on contact.
      - `Lowerarm` swings dynamically with the arm arc instead of staying rigid.
    """
    ang = 2.0 * math.pi * phase
    c = math.cos(ang)
    s = math.sin(ang)

    # True double-frequency stride bounce: 2 peaks per full L+R cycle (step_phase = 2 * phase)
    step_phase = 2.0 * phase
    bob = abs(math.sin(math.pi * step_phase)) * float(bob_amp)

    # Leg swing: +c on R, -c on L
    r_hip = leg_deg * c
    l_hip = -leg_deg * c

    # Knee bend peaks during passing/swing phase (sin > 0 for swinging leg)
    knee_base = 34.0 if stair_mode else 24.0
    knee_lift = 36.0 if stair_mode else 22.0
    r_knee = -(knee_base * max(0.0, -s) + knee_lift * max(0.0, -c) * 0.45)
    l_knee = -(knee_base * max(0.0, s) + knee_lift * max(0.0, c) * 0.45)
    if stair_mode:
        # Lift front thigh slightly more to clear stair nosing cleanly
        r_hip += 14.0 * max(0.0, -s)
        l_hip += 14.0 * max(0.0, s)

    # Arms swing opposite legs; forearms flex more on forward swing
    r_arm = -arm_deg * c
    l_arm = arm_deg * c
    r_elbow = -18.0 - 22.0 * max(0.0, -c) - 6.0 * abs(s)
    l_elbow = -18.0 - 22.0 * max(0.0, c) - 6.0 * abs(s)

    # Counter-twist torso +-10 deg Z and forward lean on X
    lean_x = -abs(float(lean_deg))
    twist_z = float(torso_twist_deg) * c
    head_x = abs(float(lean_deg)) * 0.45
    head_z = -twist_z * 0.35

    bones: PoseDict = {
        "Upperleg.R": clamp_bone_rot("Upperleg.R", (r_hip, 0.0, 0.0)),
        "Upperleg.L": clamp_bone_rot("Upperleg.L", (l_hip, 0.0, 0.0)),
        "Lowerleg.R": clamp_bone_rot("Lowerleg.R", (r_knee, 0.0, 0.0)),
        "Lowerleg.L": clamp_bone_rot("Lowerleg.L", (l_knee, 0.0, 0.0)),
        "Upperarm.R": clamp_bone_rot("Upperarm.R", (r_arm, 0.0, -6.0)),
        "Upperarm.L": clamp_bone_rot("Upperarm.L", (l_arm, 0.0, 6.0)),
        "Lowerarm.R": clamp_bone_rot("Lowerarm.R", (r_elbow, 0.0, 0.0)),
        "Lowerarm.L": clamp_bone_rot("Lowerarm.L", (l_elbow, 0.0, 0.0)),
        "Uppertorso": clamp_bone_rot("Uppertorso", (lean_x, 0.0, twist_z)),
        "Head": clamp_bone_rot("Head", (head_x, 0.0, head_z)),
    }
    return bones, bob


def compute_bike_pedal_sample(phase: float) -> Tuple[PoseDict, float]:
    """Compute one bent-knee cycling sample at crank `phase` in [0, 1).

    Guarantees:
      - `Upperleg.R/L` X stays strictly in [35, 65] deg (never kicks above bar).
      - `Lowerleg.R/L` X stays strictly in [-75, -45] deg (feet stay on pedals).
      - Hands stay planted on handlebars; gentle cobblestone seat bounce returned.
    """
    ang = 2.0 * math.pi * phase
    s = math.sin(ang)
    c = math.cos(ang)

    # Right & left cranks 180 deg apart
    r_hip = 50.0 + 15.0 * s          # [35.0, 65.0]
    l_hip = 50.0 - 15.0 * s          # [35.0, 65.0]
    r_knee = -60.0 - 15.0 * c        # [-75.0, -45.0]
    l_knee = -60.0 + 15.0 * c        # [-75.0, -45.0]

    # Subtle upper-body cadence sway & cobblestone seat bounce
    sway_z = 3.5 * s
    bounce_z = abs(math.sin(2.0 * math.pi * phase)) * 0.04 + math.sin(4.0 * math.pi * phase) * 0.012

    bones: PoseDict = {
        "Upperleg.R": (r_hip, 0.0, -4.0),
        "Upperleg.L": (l_hip, 0.0, 4.0),
        "Lowerleg.R": (r_knee, 0.0, 0.0),
        "Lowerleg.L": (l_knee, 0.0, 0.0),
        "Upperarm.R": (66.0, 0.0, -10.0),
        "Upperarm.L": (66.0, 0.0, 10.0),
        "Lowerarm.R": (-28.0, 0.0, 0.0),
        "Lowerarm.L": (-28.0, 0.0, 0.0),
        "Uppertorso": (-22.0, 0.0, sway_z),
        "Head": (16.0, 0.0, -sway_z * 0.4),
    }
    return bones, bounce_z


def compute_anticipation_schedule(
    base_pose: PoseDict,
    target_pose: PoseDict,
    f_hit: int,
    antic_frames: int = 5,
    settle_frames: int = 4,
    antic_ratio: float = 0.22,
    overshoot_ratio: float = 0.12,
) -> List[Tuple[int, PoseDict]]:
    """Build `(frame, pose_dict)` keyframes for anticipation -> overshoot -> settle.

    Frame layout:
      - `f_hit - antic_frames - 2`: hold base pose (anchor)
      - `f_hit - antic_frames`:     anticipation wind-up (`-antic_ratio` delta)
      - `f_hit`:                    hit + subtle overshoot (`1 + overshoot_ratio`)
      - `f_hit + settle_frames`:    settled target pose (`1.0`)
    """
    antic_frames = max(2, int(antic_frames))
    settle_frames = max(2, int(settle_frames))
    f_anchor = f_hit - antic_frames - 2
    f_antic = f_hit - antic_frames
    f_settle = f_hit + settle_frames

    all_bones = sorted(set(base_pose) | set(target_pose))
    antic_pose: PoseDict = {}
    over_pose: PoseDict = {}
    final_pose: PoseDict = {}

    for b in all_bones:
        b0 = base_pose.get(b, (0.0, 0.0, 0.0))
        b1 = target_pose.get(b, (0.0, 0.0, 0.0))
        delta = (b1[0] - b0[0], b1[1] - b0[1], b1[2] - b0[2])

        # Anticipation pulls opposite the main delta (suppress inward arm clip on Z)
        a_rot = (
            b0[0] - antic_ratio * delta[0],
            b0[1] - antic_ratio * delta[1],
            b0[2] - (0.5 * antic_ratio * delta[2] if b.startswith("Upperarm") else antic_ratio * delta[2]),
        )
        o_rot = (
            b1[0] + overshoot_ratio * delta[0],
            b1[1] + overshoot_ratio * delta[1],
            b1[2] + overshoot_ratio * delta[2],
        )
        antic_pose[b] = clamp_bone_rot(b, a_rot)
        over_pose[b] = clamp_bone_rot(b, o_rot)
        final_pose[b] = clamp_bone_rot(b, b1)

    return [
        (f_anchor, {b: base_pose.get(b, (0.0, 0.0, 0.0)) for b in all_bones}),
        (f_antic, antic_pose),
        (int(f_hit), over_pose),
        (f_settle, final_pose),
    ]


def compute_camera_preroll(
    pts: Sequence[Sequence[float]],
    f0: int,
    f1: int,
) -> List[Tuple[int, Tuple[float, float, float]]]:
    """Build continuous spline camera keyframes with `f0 - 1` velocity pre-roll.

    Prevents 1-frame cut-boundary holds and Bezier flat-spot freezes by placing
    extrapolated velocity anchor keys at `f0 - 1` and `f1 + 1`.
    """
    if not pts:
        raise ValueError("Camera point list cannot be empty")
    n = len(pts)
    if n == 1:
        p = (float(pts[0][0]), float(pts[0][1]), float(pts[0][2]))
        return [(f0 - 1, p), (f0, p), (f1, p), (f1 + 1, p)]

    span = max(1, int(f1) - int(f0))
    interior: List[Tuple[int, Tuple[float, float, float]]] = []
    for i, pt in enumerate(pts):
        fi = int(f0) + round(i * span / (n - 1))
        interior.append((fi, (float(pt[0]), float(pt[1]), float(pt[2]))))

    # Velocity pre-roll at f0 - 1
    df_start = max(1, interior[1][0] - interior[0][0])
    v0 = (
        (interior[1][1][0] - interior[0][1][0]) / df_start,
        (interior[1][1][1] - interior[0][1][1]) / df_start,
        (interior[1][1][2] - interior[0][1][2]) / df_start,
    )
    p_pre = (
        interior[0][1][0] - v0[0],
        interior[0][1][1] - v0[1],
        interior[0][1][2] - v0[2],
    )

    # Velocity post-roll at f1 + 1 so motion doesn't brake into the outgoing cut
    df_end = max(1, interior[-1][0] - interior[-2][0])
    v1 = (
        (interior[-1][1][0] - interior[-2][1][0]) / df_end,
        (interior[-1][1][1] - interior[-2][1][1]) / df_end,
        (interior[-1][1][2] - interior[-2][1][2]) / df_end,
    )
    p_post = (
        interior[-1][1][0] + v1[0],
        interior[-1][1][1] + v1[1],
        interior[-1][1][2] + v1[2],
    )

    return [(int(f0) - 1, p_pre)] + interior + [(int(f1) + 1, p_post)]


# ---------------------------------------------------------------------------
# Internal Blender Keying Helpers
# ---------------------------------------------------------------------------
def _require_bpy(func_name: str) -> None:
    if not HAS_BPY:
        raise RuntimeError(f"{func_name}() requires Blender's `bpy` runtime.")


def _arm_z0(arm: Any) -> float:
    try:
        return float(arm["z0"])
    except Exception:
        return float(arm.location.z)


def _key_bones(arm: Any, frame: int, bones: PoseDict, extra: Optional[PoseDict] = None) -> None:
    """Insert XYZ Euler rotation keyframes on Starter-rig pose bones."""
    want = dict(bones)
    if extra:
        want.update(extra)
    pbs = arm.pose.bones
    for bname, rot_deg in want.items():
        pb = pbs.get(bname)
        if pb is None:
            continue
        pb.rotation_mode = "XYZ"
        clamped = clamp_bone_rot(bname, rot_deg)
        pb.rotation_euler = (
            math.radians(clamped[0]),
            math.radians(clamped[1]),
            math.radians(clamped[2]),
        )
        pb.keyframe_insert("rotation_euler", frame=int(frame))


def _set_fcurve_interp(
    obj: Any,
    f0: int,
    f1: int,
    interp: str = "BEZIER",
    handle_type: str = "AUTO_CLAMPED",
    data_path_prefixes: Optional[Tuple[str, ...]] = None,
) -> None:
    """Set interpolation and handle types on keys within [f0, f1] using 5.2 slotted fcurves."""
    ad = getattr(obj, "animation_data", None)
    if not ad or not ad.action:
        return
    for fc in fcurves_of(ad.action, obj):
        if data_path_prefixes and not fc.data_path.startswith(data_path_prefixes):
            continue
        for kp in fc.keyframe_points:
            if f0 - 0.5 <= kp.co.x <= f1 + 0.5:
                kp.interpolation = interp
                if interp == "BEZIER":
                    kp.handle_left_type = handle_type
                    kp.handle_right_type = handle_type


# ---------------------------------------------------------------------------
# 1. R6 Locomotion Cycle (True Bounce, 4-Key Passing, Counter-Twist, Stairs)
# ---------------------------------------------------------------------------
def r6_locomotion_cycle(
    arm: Any,
    path_pts: Sequence[Sequence[float]],
    f0: int,
    f1: int,
    period: int = 12,
    leg_deg: float = 54.0,
    arm_deg: float = 60.0,
    bob_amp: float = 0.22,
    lean_deg: float = 14.0,
    stair_steps: int = 0,
    extra: Optional[PoseDict] = None,
) -> List[int]:
    """Animate an R6 character walking/running along `path_pts` from `f0` to `f1`.

    Improvements over Ep021 V10 `cycle()`:
      - True double-frequency stride bounce (`abs(sin(pi * phase)) * bob_amp`),
        replacing the flat `bob = 0.04` hover.
      - 4 keys per cycle (contact L -> passing L -> contact R -> passing R).
      - `+-10 deg` Z-axis `Uppertorso` counter-twist & dynamic `Lowerarm` swing.
      - Continuously unwrapped yaw along multi-point paths (no +-pi flips).
      - `stair_steps > 0` lands feet on stepped treads without +1.5-stud hover.
      - Smooth `BEZIER` ease-in/out on both root and limb F-curves.

    Returns the list of keyed frame numbers.
    """
    _require_bpy("r6_locomotion_cycle")
    if len(path_pts) < 2:
        raise ValueError("path_pts must contain at least 2 (x, y, z) waypoints")
    period = max(4, int(period))
    span = max(1, int(f1) - int(f0))

    # 4 keys per full stride cycle (contact, passing, contact, passing)
    step = max(1, round(period / 4.0))
    frames = list(range(int(f0), int(f1), step))
    if not frames or frames[-1] != int(f1):
        frames.append(int(f1))

    z0_arm = _arm_z0(arm)
    z_start = float(path_pts[0][2])
    z_end = float(path_pts[-1][2])

    # Pre-sample positions and unwrap yaw continuously
    positions: List[Tuple[float, float, float]] = []
    raw_yaws: List[float] = []
    for f in frames:
        t = (f - f0) / span
        pos, tan = sample_polyline(path_pts, t)
        if stair_steps > 0:
            pos = (pos[0], pos[1], stair_tread_z(z_start, z_end, t, stair_steps))
        positions.append(pos)
        if abs(tan[0]) > 1e-6 or abs(tan[1]) > 1e-6:
            raw_yaws.append(yaw_from_vec(tan[0], tan[1]))
        else:
            raw_yaws.append(raw_yaws[-1] if raw_yaws else 0.0)

    smooth_yaws = unwrap_angles(raw_yaws)

    for f, pos, yaw in zip(frames, positions, smooth_yaws):
        phase = (f - f0) / float(period)
        bones, bob = compute_locomotion_sample(
            phase=phase,
            leg_deg=leg_deg,
            arm_deg=arm_deg,
            bob_amp=bob_amp,
            lean_deg=lean_deg,
            torso_twist_deg=10.0,
            stair_mode=(stair_steps > 0),
        )
        arm.location = Vector((pos[0], pos[1], pos[2] + z0_arm + bob))
        arm.rotation_euler = (0.0, 0.0, yaw)
        arm.keyframe_insert("location", frame=f)
        arm.keyframe_insert("rotation_euler", index=2, frame=f)
        _key_bones(arm, f, bones, extra=extra)

    _set_fcurve_interp(arm, f0, f1, interp="BEZIER", handle_type="AUTO_CLAMPED")
    return frames


# ---------------------------------------------------------------------------
# 2. R6 Bicycle Pedaling (Bent-Knee, Hands on Bars, Distance-Driven Wheels)
# ---------------------------------------------------------------------------
def r6_cycle_bike(
    arm: Any,
    bike_obj: Any,
    wheels: Sequence[Any],
    f0: int,
    f1: int,
    start_pos: Sequence[float],
    end_pos: Sequence[float],
    pedal_period: int = 10,
    wheel_radius: float = 1.1,
    seat_offset: Tuple[float, float, float] = (0.0, -0.35, 1.35),
) -> List[int]:
    """Animate an R6 rider + bicycle from `start_pos` to `end_pos`.

    Fixes Ep021 cycling flaw:
      - Bent-knee pedaling (`Upperleg` 35..65 deg, `Lowerleg` -75..-45 deg)
        keeps feet on pedals — never kicks shins upward above the crossbar.
      - Hands stay planted on handlebars; torso leans forward into the ride.
      - Distance-driven wheel rotation (`-distance / wheel_radius`).
      - Gentle cobblestone seat bounce layered on the rider root.
    """
    _require_bpy("r6_cycle_bike")
    pedal_period = max(4, int(pedal_period))
    span = max(1, int(f1) - int(f0))

    dx = float(end_pos[0] - start_pos[0])
    dy = float(end_pos[1] - start_pos[1])
    total_dist = _vec3_dist(start_pos, end_pos)
    yaw = yaw_from_vec(dx, dy) if (abs(dx) > 1e-6 or abs(dy) > 1e-6) else 0.0

    # Local seat offset rotated by travel yaw
    cos_y, sin_y = math.cos(yaw), math.sin(yaw)
    sx = seat_offset[0] * cos_y - seat_offset[1] * sin_y
    sy = seat_offset[0] * sin_y + seat_offset[1] * cos_y
    sz = seat_offset[2]

    step = max(1, round(pedal_period / 4.0))
    frames = list(range(int(f0), int(f1), step))
    if not frames or frames[-1] != int(f1):
        frames.append(int(f1))

    # Key bike root and distance-driven wheel rotation
    for f, p in ((int(f0), start_pos), (int(f1), end_pos)):
        bike_obj.location = Vector((float(p[0]), float(p[1]), float(p[2])))
        bike_obj.rotation_euler = (0.0, 0.0, yaw)
        bike_obj.keyframe_insert("location", frame=f)
        bike_obj.keyframe_insert("rotation_euler", index=2, frame=f)
    _set_fcurve_interp(bike_obj, f0, f1, interp="BEZIER", handle_type="AUTO_CLAMPED")

    spin_rad = -total_dist / max(float(wheel_radius), 0.05)
    for w in wheels or ():
        w.rotation_mode = "XYZ"
        w.rotation_euler.x = 0.0
        w.keyframe_insert("rotation_euler", index=0, frame=int(f0))
        w.rotation_euler.x = spin_rad
        w.keyframe_insert("rotation_euler", index=0, frame=int(f1))
        _set_fcurve_interp(w, f0, f1, interp="LINEAR")

    # Key rider bent-knee pedaling + cobblestone seat bounce
    for f in frames:
        t = (f - f0) / span
        bpos = _vec3_lerp(start_pos, end_pos, t)
        phase = (f - f0) / float(pedal_period)
        bones, bounce_z = compute_bike_pedal_sample(phase)

        arm.location = Vector((bpos[0] + sx, bpos[1] + sy, bpos[2] + sz + bounce_z))
        arm.rotation_euler = (0.0, 0.0, yaw)
        arm.keyframe_insert("location", frame=f)
        arm.keyframe_insert("rotation_euler", index=2, frame=f)
        _key_bones(arm, f, bones)

    _set_fcurve_interp(arm, f0, f1, interp="BEZIER", handle_type="AUTO_CLAMPED")
    return frames


# ---------------------------------------------------------------------------
# 3. Layered Living Idle (No Character Frozen > 1s)
# ---------------------------------------------------------------------------
def add_living_idle(
    arm: Any,
    f0: int,
    f1: int,
    breath_period: int = 48,
    nod_frames: Optional[Sequence[int]] = None,
    breath_deg: float = 1.5,
    arm_shift_deg: float = 2.5,
) -> List[int]:
    """Layer subtle breathing, head micro-nods, and arm weight shifts over [f0, f1].

    Guarantees no character ever sits frozen like a mannequin for > 1 second:
      - `Uppertorso`: `+-1.5 deg` X breathing cycle + gentle `+-1.0 deg` Z sway.
      - `Head`: micro-nods (`-4.5 deg` X) on explicit `nod_frames` (narration
        beats), plus subtle `+-1.2 deg` counter-breath drift.
      - `Upperarm.R/L` & `Lowerarm.R/L`: subtle alternating `+-2.5 deg` shift.
    """
    _require_bpy("add_living_idle")
    breath_period = max(12, int(breath_period))
    half = max(6, breath_period // 2)
    nod_set = {int(nf) for nf in (nod_frames or ())}

    # Sample at quarter-breath intervals (every <= 12 frames at 30 fps) + nod beats
    quarter = max(4, breath_period // 4)
    frame_set = set(range(int(f0), int(f1) + 1, quarter))
    frame_set.add(int(f0))
    frame_set.add(int(f1))
    for nf in nod_set:
        if f0 <= nf <= f1:
            frame_set.add(nf)
            if nf - 3 >= f0:
                frame_set.add(nf - 3)
            if nf + 4 <= f1:
                frame_set.add(nf + 4)

    frames = sorted(frame_set)
    pbs = arm.pose.bones

    # Snapshot current bone rest/pose baseline at f0 so we layer cleanly on top
    base_euler: Dict[str, Tuple[float, float, float]] = {}
    for bname in ("Uppertorso", "Head", "Upperarm.R", "Upperarm.L", "Lowerarm.R", "Lowerarm.L"):
        pb = pbs.get(bname)
        if pb is not None:
            pb.rotation_mode = "XYZ"
            base_euler[bname] = (
                math.degrees(pb.rotation_euler[0]),
                math.degrees(pb.rotation_euler[1]),
                math.degrees(pb.rotation_euler[2]),
            )

    for f in frames:
        phase = (f - f0) / float(breath_period)
        s = math.sin(2.0 * math.pi * phase)
        c = math.cos(2.0 * math.pi * phase)

        # Check proximity to any narration nod beat
        nod_dip = 0.0
        for nf in nod_set:
            dt = abs(f - nf)
            if dt <= 3:
                nod_dip = min(nod_dip, -4.5 * math.cos(math.pi * dt / 6.0))

        deltas: PoseDict = {
            "Uppertorso": (breath_deg * s, 0.0, 1.0 * c),
            "Head": (0.8 * s + nod_dip, 0.0, -1.2 * c),
            "Upperarm.R": (arm_shift_deg * s, 0.0, -0.8 * (1.0 + s)),
            "Upperarm.L": (-arm_shift_deg * 0.7 * s, 0.0, 0.8 * (1.0 + s)),
            "Lowerarm.R": (-2.0 * (0.5 + 0.5 * s), 0.0, 0.0),
            "Lowerarm.L": (-1.5 * (0.5 - 0.5 * s), 0.0, 0.0),
        }
        layered: PoseDict = {}
        for bname, d in deltas.items():
            if bname in base_euler:
                b0 = base_euler[bname]
                layered[bname] = (b0[0] + d[0], b0[1] + d[1], b0[2] + d[2])
        _key_bones(arm, f, layered)

    _set_fcurve_interp(arm, f0, f1, interp="BEZIER", handle_type="AUTO_CLAMPED")
    return frames


# ---------------------------------------------------------------------------
# 4. Expressive Pose with Anticipation & Subtle Overshoot
# ---------------------------------------------------------------------------
def pose_with_anticipation(
    arm: Any,
    pose_name: Union[str, PoseDict],
    f_hit: int,
    antic_frames: int = 5,
    settle_frames: int = 4,
    base_pose: Union[str, PoseDict] = "idle",
    apply_root_drop: bool = True,
) -> List[int]:
    """Key an expressive R6 pose with 4-6 frame anticipation, overshoot, and settle.

    Supports any key in `POSE_V11` (plus aliases `"give"` -> `"give_prop"`,
    `"cup"` -> `"cup_chest"`, `"wave"` -> `"wave_3q"`) or a custom pose dict.
    Automatically applies `KNEEL_DROP` / `SIT_DROP` on the armature root Z when
    `apply_root_drop=True` and transitioning into `"kneel"` or `"sit"`.
    """
    _require_bpy("pose_with_anticipation")
    target_dict, resolved_name = resolve_pose(pose_name)
    base_dict, base_name = resolve_pose(base_pose)

    schedule = compute_anticipation_schedule(
        base_pose=base_dict,
        target_pose=target_dict,
        f_hit=int(f_hit),
        antic_frames=antic_frames,
        settle_frames=settle_frames,
    )

    frames: List[int] = []
    for f, pdict in schedule:
        _key_bones(arm, f, pdict)
        frames.append(f)

    # Smooth root Z drop for kneel / sit (with slight anticipation rise)
    if apply_root_drop and (resolved_name in POSE_ROOT_DROPS or base_name in POSE_ROOT_DROPS):
        z0 = _arm_z0(arm)
        drop_from = POSE_ROOT_DROPS.get(base_name, 0.0)
        drop_to = POSE_ROOT_DROPS.get(resolved_name, 0.0)
        f_anchor, f_antic, f_peak, f_settle = frames[0], frames[1], frames[2], frames[3]
        z_start = z0 - drop_from
        z_end = z0 - drop_to
        z_antic = z_start + 0.06 * (1.0 if drop_to > drop_from else -1.0)
        z_over = z_end - 0.04 * (1.0 if drop_to > drop_from else -1.0)
        for f, z_val in ((f_anchor, z_start), (f_antic, z_antic), (f_peak, z_over), (f_settle, z_end)):
            arm.location.z = z_val
            arm.keyframe_insert("location", index=2, frame=f)

    _set_fcurve_interp(arm, frames[0], frames[-1], interp="BEZIER", handle_type="AUTO_CLAMPED")
    return frames


# ---------------------------------------------------------------------------
# 5. Continuous Spline Camera (f0-1 Velocity Pre-Roll) + Build-Time LOS Check
# ---------------------------------------------------------------------------
def build_spline_camera(
    name: str,
    cam_pts: Sequence[Sequence[float]],
    look_pts: Sequence[Sequence[float]],
    f0: int,
    f1: int,
    lens: float = 35.0,
    shake_amp: float = 0.0,
    shake_scale: float = 5.0,
    clip_start: float = 0.1,
    clip_end: float = 1500.0,
    marker_name: Optional[str] = None,
) -> Tuple[Any, Any]:
    """Create a continuous smooth dolly/orbit camera with `f0 - 1` velocity pre-roll.

    Fixes Ep021 camera flaws:
      - Extrapolates `f0 - 1` pre-roll (and `f1 + 1` post-roll) keys so the
        camera enters `f0` at full velocity (zero 1-frame cut-boundary holds).
      - Uses `AUTO` Bezier handles (never flat `AUTO_CLAMPED` ease-to-zero at
        shot cuts) so continuous tracking shots never freeze mid-move.
      - Optional handheld/impact shake via restricted-range `NOISE` modifiers.

    Returns `(cam_obj, tgt_obj)`.
    """
    _require_bpy("build_spline_camera")
    cam_data = bpy.data.cameras.new(name)
    cam_data.lens = float(lens)
    cam_data.clip_start = float(clip_start)
    cam_data.clip_end = float(clip_end)

    cam_obj = bpy.data.objects.new(name, cam_data)
    tgt_obj = bpy.data.objects.new(f"{name}_tgt", None)
    scene = bpy.context.scene
    scene.collection.objects.link(cam_obj)
    scene.collection.objects.link(tgt_obj)

    trk = cam_obj.constraints.new("TRACK_TO")
    trk.target = tgt_obj
    trk.track_axis = "TRACK_NEGATIVE_Z"
    trk.up_axis = "UP_Y"

    cam_keys = compute_camera_preroll(cam_pts, f0, f1)
    look_keys = compute_camera_preroll(look_pts, f0, f1)

    for f, p in cam_keys:
        cam_obj.location = Vector(p)
        cam_obj.keyframe_insert("location", frame=f)

    for f, p in look_keys:
        tgt_obj.location = Vector(p)
        tgt_obj.keyframe_insert("location", frame=f)

    # Smooth continuous velocity handles (no flat-spot freezes)
    _set_fcurve_interp(cam_obj, f0 - 1, f1 + 1, interp="BEZIER", handle_type="AUTO")
    _set_fcurve_interp(tgt_obj, f0 - 1, f1 + 1, interp="BEZIER", handle_type="AUTO")

    if shake_amp and float(shake_amp) > 0.0 and cam_obj.animation_data and cam_obj.animation_data.action:
        for fc in fcurves_of(cam_obj.animation_data.action, cam_obj):
            if fc.data_path != "location":
                continue
            mod = fc.modifiers.new("NOISE")
            mod.scale = float(shake_scale)
            mod.strength = float(shake_amp)
            mod.phase = float(f0) * 0.37 + fc.array_index * 11.3
            mod.use_restricted_range = True
            mod.frame_start = float(f0)
            mod.frame_end = float(f1)
            mod.blend_in = min(3.0, max(0.0, (f1 - f0) * 0.1))
            mod.blend_out = min(3.0, max(0.0, (f1 - f0) * 0.1))

    if marker_name:
        mk = scene.timeline_markers.new(marker_name, frame=int(f0))
        mk.camera = cam_obj

    return cam_obj, tgt_obj


def check_camera_los(
    cam_obj: Any,
    tgt_obj: Any,
    f0: int,
    f1: int,
    step: int = 5,
    ignore_names: Optional[Iterable[str]] = None,
    margin: float = 0.6,
    scene: Any = None,
) -> List[Dict[str, Any]]:
    """Build-time line-of-sight occlusion audit between `cam_obj` and `tgt_obj`.

    Raycasts across `[f0, f1]` every `step` frames to catch pillars, walls, or
    props blocking the camera at build time (so shots are repositioned cleanly
    instead of teleporting cameras every 3 frames).

    Returns a list of occlusion dicts:
      `[{"frame": int, "hit_object": str, "distance": float, "hit_location": (x, y, z)}, ...]`
    """
    _require_bpy("check_camera_los")
    sc = scene or bpy.context.scene
    depsgraph = bpy.context.evaluated_depsgraph_get()
    ignore = set(ignore_names or ())
    ignore.add(cam_obj.name)
    ignore.add(tgt_obj.name)

    step = max(1, int(step))
    frames = list(range(int(f0), int(f1), step))
    if not frames or frames[-1] != int(f1):
        frames.append(int(f1))

    prev_frame = sc.frame_current
    occlusions: List[Dict[str, Any]] = []
    try:
        for f in frames:
            sc.frame_set(f)
            depsgraph.update()
            origin = cam_obj.matrix_world.translation.copy()
            dest = tgt_obj.matrix_world.translation.copy()
            vec = dest - origin
            dist = vec.length
            if dist <= margin + 1e-4:
                continue
            direction = vec / dist
            hit, loc, _norm, _idx, hit_obj, _mat = sc.ray_cast(
                depsgraph, origin, direction, distance=dist - margin
            )
            if hit and hit_obj is not None and hit_obj.name not in ignore:
                occlusions.append(
                    {
                        "frame": int(f),
                        "hit_object": hit_obj.name,
                        "distance": round((loc - origin).length, 3),
                        "hit_location": (round(loc.x, 3), round(loc.y, 3), round(loc.z, 3)),
                    }
                )
    finally:
        sc.frame_set(prev_frame)

    return occlusions


# ---------------------------------------------------------------------------
# 6. CONSTANT 2D Face-Atlas Expression Snaps (Story-Beat Driven Only)
# ---------------------------------------------------------------------------
def snap_expression_beats(
    owner: Any,
    beats: Sequence[Any],
    faces_map: Optional[Dict[str, Dict[str, Any]]] = None,
    face_setter: Optional[Callable[[Any, str, int], None]] = None,
) -> List[Tuple[int, str]]:
    """Snap 2D face-atlas expressions on `owner` with `CONSTANT` interpolation.

    CRITICAL RULE (Ep021 Audit Fix):
      ZERO blind mouth flapping on narrator-quoted lines!
      Only pass intentional story / emotional expression beats (e.g.
      `[(12, "shocked"), (48, "determined"), (92, "warm_smile")]`).
      Do NOT auto-generate high-frequency phoneme/mouth-open snaps on voiceover
      narrator lines where no on-screen character is directly speaking.

    Args:
      owner: Character armature/object with `owner["face_mat"]` (material name
             containing a `"FaceAtlas"` Mapping node), or accepted by `face_setter`.
      beats: Sequence of `(frame, face_name)` tuples or `{"frame": int, "face": str}`
             dicts. Sorted chronologically before keying.
      faces_map: Optional `{face_name: {"uv_offset": (u, v)}}` dict used when
                 `face_setter` is not provided.
      face_setter: Optional callback `face_setter(owner, face_name, frame)`
                   (e.g., `build_hero_r6.set_face`).

    Returns the sorted list of `(frame, face_name)` beats applied.
    """
    _require_bpy("snap_expression_beats")
    normalized: List[Tuple[int, str]] = []
    for item in beats or ():
        if isinstance(item, dict):
            normalized.append((int(item["frame"]), str(item["face"])))
        else:
            normalized.append((int(item[0]), str(item[1])))
    normalized.sort(key=lambda pair: pair[0])

    if not normalized:
        return []

    if face_setter is not None:
        for frame, face_name in normalized:
            face_setter(owner, face_name, frame)
    else:
        mat_name = owner.get("face_mat") if hasattr(owner, "get") else owner["face_mat"]
        mat = bpy.data.materials[mat_name]
        nt = mat.node_tree
        mp = nt.nodes["FaceAtlas"]
        lookup = faces_map if faces_map is not None else owner.get("face_atlas_map", {})
        for frame, face_name in normalized:
            if face_name not in lookup:
                raise KeyError(f"Unknown face '{face_name}' in faces_map")
            uv = lookup[face_name]["uv_offset"] if isinstance(lookup[face_name], dict) else lookup[face_name]
            mp.inputs["Location"].default_value = (float(uv[0]), float(uv[1]), 0.0)
            mp.inputs["Location"].keyframe_insert("default_value", frame=frame)

    # Always enforce CONSTANT interpolation on FaceAtlas node-tree F-curves
    mat_name = owner.get("face_mat") if hasattr(owner, "get") else None
    if mat_name and mat_name in bpy.data.materials:
        nt = bpy.data.materials[mat_name].node_tree
        if nt and nt.animation_data and nt.animation_data.action:
            for fc in fcurves_of(nt.animation_data.action, nt):
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT"

    return normalized


# ---------------------------------------------------------------------------
# Pure-Python Self-Test (runs cleanly outside Blender)
# ---------------------------------------------------------------------------
def _selftest_pure_python() -> None:
    # 1. POSE_V11 coverage & anatomical validity
    required_poses = (
        "kneel", "sit", "cup_chest", "give_prop", "wave_3q",
        "strain", "cheer", "shield", "shock_recoil", "idle",
    )
    for name in required_poses:
        assert name in POSE_V11, f"Missing required pose: {name}"
        full, resolved = resolve_pose(name)
        assert resolved == name
        issues = validate_pose(full)
        assert not issues, f"Pose '{name}' failed validation: {issues}"

    # Verify kneel is proper bent-knee crouch, NOT 180-deg floor split
    kn = POSE_V11["kneel"]
    assert kn["Upperleg.L"][0] == 48.0 and kn["Lowerleg.L"][0] == -50.0
    assert kn["Upperleg.R"][0] == -32.0 and kn["Lowerleg.R"][0] == -85.0
    assert kn["Uppertorso"][0] == -16.0 and abs(KNEEL_DROP - 0.65) < 1e-6
    assert abs(kn["Upperleg.L"][0] - kn["Upperleg.R"][0]) < 90.0

    # Verify cup_chest is chest height (>= 70 deg upperarm) and wave_3q clears face
    assert POSE_V11["cup_chest"]["Upperarm.R"][0] >= 70.0
    assert POSE_V11["wave_3q"]["Upperarm.R"][2] <= -120.0

    # Verify aliases
    _, r_give = resolve_pose("give")
    assert r_give == "give_prop"

    # 2. Locomotion double-frequency bounce, counter-twist, stair treads, unwrapped yaw
    b0, bob_contact = compute_locomotion_sample(0.0, bob_amp=0.22)
    b25, bob_pass = compute_locomotion_sample(0.25, bob_amp=0.22)
    b50, bob_contact2 = compute_locomotion_sample(0.5, bob_amp=0.22)
    b75, bob_pass2 = compute_locomotion_sample(0.75, bob_amp=0.22)
    assert abs(bob_contact) < 1e-6 and abs(bob_contact2) < 1e-6
    assert abs(bob_pass - 0.22) < 1e-6 and abs(bob_pass2 - 0.22) < 1e-6
    assert abs(b0["Uppertorso"][2] - 10.0) < 1e-6
    assert abs(b50["Uppertorso"][2] + 10.0) < 1e-6
    assert b0["Lowerarm.R"][0] != b50["Lowerarm.R"][0]  # dynamic elbow swing

    # Stair tread monotonic landing without +1.5-stud hovering
    zs = [stair_tread_z(0.0, 4.0, i / 20.0, stair_steps=4) for i in range(21)]
    assert zs[0] == 0.0 and zs[-1] == 4.0
    assert all(zs[i] <= zs[i + 1] + 1e-9 for i in range(len(zs) - 1))
    assert max(zs) <= 4.0 + 1e-9

    # Yaw unwrapping across +-pi seam
    unwrapped = unwrap_angles([3.0, -3.0, -2.8])
    assert abs(unwrapped[1] - (3.0 + (2 * math.pi - 6.0))) < 1e-6
    assert unwrapped[2] > unwrapped[1]

    # 3. Bent-knee cycling bounds across full crank revolution
    for step in range(36):
        ph = step / 36.0
        cb, bounce = compute_bike_pedal_sample(ph)
        for side in ("R", "L"):
            assert 35.0 - 1e-6 <= cb[f"Upperleg.{side}"][0] <= 65.0 + 1e-6
            assert -75.0 - 1e-6 <= cb[f"Lowerleg.{side}"][0] <= -45.0 + 1e-6
        assert -0.02 <= bounce <= 0.06

    # 4. Anticipation schedule
    base_p, _ = resolve_pose("idle")
    tgt_p, _ = resolve_pose("cheer")
    sched = compute_anticipation_schedule(base_p, tgt_p, f_hit=30, antic_frames=5, settle_frames=4)
    assert [f for f, _ in sched] == [23, 25, 30, 34]
    assert sched[1][1]["Upperarm.R"][2] > sched[0][1]["Upperarm.R"][2]  # wind-up opposite -156
    assert sched[2][1]["Upperarm.R"][2] < sched[3][1]["Upperarm.R"][2]  # overshoot past target

    # 5. Camera velocity pre-roll at f0 - 1
    ck = compute_camera_preroll([(0, 0, 2), (10, 0, 2)], f0=100, f1=110)
    assert ck[0][0] == 99 and abs(ck[0][1][0] - (-1.0)) < 1e-6
    assert ck[1][0] == 100 and ck[1][1][0] == 0.0
    assert ck[-1][0] == 111 and abs(ck[-1][1][0] - 11.0) < 1e-6

    # 6. Safe fcurves_of fallback outside Blender
    assert fcurves_of(None) == []

    print(
        f"ANIM_LIBRARY_V11_SELFTEST_OK "
        f"(poses={len(POSE_V11)}, kneel_drop={KNEEL_DROP}, bpy={HAS_BPY})"
    )


if __name__ == "__main__":
    _selftest_pure_python()
