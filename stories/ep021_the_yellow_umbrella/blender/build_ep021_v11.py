"""Ep021 "The Yellow Umbrella" - V11.1 glTF-Native Hybrid scene builder (run inside Blender 5.2.5).

    blender --gpu-backend opengl -b --factory-startup --python stories/ep021_the_yellow_umbrella/blender/build_ep021_v11.py [-- --refs]

story.json / words.json / audio stay verbatim. Builds cast (real Starter Blocky rigs, skin-baked outfits, UGC hair, 6x8 decal faces),
set_01 rainy crosswalk (x=0) and set_02 office lobby (x=300), hero props, 12 word-locked shots, per-act world (HDRI + key sun),
then exports v11_export/ep021_v11.glb + v11_manifest.json and saves renders/ep021.blend. --refs also renders 12 Blender mid-shot refs.
"""
import json
import math
import sys
from pathlib import Path

import bmesh
import bpy
from mathutils import Matrix, Vector

EP = Path(__file__).resolve().parents[1]
ROOT = EP.parents[1]
sys.path.insert(0, str(ROOT))
from engine import rig_helpers as rig  # noqa: E402
from engine import anim_library_v11 as AL  # noqa: E402
from engine.gltf_r6_rig_v11 import (apply_gltf_outfit, attach_gltf_face_decal, fix_ugc_hair_normals,  # noqa: E402
                                    set_gltf_visibility, snap_face_decal_uv)
from tools.export_v11_glb import export_scene_to_v11  # noqa: E402

STORY = json.loads((EP / "story.json").read_text(encoding="utf-8"))
SHOTS = {s["shot_id"]: s for s in STORY["shots"]}
TOTAL = STORY["total_frames"]
FACES = json.loads((ROOT / "assets/r6_decal_faces_v1/manifest.json").read_text(encoding="utf-8"))
ATLAS = ROOT / "assets/r6_decal_faces_v1/r6_decal_atlas_8x6.png"
OUTFITS = ROOT / "assets/outfits"
BAKED = EP / "renders" / "outfit_baked"
S2 = 300.0                                                     # set_02 x offset
PARK = Vector((0.0, 0.0, -500.0))                              # off-stage park position (below the world)
F_SET2 = SHOTS[6]["start_frame"]

# story face names -> real atlas cells (6 cols x 8 rows)
FACE_MAP = {
    "annoyed_frown": "angry_closed", "gentle_warm_smile": "happy_closed", "angry_open_mid": "angry_open_mid",
    "shocked_round_o": "shocked_round_o", "smug_smirk": "smug_closed", "sad_teary_eyes": "sad_idle",
    "happy_wide_smile": "happy_wide_smile", "touched_grateful_smile": "happy_idle", "nervous_hopeful": "sad_closed",
    "hurt_embarrassed": "sad_idle", "laughing_mock_open": "smug_shout_big", "sad_determined": "neutral_closed",
    "calm_authority_smile": "happy_closed", "surprised_happy": "shocked_wide_smile", "warm_proud_smile": "happy_wide_smile",
    "defeated_frown": "sad_idle", "neutral": "neutral_idle", "firm_calm": "strain_closed",
}


def fr(sid):
    """Inclusive frames of a shot. story.json end_frame == next shot's start_frame, so the last own frame is end - 1."""
    return SHOTS[sid]["start_frame"], SHOTS[sid]["end_frame"] - 1


def hexc(h):
    h = h.lstrip("#"); return tuple(rig.srgb_to_linear([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)])) + (1.0,)


def link(o):
    bpy.context.scene.collection.objects.link(o); return o


def mat(name, col, rough=0.5, metal=0.0, emit=None, strength=0.0):
    m = bpy.data.materials.new(name); m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = hexc(col) if isinstance(col, str) else col
    b.inputs["Roughness"].default_value = rough; b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = hexc(emit); b.inputs["Emission Strength"].default_value = strength
    return m


def tex_mat(name, folder, scale=1.0, rough=None, color=None):
    """PBR material from assets/textures_pbr/<folder> (diff + rough + normal), no Mix nodes.
    color: flat sRGB hex replaces the diffuse map (keeps the normal map) for tinted surfaces."""
    m = bpy.data.materials.new(name); m.use_nodes = True
    nt = m.node_tree; b = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    d = ROOT / "assets/textures_pbr" / folder
    if color:
        b.inputs["Base Color"].default_value = hexc(color)
    else:
        td = nt.nodes.new("ShaderNodeTexImage"); td.image = bpy.data.images.load(str(d / "diff.jpg"), check_existing=True)
        nt.links.new(td.outputs["Color"], b.inputs["Base Color"])
    if rough is None and (d / "rough.jpg").exists():
        tr = nt.nodes.new("ShaderNodeTexImage"); tr.image = bpy.data.images.load(str(d / "rough.jpg"), check_existing=True)
        tr.image.colorspace_settings.name = "Non-Color"; nt.links.new(tr.outputs["Color"], b.inputs["Roughness"])
    else:
        b.inputs["Roughness"].default_value = rough if rough is not None else 0.6
    if (d / "nor_gl.jpg").exists():
        tn = nt.nodes.new("ShaderNodeTexImage"); tn.image = bpy.data.images.load(str(d / "nor_gl.jpg"), check_existing=True)
        tn.image.colorspace_settings.name = "Non-Color"
        nm = nt.nodes.new("ShaderNodeNormalMap"); nt.links.new(tn.outputs["Color"], nm.inputs["Color"])
        nt.links.new(nm.outputs["Normal"], b.inputs["Normal"])
    m["uv_scale"] = scale
    return m


def box(name, size, loc, m, uv=0.25):
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Diagonal((*size, 1.0)))
    uvl = bm.loops.layers.uv.verify()
    for f in bm.faces:                                        # world-scale box UVs (textures tile per stud)
        ax = max(range(3), key=lambda i: abs(f.normal[i]))
        a, b_ = [i for i in range(3) if i != ax]
        for lp in f.loops:
            co = lp.vert.co + Vector(loc)
            lp[uvl].uv = (co[a] * uv, co[b_] * uv)
    bm.to_mesh(me); bm.free()
    o = link(bpy.data.objects.new(name, me)); o.location = loc; me.materials.append(m)
    return o


def cyl(name, r, depth, loc, m, verts=24, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(radius=r, depth=depth, vertices=verts, location=loc, rotation=rot)
    o = bpy.context.object; o.name = name; o.data.materials.append(m); return o


def import_gltf(path, loc, scale=1.0, yaw=0.0):
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=str(path))
    roots = [o for o in bpy.data.objects if o not in before and o.parent is None]
    for o in roots:
        o.location = loc; o.scale = (scale,) * 3; o.rotation_euler.z = yaw
    return roots


# ================================================================ cast
def make_actor(cid, shirt, pants, hair, hair_tint=None):
    arm = rig.spawn_rig(cid, kind="Blocky", location=PARK)
    apply_gltf_outfit(arm, str(OUTFITS / shirt), str(OUTFITS / pants), out_dir=str(BAKED))
    h = rig.attach_glb_hair(arm, str(ROOT / "assets/hair" / f"{hair}.glb"))
    fix_ugc_hair_normals(h, min_verts=300)
    if hair_tint:                                             # one plain BSDF (glTF-safe tint)
        hm = mat(f"{cid}_HairTint", hair_tint, 0.5)
        for s in h.material_slots:
            s.link = "OBJECT"; s.material = hm
    decal = attach_gltf_face_decal(rig.part(arm, "Head"), str(ATLAS), char_name=cid, cols=FACES["cols"], rows=FACES["rows"])
    arm["decal"] = decal.name
    arm["z0"] = 0.0
    return arm


def face(arm, f, story_face):
    cell = FACES["faces"][FACE_MAP.get(story_face, story_face)]
    snap_face_decal_uv(bpy.data.objects[arm["decal"]], frame=f, col=cell["col"], row=cell["row"],
                       cols=FACES["cols"], rows=FACES["rows"])


