"""Compiled story -> scene.blend (run in Blender 5.2.5):
    blender -b --factory-startup --python engine/scene_builder.py -- stories/<dir>/compiled.json stories/<dir>/scene.blend

Hub appended from assets/hubs; cast = StudVerse_R15_Blocky_v1 copies recoloured per story.cast, hair blocks, face decal
(eyes atlas over mouth atlas, CONSTANT keys from Rhubarb cues + emotion rows); acting clips pushed on NLA per shot;
props pinned to hand.R; one camera per shot solved from lens + NDC eye line, bound with timeline markers; rain on.
"""
import json
import math
import os
import sys

import bpy
from mathutils import Vector

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from engine import anim_library as al  # noqa: E402
from engine import vfx_v10 as vfx  # noqa: E402
from engine.bl52_compat import bind_slotted_action, fcurves_of, setup_scene  # noqa: E402
from engine.qa_gate import FACING_MIN, face_decal, facing  # noqa: E402

S = 0.28
EYE_Z = 4.75 * S                    # eye height of the R15 rig (m)
HEAD_TOP = 5.2 * S
# vertical metres covered by the frame at the subject, per shot type
FRAME_H = {"close_up": 1.0, "insert": 0.9, "medium": 1.55, "medium_ots": 1.75, "wide_environmental": 4.2,
           "wide_establishing": 6.5}
V_EYE = 0.36                        # eyes at 36% from the top (NDC safe band 0.30-0.42)
VISEME_COL = {v: i for i, v in enumerate("XABCDEFGH")}
MOOD_ROW = {"neutral": 0, "happy_excited": 1, "angry_tense": 2}
EYES_IDX = {"neutral": 0, "happy_excited": 1, "angry_tense": 2}


def append_all(blend):
    with bpy.data.libraries.load(blend, link=False) as (src, dst):
        dst.objects = list(src.objects)
        dst.collections = list(src.collections)
    for c in dst.collections:
        if c and c.name not in bpy.context.scene.collection.children and not any(c.name in p.children for p in dst.collections if p):
            bpy.context.scene.collection.children.link(c)
    for o in dst.objects:
        if o and not o.users_collection:
            bpy.context.scene.collection.objects.link(o)
    return [o for o in dst.objects if o]


def load_world(hub):
    path = os.path.join(ROOT, "assets", "hubs", f"{hub}.blend")
    with bpy.data.libraries.load(path, link=False) as (src, dst):
        dst.worlds = list(src.worlds)
    if dst.worlds:
        bpy.context.scene.world = dst.worlds[0]
    return append_all(path)


