"""Stage 3: world (V7.1 dressed living room, open-window midnight porch, hallway archway & handheld props).
Run: blender -b --factory-startup --python-exit-code 1 --python scripts/01_world.py
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bmesh  # noqa: E402
import bpy  # noqa: E402
from mathutils import Matrix, Vector  # noqa: E402
from _common import cuts, save_scene  # noqa: E402
from engine import lighting_helpers as lit, world_helpers as world  # noqa: E402


def _mat(name, color, roughness=0.75, metallic=0.0, emission=None, emission_strength=0.0, alpha=1.0, bump=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color, 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
    if emission is not None:
        bsdf.inputs["Emission Color"].default_value = (*emission, 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    if bump > 0.0:
        tc = nt.nodes.new("ShaderNodeTexCoord")
        ns = nt.nodes.new("ShaderNodeTexNoise")
        ns.inputs["Scale"].default_value = 18.0
        ns.inputs["Detail"].default_value = 6.0
        bp = nt.nodes.new("ShaderNodeBump")
        bp.inputs["Strength"].default_value = bump
        nt.links.new(tc.outputs["Object"], ns.inputs["Vector"])
        nt.links.new(ns.outputs["Fac"], bp.inputs["Height"])
        nt.links.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def _wood_plank_mat(name):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.60
    tc = nt.nodes.new("ShaderNodeTexCoord")
    bk = nt.nodes.new("ShaderNodeTexBrick")
    bk.inputs["Scale"].default_value = 2.4
    bk.inputs["Mortar Size"].default_value = 0.015
    bk.inputs["Brick Width"].default_value = 3.2
    bk.inputs["Row Height"].default_value = 0.45
    bk.inputs["Color1"].default_value = (0.11, 0.06, 0.03, 1.0)
    bk.inputs["Color2"].default_value = (0.07, 0.04, 0.02, 1.0)
    bk.inputs["Mortar"].default_value = (0.02, 0.01, 0.008, 1.0)
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.15
    nt.links.new(tc.outputs["Object"], bk.inputs["Vector"])
    nt.links.new(bk.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bk.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def _siding_mat(name):
    """Horizontal clapboard house siding with bump."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.78
    tc = nt.nodes.new("ShaderNodeTexCoord")
    bk = nt.nodes.new("ShaderNodeTexBrick")
    bk.inputs["Scale"].default_value = 1.6
    bk.inputs["Mortar Size"].default_value = 0.02
    bk.inputs["Brick Width"].default_value = 16.0
    bk.inputs["Row Height"].default_value = 0.55
    bk.inputs["Color1"].default_value = (0.12, 0.14, 0.19, 1.0)
    bk.inputs["Color2"].default_value = (0.10, 0.12, 0.17, 1.0)
    bk.inputs["Mortar"].default_value = (0.04, 0.05, 0.07, 1.0)
    bp = nt.nodes.new("ShaderNodeBump")
    bp.inputs["Strength"].default_value = 0.22
    nt.links.new(tc.outputs["Object"], bk.inputs["Vector"])
    nt.links.new(bk.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(bk.outputs["Fac"], bp.inputs["Height"])
    nt.links.new(bp.outputs["Normal"], bsdf.inputs["Normal"])
    return m


def _bevel(ob, width=0.035, segments=2):
    mod = ob.modifiers.new("Bevel", "BEVEL")
    mod.width = width
    mod.segments = segments
    mod.limit_method = "ANGLE"
    return ob


def _box(name, size, loc, mat, col, target_height=None, place_on_z0=False, bevel=0.03):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=(0, 0, 0))
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = size
    bpy.ops.object.transform_apply(scale=True)
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    col.objects.link(ob)
    ob.data.materials.append(mat)
    ob.location = loc
    if target_height is not None:
        world.normalize_asset(ob, target_height=target_height, place_on_z0=place_on_z0)
    if bevel > 0.0:
        _bevel(ob, width=bevel)
    return ob


