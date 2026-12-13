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

S = 0.28
EYE_Z = 4.75 * S                    # eye height of the R15 rig (m)
HEAD_TOP = 5.2 * S
# vertical metres covered by the frame at the subject, per shot type
FRAME_H = {"close_up": 0.75, "insert": 0.9, "medium": 1.55, "medium_ots": 1.75, "wide_environmental": 4.2,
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

    mouth_c, mouth_a = layer("Mouth_Viseme_Atlas.png", 9, 3, 0.22, 0.78, 0.02, 0.48, "mouth")
    eyes_c, eyes_a = layer("Eyes_Brows_Atlas.png", 4, 2, 0.08, 0.92, 0.40, 1.0, "eyes")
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
    face = next(o for o in objs if o.name.endswith("Face_Decal_Patch"))
    fm = face_material(name); face.data.materials.clear(); face.data.materials.append(fm)
    hair = spec.get("hair", "none")
    if hair != "none":
        hm = bpy.data.materials.new(f"{name}_Hair")
        next(n for n in hm.node_tree.nodes if n.type == "BSDF_PRINCIPLED").inputs["Base Color"].default_value = \
            (0.12, 0.07, 0.04, 1) if hair != "cap" else (0.8, 0.1, 0.1, 1)
        head = next(o for o in objs if o.name.endswith("_Head"))
        hz = head.matrix_world.translation.z
        pieces = [((1.30, 1.30, 0.30), (0, 0.03, 0.62))]
        if hair == "spiky":
            pieces += [((0.3, 0.3, 0.3), (x, 0, 0.82)) for x in (-0.35, 0, 0.35)]
        if hair == "long":
            pieces += [((1.30, 0.35, 1.0), (0, 0.5, 0.15)), ((0.2, 1.1, 0.9), (0.65, 0.1, 0.2)), ((0.2, 1.1, 0.9), (-0.65, 0.1, 0.2))]
        for k, (sz, off) in enumerate(pieces):
            bpy.ops.mesh.primitive_cube_add(size=1, location=(off[0] * S, (off[1] + 0.015 / S) * S, hz + off[2] * S))
            h = bpy.context.object; h.name = f"{name}_Hair{k}"; h.scale = [c * S for c in sz]
            h.data.materials.append(hm)
            mw = h.matrix_world.copy(); h.parent, h.parent_type, h.parent_bone = arm, "BONE", "head"
            bpy.context.view_layer.update(); h.matrix_world = mw
    return arm, fm


def add_prop(kind, arm):
    if kind == "phone":
        bpy.ops.mesh.primitive_cube_add(size=1); p = bpy.context.object; p.scale = (0.07, 0.015, 0.14)
        col = (0.05, 0.05, 0.08)
    elif kind == "umbrella":
        bpy.ops.mesh.primitive_cone_add(radius1=0.75, depth=0.35, vertices=12); p = bpy.context.object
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
        p.location = (0, 0, -0.05)
        vfx.collection(vfx.OCCLUDERS)                          # umbrella blocks rain on its owner
    p.hide_render = True; p.keyframe_insert("hide_render", frame=0)
    return p


def mark_pos(name):
    o = bpy.data.objects.get(f"MK_{name}")
    if not o:
        raise RuntimeError(f"missing mark MK_{name}")
    return o.matrix_world.translation.copy(), o.rotation_euler.z


def place_camera(shot, subj_loc, subj_face_z, other_loc=None):
    typ = shot["type"]
    lens = shot["camera"]["lens_mm"]
    vfov = 2 * math.atan(18.0 / lens)                       # sensor fit: 36 mm on the long (vertical) side
    H = FRAME_H[typ]
    d = (H / 2) / math.tan(vfov / 2)
    yaw = math.radians(shot["camera"]["yaw_deg"])
    fwd = Vector((math.sin(subj_face_z), -math.cos(subj_face_z), 0))   # direction the subject faces
    if other_loc is not None and (other_loc - subj_loc).length > 0.3:
        fwd = (other_loc - subj_loc); fwd.z = 0; fwd.normalize()
        fwd = Vector((fwd.x, fwd.y, 0))
    rot = Vector((fwd.x * math.cos(yaw) - fwd.y * math.sin(yaw), fwd.x * math.sin(yaw) + fwd.y * math.cos(yaw), 0))
    eye = subj_loc + Vector((0, 0, EYE_Z))
    if typ.startswith("wide"):
        eye = subj_loc + Vector((0, 0, 0.9))
    aim = eye - Vector((0, 0, (0.5 - V_EYE) * H)) if not typ.startswith("wide") else eye
    cam_pos = aim + rot * d
    cam_pos.z = eye.z + (0.05 if not typ.startswith("wide") else 0.7)
    cd = bpy.data.cameras.new(f"Cam{shot['index']:02d}"); cd.lens = lens; cd.sensor_fit = "VERTICAL"; cd.sensor_height = 36
    cd.clip_start = 0.05
    if shot["camera"]["dof"]:
        cd.dof.use_dof = True; cd.dof.focus_distance = (cam_pos - eye).length; cd.dof.aperture_fstop = 2.8
    cam = bpy.data.objects.new(f"Cam{shot['index']:02d}", cd); bpy.context.scene.collection.objects.link(cam)
    cam.location = cam_pos
    direction = aim - cam_pos
    cam.rotation_euler = direction.to_track_quat("-Z", "Y").to_euler()
    return cam


def build(compiled_path, out_blend):
    C = json.loads(open(compiled_path, encoding="utf-8").read())
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = setup_scene(bpy.context.scene)
    sc.frame_start, sc.frame_end = 0, C["frames"] - 1
    sc.render.use_motion_blur = True; sc.render.motion_blur_shutter = 0.5; sc.eevee.motion_blur_steps = 3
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
        for clip in s["acting"]:
            if clip in al.CLIPS:
                who = actors[lead][0]
                strip = al.push_clip(who, clip, f0)
                spec = al.CLIPS[clip]
                if "loop" in spec:
                    strip.repeat = max(1.0, s["frames"] / spec["loop"])
                strip.frame_end = max(strip.frame_start + 1, f1 + 1) if "loop" in spec else strip.frame_end
        if s.get("prop"):
            owner = actors[lead][0]
            key = (s["prop"], owner.name)
            if key not in props:
                props[key] = add_prop(s["prop"], owner)
            p = props[key]
            if p:
                p.hide_render = False; p.keyframe_insert("hide_render", frame=f0)
                p.hide_render = True; p.keyframe_insert("hide_render", frame=f1 + 1)
        other = [pos[o][0] for o in actors if o != lead]
        cam = place_camera(s, pos[lead][0], pos[lead][1], other[0] if other and s.get("target") else None)
        m = sc.timeline_markers.new(f"S{s['index']:02d}", frame=f0); m.camera = cam
        s["_cam"] = cam.name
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
    sc.camera = bpy.data.objects[C["shots"][0]["_cam"]]
    for s in C["shots"]:
        s.pop("_cam", None)
    bpy.ops.wm.save_as_mainfile(filepath=out_blend, compress=True)
    print(f"SCENE_OK {out_blend} shots={len(C['shots'])} frames={C['frames']} actors={len(actors)}")


if __name__ == "__main__":
    a = sys.argv[sys.argv.index("--") + 1:]
    build(a[0], a[1])