def face_material(name):
    m = bpy.data.materials.new(f"{name}_Face")
    if hasattr(m, "surface_render_method"):
        m.surface_render_method = "DITHERED"
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type == "BSDF_PRINCIPLED":
            nt.nodes.remove(n)
    out = next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL")
    uv = nt.nodes.new("ShaderNodeTexCoord")

    def layer(img_name, cols, rows, u0, u1, v0, v1, tag):
        img = bpy.data.images.load(os.path.join(ROOT, "assets", "faces", img_name), check_existing=True)
        img.alpha_mode = "STRAIGHT"
        sep = nt.nodes.new("ShaderNodeSeparateXYZ"); nt.links.new(uv.outputs["UV"], sep.inputs[0])
        def rng(ch, a, b, idx_name):
            mr = nt.nodes.new("ShaderNodeMapRange"); mr.clamp = False
            mr.inputs["From Min"].default_value, mr.inputs["From Max"].default_value = a, b
            nt.links.new(sep.outputs[ch], mr.inputs["Value"])
            add = nt.nodes.new("ShaderNodeMath"); add.operation = "ADD"; add.name = idx_name
            nt.links.new(mr.outputs["Result"], add.inputs[0])
            div = nt.nodes.new("ShaderNodeMath"); div.operation = "DIVIDE"
            div.inputs[1].default_value = cols if ch == "X" else rows
            nt.links.new(add.outputs[0], div.inputs[0])
            return mr, div
        mx, dx = rng("X", u0, u1, f"{tag}_col")
        my, dy = rng("Y", v0, v1, f"{tag}_row")
        com = nt.nodes.new("ShaderNodeCombineXYZ")
        nt.links.new(dx.outputs[0], com.inputs["X"]); nt.links.new(dy.outputs[0], com.inputs["Y"])
        tex = nt.nodes.new("ShaderNodeTexImage"); tex.image, tex.extension, tex.interpolation = img, "CLIP", "Closest"
        nt.links.new(com.outputs[0], tex.inputs["Vector"])
        # mask: only inside the sub-rect (CLIP handles outside the atlas; this handles neighbour cells)
        inside = nt.nodes.new("ShaderNodeMath"); inside.operation = "MULTIPLY"
        gx = [nt.nodes.new("ShaderNodeMath") for _ in range(4)]
        for g, (ch, op, lim) in zip(gx, (("X", "GREATER_THAN", u0), ("X", "LESS_THAN", u1), ("Y", "GREATER_THAN", v0),
                                         ("Y", "LESS_THAN", v1))):
            g.operation = op; g.inputs[1].default_value = lim; nt.links.new(sep.outputs[ch], g.inputs[0])
        m1 = nt.nodes.new("ShaderNodeMath"); m1.operation = "MULTIPLY"; nt.links.new(gx[0].outputs[0], m1.inputs[0]); nt.links.new(gx[1].outputs[0], m1.inputs[1])
        m2 = nt.nodes.new("ShaderNodeMath"); m2.operation = "MULTIPLY"; nt.links.new(gx[2].outputs[0], m2.inputs[0]); nt.links.new(gx[3].outputs[0], m2.inputs[1])
        nt.links.new(m1.outputs[0], inside.inputs[0]); nt.links.new(m2.outputs[0], inside.inputs[1])
        a = nt.nodes.new("ShaderNodeMath"); a.operation = "MULTIPLY"
        nt.links.new(tex.outputs["Alpha"], a.inputs[0]); nt.links.new(inside.outputs[0], a.inputs[1])
        return tex, a

    mouth_c, mouth_a = layer("Mouth_Viseme_Atlas.png", 9, 3, 0.10, 0.90, 0.0, 0.50, "mouth")
    eyes_c, eyes_a = layer("Eyes_Brows_Atlas.png", 4, 2, 0.04, 0.96, 0.38, 1.0, "eyes")
    em = nt.nodes.new("ShaderNodeEmission"); em.inputs["Strength"].default_value = 0.0
    dif_m = nt.nodes.new("ShaderNodeBsdfDiffuse"); nt.links.new(mouth_c.outputs["Color"], dif_m.inputs["Color"])
    dif_e = nt.nodes.new("ShaderNodeBsdfDiffuse"); nt.links.new(eyes_c.outputs["Color"], dif_e.inputs["Color"])
    tr = nt.nodes.new("ShaderNodeBsdfTransparent")
    mix1 = nt.nodes.new("ShaderNodeMixShader"); nt.links.new(mouth_a.outputs[0], mix1.inputs[0])
    nt.links.new(tr.outputs[0], mix1.inputs[1]); nt.links.new(dif_m.outputs[0], mix1.inputs[2])
    mix2 = nt.nodes.new("ShaderNodeMixShader"); nt.links.new(eyes_a.outputs[0], mix2.inputs[0])
    nt.links.new(mix1.outputs[0], mix2.inputs[1]); nt.links.new(dif_e.outputs[0], mix2.inputs[2])
    nt.links.new(mix2.outputs[0], out.inputs["Surface"])
    return m


def key_index(mat, node_name, frame, value):
    n = mat.node_tree.nodes[node_name]
    n.inputs[1].default_value = value
    n.inputs[1].keyframe_insert("default_value", frame=frame)


def _detail(part, name, size, loc, rgb):
    """Small box in `part`'s local space (moves with the part)."""
    me = bpy.data.meshes.new(name); sx, sy, sz = (s / 2 for s in size)
    me.from_pydata([(x * sx + loc[0], y * sy + loc[1], z * sz + loc[2]) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)], [],
                   [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)])
    m = bpy.data.materials.get(f"{name}_m") or bpy.data.materials.new(f"{name}_m")
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*rgb, 1); b.inputs["Roughness"].default_value = 0.7
    me.materials.append(m)
    o = bpy.data.objects.new(name, me); bpy.context.scene.collection.objects.link(o)
    o.parent = part; o.matrix_parent_inverse.identity()
    return o