def _cyl(name, radius, depth, loc, mat, col, rot=(0, 0, 0), target_height=None, place_on_z0=False):
    bpy.ops.mesh.primitive_cylinder_add(radius=radius, depth=depth, location=(0, 0, 0))
    ob = bpy.context.active_object
    ob.name = name
    ob.rotation_euler = rot
    bpy.ops.object.transform_apply(rotation=True)
    for c in list(ob.users_collection):
        c.objects.unlink(ob)
    col.objects.link(ob)
    ob.data.materials.append(mat)
    ob.location = loc
    if target_height is not None:
        world.normalize_asset(ob, target_height=target_height, place_on_z0=place_on_z0)
    return ob


def _pleated_curtain(name, width, height, loc, mat, col, pleats=5):
    """Build a multi-pleat fabric curtain mesh with origin at its top-center."""
    bm = bmesh.new()
    pw = width / pleats
    for i in range(pleats):
        x0 = -width / 2 + (i + 0.5) * pw
        y_off = 0.06 if i % 2 == 0 else -0.06
        ret = bmesh.ops.create_cube(bm, size=1.0)
        m = Matrix.Translation((x0, y_off, -height / 2)) @ Matrix.Diagonal((pw * 0.92, 0.14, height, 1.0))
        bmesh.ops.transform(bm, matrix=m, verts=ret["verts"])
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    ob = bpy.data.objects.new(name, me)
    ob.data.materials.append(mat)
    ob.location = loc
    col.objects.link(ob)
    _bevel(ob, width=0.02, segments=1)
    return ob


def _point_light(name, loc, energy, color, radius, col, shadow=True):
    ldata = bpy.data.lights.new(name, "POINT")
    ldata.energy, ldata.color, ldata.shadow_soft_size = energy, color, radius
    ldata.use_shadow = shadow
    lobj = bpy.data.objects.new(name, ldata)
    lobj.location = loc
    col.objects.link(lobj)
    return lobj


def _spot_light(name, loc, aim, energy, color, size_deg, blend, col):
    ldata = bpy.data.lights.new(name, "SPOT")
    ldata.energy, ldata.color = energy, color
    ldata.spot_size = math.radians(size_deg)
    ldata.spot_blend = blend
    lobj = bpy.data.objects.new(name, ldata)
    lobj.location = loc
    lobj.rotation_euler = (Vector(aim) - Vector(loc)).to_track_quat("-Z", "Y").to_euler()
    col.objects.link(lobj)
    return lobj


def _parent_keep(child, parent):
    bpy.context.view_layer.update()
    mw = child.matrix_world.copy()
    child.parent = parent
    child.matrix_world = mw


bpy.ops.wm.read_factory_settings(use_empty=True)
c = cuts()
lit.setup_scene(
    duration_sec=c["duration_sec"] + 0.5,
    samples=16,
    name=os.path.basename(os.path.dirname(os.path.dirname(__file__))),
)
lit.mood("night_horror")
world.floor(size=80.0, color=(0.025, 0.028, 0.04), name="GroundFloor")

world_col = bpy.data.collections.new("World_012")
bpy.context.scene.collection.children.link(world_col)