def place(arm, f, xy, face_to=None, yaw=None, z=0.0):
    arm.location = (xy[0], xy[1], z); arm.keyframe_insert("location", frame=f)
    if face_to is not None:
        yaw = AL.yaw_from_vec(face_to[0] - xy[0], face_to[1] - xy[1])
    if yaw is not None:
        arm.rotation_euler = (0, 0, yaw); arm.keyframe_insert("rotation_euler", frame=f)


def park(arm, f):
    """Off stage from frame f (CONSTANT jump, so nothing slides across a cut)."""
    arm.location = PARK; arm.keyframe_insert("location", frame=f)


def pose(arm, f, name, extra=None):
    d, _ = AL.resolve_pose(name)
    full = dict(AL.POSE_V11["idle"]); full.update(d)
    AL._key_bones(arm, f, full, extra)


def walk(arm, pts, f0, f1, period=14, leg=40, arm_deg=36, bob=0.12, lean=4, extra=None):
    AL.r6_locomotion_cycle(arm, [(x, y, 0.0) for x, y in pts], f0, f1, period=period, leg_deg=leg, arm_deg=arm_deg,
                           bob_amp=bob, lean_deg=lean, extra=extra)


def hand(arm, side="R"):
    pb = arm.pose.bones[f"Lowerarm.{side}"]
    return arm.matrix_world @ pb.tail


def follow(obj, arm, side, f0, f1, off=(0, 0, 0), step=2, yaw_with=False):
    """Hand-held prop: world-space keys every `step` frames at the hand (upright, glTF-safe)."""
    sc = bpy.context.scene
    for f in list(range(f0, f1, step)) + [f1]:
        sc.frame_set(f)
        o = Vector(off)
        if yaw_with:
            o = Matrix.Rotation(arm.matrix_world.to_euler().z, 3, "Z") @ o
        obj.location = hand(arm, side) + o; obj.keyframe_insert("location", frame=f)
        if yaw_with:
            obj.rotation_euler.z = arm.matrix_world.to_euler().z; obj.keyframe_insert("rotation_euler", frame=f)


def pin(obj, f, loc, rot=None):
    obj.location = loc; obj.keyframe_insert("location", frame=f)
    if rot is not None:
        obj.rotation_euler = rot; obj.keyframe_insert("rotation_euler", frame=f)


def show(obj, f0, f1):
    """Visible only in [f0, f1) via CONSTANT scale keys (set_gltf_visibility) on the prop root."""
    set_gltf_visibility(obj, f0, f1)


def constant(obj):
    from engine.bl52_compat import fcurves_of
    if obj.animation_data and obj.animation_data.action:
        for fc in fcurves_of(obj.animation_data.action, obj):
            for k in fc.keyframe_points:
                k.interpolation = "CONSTANT"


# ================================================================ props
def follow_rot(obj, arm, side, f0, f1, off=(0, 0, 0), rot=(0.0, 0.0), step=2):
    """Hand-held prop with a fixed tilt (rx, ry) that turns with the holder's yaw (glTF-safe world keys)."""
    sc = bpy.context.scene
    for f in list(range(f0, f1, step)) + [f1]:
        sc.frame_set(f)
        yaw = arm.matrix_world.to_euler().z
        obj.location = hand(arm, side) + Matrix.Rotation(yaw, 3, "Z") @ Vector(off)
        obj.rotation_euler = (rot[0], rot[1], yaw)
        obj.keyframe_insert("location", frame=f); obj.keyframe_insert("rotation_euler", frame=f)


def build_umbrella(name, col, open_=True, ribs=8, radius=2.1, shaft=2.7, handle_col="#7A4A26"):
    """8-rib canopy (scalloped dome), slender shaft, curved wooden J-handle. Origin = grip (handle)."""
    root = link(bpy.data.objects.new(name, None))
    cm = mat(f"{name}_Canopy", col, 0.38); sm = mat(f"{name}_Shaft", "#2B2B2E", 0.3, 0.8)
    hm = mat(f"{name}_Handle", handle_col, 0.42)
    me = bpy.data.meshes.new(f"{name}_CanopyMesh"); bm = bmesh.new()
    n = ribs * 4
    if open_:
        top = bm.verts.new((0, 0, shaft + 0.9))
        mid = [bm.verts.new((math.cos(2 * math.pi * i / n) * radius * 0.62, math.sin(2 * math.pi * i / n) * radius * 0.62,
                             shaft + 0.62)) for i in range(n)]
        rim = [bm.verts.new((math.cos(2 * math.pi * i / n) * radius, math.sin(2 * math.pi * i / n) * radius,
                             shaft + 0.05 - (0.22 if i % 4 == 0 else 0.0))) for i in range(n)]
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((top, mid[i], mid[j])); bm.faces.new((mid[i], rim[i], rim[j], mid[j]))
    else:                                                     # furled: slim fabric spindle around the shaft
        top = bm.verts.new((0, 0, shaft + 0.55))
        ring = [bm.verts.new((math.cos(2 * math.pi * i / n) * 0.2, math.sin(2 * math.pi * i / n) * 0.2, shaft * 0.62))
                for i in range(n)]
        bot = bm.verts.new((0, 0, shaft * 0.3))
        for i in range(n):
            j = (i + 1) % n
            bm.faces.new((top, ring[i], ring[j])); bm.faces.new((bot, ring[j], ring[i]))
    bm.to_mesh(me); bm.free()
    can = link(bpy.data.objects.new(f"{name}_Canopy", me)); can.data.materials.append(cm); can.parent = root
    for p in can.data.polygons:
        p.use_smooth = True
    s = cyl(f"{name}_Shaft", 0.04, shaft + 0.75, (0, 0, (shaft + 0.75) / 2 + 0.25), sm, verts=10); s.parent = root
    bpy.ops.mesh.primitive_torus_add(major_radius=0.26, minor_radius=0.075, major_segments=24, minor_segments=10,
                                     location=(0.26, 0, 0.26), rotation=(math.pi / 2, 0, 0))
    j = bpy.context.object; j.name = f"{name}_Handle"; j.data.materials.append(hm); j.parent = root
    bm2 = bmesh.new(); bm2.from_mesh(j.data)                 # keep the lower half only -> wooden J hook
    bmesh.ops.delete(bm2, geom=[v for v in bm2.verts if v.co.y > 0.06], context="VERTS")
    bm2.to_mesh(j.data); bm2.free()
    g = cyl(f"{name}_Grip", 0.07, 0.6, (0, 0, 0.55), hm, verts=12); g.parent = root
    return root


def build_snapped_umbrella(name):
    """Black umbrella snapped in half: two crumpled canopy halves + a shaft broken at an angle, lying in a puddle."""
    root = link(bpy.data.objects.new(name, None))
    cm = mat(f"{name}_Canopy", "#141417", 0.3); sm = mat(f"{name}_Shaft", "#2B2B2E", 0.3, 0.8)
    hm = mat(f"{name}_Handle", "#1B1B1D", 0.4)

    def half(nm, ofs, tilt, flip):
        me = bpy.data.meshes.new(nm); bm = bmesh.new()
        c = bm.verts.new((0, 0, 0.42)); rim = []
        for i in range(11):
            a = math.pi * i / 10 + (math.pi if flip else 0)
            r = 1.35 * (0.75 if i in (3, 4, 7) else 1.0)
            rim.append(bm.verts.new((math.cos(a) * r, math.sin(a) * r, 0.04 + 0.16 * (i % 2))))
        for i in range(10):
            bm.faces.new((c, rim[i], rim[i + 1]))
        bm.to_mesh(me); bm.free()
        o = link(bpy.data.objects.new(nm, me)); o.data.materials.append(cm); o.parent = root
        o.location = ofs; o.rotation_euler = tilt
        return o
    half(f"{name}_HalfA", (0, 0, 0), (0.0, 0.0, 0.0), False)
    half(f"{name}_HalfB", (0.5, -0.9, 0.25), (0.9, 0.2, 0.7), True)            # folded up, clearly separate
    a = cyl(f"{name}_ShaftA", 0.04, 1.4, (0.1, 0.1, 0.3), sm, 8, (0.3, math.pi / 2.6, 0.2)); a.parent = root
    b = cyl(f"{name}_ShaftB", 0.04, 1.2, (1.2, -1.1, 0.12), sm, 8, (0, math.pi / 2, -0.6)); b.parent = root
    bpy.ops.mesh.primitive_torus_add(major_radius=0.22, minor_radius=0.06, location=(1.75, -1.5, 0.1), rotation=(0, 0, 0.4))
    h = bpy.context.object; h.name = f"{name}_Handle"; h.data.materials.append(hm); h.parent = root
    return root


