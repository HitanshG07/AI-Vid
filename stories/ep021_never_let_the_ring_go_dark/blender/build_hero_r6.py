"""ep021 Hero Pure-R6 cast (run inside Blender 5.2.5; imported by animate_shots.py).

Base = official Starter Blocky R6 rig (beveled cylindrical head, 2x1x2 torso, 1x1x2 limbs) via engine.rig_helpers.
Plastic: Roughness 0.34 / Coat 0.20 / Specular 0.50. Clothing: real 585x559 templates painted per character into
blender/outfits/<id>/. Faces: assets/r6_decal_faces_v1 atlas, Mapping.Location keyed CONSTANT only.
Standalone:  blender -b --factory-startup --python build_hero_r6.py -- out.blend   (cast lineup scene)
"""
import json
import math
import os
import sys
from pathlib import Path

import bpy
from mathutils import Vector

EP = Path(__file__).resolve().parents[1]
ROOT = EP.parents[1]
sys.path.insert(0, str(ROOT))
from engine import rig_helpers as rig                       # noqa: E402
from engine import lighting_helpers as lh                   # noqa: E402
from engine.bl52_compat import fcurves_of                   # noqa: E402

FACE_DIR = ROOT / "assets" / "r6_decal_faces_v1"
ATLAS = FACE_DIR / "r6_decal_atlas_8x6.png"
FACES = json.loads((FACE_DIR / "manifest.json").read_text(encoding="utf-8"))["faces"]
HAIR = ROOT / "assets" / "hair"
OUT18 = ROOT / "assets" / "outfits"


def hexc(h):
    h = h.lstrip("#")
    return tuple(int(h[i:i + 2], 16) / 255 for i in (0, 2, 4))


lin = rig.srgb_to_linear
SKIN = hexc("#F2C9A0")

# id: outfit style (rig.make_outfit_textures), primary/accent/pants hex, hair glb + tint, extras
CAST = {
    "Kova":      dict(style="jacket_open", p="#D99B26", a="#1B2A4A", legs="#23262E", shorts=True,
                      hair="messy_brown", tint="#2D1D14", streak="#F4A62A", fill=True),
    "Mom":       dict(style="jacket_open", p="#5C1A24", a="#EFE3CC", legs="#3A2A26", hair="short_wavy_brown",
                      tint="#5A3A24", fill=True),
    "Mrs_Finch": dict(style="polo", p="#D9809A", a="#FFF1D6", legs="#7A5A6A", hair="brown_bun", tint="#C9CCD2", fill=True),
    "Bully":     dict(style="band_tee", p="#B8322E", a="#F0F0F0", legs="#2E3A5A", hair="spiky_blonde", fill=True),
    "Cyclist":   dict(style="polo", p="#2E8C86", a="#F4E7C8", legs="#3B3B44", hair="beanie_hat", tint="#C8452E", fill=True),
    "Guard":     dict(style="jacket_open", p="#33405A", a="#C9B27A", legs="#22262E", hair="beanie_hat", tint="#22283A", fill=True),
    "Mayor":     dict(style="jacket_open", p="#3A3C42", a="#F2F2F2", legs="#26272B", hair="vintage_50s_brown",
                      tint="#6A6A6A", tophat=True, fill=True),
    **{f"Torch{i}": dict(style="plain_tee", p="#7A1C1C", a="#4A1010", legs="#2A1A1A", hair="beanie_hat",
                         tint="#7A1C1C", torch=True, fill=True) for i in (1, 2, 3)},
}
KID_HAIRS = ("curly_hair_a", "ponytail_black", "short_wavy_brown", "blonde_a", "girl_long", "messy_brown")
EXTRA_LOOKS = ("plain_tee", "polo", "band_tee", "jacket_open", "striped_hoodie", "plain_tee")
WARM = ("#C8553D", "#E0A458", "#5B8E7D", "#F2E3BC", "#8C5383", "#3D6F99", "#D96C4A", "#7FA36B", "#E8C07D", "#A44A3F")
for i in range(4):
    CAST[f"Kid{i + 1}"] = dict(file=f"018_extra{i + 1:02d}", look=EXTRA_LOOKS[i], hair=KID_HAIRS[i], kid=True)