# Materials
m_wood_floor = _wood_plank_mat("WoodFloorMat")
m_wall = _mat("WallWallpaper", (0.12, 0.13, 0.19), roughness=0.86, bump=0.08)
m_wainscot = _mat("WallWainscot", (0.08, 0.06, 0.05), roughness=0.72, bump=0.04)
m_trim = _mat("TrimWood", (0.16, 0.10, 0.06), roughness=0.58)
m_rug = _mat("LivingRug", (0.24, 0.07, 0.08), roughness=0.95, bump=0.12)
m_door = _mat("FrontDoorWood", (0.22, 0.12, 0.07), roughness=0.52, bump=0.06)
m_door_panel = _mat("FrontDoorPanel", (0.16, 0.08, 0.045), roughness=0.56)
m_brass = _mat("BrassKnob", (0.96, 0.80, 0.34), roughness=0.20, metallic=0.94)
m_glass = _mat("WindowGlass", (0.14, 0.24, 0.42), roughness=0.05, alpha=0.14)
m_curtain = _mat("CurtainFabric", (0.28, 0.09, 0.14), roughness=0.90, bump=0.10)
m_sofa = _mat("SofaNavy", (0.11, 0.15, 0.26), roughness=0.84, bump=0.08)
m_cushion = _mat("SofaCushion", (0.16, 0.21, 0.34), roughness=0.82)
m_lamp_shade = _mat("LampShade", (1.0, 0.78, 0.45), roughness=0.55, emission=(1.0, 0.72, 0.38), emission_strength=3.5)
m_art = _mat("WallArt", (0.20, 0.26, 0.34), roughness=0.65)
m_siding = _siding_mat("HouseSiding")
m_sidewalk = _mat("SidewalkStone", (0.14, 0.15, 0.18), roughness=0.90, bump=0.08)
m_road = _mat("AsphaltRoad", (0.03, 0.03, 0.04), roughness=0.92, bump=0.08)
m_metal = _mat("PoleMetal", (0.09, 0.10, 0.12), roughness=0.35, metallic=0.85)
m_streetlight = _mat("StreetGlow", (0.72, 0.84, 1.0), roughness=0.2, emission=(0.72, 0.84, 1.0), emission_strength=7.5)
m_sconce_glow = _mat("PorchSconceGlow", (1.0, 0.72, 0.35), roughness=0.2, emission=(1.0, 0.72, 0.35), emission_strength=5.0)
m_phone_body = _mat("PhoneBody", (0.05, 0.05, 0.07), roughness=0.30, metallic=0.5)
m_phone_screen = _mat("PhoneScreen", (0.28, 0.62, 1.0), roughness=0.15, emission=(0.35, 0.70, 1.0), emission_strength=2.8)
m_flash_lens = _mat("FlashLens", (1.0, 0.96, 0.85), roughness=0.1, emission=(1.0, 0.96, 0.85), emission_strength=6.0)
m_foliage = _mat("NightFoliage", (0.03, 0.06, 0.04), roughness=0.90)

# --- LIVING ROOM (X: -10..10, Y: -9..9) + HALLWAY ARCHWAY (X: -16..-10, Y: -2.5..2.5) ---
_box("LivingWoodFloor", (20.0, 18.0, 0.04), (0.0, 0.0, 0.0), m_wood_floor, world_col, target_height=0.04, place_on_z0=True, bevel=0.0)
_box("HallWoodFloor", (6.0, 5.0, 0.04), (-13.0, 0.0, 0.0), m_wood_floor, world_col, target_height=0.04, place_on_z0=True, bevel=0.0)
_box("LivingRug", (8.5, 6.5, 0.07), (0.0, 0.8, 0.0), m_rug, world_col, target_height=0.07, place_on_z0=True, bevel=0.02).location.z = 0.04

# Front Wall (Y = 9.0) with Door (-3.5..-0.5) & Window (3.0..7.0, Z=2.5..6.5) openings
_box("WallFront_Left", (6.5, 0.6, 9.0), (-6.75, 9.0, 0.0), m_wall, world_col, target_height=9.0, place_on_z0=True, bevel=0.0)
_box("WallFront_Center", (3.5, 0.6, 9.0), (1.25, 9.0, 0.0), m_wall, world_col, target_height=9.0, place_on_z0=True, bevel=0.0)
_box("WallFront_Right", (3.0, 0.6, 9.0), (8.5, 9.0, 0.0), m_wall, world_col, target_height=9.0, place_on_z0=True, bevel=0.0)
_box("WallFront_AboveDoor", (3.0, 0.6, 1.8), (-2.0, 9.0, 0.0), m_wall, world_col, target_height=1.8, place_on_z0=True, bevel=0.0).location.z = 7.2
_box("WallFront_BelowWin", (4.0, 0.6, 2.5), (5.0, 9.0, 0.0), m_wall, world_col, target_height=2.5, place_on_z0=True, bevel=0.0)
_box("WallFront_AboveWin", (4.0, 0.6, 2.5), (5.0, 9.0, 0.0), m_wall, world_col, target_height=2.5, place_on_z0=True, bevel=0.0).location.z = 6.5