def build_folder(name):
    root = link(bpy.data.objects.new(name, None))
    b = box(f"{name}_Body", (0.95, 0.06, 0.7), (0, 0, 0), mat(f"{name}_Paper", "#E3D29C", 0.85)); b.parent = root
    t = box(f"{name}_Sheet", (0.85, 0.02, 0.62), (0.03, -0.045, 0.02), mat(f"{name}_Sheet", "#F3EEDF", 0.85)); t.parent = root
    t.rotation_euler.y = 0.05
    return root


# ================================================================ sets
def joined_facade(name, parts, mats):
    """One mesh per building: list of (size, loc, mat_index) boxes (keeps the GLB lean)."""
    me = bpy.data.meshes.new(name); bm = bmesh.new()
    uvl = bm.loops.layers.uv.verify()
    for size, loc, mi in parts:
        geom = bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation(loc) @ Matrix.Diagonal((*size, 1.0)))
        for f in {f for v in geom["verts"] for f in v.link_faces}:
            f.material_index = mi
            ax = max(range(3), key=lambda i: abs(f.normal[i])); a, b_ = [i for i in range(3) if i != ax]
            for lp in f.loops:
                lp[uvl].uv = (lp.vert.co[a] * 0.22, lp.vert.co[b_] * 0.22)
    bm.to_mesh(me); bm.free()
    for m in mats:
        me.materials.append(m)
    return link(bpy.data.objects.new(name, me))


