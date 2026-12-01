"""Stage 3: Bright Sunny Town Park & Cafe Plaza (rich golden-afternoon contrast, zero packed assets)."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from mathutils import Vector  # noqa: E402
from _common import cuts, save_scene  # noqa: E402
from engine import lighting_helpers as lit, world_helpers as world  # noqa: E402


def _mat(name, color, roughness=0.75, metallic=0.0, emission=None, emission_strength=0.0, alpha=1.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    bsdf = m.node_tree.nodes["Principled BSDF"]
    bsdf.inputs["Base Color"].default_value = (*color[:3], 1.0)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    if emission is not None and emission_strength > 0:
        bsdf.inputs["Emission Color"].default_value = (*emission[:3], 1.0)
        bsdf.inputs["Emission Strength"].default_value = emission_strength
    if alpha < 1.0:
        bsdf.inputs["Alpha"].default_value = alpha
    return m


def _box(name, loc, size, mat, rot_deg=(0, 0, 0), bevel=0.04, smooth=False, col=None):
    bpy.ops.mesh.primitive_cube_add(size=1.0, location=loc)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = size
    ob.rotation_euler = [math.radians(a) for a in rot_deg]
    bpy.ops.object.transform_apply(scale=True)
    if bevel > 0:
        b = ob.modifiers.new("Bevel", "BEVEL")
        b.width = bevel
        b.segments = 2
    if smooth:
        for p in ob.data.polygons:
            p.use_smooth = True
    ob.data.materials.append(mat)
    if col and ob.name not in col.objects:
        for c in list(ob.users_collection):
            c.objects.unlink(ob)
        col.objects.link(ob)
    return ob


def _cyl(name, loc, radius, depth, mat, rot_deg=(0, 0, 0), verts=20, col=None):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=radius, depth=depth, location=loc)
    ob = bpy.context.active_object
    ob.name = name
    ob.rotation_euler = [math.radians(a) for a in rot_deg]
    for p in ob.data.polygons:
        p.use_smooth = True
    ob.data.materials.append(mat)
    if col and ob.name not in col.objects:
        for c in list(ob.users_collection):
            c.objects.unlink(ob)
        col.objects.link(ob)
    return ob


def _ico(name, loc, radius, mat, scale=(1, 1, 1), col=None):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=2, radius=radius, location=loc)
    ob = bpy.context.active_object
    ob.name = name
    ob.scale = scale
    bpy.ops.object.transform_apply(scale=True)
    for p in ob.data.polygons:
        p.use_smooth = True
    ob.data.materials.append(mat)
    if col and ob.name not in col.objects:
        for c in list(ob.users_collection):
            c.objects.unlink(ob)
        col.objects.link(ob)
    return ob


def setup_sunny_sky():
    """Rich golden-afternoon sunlight with 3D contrast; shadow-free sky bounce reduced ~60%."""
    lit.mood("day_bright")
    sun = bpy.data.objects["KeySun"]
    sun.data.energy = 2.0
    sun.data.color = (1.0, 0.89, 0.72)
    sun.data.angle = math.radians(2.2)
    sun.rotation_euler = [math.radians(46), math.radians(8), math.radians(42)]

    w = bpy.context.scene.world
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 0.48

    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    nt.links.new(tc.outputs["Generated"], sep.inputs[0])

    # Vibrant blue sky gradient -> soft warm horizon
    ramp_sky = nt.nodes.new("ShaderNodeValToRGB")
    ramp_sky.color_ramp.elements[0].position = 0.0
    ramp_sky.color_ramp.elements[0].color = (0.64, 0.84, 1.0, 1.0)
    ramp_sky.color_ramp.elements[1].position = 0.45
    ramp_sky.color_ramp.elements[1].color = (0.16, 0.48, 0.96, 1.0)
    nt.links.new(sep.outputs["Z"], ramp_sky.inputs["Fac"])

    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Scale"].default_value = (2.5, 2.5, 6.0)
    nt.links.new(tc.outputs["Generated"], mapping.inputs["Vector"])
    noise = nt.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 2.8
    noise.inputs["Detail"].default_value = 4.0
    noise.inputs["Roughness"].default_value = 0.55
    nt.links.new(mapping.outputs["Vector"], noise.inputs["Vector"])

    ramp_cld = nt.nodes.new("ShaderNodeValToRGB")
    ramp_cld.color_ramp.elements[0].position = 0.52
    ramp_cld.color_ramp.elements[0].color = (0.0, 0.0, 0.0, 1.0)
    ramp_cld.color_ramp.elements[1].position = 0.74
    ramp_cld.color_ramp.elements[1].color = (0.85, 0.85, 0.85, 1.0)
    nt.links.new(noise.outputs["Fac"], ramp_cld.inputs["Fac"])

    mix = nt.nodes.new("ShaderNodeMix")
    mix.data_type = "RGBA"
    nt.links.new(ramp_cld.outputs["Color"], mix.inputs[0])
    nt.links.new(ramp_sky.outputs["Color"], mix.inputs[6])
    mix.inputs[7].default_value = (1.0, 0.98, 0.95, 1.0)
    nt.links.new(mix.outputs[2], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    # Gentle shadow-free bounce lights (~60% softer so 3D shading & colors stay rich)
    for name, loc, energy, col in (
        ("SkyBounce_N", (0, 16, 10), 16.0, (0.78, 0.88, 1.0)),
        ("SkyBounce_S", (0, -14, 10), 14.0, (1.0, 0.90, 0.76)),
    ):
        lamp = bpy.data.objects.new(name, bpy.data.lights.new(name, "AREA"))
        bpy.context.scene.collection.objects.link(lamp)
        lamp.data.energy, lamp.data.color, lamp.data.size = energy, col, 10.0
        lamp.data.use_shadow = False
        lamp.location = loc
        lamp.rotation_euler = (Vector((0, 0, 2.5)) - lamp.location).to_track_quat("-Z", "Y").to_euler()


def build_ground_and_plaza(col):
    # Lush sunlit grass field surrounding the park plaza
    grass_mat = _mat("ParkGrass", (0.18, 0.52, 0.16), roughness=0.9)
    _box("ParkGrass_Ground", (0, 0, -0.15), (140, 140, 0.26), grass_mat, bevel=0.0, col=col)

    # Warm sunlit terracotta/sandstone cobblestone walkway (richer, less washed-out grey)
    plaza_mat = bpy.data.materials.new("PlazaPaving")
    plaza_mat.use_nodes = True
    nt = plaza_mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.85
    tc = nt.nodes.new("ShaderNodeTexCoord")
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.inputs["Scale"].default_value = 0.90
    brick.inputs["Mortar Size"].default_value = 0.035
    brick.inputs["Color1"].default_value = (0.72, 0.60, 0.48, 1.0)
    brick.inputs["Color2"].default_value = (0.62, 0.50, 0.39, 1.0)
    brick.inputs["Mortar"].default_value = (0.40, 0.34, 0.28, 1.0)
    nt.links.new(tc.outputs["Object"], brick.inputs["Vector"])
    nt.links.new(brick.outputs["Color"], bsdf.inputs["Base Color"])
    _box("Plaza_Paving", (0, -0.5, -0.05), (28, 22, 0.10), plaza_mat, bevel=0.02, col=col)

    # Raised sandstone curbs & park grass lawn strips framing the plaza
    curb_mat = _mat("PlazaCurb", (0.76, 0.70, 0.62), roughness=0.8)
    _box("Curb_Back", (0, -11.5, 0.12), (28.8, 0.6, 0.28), curb_mat, bevel=0.04, col=col)
    _box("Curb_Left", (-14.2, -0.5, 0.12), (0.6, 22.6, 0.28), curb_mat, bevel=0.04, col=col)
    _box("Curb_Right", (14.2, -0.5, 0.12), (0.6, 22.6, 0.28), curb_mat, bevel=0.04, col=col)


def build_park_bench(col, loc=(0, -2.5, 0)):
    """Hero park bench at loc, facing +Y, seat top at Z=1.42."""
    wood = _mat("BenchWood", (0.48, 0.25, 0.12), roughness=0.62)
    iron = _mat("BenchIron", (0.10, 0.11, 0.13), roughness=0.45, metallic=0.65)
    bx, by, bz = loc
    for dy in (-0.42, 0.0, 0.42):
        _box(f"Bench_Seat_{dy:+.2f}", (bx, by + dy, bz + 1.35), (9.6, 0.36, 0.14), wood, bevel=0.03, smooth=True, col=col)
    for dz, dy in ((2.05, -0.68), (2.52, -0.74), (2.98, -0.80)):
        _box(f"Bench_Back_{dz:.2f}", (bx, by + dy, bz + dz), (9.6, 0.14, 0.36), wood, rot_deg=(-8, 0, 0), bevel=0.03, smooth=True, col=col)
    for sx in (-4.45, 4.45):
        _box(f"Bench_LegF_{sx:+.1f}", (bx + sx, by + 0.42, bz + 0.66), (0.24, 0.26, 1.32), iron, bevel=0.03, smooth=True, col=col)
        _box(f"Bench_LegB_{sx:+.1f}", (bx + sx, by - 0.56, bz + 1.55), (0.24, 0.28, 3.10), iron, bevel=0.03, smooth=True, col=col)
        _box(f"Bench_Arm_{sx:+.1f}", (bx + sx, by - 0.06, bz + 2.05), (0.26, 1.25, 0.16), iron, bevel=0.03, smooth=True, col=col)
        _box(f"Bench_ArmPost_{sx:+.1f}", (bx + sx, by + 0.42, bz + 1.70), (0.18, 0.18, 0.68), iron, bevel=0.02, smooth=True, col=col)


def build_cafe_and_town(col):
    """Linked CC0 KayKit cafe storefront & patio tables brought closer behind the bench/plaza."""
    wall_y = -9.5
    for x, asset, rot in (
        (-11.5, "kk-wall_window_open", 0),
        (-2.5, "kk-wall_orderwindow_decorated", 0),
        (6.8, "kk-door_A", 0),
        (12.5, "kk-wall_decorated", 0),
    ):
        world.load_kit_asset(asset, loc=(x, wall_y, 0), rot_z=rot)
    cafe_wall = _mat("CafeFacade", (0.90, 0.82, 0.70), roughness=0.78)
    cafe_roof = _mat("CafeRoof", (0.74, 0.30, 0.22), roughness=0.72)
    awning_red = _mat("CafeAwning", (0.84, 0.18, 0.18), roughness=0.65)
    _box("Cafe_BackWall", (0, -13.5, 6.5), (34, 1.0, 13.0), cafe_wall, bevel=0.05, col=col)
    _box("Cafe_SideL", (-17.0, -11.5, 6.5), (1.0, 5.0, 13.0), cafe_wall, bevel=0.05, col=col)
    _box("Cafe_SideR", (17.0, -11.5, 6.5), (1.0, 5.0, 13.0), cafe_wall, bevel=0.05, col=col)
    _box("Cafe_Roof", (0, -11.5, 13.4), (35.5, 6.5, 1.2), cafe_roof, bevel=0.08, col=col)
    _box("Cafe_Awning", (-2.5, -8.0, 8.2), (16.0, 3.2, 0.45), awning_red, rot_deg=(18, 0, 0), bevel=0.06, col=col)

    # Linked KayKit patio cafe tables & chairs placed closer behind the bench so wide/medium shots feel lively!
    for tx, ty in ((-6.2, -5.8), (6.2, -5.8)):
        world.load_kit_asset("kk-table_round_A_small_decorated", loc=(tx, ty, 0), rot_z=15)
        world.load_kit_asset("kk-kaykit-restaurant-chair_A", loc=(tx - 2.1, ty + 0.3, 0), rot_z=100)
        world.load_kit_asset("kk-kaykit-restaurant-chair_B", loc=(tx + 2.1, ty - 0.2, 0), rot_z=-80)

    # Foreground/side patio table
    world.load_kit_asset("kk-table_round_A_decorated", loc=(10.5, 1.5, 0), rot_z=-20)
    world.load_kit_asset("kk-kaykit-restaurant-chair_A", loc=(8.2, 1.5, 0), rot_z=85)

    # Distant cheerful town buildings enclosing +X, -X, +Y horizons
    town_specs = [
        ("TownBldg_L1", (-28, -4, 7.5), (8, 12, 15), (0.82, 0.87, 0.94)),
        ("TownBldg_L2", (-28, 14, 6.0), (8, 11, 12), (0.94, 0.82, 0.66)),
        ("TownBldg_R1", (28, -2, 8.0), (8, 13, 16), (0.92, 0.78, 0.72)),
        ("TownBldg_R2", (28, 15, 6.5), (8, 10, 13), (0.76, 0.88, 0.80)),
        ("TownBldg_F1", (-18, 42, 8.5), (14, 8, 17), (0.92, 0.86, 0.74)),
        ("TownBldg_F2", (0, 44, 10.0), (14, 8, 20), (0.80, 0.85, 0.94)),
        ("TownBldg_F3", (18, 42, 8.0), (14, 8, 16), (0.94, 0.81, 0.77)),
    ]
    for name, loc, sz, rgb in town_specs:
        _box(name, loc, sz, _mat(name + "_M", rgb, roughness=0.8), bevel=0.08, col=col)
        _box(name + "_Roof", (loc[0], loc[1], loc[2] * 2 + 0.5), (sz[0] + 0.8, sz[1] + 0.8, 1.0),
             _mat(name + "_RM", (0.45, 0.34, 0.30), roughness=0.75), bevel=0.06, col=col)


def build_trees_and_lamps(col):
    bark = _mat("TreeBark", (0.36, 0.21, 0.11), roughness=0.88)
    leaf1 = _mat("TreeLeafA", (0.14, 0.56, 0.18), roughness=0.76)
    leaf2 = _mat("TreeLeafB", (0.20, 0.66, 0.22), roughness=0.74)
    flower1 = _mat("FlowerPink", (0.96, 0.36, 0.56), roughness=0.6)
    flower2 = _mat("FlowerGold", (1.0, 0.78, 0.18), roughness=0.6)
    lamp_metal = _mat("LampIron", (0.12, 0.13, 0.16), roughness=0.4, metallic=0.7)
    lamp_glass = _mat("LampGlass", (1.0, 0.94, 0.78), roughness=0.2, emission=(1.0, 0.92, 0.75), emission_strength=0.45)
    planter_stone = _mat("PlanterStone", (0.70, 0.64, 0.56), roughness=0.8)

    # Trees brought closer so lush green canopies frame shots cleanly (while keeping +X walk aisle clear!)
    tree_spots = [(-9.2, -4.8), (11.2, -5.0), (-12.5, 4.5), (12.5, 4.5), (-8.5, 14.5), (8.5, 14.5)]
    for i, (tx, ty) in enumerate(tree_spots):
        _cyl(f"Tree_Trunk_{i}", (tx, ty, 3.0), 0.52, 6.0, bark, verts=14, col=col)
        m = leaf1 if i % 2 == 0 else leaf2
        _ico(f"Tree_TopA_{i}", (tx, ty, 7.1), 2.7, m, scale=(1.1, 1.1, 0.9), col=col)
        _ico(f"Tree_TopB_{i}", (tx + 1.1, ty - 0.5, 6.3), 1.9, m, col=col)
        _ico(f"Tree_TopC_{i}", (tx - 1.0, ty + 0.6, 6.5), 2.0, m, col=col)

    # Flowering planters framing bench & plaza sides while leaving (X=+5.0..+7.6) open brick walkway clear
    for i, (px, py) in enumerate(((-5.6, -2.5), (8.6, -2.5), (-7.0, 0.2), (8.8, 1.0))):
        _box(f"Planter_{i}", (px, py, 0.45), (2.2, 1.3, 0.9), planter_stone, bevel=0.05, col=col)
        _ico(f"Bush_{i}", (px, py, 1.32), 0.92, leaf2, scale=(1.2, 0.85, 0.85), col=col)
        fm = flower1 if i % 2 == 0 else flower2
        for dx, dy, dz in ((-0.45, 0.25, 1.8), (0.35, 0.35, 1.75), (0.0, -0.2, 1.9)):
            _ico(f"Flower_{i}_{dx}_{dy}", (px + dx, py + dy, dz), 0.22, fm, col=col)

    # Wider park lampposts (+/-8.2, -4.5) so upper-right wig fly-off sky stays 100% clear!
    for lx, ly in ((-8.2, -4.5), (8.2, -4.5)):
        _cyl(f"LampPost_{lx}", (lx, ly, 4.5), 0.16, 9.0, lamp_metal, verts=12, col=col)
        _box(f"LampBase_{lx}", (lx, ly, 0.45), (0.6, 0.6, 0.9), lamp_metal, bevel=0.04, smooth=True, col=col)
        _ico(f"LampGlobe_{lx}", (lx, ly, 9.3), 0.52, lamp_glass, col=col)


def build_story_props(col):
    """Gift box, open empty wallet, birthday cupcake, and bold wind streaks/leaves."""
    # 1. Wrapped Gift Box
    gift = bpy.data.objects.new("Prop_GiftBox", None)
    gift.empty_display_size = 0.5
    col.objects.link(gift)
    box_m = _mat("GiftWrap", (0.12, 0.64, 0.86), roughness=0.45)
    rib_m = _mat("GiftRibbon", (0.94, 0.16, 0.22), roughness=0.35)
    gold_m = _mat("GiftBow", (1.0, 0.78, 0.14), roughness=0.3, metallic=0.3)
    for part_ob in (
        _box("Gift_Cube", (0, 0, 0), (1.1, 1.1, 0.95), box_m, bevel=0.04, col=col),
        _box("Gift_Lid", (0, 0, 0.48), (1.18, 1.18, 0.20), box_m, bevel=0.03, col=col),
        _box("Gift_RibA", (0, 0, 0.05), (1.20, 0.22, 1.10), rib_m, bevel=0.02, col=col),
        _box("Gift_RibB", (0, 0, 0.05), (0.22, 1.20, 1.10), rib_m, bevel=0.02, col=col),
        _ico("Gift_Bow", (0, 0, 0.68), 0.26, gold_m, scale=(1.3, 0.8, 0.7), col=col),
    ):
        part_ob.parent = gift
    gift.location = (0, 0, -20)

    # 2. Open Empty Brown Wallet (clearly readable folded open V-shape with empty tan interior)
    wallet = bpy.data.objects.new("Prop_Wallet", None)
    wallet.empty_display_size = 0.4
    col.objects.link(wallet)
    leather = _mat("WalletLeather", (0.28, 0.14, 0.07), roughness=0.6)
    inner_w = _mat("WalletEmpty", (0.64, 0.50, 0.36), roughness=0.75)
    slot_w = _mat("WalletSlot", (0.16, 0.08, 0.04), roughness=0.8)
    for part_ob in (
        _box("Wallet_Left", (-0.30, 0.08, 0), (0.62, 0.08, 0.52), leather, rot_deg=(0, 0, -28), bevel=0.02, col=col),
        _box("Wallet_Right", (0.30, 0.08, 0), (0.62, 0.08, 0.52), leather, rot_deg=(0, 0, 28), bevel=0.02, col=col),
        _box("Wallet_InL", (-0.28, 0.13, -0.02), (0.50, 0.03, 0.36), inner_w, rot_deg=(0, 0, -28), bevel=0.01, col=col),
        _box("Wallet_InR", (0.28, 0.13, -0.02), (0.50, 0.03, 0.36), inner_w, rot_deg=(0, 0, 28), bevel=0.01, col=col),
        _box("Wallet_Void", (0.0, 0.02, 0.12), (0.90, 0.05, 0.14), slot_w, bevel=0.01, col=col),
    ):
        part_ob.parent = wallet
    wallet.location = (0, 0, -20)

    # 3. Birthday Cupcake with lit candle
    cup = bpy.data.objects.new("Prop_Cupcake", None)
    cup.empty_display_size = 0.35
    col.objects.link(cup)
    wrapper_m = _mat("CupcakeWrap", (0.90, 0.36, 0.52), roughness=0.6)
    frost_m = _mat("CupcakeFrosting", (1.0, 0.92, 0.82), roughness=0.4)
    candle_m = _mat("CandleBody", (0.24, 0.74, 0.96), roughness=0.45)
    flame_m = _mat("CandleFlame", (1.0, 0.72, 0.15), roughness=0.2, emission=(1.0, 0.65, 0.10), emission_strength=3.0)
    for part_ob in (
        _cyl("Cupcake_Base", (0, 0, 0), 0.34, 0.44, wrapper_m, verts=16, col=col),
        _ico("Cupcake_Frost", (0, 0, 0.28), 0.38, frost_m, scale=(1.0, 1.0, 0.75), col=col),
        _cyl("Cupcake_Candle", (0, 0, 0.66), 0.055, 0.40, candle_m, verts=10, col=col),
        _ico("Cupcake_Flame", (0, 0, 0.95), 0.11, flame_m, scale=(0.7, 0.7, 1.5), col=col),
    ):
        part_ob.parent = cup
    cup.location = (0, 0, -20)

    # 4. Wind Gust Streaks (thick sweeping cyan-white bands) + 12 Spinning Green Leaves (t=18.5-20.2s)
    # Build centered at (0,0,0) before parking at Z=-20 so animation pivots/places around local center!
    wind_m = _mat("WindStreak", (0.76, 0.96, 1.0), roughness=0.10, emission=(0.72, 0.95, 1.0), emission_strength=2.2, alpha=1.0)
    leaf_m = _mat("WindLeaf", (0.14, 0.78, 0.22), roughness=0.40)
    for i in range(6):
        ob = _box(f"WindStreak_{i}", (0, 0, 0), (4.6 + (i % 3) * 0.9, 0.14, 0.14), wind_m, bevel=0.05, smooth=True, col=col)
        ob.location = (0, 0, -20)
    for i in range(12):
        ob = _ico(f"WindLeaf_{i}", (0, 0, 0), 0.36, leaf_m, scale=(1.7, 0.9, 0.22), col=col)
        ob.location = (0, 0, -20)


def main():
    bpy.ops.wm.read_factory_settings(use_empty=True)
    c = cuts()
    ep_name = os.path.basename(os.path.dirname(os.path.dirname(__file__)))
    lit.setup_scene(duration_sec=c["duration_sec"] + 1.25, samples=32, name=ep_name)
    setup_sunny_sky()

    world_col = bpy.data.collections.new("World_ParkCafe")
    bpy.context.scene.collection.children.link(world_col)
    build_ground_and_plaza(world_col)
    build_park_bench(world_col, loc=(0.0, -2.5, 0.0))
    build_cafe_and_town(world_col)
    build_trees_and_lamps(world_col)
    build_story_props(world_col)

    save_scene()
    print("WORLD_OK:", bpy.context.scene.frame_start, bpy.context.scene.frame_end)


if __name__ == "__main__":
    main()
