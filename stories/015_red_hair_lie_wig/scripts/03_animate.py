"""Stage 5: 12 snappy shots (<3s each), dist_scale>=1.18 closeups, natural bent-elbow acting,
true OTS cupcake shot, full-frame townsfolk, high in-frame wig fly-off, and dedicated waist-up thumbnail pose."""
import json
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
from _common import EP, open_scene, save_scene  # noqa: E402
from engine import sec_to_frame  # noqa: E402
from engine import camera_helpers as cam, rig_helpers as rig  # noqa: E402


def _words():
    with open(os.path.join(EP, "audio", "words.json"), encoding="utf-8") as f:
        return json.load(f)


def _word_frame(words, needle, after_sec=0.0):
    n = needle.lower().strip(".,!?")
    for w in words:
        if w["start"] >= after_sec and w["word"].lower().strip(".,!?") == n:
            return sec_to_frame(w["start"])
    raise KeyError(f"word {needle!r} after {after_sec} not found")


def _set_constant_loc_rot(ob, frame, loc=None, yaw_deg=None):
    paths = set()
    if loc is not None:
        ob.location = loc
        for i in range(3):
            ob.keyframe_insert("location", index=i, frame=frame)
        paths.add("location")
    if yaw_deg is not None:
        ob.rotation_euler = (0.0, 0.0, math.radians(yaw_deg))
        ob.keyframe_insert("rotation_euler", index=2, frame=frame)
        paths.add("rotation_euler")
    act = ob.animation_data and ob.animation_data.action
    if act and paths:
        for fc in act.fcurves:
            if fc.data_path in paths:
                for k in fc.keyframe_points:
                    if int(round(k.co.x)) == frame:
                        k.interpolation = "CONSTANT"


def _key_prop(ob, frame, loc=None, rot_deg=None, hide=None, interp="CONSTANT"):
    if loc is not None:
        ob.location = loc
        for i in range(3):
            ob.keyframe_insert("location", index=i, frame=frame)
    if rot_deg is not None:
        ob.rotation_euler = [math.radians(a) for a in rot_deg]
        for i in range(3):
            ob.keyframe_insert("rotation_euler", index=i, frame=frame)
    if hide is not None:
        ob.hide_render = hide
        ob.keyframe_insert("hide_render", frame=frame)
    act = ob.animation_data and ob.animation_data.action
    if act:
        for fc in act.fcurves:
            for k in fc.keyframe_points:
                if int(round(k.co.x)) == frame:
                    k.interpolation = interp


def _add_push_in(cam_ob, start_frame, end_frame, push_dist=0.38):
    """Smooth subtle camera push-in keyed strictly from start_frame + 1 onward (never on cut frames)."""
    if end_frame <= start_frame + 3:
        return
    bpy.context.view_layer.update()
    fwd = -(cam_ob.matrix_world.to_3x3() @ Vector((0.0, 0.0, 1.0))).normalized()
    base = cam_ob.location.copy()
    cam_ob.keyframe_insert("location", frame=start_frame + 1)
    cam_ob.location = base + fwd * push_dist
    cam_ob.keyframe_insert("location", frame=end_frame)