# Wainscoting + Baseboards along front wall
_box("Wainscot_L", (6.5, 0.12, 2.2), (-6.75, 8.66, 0.0), m_wainscot, world_col, target_height=2.2, place_on_z0=True)
_box("Wainscot_C", (3.5, 0.12, 2.2), (1.25, 8.66, 0.0), m_wainscot, world_col, target_height=2.2, place_on_z0=True)
_box("Wainscot_Win", (4.0, 0.12, 2.2), (5.0, 8.66, 0.0), m_wainscot, world_col, target_height=2.2, place_on_z0=True)
_box("Baseboard_Front_L", (6.5, 0.16, 0.35), (-6.75, 8.64, 0.0), m_trim, world_col, target_height=0.35, place_on_z0=True)
_box("Baseboard_Front_C", (3.5, 0.16, 0.35), (1.25, 8.64, 0.0), m_trim, world_col, target_height=0.35, place_on_z0=True)

# Left Wall with Hallway Archway (Y = -2.0..2.0, Z = 0..7.2) + Hallway Enclosure
_box("WallLeft_South", (0.6, 7.0, 9.0), (-10.0, -5.5, 0.0), m_wall, world_col, target_height=9.0, place_on_z0=True, bevel=0.0)
_box("WallLeft_North", (0.6, 7.0, 9.0), (-10.0, 5.5, 0.0), m_wall, world_col, target_height=9.0, place_on_z0=True, bevel=0.0)
_box("WallLeft_AboveArch", (0.6, 4.0, 1.8), (-10.0, 0.0, 0.0), m_wall, world_col, target_height=1.8, place_on_z0=True, bevel=0.0).location.z = 7.2
_box("HallArch_L", (0.75, 0.22, 7.3), (-10.0, -2.05, 0.0), m_trim, world_col, target_height=7.3, place_on_z0=True)
_box("HallArch_R", (0.75, 0.22, 7.3), (-10.0, 2.05, 0.0), m_trim, world_col, target_height=7.3, place_on_z0=True)
_box("HallArch_Top", (0.75, 4.3, 0.24), (-10.0, 0.0, 0.0), m_trim, world_col, target_height=0.24, place_on_z0=True).location.z = 7.2
_box("HallWall_S", (6.0, 0.4, 9.0), (-13.0, -2.5, 0.0), m_wall, world_col, target_height=9.0, place_on_z0=True, bevel=0.0)
_box("HallWall_N", (6.0, 0.4, 9.0), (-13.0, 2.5, 0.0), m_wall, world_col, target_height=9.0, place_on_z0=True, bevel=0.0)
_box("HallWall_End", (0.4, 5.4, 9.0), (-16.0, 0.0, 0.0), m_wall, world_col, target_height=9.0, place_on_z0=True, bevel=0.0)
_box("HallCeiling", (6.0, 5.4, 0.4), (-13.0, 0.0, 0.0), m_wall, world_col, target_height=0.4, place_on_z0=True, bevel=0.0).location.z = 9.0

# Right, Back Walls & Ceiling
_box("WallRight", (0.6, 18.0, 9.0), (10.0, 0.0, 0.0), m_wall, world_col, target_height=9.0, place_on_z0=True, bevel=0.0)
_box("WallBack", (20.6, 0.6, 9.0), (0.0, -9.0, 0.0), m_wall, world_col, target_height=9.0, place_on_z0=True, bevel=0.0)
_box("LivingCeiling", (20.6, 18.6, 0.4), (0.0, 0.0, 0.0), m_wall, world_col, target_height=0.4, place_on_z0=True, bevel=0.0).location.z = 9.0