def add_outfit_detail(name, shirt):
    """Catalog-style clothing detail (owner-approved 2026-12-13): collar, placket, pocket, hem, belt + buckle."""
    def bounds(o):
        bb = [Vector(v) for v in o.bound_box]
        return Vector([min(v[i] for v in bb) for i in range(3)]), Vector([max(v[i] for v in bb) for i in range(3)])
    ut, lt = bpy.data.objects[f"{name}_UpperTorso"], bpy.data.objects[f"{name}_LowerTorso"]
    mn, mx = bounds(ut); w, d, h = mx - mn; fy = mn.y - 0.004; cz = (mn.z + mx.z) / 2
    dk = tuple(c * 0.55 for c in shirt); lite = tuple(min(1.0, c * 1.25 + 0.08) for c in shirt)
    _detail(ut, f"{name}_collar", (w * 0.42, 0.012, h * 0.1), (0, fy, mx.z - h * 0.06), dk)
    _detail(ut, f"{name}_placket", (w * 0.07, 0.012, h * 0.75), (0, fy, cz - h * 0.08), dk)
    _detail(ut, f"{name}_pocket", (w * 0.2, 0.012, h * 0.2), (-w * 0.24, fy, cz + h * 0.12), lite)
    _detail(ut, f"{name}_hem", (w * 1.01, d * 1.01, h * 0.07), (0, (mn.y + mx.y) / 2, mn.z + h * 0.035), dk)
    mn, mx = bounds(lt); w, d, h = mx - mn
    _detail(lt, f"{name}_belt", (w * 1.01, d * 1.01, h * 0.2), (0, (mn.y + mx.y) / 2, mx.z - h * 0.1), (0.12, 0.09, 0.07))
    _detail(lt, f"{name}_buckle", (w * 0.14, 0.012, h * 0.14), (0, mn.y - 0.006, mx.z - h * 0.1), (0.8, 0.7, 0.35))