for i in range(14):
    CAST[f"Town{i + 1}"] = dict(style=("plain_tee", "polo", "band_tee", "jacket_open", "striped_hoodie")[i % 5],
                                p=WARM[i % len(WARM)], a=WARM[(i + 3) % len(WARM)], legs=("#3A3A44", "#5A4630", "#2E3A5A")[i % 3],
                                hair=("brown_bun", "curly_hair_a", "short_wavy_brown", "vintage_50s_brown", "beautiful_brown",
                                      "messy_brown", "ponytail_black")[i % 7], fill=i < 2)   # Town1/2 double as guards


# ---------------------------------------------------------------- materials
def plastic(m):
    for n in m.node_tree.nodes:
        if n.type == "BSDF_PRINCIPLED":
            n.inputs["Roughness"].default_value = 0.34
            n.inputs["Coat Weight"].default_value = 0.20
            n.inputs["Coat Roughness"].default_value = 0.15
            n.inputs["Specular IOR Level"].default_value = 0.50


def solid_mat(name, srgb, rough=0.34, emit=None, strength=0.0, coat=0.2):
    m = bpy.data.materials.new(name)
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (*lin(srgb), 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Coat Weight"].default_value = coat
    b.inputs["Specular IOR Level"].default_value = 0.5
    if emit:
        b.inputs["Emission Color"].default_value = (*lin(emit), 1)
        b.inputs["Emission Strength"].default_value = strength
    return m


def box(name, size, loc, mat, bevel=0.06, parent=None):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.name, o.scale = name, size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)   # keep origin at loc
    if bevel:
        mod = o.modifiers.new("bev", "BEVEL"); mod.width, mod.segments = bevel, 2
    o.data.materials.append(mat)
    if parent:
        o.parent = parent
    return o


# ---------------------------------------------------------------- faces (atlas, CONSTANT UV snaps)
def _atlas_into(nt, tex, uv_socket):
    tex.image = bpy.data.images.load(str(ATLAS), check_existing=True)
    tex.extension, tex.interpolation = "CLIP", "Linear"
    mp = nt.nodes.new("ShaderNodeMapping"); mp.name = "FaceAtlas"
    mp.inputs["Scale"].default_value = (1 / 6, 1 / 8, 1)
    # mask UVs outside 0..1 (other head faces) so no neighbouring atlas tile leaks onto the back of the head
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(uv_socket, sep.inputs[0]); nt.links.new(uv_socket, mp.inputs["Vector"])
    nt.links.new(mp.outputs[0], tex.inputs["Vector"])
    mask = None
    for ax in ("X", "Y"):
        for op, thr in (("GREATER_THAN", -0.001), ("LESS_THAN", 1.001)):
            c = nt.nodes.new("ShaderNodeMath"); c.operation = op; c.inputs[1].default_value = thr
            nt.links.new(sep.outputs[ax], c.inputs[0])
            if mask is None:
                mask = c
            else:
                mul = nt.nodes.new("ShaderNodeMath"); mul.operation = "MULTIPLY"
                nt.links.new(mask.outputs[0], mul.inputs[0]); nt.links.new(c.outputs[0], mul.inputs[1]); mask = mul
    targets = [l.to_socket for l in nt.links if l.from_node == tex and l.from_socket.name == "Alpha"]
    for l in [l for l in nt.links if l.from_node == tex and l.from_socket.name == "Alpha"]:
        nt.links.remove(l)
    a = nt.nodes.new("ShaderNodeMath"); a.operation = "MULTIPLY"
    nt.links.new(tex.outputs["Alpha"], a.inputs[0]); nt.links.new(mask.outputs[0], a.inputs[1])
    for to in targets:
        nt.links.new(a.outputs[0], to)
    return mp