# Paneled Front Door (X = -2.0, Y = 9.0) + Deadbolt + Turning Brass Lever/Knob
door = _box("FrontDoor", (3.0, 0.35, 7.2), (-2.0, 9.0, 0.0), m_door, world_col, target_height=7.2, place_on_z0=True, bevel=0.03)
for pname, px, pz, pw, ph in (
    ("DoorPanel_TL", -2.65, 4.4, 0.95, 2.1),
    ("DoorPanel_TR", -1.35, 4.4, 0.95, 2.1),
    ("DoorPanel_BL", -2.65, 1.0, 0.95, 2.0),
    ("DoorPanel_BR", -1.35, 1.0, 0.95, 2.0),
):
    p = _box(pname, (pw, 0.42, ph), (px, 9.0, 0.0), m_door_panel, world_col, target_height=ph, place_on_z0=True, bevel=0.02)
    p.location.z = pz
    _parent_keep(p, door)
deadbolt = _cyl("FrontDoor_Deadbolt", 0.14, 0.48, (-0.9, 8.95, 3.85), m_brass, world_col, rot=(math.radians(90), 0, 0))
_parent_keep(deadbolt, door)
knob_rose = _cyl("FrontDoor_KnobRose", 0.22, 0.44, (-0.9, 8.95, 3.2), m_brass, world_col, rot=(math.radians(90), 0, 0))
_parent_keep(knob_rose, door)
# Lever/knob assembly whose origin is at the spindle (-0.9, 8.70, 3.2) so Z/Y rotation visibly turns the lever!
knob = _cyl("FrontDoor_Knob", 0.14, 0.50, (-0.9, 8.70, 3.2), m_brass, world_col, rot=(math.radians(90), 0, 0))
for _brass_ob in (deadbolt, knob_rose, knob):
    for _p in _brass_ob.data.polygons:
        _p.use_smooth = True
knob_lever = _box("FrontDoor_Lever", (0.55, 0.12, 0.12), (-1.15, 8.50, 3.2), m_brass, world_col, bevel=0.02)
_parent_keep(knob_lever, knob)
_parent_keep(knob, door)

_box("DoorFrame_L", (0.22, 0.72, 7.35), (-3.55, 8.95, 0.0), m_trim, world_col, target_height=7.35, place_on_z0=True)
_box("DoorFrame_R", (0.22, 0.72, 7.35), (-0.45, 8.95, 0.0), m_trim, world_col, target_height=7.35, place_on_z0=True)
_box("DoorFrame_Top", (3.35, 0.72, 0.22), (-2.0, 8.95, 0.0), m_trim, world_col, target_height=0.22, place_on_z0=True).location.z = 7.2

# Framed Window (X = 5.0, Y = 9.0, Z = 2.5..6.5) + Pleated Curtains + Rod
_box("WindowGlass", (4.0, 0.06, 4.0), (5.0, 9.0, 0.0), m_glass, world_col, target_height=4.0, place_on_z0=True, bevel=0.0).location.z = 2.5
_box("WinFrame_Sill", (4.4, 0.82, 0.18), (5.0, 8.95, 0.0), m_trim, world_col, target_height=0.18, place_on_z0=True).location.z = 2.42
_box("WinFrame_Top", (4.4, 0.75, 0.18), (5.0, 8.95, 0.0), m_trim, world_col, target_height=0.18, place_on_z0=True).location.z = 6.5
_box("WinFrame_L", (0.18, 0.75, 4.1), (3.0, 8.95, 0.0), m_trim, world_col, target_height=4.1, place_on_z0=True).location.z = 2.45
_box("WinFrame_R", (0.18, 0.75, 4.1), (7.0, 8.95, 0.0), m_trim, world_col, target_height=4.1, place_on_z0=True).location.z = 2.45
_box("WinMullion_V", (0.10, 0.14, 4.0), (5.0, 9.0, 0.0), m_trim, world_col, target_height=4.0, place_on_z0=True).location.z = 2.5
_box("WinMullion_H", (4.0, 0.14, 0.10), (5.0, 9.0, 0.0), m_trim, world_col, target_height=0.10, place_on_z0=True).location.z = 4.5
_cyl("Curtain_Rod", 0.08, 5.2, (5.0, 8.58, 6.75), m_metal, world_col, rot=(0, math.radians(90), 0))
_pleated_curtain("Curtain_L", 1.8, 4.45, (3.95, 8.58, 6.72), m_curtain, world_col, pleats=5)
_pleated_curtain("Curtain_R", 1.8, 4.45, (6.05, 8.58, 6.72), m_curtain, world_col, pleats=5)

