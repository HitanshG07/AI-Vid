"""Pure-Python unit tests (no Blender): rig polarity, atlas UVs, timing, camera, acting, faces."""
import math

import pytest

from engine import anim_library_v12 as anim
from engine import camera_presets as cp
from engine import gltf_r6_rig_v12 as rig
from engine.faces import cell, family
from engine.schema_v12 import Word, band_of, build_timeline, mid_word_cuts


# ----------------------------------------------------------------------------- arm polarity
def test_right_arm_plus_z_swings_inward():
    rest = rig.hand_point("R", (0, 0, 0))
    assert rest[0] == pytest.approx(1.5, abs=1e-6)
    assert rig.hand_point("R", (0, 0, 15))[0] < rest[0]          # toward body centre (x -> 0)
    out = rig.hand_point("R", (0, 0, -15))
    assert out[0] > rest[0] and out[2] > rest[2]                 # outward and up
    wave = rig.hand_point("R", (0, 0, -150))
    assert wave[2] > 4.0                                         # -Z far enough = hand above the head line


def test_left_arm_is_mirror():
    for deg in (7, 20, 45):
        r = rig.hand_point("R", (0, 0, -deg))
        l = rig.hand_point("L", (0, 0, deg))
        assert l[0] == pytest.approx(-r[0], abs=1e-6)
        assert l[2] == pytest.approx(r[2], abs=1e-6)


def test_plus_x_raises_arm_forward():
    p = rig.hand_point("R", (80, 0, 0))
    assert p[1] > 1.0 and p[2] > 3.0                             # characters face +Y


def test_joint_matrix_orthonormal():
    m = rig.joint_matrix("up", (12, -30, 5))
    for i in range(3):
        for j in range(3):
            dot = sum(m[k][i] * m[k][j] for k in range(3))
            assert dot == pytest.approx(1.0 if i == j else 0.0, abs=1e-9)


# ----------------------------------------------------------------------------- atlas UVs
@pytest.mark.parametrize("col,row", [(0, 0), (3, 2), (5, 7)])
def test_atlas_uv_round_trip(col, row):
    bl, br, tr, tl = rig.compute_atlas_cell_uvs(col, row)
    u_off, v_off = rig.gltf_uv_offset(col, row)
    assert bl[0] == pytest.approx(u_off, abs=1e-6)
    assert br[0] - bl[0] == pytest.approx(1 / rig.ATLAS_COLS)
    # glTF flips v: v_gltf = 1 - v_blender; the cell's top edge lands on the offset
    assert 1 - tl[1] == pytest.approx(v_off, abs=1e-6)
    assert tl[1] - bl[1] == pytest.approx(1 / rig.ATLAS_ROWS)


def test_cell_zero_is_top_left():
    bl, _br, tr, _tl = rig.compute_atlas_cell_uvs(0, 0)
    assert bl[0] == 0 and tr[1] == 1


# ----------------------------------------------------------------------------- timing
def _words():
    out, t = [], 0.3
    for i in range(30):
        out.append(Word(i, f"w{i}", t, t + 0.4))
        t += 0.4 + (0.35 if i % 5 == 4 else 0.05)                # sentence gaps every 5 words
    return tuple(out)


def test_cuts_never_mid_word():
    words = _words()
    story = {"fps": 30, "shots": [{"id": i + 1, "words": [i * 5, i * 5 + 4]} for i in range(6)]}
    tl = build_timeline(story, words)
    assert mid_word_cuts(tl) == []
    for a, b in zip(tl.shots, tl.shots[1:]):
        assert b.f0 == a.f1 + 1
        gap_lo, gap_hi = a.words[-1].end, b.words[0].start
        assert gap_lo - 0.5 / 30 <= b.f0 / 30 <= gap_hi + 0.5 / 30


def test_mid_word_cut_is_detected():
    words = _words()
    story = {"fps": 30, "shots": [{"id": 1, "words": [0, 4]}, {"id": 2, "words": [5, 29]}]}
    tl = build_timeline(story, words)
    bad = tl.shots[1].__class__(2, int(words[6].start * 30 + 4), tl.shots[1].f1, tl.shots[1].words, {})
    tl2 = tl.__class__(tl.fps, tl.total_frames, (tl.shots[0], bad), tl.words)
    assert mid_word_cuts(tl2)


@pytest.mark.parametrize("sec,ok", [(19.9, False), (20, True), (30, True), (30.5, False), (45, True),
                                    (56.05, False), (80, True), (90, False), (120, True), (170, False)])
def test_duration_bands(sec, ok):
    assert (band_of(sec) is not None) == ok


# ----------------------------------------------------------------------------- camera
def _forward(euler_rad):
    m = rig.euler_xyz([math.degrees(a) for a in euler_rad])
    return rig.apply(m, (0, 0, -1))