def atlas_face(arm, face="neutral_idle"):
    m = rig._face_material(arm)
    nt = m.node_tree
    tex = nt.nodes["Face Texture"]
    uv = next(l.from_socket for l in nt.links if l.to_node == tex)
    _atlas_into(nt, tex, uv)
    arm["face_mat"] = m.name
    set_face(arm, face, None)


def _mapping(owner):
    return bpy.data.materials[owner["face_mat"]].node_tree.nodes["FaceAtlas"]


def set_face(owner, face, frame):
    """Snap owner's face to atlas tile `face` at frame (CONSTANT). frame None = static default."""
    f = FACES[face]
    mp = _mapping(owner)
    mp.inputs["Location"].default_value = (f["uv_offset"][0], f["uv_offset"][1], 0)
    if frame is None:
        return
    mp.inputs["Location"].keyframe_insert("default_value", frame=frame)
    nt = bpy.data.materials[owner["face_mat"]].node_tree
    for fc in fcurves_of(nt.animation_data.action, nt):
        for k in fc.keyframe_points:
            k.interpolation = "CONSTANT"


# ---------------------------------------------------------------- outfits
def _outfit(cid, spec):
    if "file" in spec:
        return (str(OUT18 / f"{spec['file']}_shirt_{spec['look']}.png"), str(OUT18 / f"{spec['file']}_pants_{spec['look']}.png"))
    d = EP / "blender" / "outfits" / cid
    s, p = rig.make_outfit_textures(spec["style"], str(d), primary=hexc(spec["p"]), accent=hexc(spec["a"]),
                                    pants_color=hexc(spec["legs"]))
    if spec.get("shorts"):                         # Kova: shorts end at the knee, skin + sneakers below
        img = bpy.data.images.load(p, check_existing=False)
        import numpy as np
        W, H = img.size
        px = np.array(img.pixels[:], dtype=np.float32).reshape(H, W, 4)
        for key in ("right", "left"):
            for x, y, w, h in rig.TEMPLATE[key].values():
                r0, r1 = H - (y + h), H - (y + int(h * 0.48))       # leg rows 48%..86% -> transparent (skin)
                px[max(r0 + int(h * 0.14), 0):r1, x:x + w, 3] = 0.0
        img.pixels.foreach_set(px.ravel()); img.filepath_raw = p; img.save(); bpy.data.images.remove(img)
    return s, p