def add_character(name, spec, rig_blend):
    objs = append_all(rig_blend)
    arm = next(o for o in objs if o.type == "ARMATURE")
    arm.name = f"{name}_Rig"
    recol = {"SV_Skin": spec.get("skin", (0.96, 0.8, 0.62)), "SV_Shirt": spec.get("shirt", (0.2, 0.45, 0.85)),
             "SV_Pants": spec.get("pants", (0.16, 0.16, 0.22))}
    made = {}
    for o in objs:
        if o.type != "MESH":
            continue
        o.name = f"{name}_{o.name.split('.')[0]}"
        for i, ms in enumerate(o.material_slots):
            base = ms.material.name.split(".")[0] if ms.material else ""
            if base in recol:
                if base not in made:
                    m = ms.material.copy(); m.name = f"{name}_{base}"
                    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
                    b.inputs["Base Color"].default_value = (*recol[base], 1)
                    made[base] = m
                o.material_slots[i].material = made[base]
    add_outfit_detail(name, recol["SV_Shirt"])
    face = next(o for o in objs if o.name.endswith("Face_Decal_Patch"))
    fm = face_material(name); face.data.materials.clear(); face.data.materials.append(fm)
    hair = spec.get("hair", "none")
    if hair != "none":
        hm = bpy.data.materials.new(f"{name}_Hair")
        next(n for n in hm.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = \
            (0.12, 0.07, 0.04, 1) if hair != "cap" else (0.8, 0.1, 0.1, 1)
        head = next(o for o in objs if o.name.endswith("_Head"))
        bpy.context.view_layer.update()
        hz = max((head.matrix_world @ Vector(c)).z for c in head.bound_box) - 0.6 * S   # head centre from mesh bounds
        pieces = [((1.30, 1.30, 0.30), (0, 0.03, 0.62))]
        if hair == "spiky":
            pieces += [((0.3, 0.3, 0.3), (x, 0, 0.82)) for x in (-0.35, 0, 0.35)]
        if hair == "long":
            pieces += [((1.30, 0.35, 1.0), (0, 0.5, 0.15)), ((0.2, 1.1, 0.9), (0.65, 0.1, 0.2)), ((0.2, 1.1, 0.9), (-0.65, 0.1, 0.2))]
        for k, (sz, off) in enumerate(pieces):
            bpy.ops.mesh.primitive_cube_add(size=1, location=(off[0] * S, (off[1] + 0.015 / S) * S, hz + off[2] * S))
            h = bpy.context.object; h.name = f"{name}_Hair{k}"; h.scale = [c * S for c in sz]
            h.data.materials.append(hm)
            bpy.context.view_layer.update()                    # bake scale into matrix_world before reparenting
            mw = h.matrix_world.copy(); h.parent, h.parent_type, h.parent_bone = arm, "BONE", "head"
            bpy.context.view_layer.update(); h.matrix_world = mw
    return arm, fm


def add_prop(kind, arm):
    if kind == "phone":
        bpy.ops.mesh.primitive_cube_add(size=1); p = bpy.context.object; p.scale = (0.07, 0.015, 0.14)
        col = (0.05, 0.05, 0.08)
    elif kind == "umbrella":
        bpy.ops.mesh.primitive_cone_add(radius1=0.55, depth=0.28, vertices=12); p = bpy.context.object
        p.location.z = 1.0
        bpy.ops.mesh.primitive_cylinder_add(radius=0.012, depth=1.0, location=(0, 0, 0.5)); stick = bpy.context.object
        bpy.ops.object.select_all(action="DESELECT"); p.select_set(True); stick.select_set(True)
        bpy.context.view_layer.objects.active = p; bpy.ops.object.join(); p = bpy.context.object
        col = (0.95, 0.75, 0.1)
    else:
        return None
    p.name = f"Prop_{kind}_{arm.name}"
    m = bpy.data.materials.new(p.name); next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = (*col, 1)
    p.data.materials.append(m)
    c = p.constraints.new("CHILD_OF"); c.target, c.subtarget = arm, "hand.R"
    c.set_inverse_pending = False
    p.location = (0, 0, 0)
    if kind == "umbrella":
        p.location = (0, 0.02, 0); p.rotation_euler = (math.radians(-90), 0, 0)   # canopy along the raised hand bone
        vfx.collection(vfx.OCCLUDERS)                          # umbrella blocks rain on its owner
        p.visible_shadow = False                               # no hard shadow band across the holder's face
    p.hide_render = True; p.keyframe_insert("hide_render", frame=0)
    return p


def mark_pos(name):
    o = bpy.data.objects.get(f"MK_{name}")
    if not o:
        raise RuntimeError(f"missing mark MK_{name}")
    return o.matrix_world.translation.copy(), o.rotation_euler.z


V_EYE_BY = {"close_up": 0.37, "insert": 0.37, "medium": 0.345, "medium_ots": 0.345}


def head_frame(arm):
    """Same head points as engine/qa_gate.head_points: eye, head-up, facing (armature -Y)."""
    m = arm.matrix_world @ arm.pose.bones["head"].matrix
    up = (m.to_3x3() @ Vector((0, 1, 0))).normalized()
    fwd = (arm.matrix_world.to_3x3() @ Vector((0, -1, 0))).normalized()
    eye = m.translation + up * 0.75 * S + fwd * 0.62 * S
    top = m.translation + up * 1.2 * S
    return eye, up, fwd, top


def scene_bvh(skip_prefixes):
    from mathutils.bvhtree import BVHTree
    dg = bpy.context.evaluated_depsgraph_get()
    verts, polys = [], []
    for o in bpy.context.scene.objects:
        if o.type != "MESH" or o.hide_render or any(o.name.startswith(p) for p in skip_prefixes):
            continue
        if "glass" in o.name.lower() or any(c.name == vfx.INDOOR for c in o.users_collection) or o.name.startswith("SV_Rain"):
            continue
        ev = o.evaluated_get(dg); me = ev.to_mesh()
        base = len(verts); verts += [o.matrix_world @ v.co for v in me.vertices]
        polys += [[base + i for i in p.vertices] for p in me.polygons]
        ev.to_mesh_clear()
    return BVHTree.FromPolygons(verts, polys) if polys else None


def solve_camera(shot, arm, other_arm, bvh):
    from mathutils import Matrix
    from bpy_extras.object_utils import world_to_camera_view
    sc = bpy.context.scene
    typ = shot["type"]
    lens = shot["camera"]["lens_mm"]
    vfov = 2 * math.atan(18.0 / lens)
    H = FRAME_H[typ]
    eye, up, fwd, top = head_frame(arm)
    if other_arm is not None and typ in ("medium_ots", "medium", "close_up"):
        o_eye = head_frame(other_arm)[0]
        v = o_eye - eye; v.z = 0
        if 0.3 < v.length < 8:
            fwd = v.normalized()
    upright = abs(up.z) > 0.7
    aim_up = Vector((0, 0, 1)) if upright else up
    wide = typ.startswith("wide")
    aim = (arm.matrix_world.translation + Vector((0, 0, 0.9))) if wide else eye - aim_up * (0.5 - V_EYE_BY[typ]) * H
    cd = bpy.data.cameras.new(f"Cam{shot['index']:02d}"); cd.lens = lens; cd.sensor_fit = "VERTICAL"; cd.sensor_height = 36
    cd.clip_start = 0.05
    cam = bpy.data.objects.new(f"Cam{shot['index']:02d}", cd); sc.collection.objects.link(cam)

    def place(pos):
        cam.matrix_world = Matrix.Translation(pos) @ (aim - pos).to_track_quat("-Z", "Y").to_matrix().to_4x4()
        bpy.context.view_layer.update()
        if not upright and not wide:                      # roll so the head's up points up in frame
            fwd_c = (aim - pos).normalized()
            cam_up = cam.matrix_world.to_3x3() @ Vector((0, 1, 0))
            want = (aim_up - fwd_c * aim_up.dot(fwd_c)).normalized()
            ang = cam_up.angle(want)
            sign = 1 if fwd_c.dot(cam_up.cross(want)) < 0 else -1
            cam.matrix_world = Matrix.Translation(pos) @ Matrix.Rotation(sign * ang, 4, fwd_c) @                 Matrix.Translation(-pos) @ cam.matrix_world
            bpy.context.view_layer.update()
        if not wide:                                      # NDC correction on the evaluated head
            for _ in range(8):
                v_eye = 1 - world_to_camera_view(sc, cam, eye).y
                v_top = 1 - world_to_camera_view(sc, cam, top).y
                # shift s (subtracted from v) must keep top in [0.18,0.26] and eye in [0.31,0.41]
                lo = max(v_top - 0.26, v_eye - 0.41)
                hi = min(v_top - 0.18, v_eye - 0.31)
                want = v_eye - V_EYE_BY[typ]
                err = min(max(want, lo), hi) if lo <= hi else (lo + hi) / 2
                if abs(err) < 0.004:
                    break
                cu = (cam.matrix_world.to_3x3() @ Vector((0, 1, 0))).normalized()
                cam.matrix_world = Matrix.Translation(-cu * err * H) @ cam.matrix_world
                bpy.context.view_layer.update()
        p = cam.matrix_world.translation
        if not wide and facing(arm.name[:-4], p) < FACING_MIN + 0.05:
            return False
        if os.environ.get("SV_CAMDEBUG") == str(shot["index"]):
            print("CAMDBG", shot["index"], sc.frame_current, round(1 - world_to_camera_view(sc, cam, top).y, 3),
                  round(1 - world_to_camera_view(sc, cam, eye).y, 3))
        if bvh:
            n = bvh.find_nearest(p)
            if n[0] is not None and n[3] < 0.3:
                return False
            right = up.cross(fwd).normalized()
            mouth = eye - up * 0.40 * S
            face_pts = (eye + right * 0.2 * S, eye - right * 0.2 * S, mouth, mouth + right * 0.32 * S, mouth - right * 0.32 * S)
            for tgt in face_pts:                       # identical to engine/qa_gate 5-ray face LOS
                dv = tgt - p
                if bvh.ray_cast(p, dv.normalized(), dv.length - 0.05)[0] is not None:
                    return False
            root = arm.matrix_world.translation
            side_v = Vector((-fwd.y, fwd.x, 0)) * 0.3
            heights = (1.15, 1.35) if typ in ("close_up", "insert") else (0.85, 1.15)     # upper body only
            body = [root + Vector((0, 0, z)) + side_v * k for z in heights for k in (-1, 0, 1)]
            blocked = 0
            for tgt in body:
                dv = tgt - p
                if bvh.ray_cast(p, dv.normalized(), dv.length - 0.05)[0] is not None:
                    blocked += 1
            if blocked > 1 and not wide:              # foreground pole/prop covering the subject
                return False
        return True

    base_yaw = shot["camera"]["yaw_deg"]
    axis = Vector((0, 0, 1)) if upright else up
    for dyaw in (0, 8, -8, 16, -16, 24, -24, 32, -32):
        for dscale in (1.0, 0.85, 0.72, 1.2):
            d = (H / 2) / math.tan(vfov / 2) * dscale
            dirv = (Matrix.Rotation(math.radians(base_yaw + dyaw), 3, axis) @ fwd).normalized()
            pos = aim + dirv * d
            if wide:
                pos.z = max(pos.z, aim.z + 0.6)
            elif upright:
                pos.z = eye.z + 0.04
            if place(pos):
                if shot["camera"]["dof"]:
                    cd.dof.use_dof = True; cd.dof.focus_distance = (cam.matrix_world.translation - eye).length
                    cd.dof.aperture_fstop = 8.0            # 85 mm @ ~1 m: still shallow, the dressed set stays legible
                return cam
    print(f"CAMERA_WARN shot {shot['index']}: no clear position; Stage 2 will judge")
    return cam


def push_trimmed(arm, clip, c0, c1):
    """Push `clip` at c0 on its NLA track; earlier strips still running are trimmed to end at c0 - 1.
    Loop clips repeat to fill [c0, c1]."""
    spec = al.CLIPS[clip]
    track = spec.get("track", "acting")
    if track == "idle":                              # the living idle is always on (pushed once over the whole timeline)
        return None
    tr = arm.animation_data.nla_tracks.get(track) if arm.animation_data else None
    if tr:
        for st in list(tr.strips):
            if st.frame_end > c0 - 1 and st.frame_start < c0:
                keep = max(1.0, (c0 - 1 - st.frame_start) / max(st.scale, 1e-6) / max(st.repeat, 1.0))
                st.action_frame_end = st.action_frame_start + keep
                st.repeat = 1.0
            elif st.frame_start >= c0:
                tr.strips.remove(st)
    strip = al.push_clip(arm, clip, c0)
    strip.extrapolation = "NOTHING"                  # never hold a pose past the clip
    if "loop" in spec:
        strip.repeat = max(1.0, (c1 - c0 + 1) / spec["loop"])
    return strip


def build(compiled_path, out_blend):
    C = json.loads(open(compiled_path, encoding="utf-8").read())
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = setup_scene(bpy.context.scene)
    sc.frame_start, sc.frame_end = 0, C["frames"] - 1
    sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5; sc.eevee.motion_blur_steps = 3
    sc.view_settings.exposure = -0.2
    load_world(C["defaults"]["location"])
    rig_blend = os.path.join(ROOT, "assets", "rigs", "StudVerse_R15_Blocky_v1.blend")
    actors = {n: add_character(n, spec, rig_blend) for n, spec in C["cast"].items()}
    if any(s["weather"] == "rain" for s in C["shots"]):
        vfx.add_weather("rain", location=(0, -6, 0), size=(30, 18), height=9)
    props = {}
    pos = {n: None for n in actors}
    for s in C["shots"]:
        f0, f1 = s["start"], s["end"]
        speaker = s["speaker"]
        mk_loc, mk_rot = mark_pos(s["mark"]) if s.get("mark") else (None, 0)
        lead = speaker or (s["target"] if s.get("target") else None) or next(iter(actors))
        if mk_loc is not None:
            pos[lead] = (mk_loc, mk_rot)
            for n in actors:                                  # never stack two actors on one mark
                if n != lead and pos[n] is not None and (pos[n][0] - mk_loc).length < 1.0:
                    pos[n] = (mk_loc + Vector((1.6, 0.8, 0)), pos[n][1])
        for n in actors:
            if pos[n] is None:
                off = Vector((1.6, 0.8, 0)) if n != lead else Vector((0, 0, 0))
                pos[n] = ((mk_loc or Vector()) + off, mk_rot)
        for n, (arm, fm) in actors.items():
            loc, rot = pos[n]
            other = [pos[o][0] for o in actors if o != n]
            arm.location = loc
            if other and (other[0] - loc).length < 8:
                v = other[0] - loc
                arm.rotation_euler = (0, 0, math.atan2(v.x, -v.y) if v.length > 0.1 else rot)
            else:
                arm.rotation_euler = (0, 0, rot)
            for path in ("location", "rotation_euler"):
                arm.keyframe_insert(path, frame=f0)
            mood = s["emotion"] if n == speaker else "neutral"
            key_index(fm, "eyes_row", f0, 1 - (EYES_IDX[mood] // 4))
            key_index(fm, "eyes_col", f0, EYES_IDX[mood] % 4)
            key_index(fm, "mouth_row", f0, 2 - MOOD_ROW[mood])
            key_index(fm, "mouth_col", f0, 0)
        if s.get("lip_sync_character_id") and s.get("audio") and s["audio"].get("lipsync"):
            arm, fm = actors[s["lip_sync_character_id"]]
            a0 = s["audio"]["start"]
            for fr, vis in s["audio"]["lipsync"]["cues"]:
                if a0 + fr <= f1:
                    key_index(fm, "mouth_col", a0 + fr, VISEME_COL[vis])
            key_index(fm, "mouth_col", min(f1, a0 + s["audio"]["lipsync"]["frames"]), 0)
        clips = [c for c in s["acting"] if c in al.CLIPS]
        for k, clip in enumerate(clips):
            who = actors[lead][0]
            c0 = f0 + k * s["frames"] // max(1, len(clips))
            c1 = f0 + (k + 1) * s["frames"] // max(1, len(clips)) - 1
            push_trimmed(who, clip, c0, c1)
        if s.get("prop"):
            owner = actors[lead][0]
            key = (s["prop"], owner.name)
            if key not in props:
                props[key] = add_prop(s["prop"], owner)
            p = props[key]
            if p:
                if s["prop"] == "umbrella":
                    push_trimmed(owner, "hold_umbrella", f0, f1)
                p.hide_render = False; p.keyframe_insert("hide_render", frame=f0)
                p.hide_render = True; p.keyframe_insert("hide_render", frame=f1 + 1)
        s["_lead"] = lead
    for arm, fm in actors.values():
        for act in [arm.animation_data.action] if arm.animation_data and arm.animation_data.action else []:
            for fc in fcurves_of(act, arm):
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT"
        if fm.node_tree.animation_data and fm.node_tree.animation_data.action:
            for fc in fcurves_of(fm.node_tree.animation_data.action):
                for kp in fc.keyframe_points:
                    kp.interpolation = "CONSTANT"
        for name, track in (("idle_living_base", "idle"),):
            strip = al.push_clip(arm, name, 0)
            strip.repeat = max(1.0, C["frames"] / al.CLIPS[name]["loop"])
    for s in C["shots"]:                                  # cameras from the evaluated pose at each shot's middle
        sc.frame_set((s["start"] + s["end"]) // 2)
        lead = s["_lead"]
        other = next((actors[o][0] for o in actors if o != lead), None) if s.get("target") else None
        cam = solve_camera(s, actors[lead][0], other, scene_bvh([f"{lead}_", "Face_Decal"]))
        m = sc.timeline_markers.new(f"S{s['index']:02d}", frame=s["start"]); m.camera = cam
        fill = bpy.data.objects.get("SV_FaceFill")
        if fill is None:
            ld = bpy.data.lights.new("SV_FaceFill", "AREA"); ld.size = 1.2; ld.color = (1.0, 0.93, 0.85)
            ld.use_shadow = False
            fill = bpy.data.objects.new("SV_FaceFill", ld); sc.collection.objects.link(fill)
        eye = head_frame(actors[lead][0])[0]
        cpos = cam.matrix_world.translation
        nrm = face_decal(lead)[3]                          # soft key along the face's own normal, blended toward camera
        dirn = (nrm * 0.6 + (cpos - eye).normalized() * 0.4 + Vector((0, 0, 0.25))).normalized()
        fill.location = eye + dirn * max(0.6, (cpos - eye).length * 0.65)
        fill.rotation_euler = (eye - fill.location).to_track_quat("-Z", "Y").to_euler()
        fill.data.energy = min(400.0, 70.0 * (eye - fill.location).length_squared)   # = 25 W at 0.6 m
        for path in ("location", "rotation_euler"):
            fill.keyframe_insert(path, frame=s["start"])
        fill.data.keyframe_insert("energy", frame=s["start"])
        s["_cam"] = cam.name
        tight_in = (s.get("mark") or "").startswith(("class_", "hall_")) and s["type"] in ("close_up", "insert", "medium_ots")
        for nm in ("SV_Rain", "SV_PuddleProbe"):
            ob = bpy.data.objects.get(nm)
            if ob:
                ob.hide_render = tight_in; ob.keyframe_insert("hide_render", frame=s["start"])
    sc.camera = bpy.data.objects[C["shots"][0]["_cam"]]
    for s in C["shots"]:
        s.pop("_cam", None); s.pop("_lead", None)
    bpy.ops.wm.save_as_mainfile(filepath=out_blend, compress=True)
    print(f"SCENE_OK {out_blend} shots={len(C['shots'])} frames={C['frames']} actors={len(actors)}")


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]
    build(a[0], a[1])