@pytest.mark.parametrize("pos,aim", [((0, -10, 5), (0, 0, 4)), ((7, 3, 2), (-1, 0, 6)), ((0, 0, 0), (0, 5, -3))])
def test_look_rotation_aims(pos, aim):
    d = [a - p for a, p in zip(aim, pos)]
    n = math.sqrt(sum(x * x for x in d))
    f = _forward(cp.look_rotation(pos, aim))
    assert sum(a * b / n for a, b in zip(f, d)) == pytest.approx(1.0, abs=1e-6)


def test_vfov_and_lens_order():
    assert cp.vfov_deg(35) > cp.vfov_deg(50) > cp.vfov_deg(85)
    assert cp.vfov_deg(35) == pytest.approx(54.4, abs=0.2)       # 36 mm upright full-frame sensor


def test_ray_grid_size():
    rays = cp.ray_grid((0, -10, 5), [((0, 0, 4.5), (0.6, 0.6, 0.6)), ((0, 0, 3), (1, 0.5, 1))], n=5)
    assert len(rays) == 50


def test_drift_deterministic_and_small():
    assert cp.drift(42, 3) == cp.drift(42, 3)
    for f in range(0, 600, 7):
        dx, dy, dz, roll = cp.drift(f, 1)
        assert max(abs(dx), abs(dy), abs(dz)) <= cp.DRIFT_AMP + 1e-9 and abs(roll) <= cp.DRIFT_ROT + 1e-9


def test_shake_decays_and_is_local():
    assert cp.shake(99, 100) == (0.0, 0.0, 0.0)
    assert cp.shake(100 + cp.SHAKE_FRAMES, 100) == (0.0, 0.0, 0.0)


# ----------------------------------------------------------------------------- acting
def test_rest_arms_natural_abduction():
    for side, j in (("R", "ArmR"), ("L", "ArmL")):
        h = rig.hand_point(side, anim.REST[j])
        piv = rig.JOINTS[j][1]
        ang = math.degrees(math.atan2(abs(h[0]) - abs(piv[0]), piv[2] - h[2]))
        assert 6.0 <= ang <= 8.0, (side, ang)


def test_back_out_overshoots_then_settles():
    vals = [anim.back_out(t / 100) for t in range(101)]
    assert max(vals) > 1.0
    assert vals[-1] == pytest.approx(1.0)


def test_gaze_to_actor_on_left_is_positive_yaw():
    a = anim.ActorPlan("a").at(0, (0, 0), 0).gaze(0, "actor:b")
    b = anim.ActorPlan("b").at(0, (-5, 5), 0)
    yaw, _pitch = anim.gaze_angles(a, 10, {"a": a, "b": b}, lambda f: (0, -10, 5))
    assert yaw > 0


def test_gaze_down_pitches_head_down():
    a = anim.ActorPlan("a").gaze(0, "down")
    _yaw, pitch = anim.gaze_angles(a, 0, {"a": a}, lambda f: (0, -10, 5))
    assert pitch < -20


def test_idle_never_static():
    p = anim.ActorPlan("a", seed=1)
    s1 = anim.sample(p, 10, {"a": p}, lambda f: (0, -10, 5))["joints"]["Torso"]
    s2 = anim.sample(p, 40, {"a": p}, lambda f: (0, -10, 5))["joints"]["Torso"]
    assert s1 != s2


# ----------------------------------------------------------------------------- faces
@pytest.mark.parametrize("face,fam", [("gentle_smile", "happy"), ("sad", "sad"), ("stern", "angry"),
                                      ("shocked", "shocked"), ("calm", "neutral")])
def test_faces_cell_and_family(face, fam):
    col, row = cell(face)
    assert 0 <= col < 6 and 0 <= row < 8
    assert family(face) == fam


def test_raw_atlas_name():
    assert cell("happy_wide_smile") == cell("happy")


def test_pan_tilt_aim():
    from engine import camera_presets as cp
    base = {"pos": (0.0, 0.0, 5.0), "aim": (0.0, 10.0, 5.0)}
    l = cp.pan_tilt_aim(base, "pan_left", 1.0, 0.12)
    r = cp.pan_tilt_aim(base, "pan_right", 1.0, 0.12)
    assert l[0] < -1.5 and r[0] > 1.5 and abs(l[2] - 5.0) < 1e-6          # ~12 deg each way, level
    u = cp.pan_tilt_aim(base, "tilt_up", 1.0, 0.12)
    assert u[2] > 6.5 and abs(u[0]) < 1e-6
    assert cp.pan_tilt_aim(base, "push_in", 1.0) == base["aim"]