def make_hero(cid, loc=(0, 0, 0), yaw_deg=0.0):
    spec = CAST[cid]
    arm = rig.spawn_rig(cid, "Blocky", location=loc, facing_deg=yaw_deg)
    rig.store_head_rest(arm)
    shirt, pants = _outfit(cid, spec)
    rig.apply_outfit(arm, shirt=shirt, pants=pants, skin=lin(SKIN))
    for o in rig.body_parts(arm):
        for s in o.material_slots:
            if s.material:
                plastic(s.material)
    tint = lin(hexc(spec["tint"])) if spec.get("tint") else None
    hair = rig.attach_glb_hair(arm, str(HAIR / f"{spec['hair']}.glb"), color_tint=tint)
    try:
        rig.hair_chest_clear(arm, hair)
    except Exception as e:                         # cosmetic only
        print("[hero] hair_chest_clear", cid, e)
    for h in [c for c in arm.children_recursive if c.type == "MESH" and "Hair" in c.name and not c.name.endswith("_Fill")]:
        while len(h.data.vertices) < 300:          # owner-approved 2026-12-15: 1-level subdivide low-poly UGC hair (Stage 1)
            import bmesh
            if h.data.library:                     # linked UGC mesh: edits only persist on a local copy
                h.data = h.data.copy()
            bm = bmesh.new(); bm.from_mesh(h.data)
            bmesh.ops.subdivide_edges(bm, edges=bm.edges[:], cuts=1, use_grid_fill=True, smooth=1.0)
            bm.to_mesh(h.data); bm.free()
    atlas_face(arm)
    hc = rig.head_world(arm)
    if spec.get("streak"):                         # Kova's amber-gold front streak (signature silhouette)
        s = box(f"{cid}_Streak", (0.34, 0.22, 0.16), hc + Vector((-0.22, 0.56, 0.52)),
                solid_mat(f"{cid}_streak", hexc(spec["streak"]), 0.45), bevel=0.05)
        s.rotation_euler = (0.25, 0, -0.35)
        _to_bone(s, arm, "Head")
    if spec.get("tophat"):
        m = solid_mat(f"{cid}_hat", hexc("#141418"), 0.45)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.48, depth=1.1, location=hc + Vector((0, 0, 1.15)))
        t = bpy.context.object; t.name = f"{cid}_TopHat"; t.data.materials.append(m)
        bpy.ops.mesh.primitive_cylinder_add(radius=0.82, depth=0.08, location=hc + Vector((0, 0, 0.64)))
        b = bpy.context.object; b.name = f"{cid}_HatBrim"; b.data.materials.append(m)
        _to_bone(t, arm, "Head"); _to_bone(b, arm, "Head")
    if spec.get("torch"):
        attach_torch(arm)
    if spec.get("kid"):
        arm.scale = (0.85, 0.85, 0.85)
    if spec.get("fill"):
        lh.attach_character_fill_light(arm, energy=110.0, color=(1.0, 0.93, 0.84), size=2.5, side_deg=25.0)
    return arm


def _to_bone(ob, arm, bone):
    bpy.context.view_layer.update()
    mw = ob.matrix_world.copy()
    ob.parent, ob.parent_type, ob.parent_bone = arm, "BONE", bone
    bpy.context.view_layer.update()
    ob.matrix_world = mw
    for c in arm.users_collection:
        if ob.name not in c.objects:
            c.objects.link(ob)


def hand_pos(arm, side="R"):
    bpy.context.view_layer.update()
    pb = arm.pose.bones[f"Hand.{side}"] if f"Hand.{side}" in arm.pose.bones else arm.pose.bones[f"Lowerarm.{side}"]
    return arm.matrix_world @ pb.tail


def attach_torch(arm):
    p = hand_pos(arm, "R")
    wood = solid_mat(f"{arm.name}_torchwood", hexc("#5A3A1E"), 0.45, coat=0)
    bpy.ops.mesh.primitive_cylinder_add(radius=0.12, depth=2.4, location=p + Vector((0, 0.3, 0.6)))
    t = bpy.context.object; t.name = f"{arm.name}_Torch"; t.data.materials.append(wood)
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.42, location=p + Vector((0, 0.3, 2.0)))
    fl = bpy.context.object; fl.name = f"{arm.name}_TorchFlame"; fl.scale = (1, 1, 1.6)
    fl.data.materials.append(solid_mat(f"{arm.name}_flame", hexc("#FF8A2A"), 0.45, emit=hexc("#FF7A00"), strength=2))
    fl.visible_shadow = False
    fl.parent = t
    fl.matrix_parent_inverse = t.matrix_world.inverted()
    _to_bone(t, arm, "Lowerarm.R" if "Hand.R" not in arm.pose.bones else "Hand.R")
    arm["torch_flame"] = fl.name


# ---------------------------------------------------------------- props + cat
def make_prism(name="Prism"):
    bpy.ops.mesh.primitive_cylinder_add(vertices=3, radius=0.32, depth=0.16)
    o = bpy.context.object; o.name = name
    o.rotation_euler = (math.pi / 2, 0, 0)
    m = bpy.data.materials.new("PrismGlass")
    b = m.node_tree.nodes["Principled BSDF"]
    b.inputs["Base Color"].default_value = (0.9, 0.95, 1.0, 1)
    b.inputs["Roughness"].default_value = 0.05
    b.inputs["Transmission Weight"].default_value = 0.9
    b.inputs["Emission Color"].default_value = (1.0, 0.85, 0.55, 1)
    b.inputs["Emission Strength"].default_value = 0.6
    o.data.materials.append(m)
    return o