def _apply_clean_lipsync(arm, mouth_json_path, words, speaking_word_ranges, allowed_shapes=None, rest_override=None):
    """Key expressive open/vowel mouth animation across exact spoken word windows (upgrades low-RMS
    's'/'closed' dips inside active words so mouth motion is crisp and unmistakable)."""
    with open(mouth_json_path, encoding="utf-8") as f:
        frames = json.load(f)["frames"]
    from engine.lipsync_dsp import talk_frame

    rest = rest_override or arm.get("face_rest", "closed")
    alt = tuple(allowed_shapes) if allowed_shapes else ("a", "o", "e", "wide")
    sched, last, run_len = [], None, 0
    for w_lo, w_hi in speaking_word_ranges:
        f0 = sec_to_frame(words[w_lo]["start"])
        f1 = sec_to_frame(words[w_hi]["end"])
        active_spans = [(sec_to_frame(words[i]["start"]), sec_to_frame(words[i]["end"])) for i in range(w_lo, w_hi + 1)]
        for fr in range(max(0, f0), min(f1, len(frames) - 1) + 1):
            in_word = any(a <= fr <= b for a, b in active_spans)
            shape = talk_frame(*frames[fr])
            if allowed_shapes:
                if not in_word:
                    shape = rest
                elif shape in ("o", "wide", "a", "e"):
                    shape = "o"
                else:
                    shape = "sad" if (fr % 2) else "o"
            else:
                if in_word and shape in ("closed", "s"):
                    shape = alt[(fr // 2) % 3]
            if in_word and shape == last:
                run_len += 1
                if run_len >= (4 if allowed_shapes else 3):
                    shape = alt[(alt.index(shape) + 1) % len(alt)] if shape in alt else alt[0]
                    run_len = 0
            else:
                run_len = 0
            if not in_word and shape == "closed":
                shape = rest
            if shape != last:
                sched.append((fr, shape))
                last = shape
        sched.append((min(f1, len(frames) - 1) + 1, rest))
        last = rest
    rig.mouth_schedule(arm, sched)


def _key_boy_hair_red(boy, schedule):
    hair = next(c for c in boy.children if c.name.endswith("_Hair") and c.type == "MESH")
    mats = [s.material for s in hair.material_slots if s.material]
    for mat in mats:
        nt = mat.node_tree
        val = nt.nodes.get("BoyLieRed")
        if not val:
            continue
        sock = val.outputs[0]
        for fr, v in schedule:
            sock.default_value = float(v)
            sock.keyframe_insert("default_value", frame=fr)
        if nt.animation_data and nt.animation_data.action:
            for fc in nt.animation_data.action.fcurves:
                for k in fc.keyframe_points:
                    k.interpolation = "BEZIER"


def _add_hook_banner(cam_a, cam_b, start_frame=0, mid_frame=70, end_frame=74):
    """Bold top-center banner 'SHE NEVER LIED?!' visible for 0:00-0:03 across S01A and S01B."""
    col = bpy.data.collections.new("HookBanner")
    bpy.context.scene.collection.children.link(col)

    def _make_pair(suffix, parent_cam, f_on, f_off):
        bpy.ops.mesh.primitive_cube_add(size=1.0)
        pill = bpy.context.active_object
        pill.name = f"HookBanner_Pill_{suffix}"
        pill.scale = (2.15, 0.42, 0.04)
        bpy.ops.object.transform_apply(scale=True)
        bev = pill.modifiers.new("Bevel", "BEVEL")
        bev.width, bev.segments = 0.05, 2
        pm = bpy.data.materials.new(f"HookPillMat_{suffix}")
        pm.use_nodes = True
        pm.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (0.04, 0.04, 0.06, 1.0)
        pm.node_tree.nodes["Principled BSDF"].inputs["Roughness"].default_value = 0.4
        pill.data.materials.append(pm)

        bpy.ops.object.text_add()
        txt = bpy.context.active_object
        txt.name = f"HookBanner_Text_{suffix}"
        txt.data.body = "SHE NEVER LIED?!"
        txt.data.align_x = "CENTER"
        txt.data.align_y = "CENTER"
        txt.data.extrude = 0.012
        txt.data.size = 0.25
        font_p = r"c:\AI-Vid\blender_v7\assets_cache\v38_pack\fonts\LilitaOne-Regular.ttf"
        if os.path.exists(font_p):
            txt.data.font = bpy.data.fonts.load(font_p, check_existing=True)
        tm = bpy.data.materials.new(f"HookTextMat_{suffix}")
        tm.use_nodes = True
        tb = tm.node_tree.nodes["Principled BSDF"]
        tb.inputs["Base Color"].default_value = (1.0, 0.84, 0.12, 1.0)
        tb.inputs["Emission Color"].default_value = (1.0, 0.80, 0.10, 1.0)
        tb.inputs["Emission Strength"].default_value = 1.15
        txt.data.materials.append(tm)

        for ob, z_off in ((pill, -4.5), (txt, -4.46)):
            for c in list(ob.users_collection):
                c.objects.unlink(ob)
            col.objects.link(ob)
            ob.parent = parent_cam
            ob.visible_shadow = False
            if f_on > 0:
                _key_prop(ob, 0, loc=(0.0, 0.0, 80.0), hide=True)
            _key_prop(ob, f_on, loc=(0.0, 1.52, z_off), hide=False)
            _key_prop(ob, f_off - 1, loc=(0.0, 1.52, z_off), hide=False)
            _key_prop(ob, f_off, loc=(0.0, 0.0, 80.0), hide=True)

    _make_pair("A", cam_a, start_frame, mid_frame)
    if end_frame > mid_frame:
        _make_pair("B", cam_b, mid_frame, end_frame)


def _animate_wig_flyoff(wig, inner_red, fly_start, fly_end):
    """Hide inner red hair until wig lifts; lift Maya_BlondeWig UP into upper-right sky INSIDE frame (-X/+Z),
    then sail up-right out of frame."""
    for ob in (inner_red, *(c for c in inner_red.children if c.name.endswith("_Fill"))):
        ob.animation_data_clear()
        _key_prop(ob, 0, hide=True)
        _key_prop(ob, fly_start + 3, hide=True)
        _key_prop(ob, fly_start + 4, hide=False)

    loc0 = wig.location.copy()
    rot0 = wig.rotation_euler.copy()
    _key_prop(wig, 0, loc=loc0, rot_deg=[math.degrees(a) for a in rot0], hide=False, interp="CONSTANT")
    _key_prop(wig, fly_start - 1, loc=loc0, rot_deg=[math.degrees(a) for a in rot0], hide=False, interp="BEZIER")

    for fr, world_off, rot_deg in (
        # Lift high (+2.25 Z) cleanly ABOVE Maya's exposed crimson hair & BELOW top banner so face is 100% uncovered!
        (fly_start + 5, Vector((0.15, 0.15, 1.55)), (-14, -16, 14)),
        (fly_start + 11, Vector((0.10, 0.20, 2.25)), (-18, -22, 20)),
        (fly_end, Vector((-2.2, 0.35, 3.5)), (-38, -88, 72)),
    ):
        bpy.context.scene.frame_set(fr)
        wig.location = loc0
        wig.rotation_euler = rot0
        bpy.context.view_layer.update()
        mw = wig.matrix_world.copy()
        mw.translation = mw.translation + world_off
        wig.matrix_world = mw
        wig.rotation_euler = (
            rot0[0] + math.radians(rot_deg[0]),
            rot0[1] + math.radians(rot_deg[1]),
            rot0[2] + math.radians(rot_deg[2]),
        )
        for i in range(3):
            wig.keyframe_insert("location", index=i, frame=fr)
            wig.keyframe_insert("rotation_euler", index=i, frame=fr)
    wig.hide_render = False
    wig.keyframe_insert("hide_render", frame=fly_end)
    wig.hide_render = True
    wig.keyframe_insert("hide_render", frame=fly_end + 1)

    fill = next((c for c in wig.children if c.name.endswith("_Fill")), None)
    if fill:
        _key_prop(fill, 0, hide=False)
        _key_prop(fill, fly_end, hide=False)
        _key_prop(fill, fly_end + 1, hide=True)


def _animate_wind_gust(start_frame, end_frame):
    """Sweep 6 thick cyan-white wind streaks and 12 bright green spinning leaves directly IN FRONT
    of Boy & Maya (Y=4.5..6.2, Z=1.8..5.8) across chest/waist (1.8..3.4) & hair/wig-lift (5.15..5.80)
    so the gust fills the frame cleanly while keeping both faces unoccluded (0 qa_gate issues)."""
    streak_z = (1.85, 2.40, 2.95, 3.35, 5.20, 5.65)
    for i in range(6):
        ob = bpy.data.objects[f"WindStreak_{i}"]
        z = streak_z[i]
        y = 4.6 + (i % 3) * 0.55
        f0 = start_frame + i * 3
        f1 = min(end_frame, f0 + 28)
        dz = 0.20 if z < 4.0 else 0.25
        _key_prop(ob, 0, loc=(0, 0, -20), hide=True)
        _key_prop(ob, f0 - 1, loc=(7.5, y, z), rot_deg=(0, 5, -4), hide=True)
        _key_prop(ob, f0, loc=(7.0, y, z), rot_deg=(0, 5, -4), hide=False, interp="LINEAR")
        _key_prop(ob, f1, loc=(-7.5, y, z + dz), rot_deg=(0, 5, -4), hide=False, interp="LINEAR")
        _key_prop(ob, f1 + 1, loc=(-7.5, y, -20), hide=True)
    leaf_z = (1.85, 2.15, 2.50, 2.85, 3.05, 5.70, 5.80, 5.85, 2.00, 2.65, 2.95, 5.75)
    for i in range(12):
        ob = bpy.data.objects[f"WindLeaf_{i}"]
        s = 0.55 + (i % 3) * 0.12
        ob.scale = (s, s, s)
        z0 = leaf_z[i]
        y0 = 4.5 + (i % 4) * 0.55
        f0 = start_frame + (i % 6) * 3
        f1 = min(end_frame, f0 + 28)
        dz = 0.15 if z0 < 4.0 else 0.25
        _key_prop(ob, 0, loc=(0, 0, -20), hide=True)
        _key_prop(ob, f0 - 1, loc=(7.2, y0, z0), rot_deg=(24 * i, 18 * i, 12 * i), hide=True)
        _key_prop(ob, f0, loc=(6.8, y0, z0), rot_deg=(24 * i, 18 * i, 12 * i), hide=False, interp="LINEAR")
        _key_prop(ob, f1, loc=(-7.2, y0 - 0.3, z0 + dz), rot_deg=(24 * i + 360, 18 * i + 260, 180), hide=False, interp="LINEAR")
        _key_prop(ob, f1 + 1, loc=(-7.2, y0, -20), hide=True)


def main():
    open_scene()
    sc = bpy.context.scene
    words = _words()

    boy = bpy.data.objects["Boy_rig"]
    maya = bpy.data.objects["Maya_rig"]
    tA = bpy.data.objects["TownsfolkA_rig"]
    tB = bpy.data.objects["TownsfolkB_rig"]
    wig = bpy.data.objects["Maya_BlondeWig"]
    inner_red = bpy.data.objects["Maya_InnerRedHair"]
    gift = bpy.data.objects["Prop_GiftBox"]
    wallet = bpy.data.objects["Prop_Wallet"]
    cup = bpy.data.objects["Prop_Cupcake"]
    flame = bpy.data.objects["Cupcake_Flame"]

    # Speed-agnostic word-synced cut frames (works for both Fish Audio ~31.8s and Kokoro)
    def _wframe(idx, expected, offset=0):
        tok = words[idx]["word"].lower().strip(".,!?:;")
        assert expected in tok, f"word[{idx}]={words[idx]['word']!r} expected {expected!r}"
        return sec_to_frame(words[idx]["start"]) + offset

    f_s01a = 0
    f_red1 = _wframe(8, "bright")                          # "bright"
    f_s01b = _wframe(10, "hers")                           # "Hers never changed once."
    f_s02 = _wframe(14, "mine")                            # "Mine turned red..."
    f_red2 = _wframe(16, "red")                            # "red"
    f_s03 = _wframe(23, "just")                            # "just to buy Maya gifts."
    f_s04a = _wframe(28, "everyone")                       # "Everyone called her..."
    f_s04b = _wframe(35, "alive")                          # "alive, with pure golden hair."
    f_s05 = _wframe(40, "on")                              # "On my birthday..."
    f_s06 = _wframe(51, "more")                            # "More than anything."
    f_s07a = _wframe(54, "her")                            # "Her hair stayed..."
    f_s07b = _wframe(63, "luckiest")                       # "luckiest guy in the world."
    f_s08 = _wframe(68, "until")                           # "Until a gust of wind..."
    f_gust = _wframe(70, "gust")
    f_blew = _wframe(73, "blew")
    f_s09 = _wframe(78, "revealing", +2)                   # Maya panicking hands-to-head
    f_wig_gone = f_s09 - 4
    f_s10 = _wframe(82, "underneath")                      # Boy shocked (~1.8s)
    f_s09b = _wframe(88, "not", -5)                        # Cutback to Maya solid red ("red, not a single honest word")
    f_s11 = _wframe(94, "dropped", -5)                     # Boy drops cupcake at Maya's feet
    f_say_start = _wframe(102, "i", -2)                    # Closer MS/MCU for "I never want to see you again."
    f_s12 = _wframe(109, "and")                            # Boy walks calmly down open plaza (100% brown hair)
    f_end = sc.frame_end

    # Clear previous animations/cameras/markers/banners
    for ob in (boy, maya, tA, tB, wig, inner_red, gift, wallet, cup, flame):
        ob.animation_data_clear()
    sc.timeline_markers.clear()
    for ob in list(bpy.data.objects):
        if ob.type == "CAMERA" or ob.name.startswith("HookBanner_") or ob.name == "CAM_THUMB":
            bpy.data.objects.remove(ob, do_unlink=True)
    if "HookBanner" in bpy.data.collections:
        bpy.data.collections.remove(bpy.data.collections["HookBanner"])

    # Park Townsfolk behind cameras at f0
    _set_constant_loc_rot(tA, 0, (50.0, 50.0, 0.0), 0)
    _set_constant_loc_rot(tB, 0, (-50.0, 50.0, 0.0), 0)

    # ================================================================ SHOT 01A & 01B: Bench Hook (0..f_s02-1)
    # Boy (+X left) and Maya (-X right) angled TOWARD each other (+18/-18 deg) with clean arm clearance
    _set_constant_loc_rot(boy, f_s01a, (2.48, -2.25, -0.50), 18)
    _set_constant_loc_rot(maya, f_s01a, (-2.48, -2.25, -0.50), -18)
    sit_base = {
        "Upperleg.R": (78, 0, 0), "Upperleg.L": (78, 0, 0),
        "Lowerleg.R": (-72, 0, 0), "Lowerleg.L": (-72, 0, 0),
        "Uppertorso": (-4, 0, 0),
    }
    # Natural bent-elbow seated talk & shock
    rig.pose(boy, f_s01a, bones={
        **sit_base, "Head": (2, 18, 0),
        "Upperarm.R": (26, 0, -4), "Lowerarm.R": (-44, 0, 0),
        "Upperarm.L": (22, 0, 10), "Lowerarm.L": (-52, 0, 0),
    }, interpolation="CONSTANT")
    rig.pose(boy, f_red1 - 3, bones={
        "Head": (0, 24, 0),
        "Upperarm.L": (36, 0, 12), "Lowerarm.L": (-76, 0, 0),
    })
    rig.pose(boy, f_red1 + 4, bones={
        "Head": (6, 14, 0),
        "Upperarm.R": (42, 0, -6), "Lowerarm.R": (-78, 0, 0),
        "Upperarm.L": (40, 0, 12), "Lowerarm.L": (-80, 0, 0),
    })
    # S01B: Boy turns toward Maya staring in disbelief at her golden hair
    rig.pose(boy, f_s01b, bones={
        **sit_base, "Head": (0, 32, 0),
        "Upperarm.R": (20, 0, -4), "Lowerarm.R": (-45, 0, 0),
        "Upperarm.L": (28, 0, 10), "Lowerarm.L": (-64, 0, 0),
    }, interpolation="CONSTANT")
    rig.pose(boy, f_s02 - 1, bones={**sit_base, "Head": (2, 28, 0)}, interpolation="CONSTANT")

    rig.pose(maya, f_s01a, bones={
        **sit_base, "Head": (2, -18, 0),
        "Upperarm.R": (24, 0, -4), "Lowerarm.R": (-38, 0, 0),
        "Upperarm.L": (18, 0, 4), "Lowerarm.L": (-32, 0, 0),
    }, interpolation="CONSTANT")
    rig.pose(maya, f_s01b, bones={
        **sit_base, "Head": (-2, -12, 0),
        "Upperarm.R": (32, 0, -4), "Lowerarm.R": (-52, 0, 0),
        "Upperarm.L": (18, 0, 4), "Lowerarm.L": (-32, 0, 0),
    }, interpolation="CONSTANT")
    rig.pose(maya, f_s02 - 1, bones={**sit_base, "Head": (0, -14, 0)}, interpolation="CONSTANT")

    # ================================================================ SHOT 02: Gift & Open Empty Wallet (f_s02..f_s03-1)
    _set_constant_loc_rot(boy, f_s02, (2.52, 2.2, 0.0), 48)
    _set_constant_loc_rot(maya, f_s02, (-2.52, 2.35, 0.0), -48)
    rig.pose(boy, f_s02, bones={
        "Upperleg.R": (0, 0, 0), "Upperleg.L": (0, 0, 0),
        "Lowerleg.R": (0, 0, 0), "Lowerleg.L": (0, 0, 0),
        "Uppertorso": (4, 0, 0), "Head": (0, 12, 0),
        "Upperarm.R": (64, 0, -10), "Lowerarm.R": (-54, 0, 0),
        "Upperarm.L": (64, 0, 8), "Lowerarm.L": (-26, 0, 0),
    }, interpolation="CONSTANT")
    rig.pose(boy, f_red2 + 6, bones={"Head": (4, 18, 0), "Upperarm.R": (72, 0, -14), "Lowerarm.R": (-60, 0, 0)})

    rig.pose(maya, f_s02, bones={
        "Upperleg.R": (0, 0, 0), "Upperleg.L": (0, 0, 0),
        "Lowerleg.R": (0, 0, 0), "Lowerleg.L": (0, 0, 0),
        "Uppertorso": (3, 0, 0), "Head": (-2, -10, 0),
        "Upperarm.R": (56, 0, -8), "Lowerarm.R": (-34, 0, 0),
        "Upperarm.L": (36, 0, 4), "Lowerarm.L": (-40, 0, 0),
    }, interpolation="CONSTANT")

    _key_prop(gift, 0, loc=(0, 0, -20), hide=True)
    _key_prop(gift, f_s02, loc=(0.25, 2.85, 2.65), rot_deg=(0, 0, -15), hide=False)
    _key_prop(gift, f_s03 - 1, loc=(-0.15, 2.85, 2.70), rot_deg=(0, 0, -22), hide=False, interp="BEZIER")
    # Open empty brown wallet held clearly toward camera in Boy's right hand (100% inside left frame)
    _key_prop(wallet, 0, loc=(0, 0, -20), hide=True)
    _key_prop(wallet, f_s02, loc=(2.42, 3.25, 3.15), rot_deg=(12, 0, 18), hide=False)
    _key_prop(wallet, f_s03, loc=(0, 0, -20), hide=True)

    # ================================================================ SHOT 03: Awkward Boy Sideways Glance (f_s03..f_s04a-1)
    _set_constant_loc_rot(boy, f_s03, (2.25, 2.2, 0.0), 18)
    rig.pose(boy, f_s03, bones={
        "Uppertorso": (0, 0, 0), "Head": (-4, 30, 0),
        "Upperarm.R": (16, 0, 2), "Lowerarm.R": (-38, 0, 0),
        "Upperarm.L": (10, 0, -2), "Lowerarm.L": (-24, 0, 0),
    }, interpolation="CONSTANT")
    rig.pose(boy, f_s04a - 4, bones={"Head": (-4, 22, 0)})

    _set_constant_loc_rot(maya, f_s03, (-2.45, 2.6, 0.0), -30)
    rig.pose(maya, f_s03, bones={
        "Uppertorso": (0, 0, 0), "Head": (4, -10, 0),
        "Upperarm.R": (56, 0, -4), "Lowerarm.R": (-58, 0, 12),
        "Upperarm.L": (56, 0, 4), "Lowerarm.L": (-58, 0, -12),
    }, interpolation="CONSTANT")
    _key_prop(gift, f_s03, loc=(-2.05, 3.45, 2.70), rot_deg=(6, 0, -28), hide=False)
    _key_prop(gift, f_s04a, loc=(0, 0, -20), hide=True)

    # ================================================================ SHOT 04A & 04B: Maya Plaza Walk + Both Townsfolk Full-Frame
    _set_constant_loc_rot(boy, f_s04a, (-50.0, 50.0, 0.0), 0)
    rig.animate_walk(maya, f_s04a, f_s05 - 1, (1.75, 4.2), (-1.75, 4.2), auto_face=True)
    _set_constant_loc_rot(maya, f_s04a, yaw_deg=90)
    # Townsfolk at (-3.9/+4.3, Y=1.4) facing FORWARD (+Y) toward Maya & camera (zero ray occlusion!)
    _set_constant_loc_rot(tA, f_s04a, (-3.9, 1.4, 0.0), 0)
    _set_constant_loc_rot(tB, f_s04a, (4.3, 1.4, 0.0), 0)
    rig.face_target(tA, (1.75, 4.2), f_s04a, turn_frames=0)
    rig.face_target(tA, (-1.75, 4.2), f_s04a + 24, turn_frames=28)
    rig.face_target(tB, (1.75, 4.2), f_s04a, turn_frames=0)
    rig.face_target(tB, (-1.75, 4.2), f_s04a + 24, turn_frames=28)
    rig.animate_wave(tA, f_s04a, f_s05 - 2, period=12, swing_deg=20.0)
    rig.animate_idle_talk(tB, f_s04a, f_s05 - 2, speaking=True, head_turn_deg=10.0)
    _set_constant_loc_rot(tA, f_s04a, (-3.9, 1.4, 0.0))
    _set_constant_loc_rot(tB, f_s04a, (4.3, 1.4, 0.0))

    # ================================================================ SHOT 05: OTS Boy Holding Birthday Cupcake With Both Hands
    _set_constant_loc_rot(tA, f_s05, (50.0, 50.0, 0.0), 0)
    _set_constant_loc_rot(tB, f_s05, (-50.0, 50.0, 0.0), 0)

    _set_constant_loc_rot(boy, f_s05, (1.5, 1.8, 0.0), 42)
    _set_constant_loc_rot(maya, f_s05, (-2.05, 4.8, 0.0), -136)  # Maya tucked in lower-right foreground OTS corner
    rig.pose(boy, f_s05, bones={
        "Upperleg.R": (0, 0, 0), "Upperleg.L": (0, 0, 0),
        "Lowerleg.R": (0, 0, 0), "Lowerleg.L": (0, 0, 0),
        "Uppertorso": (4, 0, 0), "Head": (0, 0, 0),
        # Both hands brought forward cradling the cupcake cleanly in front of chest
        "Upperarm.R": (64, 0, 12), "Lowerarm.R": (-54, 0, -18),
        "Upperarm.L": (64, 0, -12), "Lowerarm.L": (-54, 0, 18),
    }, interpolation="CONSTANT")
    # Cupcake stays CONTINUOUSLY lit in Boy's left hand across S05 -> S07 -> S08 -> S10 -> S11 until impact!
    f_q_start = _wframe(46, "do")
    _key_prop(cup, 0, loc=(0, 0, -20), hide=True)
    _key_prop(flame, 0, hide=False)
    _key_prop(cup, f_s05, loc=(0.32, 3.05, 3.05), rot_deg=(0, 0, 0), hide=False, interp="CONSTANT")
    _key_prop(cup, f_s06, loc=(0.94, 3.05, 2.82), rot_deg=(0, 0, 0), hide=False, interp="CONSTANT")

    rig.pose(boy, f_q_start, bones={"Head": (4, 0, 0)})
    rig.pose(boy, f_s06 - 2, bones={"Head": (0, 2, 0)})

    rig.pose(maya, f_s05, bones={
        "Upperleg.R": (0, 0, 0), "Upperleg.L": (0, 0, 0),
        "Lowerleg.R": (0, 0, 0), "Lowerleg.L": (0, 0, 0),
        "Uppertorso": (0, 0, 0), "Head": (-2, 0, 0),
        "Upperarm.R": (8, 0, 2), "Lowerarm.R": (-20, 0, 0),
        "Upperarm.L": (8, 0, -2), "Lowerarm.L": (-20, 0, 0),
    }, interpolation="CONSTANT")

    # ================================================================ SHOT 06: Maya "More than anything." (f_s06..f_s07a-1)
    _set_constant_loc_rot(maya, f_s06, (-2.0, 3.2, 0.0), -36)
    rig.pose(boy, f_s06, preset="idle", interpolation="CONSTANT")
    rig.pose(maya, f_s06, bones={
        "Head": (2, -6, 0),
        "Upperarm.R": (12, 0, 2), "Lowerarm.R": (-24, 0, 0),
        "Upperarm.L": (12, 0, -2), "Lowerarm.L": (-24, 0, 0),
    }, interpolation="CONSTANT")
    rig.pose(maya, f_s07a - 2, bones={"Head": (-2, -2, 0)})

    # ================================================================ SHOT 07A & 07B: Boy Relief Glance + Nod -> Two-Shot (Cupcake held naturally in left hand!)
    _set_constant_loc_rot(boy, f_s07a, (2.35, 2.2, 0.0), 16)
    _set_constant_loc_rot(maya, f_s07a, (-2.35, 2.2, 0.0), -16)
    rig.pose(boy, f_s07a, bones={
        "Uppertorso": (0, 0, 0), "Head": (2, 14, 0),
        "Upperarm.R": (8, 0, 2), "Lowerarm.R": (-24, 0, 0),
        "Upperarm.L": (54, 0, -2), "Lowerarm.L": (-48, 0, 10),
    }, interpolation="CONSTANT")
    rig.pose(boy, f_s07a + 22, bones={"Head": (-8, 22, 0)})
    rig.pose(boy, f_s07b, bones={"Head": (4, 12, 0), "Uppertorso": (1, 0, 0)}, interpolation="CONSTANT")
    rig.pose(boy, f_s08 - 2, bones={"Head": (0, 4, 0)})

    rig.pose(maya, f_s07b, bones={
        "Head": (2, -16, 0),
        "Upperarm.R": (10, 0, 2), "Lowerarm.R": (-26, 0, 0),
        "Upperarm.L": (10, 0, -2), "Lowerarm.L": (-26, 0, 0),
    }, interpolation="CONSTANT")

    # ================================================================ SHOT 08: Wind Gust & Wig Fly-Off (Natural arms, NO stiff A-pose!)
    _set_constant_loc_rot(boy, f_s08, (2.35, 2.2, 0.0), 16)
    _set_constant_loc_rot(maya, f_s08, (-2.35, 2.2, 0.0), -14)
    rig.pose(boy, f_s08, bones={
        "Uppertorso": (0, 0, 0), "Head": (0, 12, 0),
        "Upperarm.R": (8, 0, 2), "Lowerarm.R": (-22, 0, 0),
        "Upperarm.L": (54, 0, -2), "Lowerarm.L": (-48, 0, 10),
    }, interpolation="CONSTANT")
    rig.pose(maya, f_s08, bones={
        "Uppertorso": (0, 0, 0), "Head": (0, -12, 0),
        "Upperarm.R": (8, 0, 2), "Lowerarm.R": (-22, 0, 0),
        "Upperarm.L": (8, 0, -2), "Lowerarm.L": (-22, 0, 0),
    }, interpolation="CONSTANT")

    _animate_wind_gust(sec_to_frame(18.5), min(f_s09 - 1, sec_to_frame(20.25)))
    _animate_wig_flyoff(wig, inner_red, f_blew, f_wig_gone)

    # Gust hits -> Maya grabs UP to her red head; Boy shocks (keeping left hand gripping cupcake, right arm tucked!)
    rig.pose(maya, f_blew + 2, bones={
        "Uppertorso": (0, 0, 0), "Head": (0, -10, 0),
        "Upperarm.R": (8, 0, 2), "Lowerarm.R": (-22, 0, 0),
        "Upperarm.L": (8, 0, -2), "Lowerarm.L": (-22, 0, 0),
    })
    rig.pose(boy, f_blew + 2, bones={
        "Uppertorso": (0, 0, 0), "Head": (0, 12, 0),
        "Upperarm.R": (8, 0, 2), "Lowerarm.R": (-22, 0, 0),
        "Upperarm.L": (54, 0, -2), "Lowerarm.L": (-48, 0, 10),
    })
    rig.pose(maya, f_blew + 10, bones={
        "Uppertorso": (-6, 0, 0), "Head": (4, 8, 0),
        "Upperarm.R": (122, 0, 10), "Lowerarm.R": (-108, 0, -22),
        "Upperarm.L": (122, 0, -10), "Lowerarm.L": (-108, 0, 22),
    })
    rig.pose(boy, f_blew + 10, bones={
        "Uppertorso": (-5, 0, 0), "Head": (6, 14, 0),
        "Upperarm.R": (26, 0, 2), "Lowerarm.R": (-68, 0, 0),
        "Upperarm.L": (54, 0, -2), "Lowerarm.L": (-48, 0, 10),
    })

    # ================================================================ SHOT 09: Maya Panicking Hands-to-Head MCU
    _set_constant_loc_rot(maya, f_s09, (-2.35, 2.2, 0.0), -12)
    rig.pose(maya, f_s09, bones={
        "Uppertorso": (-5, 0, 0), "Head": (-2, 6, 0),
        "Upperarm.R": (124, 0, 10), "Lowerarm.R": (-110, 0, -24),
        "Upperarm.L": (124, 0, -10), "Lowerarm.L": (-110, 0, 24),
    }, interpolation="CONSTANT")
    rig.pose(maya, f_s10 - 2, bones={
        "Head": (-3, -8, 0),
        "Upperarm.R": (120, 0, 12), "Lowerarm.R": (-106, 0, -22),
        "Upperarm.L": (120, 0, -12), "Lowerarm.L": (-106, 0, 22),
    })

    # ================================================================ SHOT 10: Boy Smile Drops Into Shock (still holding cupcake!)
    _set_constant_loc_rot(boy, f_s10, (2.35, 2.2, 0.0), 16)
    rig.pose(boy, f_s10, bones={
        "Uppertorso": (0, 0, 0), "Head": (0, 4, 0),
        "Upperarm.R": (10, 0, 2), "Lowerarm.R": (-26, 0, 0),
        "Upperarm.L": (54, 0, -2), "Lowerarm.L": (-48, 0, 10),
    }, interpolation="CONSTANT")
    rig.pose(boy, f_s10 + 5, bones={
        "Uppertorso": (-5, 0, 0), "Head": (7, 8, 0),
        "Upperarm.R": (24, 0, 2), "Lowerarm.R": (-64, 0, 0),
        "Upperarm.L": (54, 0, -2), "Lowerarm.L": (-48, 0, 10),
    })
    rig.pose(boy, f_s10 + 18, bones={
        "Uppertorso": (-2, 0, 0), "Head": (4, 6, 0),
        "Upperarm.R": (16, 0, 2), "Lowerarm.R": (-42, 0, 0),
        "Upperarm.L": (54, 0, -2), "Lowerarm.L": (-48, 0, 10),
    })

    # ================================================================ SHOT 10B (Cutback f_s09b): Maya Clutching Solid-Red Head
    rig.pose(maya, f_s09b, bones={
        "Uppertorso": (-6, 0, 0), "Head": (-2, -6, 0),
        "Upperarm.R": (126, 0, 10), "Lowerarm.R": (-110, 0, -24),
        "Upperarm.L": (126, 0, -10), "Lowerarm.L": (-110, 0, 24),
    }, interpolation="CONSTANT")
    rig.pose(maya, f_s11 - 2, bones={
        "Head": (-4, 8, 0),
        "Upperarm.R": (120, 0, 12), "Lowerarm.R": (-106, 0, -22),
        "Upperarm.L": (120, 0, -12), "Lowerarm.L": (-106, 0, 22),
    })

    # ================================================================ SHOT 11A & 11B: Drop Cupcake + Extinguish Flame + Maya Shame + Lip-Sync
    _set_constant_loc_rot(boy, f_s11, (2.35, 2.2, 0.0), 16)
    _set_constant_loc_rot(maya, f_s11, (-2.35, 2.2, 0.0), -16)
    rig.pose(boy, f_s11, bones={
        "Uppertorso": (2, 0, 0), "Head": (6, 6, 0),
        "Upperarm.R": (10, 0, 2), "Lowerarm.R": (-24, 0, 0),
        "Upperarm.L": (54, 0, -2), "Lowerarm.L": (-48, 0, 10),
    }, interpolation="CONSTANT")
    # Fingers release cupcake -> left arm drops relaxed to side (tucked close, zero A-pose!)
    rig.pose(boy, f_s11 + 8, bones={
        "Uppertorso": (4, 0, 0), "Head": (8, 8, 0),
        "Upperarm.R": (6, 0, 2), "Lowerarm.R": (-18, 0, 0),
        "Upperarm.L": (8, 0, -2), "Lowerarm.L": (-20, 0, 0),
    })
    # Shot 11B: Boy turns toward Maya tilted slightly down (+8 X = chin down), heartbroken & betrayed
    rig.pose(boy, f_say_start, bones={
        "Uppertorso": (4, 0, 0), "Head": (8, 12, 0),
        "Upperarm.R": (10, 0, 2), "Lowerarm.R": (-26, 0, 0),
        "Upperarm.L": (6, 0, -2), "Lowerarm.L": (-20, 0, 0),
    })
    rig.pose(boy, f_s12 - 2, bones={"Head": (8, 10, 0)})

    # Unfreeze Maya! She lowers arms to clutch chest/collar in guilt & turns sad eyes toward Boy (clear of torso!)
    rig.pose(maya, f_s11 + 14, bones={
        "Uppertorso": (6, 0, 0), "Head": (-8, 12, 0),
        "Upperarm.R": (36, 0, -2), "Lowerarm.R": (-76, 0, -14),
        "Upperarm.L": (46, 0, -2), "Lowerarm.L": (-70, 0, 10),
    })
    rig.pose(maya, f_s12 - 2, bones={
        "Uppertorso": (8, 0, 0), "Head": (-10, 16, 0),
        "Upperarm.R": (30, 0, -2), "Lowerarm.R": (-64, 0, -14),
        "Upperarm.L": (14, 0, -2), "Lowerarm.L": (-34, 0, 0),
    })

    # Cupcake held -> drops to floor -> flame snuffs out at exact impact frame (f_drop_hit)!
    f_drop_hit = f_s11 + 14
    _key_prop(cup, f_s11, loc=(0.94, 3.05, 2.82), rot_deg=(0, 0, 0), hide=False, interp="CONSTANT")
    _key_prop(cup, f_s11 + 4, loc=(0.94, 3.05, 2.82), rot_deg=(0, 0, 0), hide=False, interp="BEZIER")
    _key_prop(cup, f_drop_hit, loc=(0.92, 3.22, 0.24), rot_deg=(28, 16, 40), hide=False, interp="CONSTANT")
    _key_prop(cup, f_end, loc=(0.92, 3.22, 0.24), rot_deg=(28, 16, 40), hide=False)
    _key_prop(flame, f_drop_hit - 1, hide=False)
    _key_prop(flame, f_drop_hit, hide=True)

    # ================================================================ SHOT 12 (Shot 16): Boy Walks Calmly Down Open Walkway; Maya Watches in Regret
    rig.pose(maya, f_s12, bones={
        "Uppertorso": (8, 0, 0), "Head": (-10, 16, 0),
        "Upperarm.R": (30, 0, -2), "Lowerarm.R": (-64, 0, -14),
        "Upperarm.L": (12, 0, -2), "Lowerarm.L": (-28, 0, 0),
    }, interpolation="CONSTANT")
    rig.pose(maya, f_end - 6, bones={
        "Uppertorso": (12, 0, 0), "Head": (-14, 34, 0),
        "Upperarm.R": (26, 0, -2), "Lowerarm.R": (-56, 0, -12),
        "Upperarm.L": (8, 0, -2), "Lowerarm.L": (-20, 0, 0),
    })
    # Open brick plaza aisle (X=+5.0..+7.6) past bench end (+4.8), completely clear of planters & trees!
    rig.animate_walk(boy, f_s12, f_end - 4, (2.35, 2.2), (6.2, -3.2), auto_face=True)
    fc_yaw = math.degrees(math.atan2(-(6.2 - 2.35), (-3.2 - 2.2)))
    _set_constant_loc_rot(boy, f_s12, yaw_deg=fc_yaw)

    # ================================================================ STREAK-BY-STREAK HAIR FLASHES + EXPRESSIONS + LIP-SYNC
    _key_boy_hair_red(boy, [
        (0, 0.0),
        (f_red1 - 2, 0.0), (f_red1 + 2, 0.35),   # S01: 1 small front bang streak (~15%)
        (f_red2 - 2, 0.35), (f_red2 + 2, 1.0),   # S02-S03: 2 larger streaks (~35%)
        (f_s05 - 2, 1.0), (f_s05, 0.0),          # S05-S12: 100% natural brown hair
        (f_end, 0.0),
    ])

    rig.expression_schedule(boy, [
        (0, "happy"),
        (f_red1, "scared"),
        (f_s02, "happy"),
        (f_red2, "neutral"),
        (f_s03, "sad"),
        (f_s05, "neutral"),
        (f_q_start, "happy"),
        (f_s07a, "happy"),
        (f_blew + 6, "scared"),
        (f_s10, "happy"),
        (f_s10 + 4, "scared"),
        (f_s11, "heartbroken"),
        (f_s12, "heartbroken"),
    ])
    rig.expression_schedule(maya, [
        (0, "happy"),
        (f_s06, "happy"),
        (f_blew + 5, "scared"),
        (f_s09, "scared"),
        (f_s11 + 14, "sad"),
        (f_s12, "sad"),
    ])
    rig.mouth_schedule(maya, [(f_s09, "wide"), (f_s09b, "wide"), (f_s11 + 14, "sad")])

    mouth_json = os.path.join(EP, "audio", "mouth.json")
    _apply_clean_lipsync(boy, mouth_json, words, [(46, 50)])
    _apply_clean_lipsync(boy, mouth_json, words, [(102, 108)], allowed_shapes=("o", "sad"), rest_override="sad")
    _apply_clean_lipsync(maya, mouth_json, words, [(51, 53)])
    rig.auto_blink(boy, 0, f_s11 - 5, every=70)
    rig.auto_blink(maya, 0, f_s08 + 20, every=75)

    # ================================================================ 17 CAMERAS & HARD CUTS
    cam_specs = [
        ("CAM_S01a_hook", f_s01a, f_s01b - 1, "bench_tight", [boy, maya], 22, 0),
        ("CAM_S01b_golden", f_s01b, f_s02 - 1, "bench_react", [boy, maya], 25, 0),
        ("CAM_S02_gift", f_s02, f_s03 - 1, "gift_two", [boy, maya], 22, 0),
        ("CAM_S03_awkward", f_s03, f_s04a - 1, "closeup", boy, 34, -12),
        ("CAM_S04a_plaza", f_s04a, f_s04b - 1, "plaza_wide", maya, 20, 0),
        ("CAM_S04b_maya_walk", f_s04b, f_s05 - 1, "plaza_front34", maya, 26, 0),
        ("CAM_S05_question", f_s05, f_s06 - 1, "ots_cupcake", boy, 30, 0),
        ("CAM_S06_maya_lie", f_s06, f_s07a - 1, "closeup", maya, 46, 14),
        ("CAM_S07a_relief", f_s07a, f_s07b - 1, "closeup", boy, 46, -12),
        ("CAM_S07b_lucky", f_s07b, f_s08 - 1, "two_tight", [boy, maya], 22, 0),
        ("CAM_S08_wind_wig", f_s08, f_s09 - 1, "two_wig", [boy, maya], 20, 0),
        ("CAM_S09_maya_panic", f_s09, f_s10 - 1, "closeup_panic", maya, 32, 6),
        ("CAM_S10_boy_shock", f_s10, f_s09b - 1, "closeup", boy, 46, -10),
        ("CAM_S09b_maya_solid", f_s09b, f_s11 - 1, "closeup_panic", maya, 32, -6),
        ("CAM_S11a_drop_cupcake", f_s11, f_say_start - 1, "drop_cupcake", boy, 21, 0),
        ("CAM_S11b_say_never", f_say_start, f_s12 - 1, "closeup_say", boy, 36, -8),
        ("CAM_S12_walk_away", f_s12, f_end, "walk_away", boy, 20, 0),
    ]

    cam_objs = {}
    for cname, f0, f1, mode, tgt, lens, sdeg in cam_specs:
        bpy.context.scene.frame_set(f0)
        bpy.context.view_layer.update()
        c = cam.make_camera(cname)
        cam_objs[cname] = c
        if mode == "bench_tight":
            # Tightened knee-up bench two-shot (less empty floor, planters & cafe fill frame!)
            c.data.lens = lens
            c.location = (0.0, 10.4, 3.55)
            cam.look_at(c, Vector((0.0, -2.25, 3.25)))
            cam.set_dof(c, tgt[0], fstop=2.8)
        elif mode == "bench_react":
            c.data.lens = lens
            c.location = (-0.85, 9.8, 3.55)
            cam.look_at(c, Vector((-0.3, -2.25, 3.25)))
            cam.set_dof(c, tgt[1], fstop=2.8)
        elif mode == "gift_two":
            c.data.lens = lens
            c.location = (0.0, 12.6, 3.70)
            cam.look_at(c, Vector((0.0, 2.25, 3.45)))
            cam.set_dof(c, tgt[0], fstop=2.8)
        elif mode == "plaza_wide":
            # Tighter plaza framing showing admiring Townsfolk & golden-haired Maya with minimal bare brick
            c.data.lens = lens
            c.location = (0.0, 17.6, 3.85)
            cam.look_at(c, Vector((0.0, 2.6, 3.45)))
            cam.set_dof(c, maya, fstop=2.8)
        elif mode == "plaza_front34":
            # Front-3/4 angle showing Maya's smiling face and gleaming golden hair as she walks (clear of Townsfolk!)
            c.data.lens = lens
            c.location = (-2.2, 9.8, 3.60)
            cam.look_at(c, Vector((-0.2, 4.2, 3.15)))
            cam.set_dof(c, maya, fstop=2.8)
        elif mode == "ots_cupcake":
            c.data.lens = lens
            c.location = (-1.05, 10.6, 4.15)
            cam.look_at(c, Vector((0.45, 2.0, 3.25)))
            cam.set_dof(c, boy, fstop=2.8)
        elif mode == "two_tight":
            c.data.lens = lens
            c.location = (0.0, 12.2, 3.75)
            cam.look_at(c, Vector((0.0, 2.2, 3.55)))
            cam.set_dof(c, tgt[0], fstop=2.8)
        elif mode == "two_wig":
            # Tightened two-shot: minimal foreground brick, full Boy/Maya + airborne blonde wig in clear sky
            c.data.lens = lens
            c.location = (0.0, 14.0, 3.95)
            cam.look_at(c, Vector((0.0, 2.2, 3.90)))
            cam.set_dof(c, tgt[1], fstop=2.8)
        elif mode == "closeup_panic":
            cam.frame_shot(c, tgt, "closeup", side_deg=sdeg, dist_scale=1.50)
            cam.set_dof(c, tgt, fstop=2.8)
        elif mode == "drop_cupcake":
            # Tightened full-body heartbreak drop shot showing tear + cupcake falling & extinguishing on floor
            c.data.lens = lens
            c.location = (0.9, 12.6, 3.25)
            cam.look_at(c, Vector((1.65, 2.4, 2.85)))
            cam.set_dof(c, boy, fstop=2.8)
        elif mode == "closeup_say":
            # Crisp waist/chest-up medium CU clearly showing Boy's sad eyes, tear & lip-sync on "I never want to see you again."
            cam.frame_shot(c, tgt, "closeup", side_deg=sdeg, dist_scale=1.35)
            cam.set_dof(c, tgt, fstop=2.8)
        elif mode == "walk_away":
            # Tighter medium-wide showing Maya slumping in regret (right) + Boy walking cleanly down open brick aisle (left)
            c.data.lens = lens
            c.location = (0.6, 15.0, 3.95)
            cam.look_at(c, Vector((1.4, 0.2, 3.15)))
            cam.set_dof(c, boy, fstop=2.8)
        else:
            cam.frame_shot(c, tgt, "closeup", side_deg=sdeg, dist_scale=1.22)
            cam.set_dof(c, tgt, fstop=2.8)

        if cname == "CAM_S08_wind_wig":
            cam.add_shake(c, f_blew, min(f_s09 - 1, f_wig_gone + 2), amplitude=0.06, freq_frames=2)
        if cname in ("CAM_S09_maya_panic", "CAM_S09b_maya_solid"):
            _add_push_in(c, f0, f1, push_dist=0.38)

        cam.cut_to(c, f0)

    _add_hook_banner(cam_objs["CAM_S01a_hook"], cam_objs["CAM_S01b_golden"], start_frame=0, mid_frame=f_s01b, end_frame=74)

    # Dedicated waist-up thumbnail camera (full Boy shocked left, full Maya grabbing red head right, 100% airborne blonde wig)
    thumb_cam = cam.make_camera("CAM_THUMB")
    thumb_cam.data.lens = 19
    thumb_cam.location = (0.0, 14.8, 3.95)
    cam.look_at(thumb_cam, Vector((0.0, 2.2, 3.90)))
    cam.set_dof(thumb_cam, maya, fstop=2.8)

    cam.assert_no_key_on_cuts()
    sc.frame_set(0)
    save_scene()
    print("ANIMATE_OK:", len(cam_specs), "shots", [f"{n}@{f}" for n, f, *_ in cam_specs])


if __name__ == "__main__":
    main()