# Dressed Living Room Furniture IN Camera Sightlines (visible behind Sam & Toby!)
# 1. Sofa along front-left wall (X=-6.8, Y=7.2) visible behind Toby in wide & OTS shots
sofa = _box("Sofa_Base", (5.2, 2.4, 1.15), (-6.8, 7.2, 0.0), m_sofa, world_col, target_height=1.15, place_on_z0=True)
for part_name, sz, loc, mat in (
    ("Sofa_Back", (5.2, 0.55, 2.55), (-6.8, 8.15, 0.0), m_sofa),
    ("Sofa_ArmL", (0.55, 2.4, 1.75), (-9.15, 7.2, 0.0), m_sofa),
    ("Sofa_ArmR", (0.55, 2.4, 1.75), (-4.45, 7.2, 0.0), m_sofa),
    ("Sofa_CushL", (1.95, 1.85, 0.45), (-7.8, 7.1, 1.15), m_cushion),
    ("Sofa_CushR", (1.95, 1.85, 0.45), (-5.8, 7.1, 1.15), m_cushion),
):
    ob = _box(part_name, sz, loc, mat, world_col, target_height=sz[2], place_on_z0=(loc[2] == 0.0), bevel=0.06)
    if loc[2] > 0:
        ob.location.z = loc[2]
    _parent_keep(ob, sofa)

# 2. Warm Glowing Floor Lamp between Door and Window (X=1.25, Y=7.8) — visible in wide & OTS shots!
_cyl("FloorLamp_Base", 0.55, 0.12, (1.25, 7.8, 0.06), m_metal, world_col)
_cyl("FloorLamp_Pole", 0.08, 4.8, (1.25, 7.8, 2.46), m_metal, world_col)
_cyl("FloorLamp_Shade", 0.72, 1.1, (1.25, 7.8, 5.15), m_lamp_shade, world_col)

# 3. Framed Wall Art on Center Wall above Floor Lamp / between Door & Window (X=1.25, Y=8.66, Z=6.3)
_box("WallArt_Frame", (1.8, 0.12, 1.4), (1.25, 8.66, 0.0), m_trim, world_col, target_height=1.4, place_on_z0=True).location.z = 5.9
_box("WallArt_Canvas", (1.5, 0.14, 1.1), (1.25, 8.65, 0.0), m_art, world_col, target_height=1.1, place_on_z0=True).location.z = 6.05

# 4. Side Table + Coffee Table
_box("SideTable", (1.8, 1.8, 2.1), (-8.6, 4.2, 0.0), m_trim, world_col, target_height=2.1, place_on_z0=True)
_cyl("TableLamp_Stand", 0.22, 1.1, (-8.6, 4.2, 2.65), m_metal, world_col)
_cyl("TableLamp_Shade", 0.62, 0.85, (-8.6, 4.2, 3.45), m_lamp_shade, world_col)

# 5. Handheld Props (hidden/staged until parented to Sam's hand in 03_animate.py)
phone = _box("Prop_Phone_Hand", (0.28, 0.06, 0.52), (-8.2, 4.0, 2.36), m_phone_body, world_col, bevel=0.015)
phone_scr = _box("Prop_Phone_Screen", (0.23, 0.07, 0.44), (-8.2, 3.99, 2.36), m_phone_screen, world_col, bevel=0.005)
_parent_keep(phone_scr, phone)

