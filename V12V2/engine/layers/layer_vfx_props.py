"""L4 VFX + props: falling rain layers, puddles, volumetric cones, hand props parented to grip sockets.

Hand props: root origin == grip, parented to <actor>_Grip<R|L> (no constraint, no drift). bake() keys the prop's
local rotation every frame as the inverse of torso @ arm so the prop stays world-upright (plus optional tilt).
Visibility uses scale 0 (glTF-native), swaps happen on word frames.
"""
from __future__ import annotations

import math

import bpy  # type: ignore
from mathutils import Euler, Matrix  # type: ignore

from .. import gltf_r6_rig_v12 as rig
from .. import hero_props_v12 as props
from .. import vfx_presets as vfx
from ..blender_compat import set_interp


def _word_frame(ctx, i):
    return int(round(ctx.timeline.words[i].start * ctx.timeline.fps))


def build(ctx):
    coll = ctx.collection("L4_vfx")
    tl = ctx.timeline
    s = ctx.story["set"]
    out = {"props": {}, "holding": {}, "rain": [], "puddles": [], "cones": []}
    has_rain = bool(s.get("rain")) or any(ke.get("rain") for ke in s.get("kit_envs", {}).values())
    if has_rain:
        if "kits" in ctx.set:
            rain_kit = next((kn for kn, kv in s.get("kit_envs", {}).items() if kv.get("rain")), s["kit"])
            kinfo = ctx.set["kits"][rain_kit]
            x0, x1 = kinfo["x_range"]
            out["rain"] = vfx.rain(coll, x0, x1, tl.total_frames, tl.fps, exclude=kinfo["no_rain"])
            out["puddles"] = vfx.puddles(coll, kinfo["puddles"])
        else:
            x0, x1 = ctx.set["x_range"]
            out["rain"] = vfx.rain(coll, x0, x1, tl.total_frames, tl.fps, exclude=ctx.set["no_rain"])
            out["puddles"] = vfx.puddles(coll, ctx.set["puddles"])
    for i, p in enumerate(ctx.set.get("lamps", [])):
        out["cones"].append(vfx.light_cone(coll, f"lamp{i}", (p[0], p[1], p[2] - 0.4), p[2] - 0.4, 3.6))
    for pid, spec in ctx.story.get("props", {}).items():
        if spec["asset"] == "sign":                    # world-rule sign: text from the story
            ob = props.sign(pid, coll, spec["text"], spec.get("width", 4.0), spec.get("style", "post"))
        else:
            ob = props.BUILDERS[spec["asset"]](pid, coll)
        if "holder" in spec:
            a = ctx.rigs["actors"][spec["holder"]]
            hand = spec.get("hand", "R")
            ob.parent = a["sockets"][f"Grip{hand}"]
            ob.location = (0, 0, 0)
            ob.rotation_mode = "QUATERNION"
            out["holding"].setdefault(spec["holder"], set()).add(f"Arm{hand}")
            if spec.get("bounce", "umbrella" in spec["asset"] and "snapped" not in spec["asset"]
                        and "to_word" not in spec and "from_word" not in spec):
                # light through / off the canopy keeps the face readable under it (tinted by the fabric)
                from .layer_set_lighting import light
                col = (1.0, 0.86, 0.5) if "yellow" in spec["asset"] else (0.75, 0.8, 0.9)
                b = light(coll, f"{pid}_bounce", "POINT", (0, 0, 0), col, spec.get("bounce_w", 350), shadow=False,
                          radius=1.2)
                b.parent = ob
                b.location = (0, 0, 3.3)          # under the canopy apex, >1 stud from the fist (no point-light hotspot)
        else:
            pk = spec.get("kit") or s["kit"]
            ox, oy, _oz = ctx.set.get("kit_offsets", {}).get(pk, (0.0, 0.0, 0.0))
            marks = ctx.set.get("kits", {}).get(pk, ctx.set)["marks"]
            if "at" in spec:
                ax, ay, az, yaw = spec["at"]
                x, y, z = ax + ox, ay + oy, az
            else:
                x, y, z, yaw = marks[spec["mark"]]
            ob.location = (x, y, z)
            ob.rotation_euler.z = math.radians(yaw)
        if "from_shot" in spec:
            f_show = next(sh.f0 for sh in tl.shots if sh.id == spec["from_shot"])
        else:
            f_show = _word_frame(ctx, spec["from_word"]) if "from_word" in spec else 0
        if "to_shot" in spec:
            f_hide = next(sh.f1 for sh in tl.shots if sh.id == spec["to_shot"]) + 1
        else:
            f_hide = _word_frame(ctx, spec["to_word"]) if "to_word" in spec else None
        if f_show > 0 or f_hide is not None:
            rig.set_gltf_visibility(ob, f_show, f_hide)
        out["props"][pid] = {"obj": ob, "spec": spec, "f_show": f_show, "f_hide": f_hide}
    import random
    rnd = random.Random(5)
    for e in ctx.rigs.get("crowd", []):                # extras' umbrellas (gripped like hero props, no bounce light)
        if not e["umbrella"]:
            continue
        col = rnd.choice([(0.06, 0.06, 0.07), (0.1, 0.14, 0.3), (0.45, 0.08, 0.08), (0.12, 0.3, 0.16), (0.3, 0.3, 0.32)])
        pid = f"{e['name']}_umb"
        ob = props.umbrella(pid, coll, col, "open")
        ob.parent = ctx.rigs["actors"][e["name"]]["sockets"]["GripR"]
        ob.location = (0, 0, 0)
        ob.rotation_mode = "QUATERNION"
        out["holding"].setdefault(e["name"], set()).add("ArmR")
        out["props"][pid] = {"obj": ob, "spec": {"asset": "umbrella_extra", "holder": e["name"], "hand": "R"},
                             "f_show": 0, "f_hide": None}
    for o in coll.all_objects:
        o["v12_layer"] = "L4"
    ctx.vfx = out
    return out


def bake(ctx, samples):
    """samples: {frame: {actor: anim sample}} from layer_rig_anim.sample_all (shared, not recomputed)."""
    for pid, p in ctx.vfx["props"].items():
        spec = p["spec"]
        if "holder" not in spec:
            continue
        hand = spec.get("hand", "R")
        ob = p["obj"]
        tilt = spec.get("tilt_deg", [0, 0, 0])
        for f, s in samples.items():
            j = s[spec["holder"]]["joints"]
            r_t = Matrix(rig.joint_matrix("up", j["Torso"]))
            r_a = Matrix(rig.joint_matrix("down", j[f"Arm{hand}"]))
            local = (r_t @ r_a).inverted() @ Euler([math.radians(t) for t in tilt]).to_matrix()
            ob.rotation_quaternion = local.to_quaternion()
            ob.keyframe_insert("rotation_quaternion", frame=f)