def make_pebble(name="Pebble"):
    bpy.ops.mesh.primitive_uv_sphere_add(radius=0.2, segments=24, ring_count=12)
    o = bpy.context.object; o.name = name; o.scale = (1.25, 0.9, 0.6)
    bpy.ops.object.shade_smooth()
    m = solid_mat("PebbleGlow", hexc("#BFEFFF"), 0.08, emit=hexc("#8CE6FF"), strength=4.0)
    o.data.materials.append(m)
    o["glow_mat"] = m.name
    return o


def make_cat(name="Orange_Cat"):
    """Chunky neon-orange blocky cat (#FF6A00), origin at its belly-bottom, faces +Y, own atlas face card."""
    root = bpy.data.objects.new(name, None)
    bpy.context.scene.collection.objects.link(root)
    fur = solid_mat("CatFur", hexc("#FF6A00"), 0.34, emit=hexc("#FF6A00"), strength=0.25)
    parts = [("Body", (1.2, 2.0, 1.0), (0, 0, 0.6)), ("Head", (1.1, 1.0, 1.0), (0, 1.25, 1.15)),
             ("Tail", (0.25, 1.4, 0.25), (0.35, -1.45, 0.75)), ("LegFL", (0.3, 0.3, 0.3), (-0.4, 0.75, 0.12)),
             ("LegFR", (0.3, 0.3, 0.3), (0.4, 0.75, 0.12)), ("LegBL", (0.3, 0.3, 0.3), (-0.4, -0.75, 0.12)),
             ("LegBR", (0.3, 0.3, 0.3), (0.4, -0.75, 0.12))]
    objs = {}
    for n, s, l in parts:
        objs[n] = box(f"{name}_{n}", s, l, fur, bevel=0.08, parent=root)
    for sx in (-1, 1):                                     # pointy blocky ears
        bpy.ops.mesh.primitive_cone_add(vertices=4, radius1=0.26, depth=0.45, location=(sx * 0.32, 1.25, 1.85))
        e = bpy.context.object; e.name = f"{name}_Ear"; e.rotation_euler.z = math.pi / 4
        e.data.materials.append(fur); e.parent = root          # root sits at the origin while building
    bpy.ops.mesh.primitive_plane_add(size=0.9, location=(0, 1.756, 1.15), rotation=(math.pi / 2, 0, math.pi))
    card = bpy.context.object; card.name = f"{name}_Face"
    card.parent = root
    m = bpy.data.materials.new("CatFace")
    m.surface_render_method = "BLENDED"
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    uv = nt.nodes.new("ShaderNodeUVMap")
    tex = nt.nodes.new("ShaderNodeTexImage")
    nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
    bsdf.inputs["Roughness"].default_value = 0.4
    _atlas_into(nt, tex, uv.outputs["UV"])
    card.data.materials.append(m)
    card.visible_shadow = False
    root["face_mat"] = m.name
    set_face(root, "happy_closed", None)
    return root


# ---------------------------------------------------------------- standalone lineup
if __name__ == "__main__":
    out = sys.argv[sys.argv.index("--") + 1] if "--" in sys.argv else None
    for o in list(bpy.data.objects):
        bpy.data.objects.remove(o)
    for i, cid in enumerate(["Kova", "Mom", "Mrs_Finch", "Bully", "Mayor", "Torch1", "Kid1"]):
        make_hero(cid, loc=((i - 3) * 3.2, 0, 0))
    c = make_cat(); c.location = (11.5, 0, 0)
    if out:
        bpy.ops.wm.save_as_mainfile(filepath=out)