def set_01():
    asphalt = tex_mat("WetAsphalt", "asphalt", rough=0.15, color="#25272B")
    box("Street", (70, 60, 0.2), (0, 0, -0.1), asphalt, uv=0.12)
    curb = mat("Curb", "#8C8A86", 0.6)
    walk_m = tex_mat("Sidewalk", "stone_wall", rough=0.3, color="#6E6A66")
    for y in (-11.0, 11.0):
        box(f"Sidewalk{int(y)}", (70, 6, 0.3), (0, y + math.copysign(1, y) * 2, 0.05), walk_m, uv=0.2)
        box(f"Curb{int(y)}", (70, 0.4, 0.32), (0, y - math.copysign(1, y) * 1.0, 0.06), curb)
    stripe = mat("CrosswalkPaint", "#E2E0D8", 0.3)
    for i in range(-4, 5):
        box(f"Zebra{i}", (0.9, 16, 0.02), (i * 1.7, 0, 0.011), stripe)
    puddle = mat("Puddle", "#15181D", 0.02)
    for i, (x, y, sx, sy) in enumerate([(-1.2, 0.6, 2.6, 1.6), (2.8, -3.4, 1.8, 1.1), (-4.5, -2.5, 2.2, 1.4),
                                        (5.5, 3.0, 2.4, 1.2), (0.8, -6.2, 1.6, 1.0), (-3.0, 4.2, 1.8, 1.0)]):
        bpy.ops.mesh.primitive_circle_add(vertices=28, radius=1, fill_type="NGON", location=(x, y, 0.018))
        p = bpy.context.object; p.name = f"Puddle{i}"; p.scale = (sx, sy, 1); p.data.materials.append(puddle)
    brick = tex_mat("Brick", "stone_wall", rough=0.75, color="#8A4A36")      # red-brown masonry facade
    trim = mat("StoneTrim", "#CFC6B8", 0.6)
    glow = mat("WindowGlow", "#3A2E22", 0.25, emit="#FFC27A", strength=2.4)
    dark = mat("WindowDark", "#18222C", 0.1)
    shop = mat("ShopGlow", "#40301E", 0.3, emit="#FFB15C", strength=3.2)
    awn = mat("Awning", "#7A1F24", 0.6)
    for row, (y, s) in enumerate(((18.0, -1), (-18.0, 1))):  # facades face the street from both sides
        for k, (x, w, h) in enumerate([(-24, 10, 18), (-13, 11, 22), (-2, 10, 16), (9, 11, 24), (20, 10, 19)]):
            fy = y + s * 0.0
            parts = [((w, 8, h), (x, y - s * 4, h / 2), 0)]
            for r in range(1, int(h // 3.2)):
                for c in range(int(w // 2.6)):
                    wx = x - w / 2 + 1.4 + c * 2.6; wz = 2.2 + r * 3.2
                    parts += [((1.3, 0.12, 1.8), (wx, fy + s * 0.02, wz), 2 if (r * 7 + c * 3 + k + row) % 3 else 3),
                              ((1.6, 0.3, 0.16), (wx, fy + s * 0.12, wz - 1.0), 1),     # sill
                              ((1.6, 0.18, 0.12), (wx, fy + s * 0.08, wz + 0.98), 1),   # lintel
                              ((0.12, 0.18, 1.9), (wx - 0.72, fy + s * 0.08, wz), 1),
                              ((0.12, 0.18, 1.9), (wx + 0.72, fy + s * 0.08, wz), 1)]
            parts += [((w - 2, 0.12, 2.6), (x, fy + s * 0.03, 1.6), 4), ((w - 1.6, 1.4, 0.15), (x, fy + s * 0.7, 3.2), 5),
                      ((w + 0.3, 0.5, 0.4), (x, fy + s * 0.2, h), 1)]                    # cornice
            joined_facade(f"Bldg{row}_{k}", parts, [brick, trim, glow, dark, shop, awn])
    lamp = ROOT / "assets/props_polyhaven/street_lamp/street_lamp_01_1k.gltf"
    bulb = mat("LampGlow", "#FFE2A8", 0.2, emit="#FFC46B", strength=14.0)
    for i, (x, y) in enumerate([(-7.5, 8.6), (7.5, 8.6), (-7.5, -8.6), (7.5, -8.6)]):
        import_gltf(lamp, (x, y, 0.2), scale=2.2)
        bpy.ops.mesh.primitive_uv_sphere_add(radius=0.34, location=(x, y, 6.9)); g = bpy.context.object
        g.name = f"LampBulb{i}"; g.data.materials.append(bulb)


def set_02():
    x0 = S2
    oak = tex_mat("LobbyFloor", "wood_planks", rough=0.28, color="#C79E6A")    # warm light oak
    box("LobbyFloorSlab", (30, 26, 0.2), (x0, 0, -0.1), oak, uv=0.3)
    cream = mat("LobbyCream", "#F1E8D8", 0.6)
    panel = tex_mat("OakPanel", "wood_planks", rough=0.45, color="#D2AE7C")
    # back wall with a real doorway (x0-4.4 .. x0+0.4, z < 7) so the office shows through the open doors
    box("BackWallL", (10.6, 0.4, 12), (x0 - 9.7, 10.2, 6), cream)
    box("BackWallR", (14.6, 0.4, 12), (x0 + 7.7, 10.2, 6), cream)
    box("BackWallTop", (4.8, 0.4, 5), (x0 - 2.0, 10.2, 9.5), cream)
    box("WainscotL", (10.6, 0.1, 3.2), (x0 - 9.7, 9.96, 1.6), panel, uv=0.3)
    box("WainscotR", (14.6, 0.1, 3.2), (x0 + 7.7, 9.96, 1.6), panel, uv=0.3)
    box("RightWall", (0.4, 26, 12), (x0 + 15, 0, 6), cream)
    box("Ceiling", (30, 26, 0.3), (x0, 0, 12.1), mat("CeilingWhite", "#FAF6EE", 0.7))
    strip = mat("CeilingLight", "#FFFFFF", 0.3, emit="#FFF4E0", strength=4.0)
    for i in range(3):
        box(f"CeilStrip{i}", (14, 0.5, 0.05), (x0, -6 + i * 6, 11.92), strip)
    glass = mat("WindowGlass", "#DCEBFA", 0.1, emit="#FFF6E2", strength=2.2)
    mull = mat("Mullion", "#2A2D31", 0.35, 0.7)
    for i in range(6):
        y = -11 + i * 4.2
        box(f"Glass{i}", (0.1, 3.9, 11.6), (x0 - 15, y, 5.9), glass)
        box(f"Mull{i}", (0.25, 0.25, 12), (x0 - 14.9, y - 2.1, 6), mull)
    wood = tex_mat("BenchWood", "wood_planks", rough=0.45, color="#9C6B3E")
    steel = mat("BrushedSteel", "#A3A9AF", 0.28, 0.9)
    box("BenchSeat", (6.4, 1.6, 0.35), (x0 + 0.4, 0.2, 1.15), wood, uv=0.5)
    for dx in (-2.6, 3.4):
        box(f"BenchLeg{dx}", (0.3, 1.3, 1.0), (x0 + dx, 0.2, 0.5), steel)
    for i, dx in enumerate((7.0, 9.4)):
        box(f"Elevator{i}", (2.2, 0.2, 6.2), (x0 + dx, 9.95, 3.1), steel)
    box("ElevatorFrame", (5.4, 0.3, 6.8), (x0 + 8.2, 10.05, 3.4), mull)
    # THE BOSS frosted sliding doors in the doorway
    frost = mat("FrostedGlass", "#D6E2E8", 0.22, emit="#F2F7FA", strength=0.9)
    box("BossFrameL", (0.3, 0.4, 7.0), (x0 - 4.55, 10.15, 3.5), mull)
    box("BossFrameR", (0.3, 0.4, 7.0), (x0 + 0.55, 10.15, 3.5), mull)
    box("BossFrameTop", (5.4, 0.4, 0.3), (x0 - 2.0, 10.15, 7.05), mull)
    doors = [box(f"BossDoor{i}", (2.4, 0.12, 6.8), (x0 - 2.0 + dx, 9.9, 3.4), frost) for i, dx in enumerate((-1.2, 1.2))]
    gold = mat("BossGold", "#D4A93A", 0.25, 0.9)
    bpy.ops.object.text_add(location=(x0 - 2.0, 9.8, 7.7), rotation=(math.pi / 2, 0, 0))
    t = bpy.context.object; t.name = "BossSign"; t.data.body = "THE BOSS"; t.data.align_x = "CENTER"
    t.data.size = 0.8; t.data.extrude = 0.03
    bpy.ops.object.convert(target="MESH"); t = bpy.context.object; t.data.materials.append(gold)
    # bright, warmly sunlit boss office behind the doors
    ofl = tex_mat("OfficeFloor", "wood_planks", rough=0.3, color="#D9B27C")
    box("OfficeFloor", (16, 12, 0.2), (x0 - 2.0, 16.4, -0.1), ofl, uv=0.3)
    owall = mat("OfficeWall", "#FBF3E4", 0.6, emit="#FFF1DA", strength=0.35)
    box("OfficeWallL", (0.3, 12, 9), (x0 - 10, 16.4, 4.5), owall)
    box("OfficeWallR", (0.3, 12, 9), (x0 + 6, 16.4, 4.5), owall)
    box("OfficeCeiling", (16, 12, 0.3), (x0 - 2.0, 16.4, 9.1), owall)
    sunwin = mat("OfficeWindow", "#FFF4DC", 0.1, emit="#FFE9C2", strength=4.5)
    box("OfficeWindowWall", (16, 0.2, 9), (x0 - 2.0, 22.4, 4.5), sunwin)
    for i in range(5):
        box(f"OfficeMull{i}", (0.2, 0.3, 9), (x0 - 9.0 + i * 3.5, 22.2, 4.5), mull)
    desk = tex_mat("DeskWood", "wood_planks", rough=0.35, color="#8A5A34")
    box("BossDesk", (5.0, 2.2, 0.25), (x0 - 2.0, 18.2, 2.4), desk); box("BossDeskBase", (4.6, 1.8, 2.2), (x0 - 2.0, 18.2, 1.15), desk)
    box("BossChair", (1.6, 1.6, 2.8), (x0 - 2.0, 20.0, 1.4), mat("ChairLeather", "#2D2A2A", 0.4))
    pot = mat("Pot", "#3A3A3C", 0.5); leaf = mat("Leaf", "#3E7A3A", 0.55); stem = mat("Stem", "#5A4630", 0.7)
    for i, (x, y) in enumerate([(x0 - 11, 7.5), (x0 + 12, 7.5), (x0 - 8.5, 20.5)]):
        cyl(f"Pot{i}", 0.8, 1.4, (x, y, 0.7), pot)
        cyl(f"Stem{i}", 0.08, 2.4, (x, y, 2.2), stem, verts=8)
        for k, (dx, dy, dz, r) in enumerate([(0, 0, 3.6, 0.9), (0.6, 0.2, 3.0, 0.7), (-0.5, -0.3, 3.1, 0.7), (0.1, 0.5, 4.2, 0.6)]):
            bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=r, location=(x + dx, y + dy, dz))
            o = bpy.context.object; o.name = f"Leaves{i}_{k}"; o.data.materials.append(leaf)
    # Leo's wet sneakers: little puddle + droplets under his seat spot
    wet = mat("FloorWet", "#3A2A1C", 0.03)
    for i, (dx, dy, r) in enumerate([(-0.4, -1.5, 0.55), (0.45, -1.4, 0.4), (0.0, -1.95, 0.25), (-0.8, -1.95, 0.15)]):
        bpy.ops.mesh.primitive_circle_add(vertices=20, radius=r, fill_type="NGON", location=(x0 - 1.0 + dx, dy, 0.012))
        o = bpy.context.object; o.name = f"WetDrip{i}"; o.data.materials.append(wet)
    return doors


def add_rain(f_show, f_hide):
    """3 staggered streak layers pouring down continuously (looping Z fall); scale-0 hidden from f_hide."""
    import random
    from engine.bl52_compat import fcurves_of
    rnd = random.Random(21)
    m = mat("RainMat", "#D8E4F0", 0.2); b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Alpha"].default_value = 0.25; m.surface_render_method = "BLENDED"
    layers = []
    for li, (period, length) in enumerate(((11, 0.9), (14, 0.75), (17, 0.6))):
        me = bpy.data.meshes.new(f"RainStreaks{li}_Mesh"); bm = bmesh.new()
        for _ in range(520):
            x, y, z = rnd.uniform(-16, 16), rnd.uniform(-16, 14), rnd.uniform(0.0, 14.0)
            for dz in (0.0, 14.0):                            # two stacked copies -> seamless loop when shifted by 14
                bmesh.ops.create_cube(bm, size=1.0, matrix=Matrix.Translation((x, y, z + dz)) @
                                      Matrix.Diagonal((0.013, 0.013, length, 1.0)))
        bm.to_mesh(me); bm.free()
        o = link(bpy.data.objects.new(f"RainStreaks{li}", me)); o.data.materials.append(m); o.visible_shadow = False
        ph = li * 4                                           # stagger the layers
        o.location.z = 0.0; o.keyframe_insert("location", index=2, frame=-ph)
        o.location.z = -14.0; o.keyframe_insert("location", index=2, frame=period - ph)
        for fc in fcurves_of(o.animation_data.action, o):
            if fc.data_path == "location":
                for k in fc.keyframe_points:
                    k.interpolation = "LINEAR"
                fc.modifiers.new("CYCLES")
        show(o, f_show, f_hide)
        layers.append(o)
    return layers


# ================================================================ world (per act)
HDRI = {1: ROOT / "assets/hdri/storm_overcast.exr",          # Poly Haven overcast_soil_puresky (2K)
        2: ROOT / "assets/hdri/morning_sunrise.exr"}         # Poly Haven spruit_sunrise (2K)
ACT_LOOK = {1: dict(strength=0.32, sun=(1.0, (0.78, 0.84, 1.0), (52, 0, -30)), exposure=0.0),
            2: dict(strength=1.2, sun=(3.6, (1.0, 0.88, 0.7), (58, 0, 62)), exposure=0.0)}


def build_world():
    sc = bpy.context.scene
    w = bpy.data.worlds.new("Ep021World"); sc.world = w; w.use_nodes = True
    nt = w.node_tree; nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld"); bg = nt.nodes.new("ShaderNodeBackground")
    env = nt.nodes.new("ShaderNodeTexEnvironment"); env.name = "EP_ENV"
    nt.links.new(env.outputs["Color"], bg.inputs["Color"]); nt.links.new(bg.outputs["Background"], out.inputs["Surface"])
    imgs = {k: bpy.data.images.load(str(p), check_existing=True) for k, p in HDRI.items()}
    sun = link(bpy.data.objects.new("KeySun", bpy.data.lights.new("KeySun", "SUN")))
    sc.view_settings.view_transform = "AgX"

    def apply(scene, *_):                                       # HDRI/sun/exposure follow the act (Blender + exporter sampling)
        act = 1 if scene.frame_current < F_SET2 else 2
        lk = ACT_LOOK[act]
        if env.image is not imgs[act]:
            env.image = imgs[act]
        bg.inputs["Strength"].default_value = lk["strength"]
        e, col, rot = lk["sun"]
        sun.data.energy, sun.data.color = e, col
        sun.rotation_euler = tuple(math.radians(a) for a in rot)
        scene.view_settings.exposure = lk["exposure"]
    bpy.app.handlers.frame_change_pre.append(apply)
    apply(sc)


def install_face_handler():
    """Blender renders read the decal tracks too (Three.js reads them from the manifest)."""
    from engine.gltf_r6_rig_v11 import apply_face_decal_uv_for_frame
    decals = [o for o in bpy.data.objects if o.name.startswith("FaceDecal_")]

    def faces_now(scene, *_):
        for d in decals:
            apply_face_decal_uv_for_frame(d, scene.frame_current)
    bpy.app.handlers.frame_change_post.append(faces_now)


# ================================================================ cameras
def camera(sid, p0, t0, p1, t1, lens=35, mid=None):
    f0, f1 = fr(sid)
    cam = link(bpy.data.objects.new(f"Cam{sid:02d}", bpy.data.cameras.new(f"Cam{sid:02d}")))
    tgt = link(bpy.data.objects.new(f"Cam{sid:02d}_tgt", None))
    cam.data.lens, cam.data.clip_start, cam.data.clip_end = lens, 0.1, 600
    c = cam.constraints.new("TRACK_TO"); c.target, c.track_axis, c.up_axis = tgt, "TRACK_NEGATIVE_Z", "UP_Y"
    mids = mid if isinstance(mid, list) else ([mid] if mid else [])
    keys = [(f0, p0, t0)] + mids + [(f1, p1, t1)]
    for f, p, t in keys:
        cam.location = p; cam.keyframe_insert("location", frame=f)
        tgt.location = t; tgt.keyframe_insert("location", frame=f)
    bpy.context.scene.timeline_markers.new(f"S{sid:02d}", frame=f0).camera = cam
    return cam


def lerp2(a, b, t):
    return (a[0] + (b[0] - a[0]) * t, a[1] + (b[1] - a[1]) * t)


# ================================================================ shots
def build():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    sc = bpy.context.scene
    sc.render.fps = STORY["fps"]; sc.frame_start, sc.frame_end = 0, TOTAL - 1
    sc.render.resolution_x, sc.render.resolution_y = 1080, 1920
    sc.render.engine = "BLENDER_EEVEE"; sc.render.use_motion_blur = False

    leo = make_actor("Leo", "017_Chloe_shirt_v2.png", "021_Leo_pants_navy.png", "short_wavy_brown")
    vic = make_actor("Victor", "021_Victor_shirt_suit.png", "021_Victor_pants_suit.png", "brown_bun")
    cla = make_actor("Clara", "021_Clara_shirt_raincoat.png", "021_Clara_pants_raincoat.png", "vintage_50s_brown", "#B8BDC4")
    boss = make_actor("ClaraBoss", "021_Clara_shirt_blazer.png", "021_Clara_pants_blazer.png", "vintage_50s_brown", "#B8BDC4")
    for a in (leo, vic, cla, boss):
        park(a, 0); pose(a, 0, "idle")

    set_01(); doors = set_02(); build_world()
    add_rain(0, F_SET2)

    y_open = build_umbrella("YellowUmbrellaOpen", "#FFD000", open_=True)
    y_shut = build_umbrella("YellowUmbrellaClosed", "#FFD000", open_=False)
    b_open = build_umbrella("BlackUmbrella", "#151518", open_=True, radius=1.6, shaft=2.4, handle_col="#1B1B1D")
    b_snap = build_snapped_umbrella("BlackUmbrellaSnapped")
    folder = build_folder("PaperFolder")
    for p in (y_open, y_shut, b_open, b_snap, folder):
        pin(p, 0, PARK)

    # Starter rig signs (verified 2026-12-16): Upperarm X+ = forward; R: Z+ = hand inward, L: Z- = hand inward
    sit_z = -AL.SIT_DROP
    rest = {"Upperarm.R": (3.0, 0.0, 6.0), "Upperarm.L": (3.0, 0.0, -6.0)}               # arms close to the torso
    hold_up = {**rest, "Upperarm.R": (62.0, 0.0, 14.0)}                                 # umbrella grip at chest
    shiver = {"Upperarm.R": (60.0, 0.0, 36.0), "Upperarm.L": (54.0, 0.0, -36.0)}        # arms hugged across the chest
    lap = {"Upperarm.R": (24.0, 0.0, 8.0), "Upperarm.L": (24.0, 0.0, -8.0)}             # both hands on the folder in the lap
    hunch = {"Uppertorso": (-12.0, 0.0, 0.0), "Head": (-14.0, 0.0, 0.0)}
    point_down = {"Upperarm.R": (40.0, 0.0, -18.0), "Uppertorso": (8.0, 0.0, -10.0), "Head": (-10.0, 0.0, -14.0)}
    shake = {**rest, "Upperarm.R": (84.0, 0.0, 4.0)}                                    # right hand out for a handshake
    show_umb = {**rest, "Upperarm.R": (128.0, 0.0, -8.0)}                                # holds the umbrella up in front
    gesture_out = {**rest, "Upperarm.R": (70.0, 0.0, -48.0)}                            # points the way out / in
    fold_L = {"Upperarm.L": (34.0, 0.0, -10.0)}                                         # folder held in the left hand

    def stand_hold(a, f0, f1, xy, to, extra=None, face_name=None):
        place(a, f0, xy, face_to=to); place(a, f1, xy, face_to=to)
        pose(a, f0, "idle", extra or rest); pose(a, f1, "idle", extra or rest)
        if face_name:
            face(a, f0, face_name)

    # ---- 01 Victor hurries toward camera through the rain, glances at his gold watch mid-stride
    f0, f1 = fr(1); A, B = (0.6, 9.0), (0.4, -1.5); g0, g1 = f0 + 58, f0 + 96
    walk(vic, [A, lerp2(A, B, (g0 - f0) / (f1 - f0))], f0, g0, period=12, leg=46, arm_deg=34, bob=0.16, lean=8)
    walk(vic, [lerp2(A, B, (g0 - f0) / (f1 - f0)), lerp2(A, B, (g1 - f0) / (f1 - f0))], g0, g1, period=12, leg=46,
         arm_deg=30, bob=0.16, lean=8, extra={"Upperarm.L": (78.0, 0.0, -40.0), "Head": (-24.0, 0.0, -14.0)})
    walk(vic, [lerp2(A, B, (g1 - f0) / (f1 - f0)), B], g1, f1, period=12, leg=46, arm_deg=34, bob=0.16, lean=8)
    walk(cla, [(-6.5, 5.5), (-4.0, 3.2)], f0, f1, period=18, leg=22, arm_deg=8, bob=0.06, extra=hold_up)
    face(vic, f0, "annoyed_frown"); face(cla, f0, "gentle_warm_smile")
    camera(1, (0.6, -12.5, 3.6), (-1.4, 2.4, 3.3), (0.2, -8.8, 3.4), (-1.0, -0.6, 3.3), lens=30)

    # ---- 02 shoulder bump: Clara stumbles, her umbrella snaps into the puddle; Victor carries on (wide 3/4)
    f0, f1 = fr(2); hit = f0 + 50
    walk(vic, [(1.8, 4.0), (-0.4, 0.8), (0.4, -3.6)], f0, f1, period=12, leg=46, arm_deg=34, bob=0.16, lean=8)
    place(cla, f0, (-1.4, 0.9), face_to=(1.8, -1.0)); pose(cla, f0, "idle", hold_up)
    place(cla, hit - 2, (-1.4, 0.9)); pose(cla, hit - 2, "idle", hold_up)
    AL.pose_with_anticipation(cla, "shock_recoil", hit + 4, antic_frames=3, settle_frames=4, base_pose="idle")
    place(cla, hit + 10, (-2.2, 1.7)); place(cla, f1, (-2.2, 1.7)); pose(cla, f1, "shock_recoil")
    face(vic, f0, "annoyed_frown"); face(vic, hit, "angry_open_mid")
    face(cla, f0, "gentle_warm_smile"); face(cla, hit, "shocked_round_o")
    camera(2, (-10.0, -5.0, 4.0), (-0.8, 0.6, 2.6), (-9.6, -4.6, 3.9), (-0.9, 0.4, 2.5), lens=26)

    # ---- 03 "He did not even say sorry." Victor walks away (back turned) behind shivering Clara
    f0, f1 = fr(3)
    walk(vic, [(1.2, -3.6), (3.2, -8.2)], f0, f1, period=12, leg=46, arm_deg=34, bob=0.16, lean=8)
    place(cla, f0, (-2.2, 1.7), face_to=(1.0, 7.0)); place(cla, f1, (-2.2, 1.7), face_to=(1.0, 7.0))
    for i, f in enumerate(range(f0, f1 + 1, 6)):
        pose(cla, f, "idle", {**shiver, "Uppertorso": (-8.0, 0.0, 3.0 * (1 if i % 2 else -1)), "Head": (-6.0, 0.0, 0.0)})
    face(vic, f0, "smug_smirk"); face(cla, f0, "sad_teary_eyes")
    camera(3, (1.4, 7.2, 3.4), (-1.9, -5.0, 2.6), (1.2, 6.8, 3.3), (-1.7, -5.4, 2.6), lens=22)

    # ---- 04 Leo puts the yellow umbrella's J-handle into Clara's hands (3/4 front on both faces)
    f0, f1 = fr(4); give = f0 + 120
    walk(leo, [(5.5, -4.0), (0.1, 0.0)], f0, f0 + 70, period=14, arm_deg=30, extra=hold_up)
    stand_hold(leo, f0 + 70, f1, (0.1, 0.0), (-2.8, -2.0), hold_up)
    AL.pose_with_anticipation(leo, {**hold_up, "Upperarm.R": (82.0, 0.0, 22.0)}, give, antic_frames=5, settle_frames=4,
                              base_pose={**AL.POSE_V11["idle"], **hold_up})
    pose(leo, give + 22, "idle", rest); pose(leo, f1, "idle", rest)
    place(cla, f0, (-2.2, 1.7), face_to=(0.6, -2.6)); place(cla, f1, (-2.2, 1.7), face_to=(0.6, -2.6))
    pose(cla, f0, "idle", shiver); pose(cla, give - 6, "idle", shiver)
    AL.pose_with_anticipation(cla, {**AL.POSE_V11["idle"], **hold_up}, give + 6, antic_frames=3, settle_frames=3,
                              base_pose={**AL.POSE_V11["idle"], **shiver})
    pose(cla, f1, "idle", hold_up)
    face(leo, f0, "happy_wide_smile"); face(cla, f0, "sad_teary_eyes"); face(cla, give, "touched_grateful_smile")
    camera(4, (-1.2, -8.4, 3.3), (-1.0, 0.8, 3.4), (-1.0, -7.6, 3.3), (-1.0, 0.8, 3.5), lens=28)

    # ---- 05 Leo runs home in the pouring rain (camera pans right with him); Clara watches under the umbrella
    f0, f1 = fr(5)
    walk(leo, [(0.1, 0.0), (5.6, -3.4)], f0, f1, period=11, leg=50, arm_deg=40, bob=0.18, lean=10,
         extra={"Upperarm.L": (24.0, 0.0, 140.0)})
    stand_hold(cla, f0, f1, (-2.2, 1.7), (3.0, -3.0), hold_up, "touched_grateful_smile")
    face(leo, f0, "happy_wide_smile")
    camera(5, (-4.6, -10.4, 3.4), (-0.4, -0.2, 3.0), (-2.4, -10.8, 3.4), (3.4, -2.6, 2.9), lens=24)

    # ---- props, act 1
    f0, hit = fr(1)[0], fr(2)[0] + 50
    follow(b_open, cla, "R", f0, hit, off=(0, 0, -0.45))
    pin(b_open, hit + 1, PARK)
    pin(b_snap, hit + 6, (-1.1, 0.0, 0.02), (0, 0, 0.5)); pin(b_snap, F_SET2, PARK)
    give = fr(4)[0] + 120
    follow(y_open, leo, "R", fr(4)[0], give, off=(0, 0, -0.45))
    follow(y_open, cla, "R", give + 1, fr(5)[1], off=(0, 0, -0.45))
    pin(y_open, F_SET2, PARK)
    park(cla, F_SET2)

    # ---- 06 "His shirt and shoes were still wet." full-body seated: folder in his lap, wet sneakers + drips
    seat, vseat = (S2 - 1.0, 0.0), (S2 + 2.6, 0.0)
    f0, f1 = fr(6)
    place(leo, f0, seat, yaw=math.pi, z=sit_z); place(leo, f1, seat, yaw=math.pi, z=sit_z)
    for i, f in enumerate(range(f0, f1 + 1, 40)):
        pose(leo, f, "sit", {**lap, "Head": (-6.0, 0.0, 6.0 if i % 2 else -6.0)})
    face(leo, f0, "nervous_hopeful")
    camera(6, (S2 - 1.0, -11.0, 2.8), (S2 - 1.0, 0.0, 1.7), (S2 - 1.0, -9.4, 2.7), (S2 - 1.0, 0.0, 1.8), lens=30)

    # ---- 07 Victor walks in from the elevator dry and clean, sits (clean gap), points at the wet sneakers, laughs
    f0, f1 = fr(7); sit_at = f0 + 75
    walk(vic, [(S2 + 8.2, 8.6), (S2 + 4.4, 2.4), (S2 + 2.6, 0.9)], f0, sit_at - 6, period=14, arm_deg=24)
    place(vic, sit_at, vseat, yaw=math.pi, z=sit_z); place(vic, f1, vseat, yaw=math.pi, z=sit_z)
    pose(vic, sit_at, "sit", rest)
    AL.pose_with_anticipation(vic, {**AL.POSE_V11["sit"], **point_down}, sit_at + 26, base_pose="sit", apply_root_drop=False)
    for i, f in enumerate(range(sit_at + 36, f1, 12)):
        pose(vic, f, "sit", {**point_down, "Uppertorso": (14.0 if i % 2 else 4.0, 0.0, -10.0)})
    pose(vic, f1, "sit", point_down)
    place(leo, f0, seat, yaw=math.pi, z=sit_z); place(leo, f1, seat, yaw=math.pi, z=sit_z)
    pose(leo, f0, "sit", lap); pose(leo, sit_at + 30, "sit", {**lap, **hunch}); pose(leo, f1, "sit", {**lap, **hunch})
    face(vic, f0, "smug_smirk"); face(vic, sit_at + 20, "laughing_mock_open")
    face(leo, f0, "nervous_hopeful"); face(leo, sit_at + 30, "hurt_embarrassed")
    camera(7, (S2 + 2.4, -9.6, 3.2), (S2 + 3.6, 3.0, 2.6), (S2 + 0.8, -8.6, 2.9), (S2 + 0.8, 0.0, 1.9), lens=26,
           mid=(sit_at, (S2 + 1.2, -9.0, 3.0), (S2 + 1.2, 0.0, 2.0)))

    # ---- 08 "Leo stayed quiet and looked at the floor."
    f0, f1 = fr(8)
    for a, xy in ((leo, seat), (vic, vseat)):
        place(a, f0, xy, yaw=math.pi, z=sit_z); place(a, f1, xy, yaw=math.pi, z=sit_z)
    pose(leo, f0, "sit", {**lap, "Uppertorso": (-10.0, 0.0, 0.0), "Head": (-30.0, 0.0, 0.0)})
    pose(leo, f1, "sit", {**lap, "Uppertorso": (-10.0, 0.0, 0.0), "Head": (-30.0, 0.0, 0.0)})
    pose(vic, f0, "sit", {**rest, "Uppertorso": (12.0, 0.0, 0.0)}); pose(vic, f1, "sit", {**rest, "Uppertorso": (12.0, 0.0, 0.0)})
    face(leo, f0, "defeated_frown"); face(vic, f0, "smug_smirk")
    camera(8, (S2 - 1.6, -6.0, 3.4), (S2 - 1.0, 0.0, 2.2), (S2 - 1.4, -5.4, 3.3), (S2 - 1.0, 0.0, 2.2), lens=38)

    # ---- 09 "Then the big boss door opened..." doors slide, Victor jumps up hand out and freezes (unblocked)
    f0, f1 = fr(9); door = f0 + 18
    for i, d in enumerate(doors):
        x, y, z = d.location
        pin(d, f0, (x, y, z)); pin(d, door, (x, y, z)); pin(d, door + 24, (x + (-2.3 if i == 0 else 2.3), y, z))
    bstop = (S2 - 1.8, 7.2)
    walk(boss, [(S2 - 2.0, 12.0), bstop], door + 8, f0 + 110, period=16, leg=28, arm_deg=10, bob=0.05)
    stand_hold(boss, f0 + 110, f1, bstop, (S2 + 2.6, 2.4), rest)
    stand = f0 + 34; vstand = (S2 + 2.6, 2.4)
    place(vic, f0, vseat, yaw=math.pi, z=sit_z); pose(vic, f0, "sit", rest)
    place(vic, stand, vstand, face_to=(S2 - 1.8, 8.6)); place(vic, f1, vstand, face_to=(S2 - 1.8, 8.6))
    pose(vic, stand, "idle", rest)
    AL.pose_with_anticipation(vic, {**AL.POSE_V11["idle"], **shake}, stand + 18, base_pose="idle")
    pose(vic, f1, "idle", shake)
    place(leo, f0, seat, yaw=math.pi, z=sit_z); pose(leo, f0, "sit", lap)
    stand_hold(leo, stand + 16, f1, (S2 - 1.4, 1.2), (S2 - 1.8, 8.6), fold_L)
    face(vic, f0, "smug_smirk"); face(vic, door + 40, "shocked_round_o")
    face(leo, f0, "sad_determined"); face(leo, door + 40, "surprised_happy"); face(boss, door, "calm_authority_smile")
    camera(9, (S2 + 1.2, -3.6, 4.2), (S2 - 2.0, 9.6, 4.0), (S2 + 3.8, 8.4, 3.8), (S2 + 1.6, 3.0, 3.1), lens=24,
           mid=[(door + 30, (S2 + 1.2, -3.6, 4.2), (S2 - 2.0, 9.6, 4.0)), (door + 66, (S2 + 8.0, 0.5, 4.0), (S2 - 1.0, 7.0, 3.2))])

    # ---- 10 "The boss was the old lady from the rain... holding Leo's yellow umbrella." clean hero shot
    f0, f1 = fr(10); bxy = (S2 - 2.0, 8.0)
    place(boss, f0, bstop, face_to=(S2 - 1.2, 2.0)); walk(boss, [bstop, bxy], f0, f0 + 20, period=16, leg=20, arm_deg=8)
    stand_hold(boss, f0 + 20, f1, bxy, (S2 - 1.2, 2.0), rest)
    AL.pose_with_anticipation(boss, {**AL.POSE_V11["idle"], **show_umb}, f0 + 50, base_pose="idle")
    pose(boss, f1, "idle", show_umb)
    stand_hold(vic, f0, f1, vstand, (S2 - 1.8, 8.6), shake)
    pose(vic, f0 + 20, "idle", {**shake, "Uppertorso": (10.0, 0.0, 0.0)})
    stand_hold(leo, f0, f1, (S2 - 1.4, 1.2), (S2 - 1.8, 8.6), fold_L)
    face(boss, f0, "warm_proud_smile"); face(vic, f0, "shocked_round_o"); face(leo, f0, "surprised_happy")
    camera(10, (S2 - 1.6, 2.6, 4.2), (S2 - 2.0, 8.0, 4.0), (S2 - 1.6, 3.2, 4.3), (S2 - 2.0, 8.0, 4.2), lens=26)

    # ---- 11 staged IN FRONT of the bench (bench stays behind everyone); Leo + Victor step forward at the cut
    f0, f1 = fr(11); split = round(64.265 * 30); hand_off = round(62.4 * 30)
    lxy, vxy, cxy = (S2 - 1.8, -2.2), (S2 + 3.0, -1.6), (S2 + 0.3, -2.0)
    # 11A walks past Victor's ignored hand, smiles at Leo, hands him the umbrella ("You forgot this last night.")
    walk(boss, [bxy, (S2 - 3.8, 4.0), (S2 - 3.8, -1.2), cxy], f0, f0 + 66, period=16, leg=30, arm_deg=8, bob=0.05)
    place(boss, f0 + 66, cxy, face_to=(S2 - 2.4, -4.6)); place(boss, split - 1, cxy, face_to=(S2 - 2.4, -4.6))
    pose(boss, f0 + 66, "idle", rest)
    AL.pose_with_anticipation(boss, "give_prop", hand_off, base_pose="idle"); pose(boss, hand_off + 20, "idle", rest)
    stand_hold(leo, f0, f1, lxy, (S2 + 0.8, -4.8), fold_L)
    AL.pose_with_anticipation(leo, {**AL.POSE_V11["idle"], **fold_L, "Upperarm.R": (80.0, 0.0, 10.0)}, hand_off + 4,
                              base_pose={**AL.POSE_V11["idle"], **fold_L})
    pose(leo, hand_off + 26, "idle", {**fold_L, "Upperarm.R": (30.0, 0.0, 8.0)}); pose(leo, f1, "idle", {**fold_L, "Upperarm.R": (30.0, 0.0, 8.0)})
    stand_hold(vic, f0, split - 1, vxy, (S2 - 2.4, 2.0), shake)
    face(boss, f0, "calm_authority_smile"); face(boss, round(60.43 * 30), "happy_wide_smile")
    face(leo, f0, "surprised_happy"); face(leo, hand_off, "happy_wide_smile"); face(vic, f0, "shocked_round_o")
    # 11B "You can go home. The real test was in the rain." firm face, gestures to the elevator; Victor slumps off
    place(boss, split, cxy, face_to=(vxy[0], vxy[1] - 1.5)); place(boss, f1, cxy, face_to=(vxy[0], vxy[1] - 1.5))
    pose(boss, split, "idle", rest)
    AL.pose_with_anticipation(boss, {**AL.POSE_V11["idle"], **gesture_out}, split + 40, base_pose="idle")
    pose(boss, f1, "idle", gesture_out)
    place(vic, split, vxy, face_to=cxy); pose(vic, split, "idle", rest)
    place(vic, split + 50, vxy, face_to=(S2 + 5.4, 1.0)); pose(vic, split + 50, "idle", {**rest, **hunch})
    walk(vic, [vxy, (S2 + 5.4, 1.0), (S2 + 7.6, 8.4)], split + 56, f1, period=18, leg=24, arm_deg=8, bob=0.05,
         extra={**rest, **hunch, "Head": (-26.0, 0.0, 0.0)})
    face(boss, split, "firm_calm"); face(vic, split, "shocked_round_o"); face(vic, split + 30, "defeated_frown")
    camera(11, (S2 - 0.2, -11.6, 4.0), (S2 - 0.4, -1.8, 2.9), (S2 + 1.6, -11.8, 4.2), (S2 + 3.0, 0.0, 2.9), lens=28,
           mid=(split, (S2 + 0.2, -11.6, 4.0), (S2 + 0.6, -1.8, 2.9)))

    # ---- 12 "They open for a kind heart." Clara in the bright doorway welcomes Leo in with his yellow umbrella
    f0, f1 = fr(12); dxy = (S2 - 2.9, 11.2)
    walk(boss, [cxy, (S2 - 3.8, -1.2), (S2 - 3.8, 4.0), dxy], f0, f0 + 64, period=16, leg=30, arm_deg=8, bob=0.05)
    stand_hold(boss, f0 + 64, f1, dxy, (S2 - 1.0, 4.0), rest)
    AL.pose_with_anticipation(boss, {**AL.POSE_V11["idle"], "Upperarm.L": (66.0, 0.0, 44.0)}, f0 + 84, base_pose="idle")
    pose(boss, f1, "idle", {"Upperarm.L": (66.0, 0.0, 44.0)})
    place(leo, f0, lxy, face_to=(S2 - 3.8, -1.2)); place(leo, f0 + 24, lxy, face_to=(S2 - 3.8, -1.2))
    walk(leo, [lxy, (S2 - 3.8, -1.0), (S2 - 3.6, 3.6), (S2 - 1.2, 8.0), (S2 - 1.0, 12.6)], f0 + 26, f1, period=12,
         arm_deg=20, extra={**fold_L, "Upperarm.R": (30.0, 0.0, 8.0)})
    park(vic, f0)
    face(boss, f0, "happy_wide_smile"); face(leo, f0, "happy_wide_smile")
    camera(12, (S2 + 0.8, -6.4, 4.2), (S2 - 2.2, 4.0, 3.0), (S2 + 0.4, -3.4, 4.4), (S2 - 2.0, 10.8, 3.4), lens=28)

    # ---- props, act 2: folder in his lap (6-8), in his left hand (9-12); closed umbrella boss -> Leo
    lapxy = (S2 - 1.0, -0.95, 1.12)
    pin(folder, F_SET2, lapxy, (math.radians(78), 0, 0)); pin(folder, fr(9)[0] + 49, lapxy, (math.radians(78), 0, 0))
    follow_rot(folder, leo, "L", fr(9)[0] + 50, fr(12)[1], off=(0.0, 0.0, 0.25), rot=(0.0, 0.0), step=3)
    umb_hang = (math.pi + 0.38, 0.0)                       # handle up in the hand, tip down, angled out
    door = fr(9)[0] + 18
    pin(y_shut, door + 7, PARK)
    follow_rot(y_shut, boss, "R", door + 8, fr(11)[0] + 74, off=(0.0, 0.0, 0.15), rot=umb_hang)
    hand_off = round(62.4 * 30)
    follow_rot(y_shut, boss, "R", fr(11)[0] + 75, hand_off, off=(0.0, 0.0, 0.15), rot=umb_hang)
    follow_rot(y_shut, leo, "R", hand_off + 1, fr(12)[1], off=(0.0, 0.0, 0.15), rot=umb_hang)

    park(boss, 0); park(vic, fr(4)[0]); park(leo, 0); place(leo, fr(4)[0], (5.5, -4.0), face_to=(0.1, 0.0))
    place(vic, fr(7)[0], (S2 + 8.2, 8.6), face_to=(S2 + 4.4, 2.4))
    from engine.bl52_compat import fcurves_of
    for a in (cla, boss, vic, leo, y_open, y_shut, b_open, b_snap, folder):
        fcs = [fc for fc in fcurves_of(a.animation_data.action, a) if fc.data_path == "location"]
        zfc = next(fc for fc in fcs if fc.array_index == 2)
        zk = sorted(zfc.keyframe_points, key=lambda k: k.co.x)
        jumps = {zk[i].co.x for i in range(len(zk) - 1) if abs(zk[i + 1].co.y - zk[i].co.y) > 100}
        for fc in fcs:                                        # park <-> stage jumps are instant (no slide across a cut)
            for k in fc.keyframe_points:
                if k.co.x in jumps:
                    k.interpolation = "CONSTANT"
    install_face_handler()
    return dict(leo=leo, vic=vic, cla=cla, boss=boss)


def main():
    argv = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    build()
    sc = bpy.context.scene
    for o in bpy.data.objects:                               # camera keys on cut frames must not ease across the cut
        if o.name.startswith("Cam") and o.animation_data and o.animation_data.action:
            from engine.bl52_compat import fcurves_of
            for fc in fcurves_of(o.animation_data.action, o):
                for k in fc.keyframe_points:
                    k.interpolation = "LINEAR"
    (EP / "renders").mkdir(exist_ok=True)
    acts = {"acts": [{"name": "set_01_rainy_crosswalk", "start_frame": 0, "end_frame": F_SET2 - 1},
                     {"name": "set_02_office_waiting_room", "start_frame": F_SET2, "end_frame": TOTAL - 1}]}
    acts_path = EP / "v11_export" / "acts.json"; acts_path.parent.mkdir(exist_ok=True)
    acts_path.write_text(json.dumps(acts, indent=1), encoding="utf-8")
    # Export contract: decal mesh UVs sit on cell (0,0) and Three.js offsets from there, so the Blender-side face
    # handler must not rewrite UVs while the exporter steps frames.
    from engine.gltf_r6_rig_v11 import reset_face_decal_uv_origin
    face_handlers = [h for h in bpy.app.handlers.frame_change_post if h.__name__ == "faces_now"]
    for h in face_handlers:
        bpy.app.handlers.frame_change_post.remove(h)
    for d in [o for o in bpy.data.objects if o.name.startswith("FaceDecal_")]:
        reset_face_decal_uv_origin(d)
    bpy.ops.wm.save_as_mainfile(filepath=str(EP / "renders" / "ep021.blend"))
    export_scene_to_v11(sc, EP / "v11_export", compiled_path=str(acts_path), glb_name="ep021_v11.glb", strip_lights=True)
    print("EP021_BUILD_OK", len(SHOTS), "shots", TOTAL, "frames", flush=True)
    bpy.app.handlers.frame_change_post.extend(face_handlers)
    if "--refs" in argv:
        out = EP / "qa" / "gate05_blender"; out.mkdir(parents=True, exist_ok=True)
        sc.render.resolution_x, sc.render.resolution_y = 540, 960; sc.eevee.taa_render_samples = 8
        sc.render.image_settings.file_format = "JPEG"
        for sid, s in SHOTS.items():
            f = (s["start_frame"] + s["end_frame"]) // 2
            sc.frame_set(f); sc.render.filepath = str(out / f"s{sid:02d}_f{f:04d}.jpg")
            bpy.ops.render.render(write_still=True)
            print("REF", sid, f, flush=True)


if __name__ == "__main__":
    main()