flash = _cyl("Prop_Flashlight", 0.13, 0.85, (-8.9, 3.9, 2.24), m_metal, world_col, rot=(math.radians(90), 0, 0))
flash_lens = _cyl("Prop_Flashlight_Lens", 0.11, 0.05, (-8.9, 4.33, 2.24), m_flash_lens, world_col, rot=(math.radians(90), 0, 0))
_parent_keep(flash_lens, flash)
flash_beam = _spot_light("Flashlight_Beam", (-8.9, 4.36, 2.24), (-8.9, 10.0, 2.24), energy=950.0, color=(1.0, 0.96, 0.82), size_deg=36, blend=0.45, col=world_col)
_parent_keep(flash_beam, flash)

# True night_horror lighting: warm floor/table lamps + cool blue moonlight + dim hallway glow
_point_light("LivingRoom_WarmLamp", (1.25, 7.2, 4.9), energy=320.0, color=(1.0, 0.68, 0.36), radius=1.0, col=world_col, shadow=False)
_point_light("LivingRoom_SideLamp", (-7.6, 4.2, 3.6), energy=260.0, color=(1.0, 0.66, 0.34), radius=1.0, col=world_col, shadow=False)
_point_light("LivingRoom_HallFill", (0.0, 0.0, 8.2), energy=140.0, color=(0.35, 0.45, 0.78), radius=2.5, col=world_col, shadow=False)
_point_light("LivingRoom_WallBounce", (-1.0, -3.0, 5.5), energy=110.0, color=(0.18, 0.22, 0.34), radius=4.0, col=world_col, shadow=False)
_point_light("LivingRoom_BackBounce", (0.0, -7.0, 4.5), energy=85.0, color=(0.16, 0.20, 0.32), radius=4.0, col=world_col, shadow=False)
_point_light("Hallway_CoolLight", (-13.0, 0.0, 6.8), energy=160.0, color=(0.35, 0.50, 0.85), radius=1.2, col=world_col, shadow=False)
_spot_light("Moonlight_Window", (5.0, 16.0, 8.0), (4.5, 3.0, 1.5), energy=1200.0, color=(0.45, 0.65, 1.0), size_deg=55, blend=0.4, col=world_col)

# --- EXTERIOR WALL (Y = 9.32) WITH REAL WINDOW OPENING (X = 3..7, Z = 2.5..6.5) ---
_box("ExtWall_Left", (6.8, 0.22, 9.0), (-6.9, 9.32, 0.0), m_siding, world_col, target_height=9.0, place_on_z0=True, bevel=0.0)
_box("ExtWall_Center", (3.5, 0.22, 9.0), (1.25, 9.32, 0.0), m_siding, world_col, target_height=9.0, place_on_z0=True, bevel=0.0)
_box("ExtWall_Right", (3.3, 0.22, 9.0), (8.65, 9.32, 0.0), m_siding, world_col, target_height=9.0, place_on_z0=True, bevel=0.0)
_box("ExtWall_AboveDoor", (3.0, 0.22, 1.8), (-2.0, 9.32, 0.0), m_siding, world_col, target_height=1.8, place_on_z0=True, bevel=0.0).location.z = 7.2
_box("ExtWall_BelowWin", (4.0, 0.22, 2.5), (5.0, 9.32, 0.0), m_siding, world_col, target_height=2.5, place_on_z0=True, bevel=0.0)
_box("ExtWall_AboveWin", (4.0, 0.22, 2.5), (5.0, 9.32, 0.0), m_siding, world_col, target_height=2.5, place_on_z0=True, bevel=0.0).location.z = 6.5

# --- EXTERIOR PORCH, COLUMNS, RAILINGS, SCONCE & STREET (Y = 9.3..28.0) ---
_box("PorchDeck", (14.5, 4.0, 0.35), (-1.0, 11.3, 0.0), m_sidewalk, world_col, target_height=0.35, place_on_z0=True)
_box("PorchRoof", (15.0, 4.4, 0.45), (-1.0, 11.4, 0.0), m_trim, world_col, target_height=0.45, place_on_z0=True).location.z = 8.4
_box("PorchStep1", (4.6, 0.9, 0.22), (-2.0, 13.7, 0.0), m_sidewalk, world_col, target_height=0.22, place_on_z0=True)
_box("PorchStep2", (4.6, 0.9, 0.12), (-2.0, 14.5, 0.0), m_sidewalk, world_col, target_height=0.12, place_on_z0=True)
# Porch Columns + Side Railings + Balusters
for cx in (-7.2, -4.4, 0.6, 4.8):
    _box(f"PorchCol_{cx}", (0.35, 0.35, 8.1), (cx, 13.0, 0.0), m_trim, world_col, target_height=8.1, place_on_z0=True).location.z = 0.35
for rx in (-7.2, 0.6):
    _box(f"PorchRailTop_{rx}", (0.22, 3.6, 0.16), (rx, 11.2, 0.0), m_trim, world_col, target_height=0.16, place_on_z0=True).location.z = 2.4
    for by in (10.0, 10.8, 11.6, 12.4):
        _box(f"PorchBal_{rx}_{by}", (0.12, 0.12, 2.05), (rx, by, 0.0), m_trim, world_col, target_height=2.05, place_on_z0=True).location.z = 0.35
# Front porch railing to the right of steps
_box("PorchRailFront_Top", (4.2, 0.22, 0.16), (2.7, 13.0, 0.0), m_trim, world_col, target_height=0.16, place_on_z0=True).location.z = 2.4
for bx in (1.4, 2.2, 3.0, 3.8):
    _box(f"PorchBalF_{bx}", (0.12, 0.12, 2.05), (bx, 13.0, 0.0), m_trim, world_col, target_height=2.05, place_on_z0=True).location.z = 0.35

# Porch Sconce Lantern beside door
_box("PorchSconce_Box", (0.42, 0.35, 0.65), (-4.2, 9.55, 0.0), m_sconce_glow, world_col, target_height=0.65, place_on_z0=True).location.z = 5.4
_point_light("Porch_DimSconce", (-4.2, 10.1, 5.7), energy=220.0, color=(1.0, 0.66, 0.32), radius=0.8, col=world_col)

# Sidewalk, Road, StreetLamp & Distant Tree Silhouettes
_box("Sidewalk", (44.0, 6.0, 0.12), (0.0, 17.2, 0.0), m_sidewalk, world_col, target_height=0.12, place_on_z0=True)
_box("StreetRoad", (44.0, 12.0, 0.05), (0.0, 26.2, 0.0), m_road, world_col, target_height=0.05, place_on_z0=True)
_cyl("StreetLamp_Pole", 0.22, 10.5, (5.5, 15.2, 5.25), m_metal, world_col)
_box("StreetLamp_Head", (1.2, 1.2, 0.5), (5.5, 15.2, 0.0), m_streetlight, world_col, target_height=0.5, place_on_z0=True).location.z = 10.5
_spot_light("Street_ColdCone", (5.5, 15.2, 10.0), (-2.0, 13.5, 1.5), energy=1600.0, color=(0.55, 0.72, 1.0), size_deg=68, blend=0.5, col=world_col)
# Distant tree/fence silhouettes across the street (visible through window & exterior shots!)
for tx in (-8.0, 0.0, 7.5, 14.0):
    _cyl(f"TreeTrunk_{tx}", 0.45, 5.0, (tx, 23.0, 2.5), m_foliage, world_col)
    _cyl(f"TreeCrown_{tx}", 2.6, 5.5, (tx, 23.0, 7.2), m_foliage, world_col)

save_scene()
