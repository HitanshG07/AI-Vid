"""Build the bright high-rise BLOXCORP conference room with 3D city skyline, clouds, hinged glass door, and CC0 props."""
import math
import bpy

from engine import lighting_helpers as light
from engine import world_helpers as world


def material(name, color, roughness=0.65, emission=0.0, metallic=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    bsdf = mat.node_tree.nodes.get("Principled BSDF")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = roughness
    bsdf.inputs["Metallic"].default_value = metallic
    bsdf.inputs["Emission Color"].default_value = (*color, 1)
    bsdf.inputs["Emission Strength"].default_value = emission
    return mat


def mesh(name, dimensions, location, mat, shape="cube", bevel=0.03):
    if shape == "cube":
        bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    elif shape == "cylinder":
        bpy.ops.mesh.primitive_cylinder_add(vertices=24, radius=0.5, depth=1, location=location)
    elif shape == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=28, ring_count=16, radius=0.5, location=location)
    ob = bpy.context.object
    ob.name = name
    ob.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    ob.data.materials.append(mat)
    for face in ob.data.polygons:
        face.use_smooth = shape in ("sphere", "cylinder")
    if bevel and shape == "cube":
        mod = ob.modifiers.new("Bevel", "BEVEL")
        mod.width, mod.segments = bevel, 2
        ob.modifiers.new("WeightedNormal", "WEIGHTED_NORMAL")
    return ob


def text(name, body, size, xyz, mat, rot_z_deg=0.0):
    curve = bpy.data.curves.new(name, "FONT")
    curve.body, curve.size = body, size
    curve.align_x, curve.align_y = "CENTER", "CENTER"
    curve.extrude = 0.04
    ob = bpy.data.objects.new(name, curve)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = xyz
    ob.rotation_euler = (math.pi / 2, 0, math.radians(rot_z_deg))
    curve.materials.append(mat)
    return ob


def lamp(name, xyz, color, watts, kind="AREA", size=6.0, rot_deg=(0, 0, 0)):
    data = bpy.data.lights.new(name, kind)
    data.color = color
    data.energy = watts
    data.use_shadow = False  # Mandatory Eevee Next rule: zero frame-to-frame wall shimmer
    if kind == "AREA":
        data.size = size
    elif kind == "POINT":
        data.shadow_soft_size = size
    ob = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = xyz
    ob.rotation_euler = tuple(math.radians(a) for a in rot_deg)
    return ob


def build_skyline():
    """Real 3D high-rise city skyline with procedural window grids + soft white clouds outside glass."""
    sky_a = material("Skyscraper Slate", (0.10, 0.15, 0.24), roughness=0.38, metallic=0.45)
    sky_b = material("Skyscraper Steel", (0.16, 0.22, 0.33), roughness=0.32, metallic=0.55)
    sky_c = material("Skyscraper Dark", (0.07, 0.11, 0.19), roughness=0.42, metallic=0.35)

    # Procedural reflective/glowing window grid material for skyscraper facades
    grid_mat = bpy.data.materials.new("Skyscraper Window Grid")
    grid_mat.use_nodes = True
    nt = grid_mat.node_tree
    bsdf = nt.nodes["Principled BSDF"]
    bsdf.inputs["Roughness"].default_value = 0.12
    bsdf.inputs["Metallic"].default_value = 0.65
    tex_coord = nt.nodes.new("ShaderNodeTexCoord")
    brick = nt.nodes.new("ShaderNodeTexBrick")
    brick.inputs["Scale"].default_value = 3.8
    brick.inputs["Mortar Size"].default_value = 0.10
    brick.inputs["Mortar Smooth"].default_value = 0.0
    brick.inputs["Row Height"].default_value = 0.28
    brick.inputs["Brick Width"].default_value = 0.45
    brick.inputs["Color1"].default_value = (0.55, 0.80, 1.00, 1.0)
    brick.inputs["Color2"].default_value = (0.85, 0.94, 1.00, 1.0)
    brick.inputs["Mortar"].default_value = (0.06, 0.09, 0.16, 1.0)
    nt.links.new(tex_coord.outputs["Object"], brick.inputs["Vector"])
    nt.links.new(brick.outputs["Color"], bsdf.inputs["Base Color"])
    nt.links.new(brick.outputs["Color"], bsdf.inputs["Emission Color"])
    bsdf.inputs["Emission Strength"].default_value = 1.05

    # 11 varied-height towers clearly visible through front (+Y) and left (-X) floor-to-ceiling windows
    towers = [
        (-22, 20, -10, 7, 7, 28, sky_a),
        (-13, 22, -12, 8, 8, 36, sky_b),
        (-4,  24, -14, 9, 8, 42, sky_c),
        (5,   21, -11, 8, 8, 32, sky_a),
        (14,  20, -12, 9, 8, 38, sky_b),
        (23,  24, -13, 9, 9, 30, sky_c),
        (-18, 34, -16, 11, 10, 50, sky_b),
        (0,   36, -16, 12, 11, 56, sky_a),
        (18,  33, -15, 11, 10, 46, sky_c),
        # Outside left (-X) floor-to-ceiling windows
        (-24, 8,  -12, 8, 10, 34, sky_b),
        (-22, -8, -13, 9, 10, 38, sky_a),
    ]
    for i, (x, y, z0, w, d, h, mat) in enumerate(towers):
        mesh(f"Tower_{i}", (w, d, h), (x, y, z0 + h / 2), mat, bevel=0.05)
        # Windowed core sleeve slightly proud on facade for crisp window-grid silhouettes
        mesh(f"Tower_WinGrid_{i}", (w + 0.10, d + 0.10, h * 0.86), (x, y, z0 + h * 0.50), grid_mat, bevel=0)
        # Roof spire / crown on taller towers
        if h >= 46:
            mesh(f"Tower_Crown_{i}", (w * 0.55, d * 0.55, 3.2), (x, y, z0 + h + 1.6), sky_c, bevel=0.04)

    # Soft white clouds drifting in the upper skyline
    cloud_mat = material("Soft Cloud", (0.97, 0.98, 1.00), roughness=0.95, emission=0.45)
    clouds = [
        (-22, 56, 22, 12, 5, 4.5),
        (-16, 56, 23.5, 9, 5, 5.2),
        (10,  58, 25, 14, 5, 5.0),
        (17,  58, 26.2, 10, 5, 4.4),
        (28,  52, 19, 11, 5, 4.2),
        (-36, 16, 21, 5, 11, 4.2),
        (-36, -6, 23, 5, 13, 4.8),
    ]
    for i, (x, y, z, w, d, h) in enumerate(clouds):
        mesh(f"Cloud_{i}", (w, d, h), (x, y, z), cloud_mat, shape="sphere", bevel=0)


def setup_sky_gradient(scene):
    """Sunlit blue sky gradient in the World shader."""
    w = scene.world
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    tc = nt.nodes.new("ShaderNodeTexCoord")
    sep = nt.nodes.new("ShaderNodeSeparateXYZ")
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.0
    ramp.color_ramp.elements[0].color = (0.64, 0.82, 0.98, 1.0)  # sunlit horizon haze
    ramp.color_ramp.elements[1].position = 0.45
    ramp.color_ramp.elements[1].color = (0.18, 0.44, 0.88, 1.0)  # crisp sky blue zenith
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = 1.05
    out = nt.nodes.new("ShaderNodeOutputWorld")
    nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])
    nt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])


def build_office():
    floor_mat = material("Office Oak Floor", (0.42, 0.31, 0.21), roughness=0.50)
    accent_wall = material("Accent Navy Wall", (0.11, 0.16, 0.26), roughness=0.62)
    ceiling_mat = material("Office Ceiling", (0.86, 0.87, 0.90), roughness=0.8)
    mullion_mat = material("Window Mullion", (0.10, 0.12, 0.15), roughness=0.35, metallic=0.6)
    table_top_mat = material("Conference Table WarmWood", (0.36, 0.21, 0.11), roughness=0.32)
    table_leg_mat = material("Table Chrome", (0.28, 0.30, 0.34), roughness=0.25, metallic=0.8)
    sign_mat = material("BLOXCORP Sign", (0.96, 0.86, 0.48), roughness=0.25, emission=0.35)
    handle_mat = material("Door Handle", (0.80, 0.82, 0.86), roughness=0.2, metallic=0.9)
    jacket_mat = material("Draped Navy Jacket", (0.10, 0.14, 0.23), roughness=0.65)

    glass = material("Window Glass", (0.72, 0.86, 0.98), roughness=0.04)
    glass.surface_render_method = "BLENDED"
    glass.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.03

    door_glass = material("Door Glass", (0.65, 0.82, 0.96), roughness=0.08)
    door_glass.surface_render_method = "BLENDED"
    door_glass.node_tree.nodes["Principled BSDF"].inputs["Alpha"].default_value = 0.22

    # Floor & ceiling (20 x 22 studs: Y from -14 to +8)
    mesh("Office_Floor", (20.0, 22.0, 0.2), (0, -3.0, -0.1), floor_mat, bevel=0.0)
    mesh("Office_Ceiling", (20.4, 22.4, 0.3), (0, -3.0, 9.15), ceiling_mat, bevel=0.0)

    # Back wall (Y = -14.0): deep navy/slate accent wall with doorway cutout at X = 6.0..9.0
    mesh("Back_Wall_Main", (15.0, 0.3, 9.0), (-2.5, -14.0, 4.5), accent_wall, bevel=0.02)
    mesh("Back_Wall_Right", (1.0, 0.3, 9.0), (9.5, -14.0, 4.5), accent_wall, bevel=0.02)
    mesh("Back_Wall_DoorHeader", (3.2, 0.3, 2.0), (7.5, -14.0, 8.0), accent_wall, bevel=0.02)
    mesh("Door_Frame_L", (0.18, 0.36, 7.0), (5.95, -13.98, 3.5), mullion_mat, bevel=0.01)
    mesh("Door_Frame_R", (0.18, 0.36, 7.0), (9.05, -13.98, 3.5), mullion_mat, bevel=0.01)
    mesh("Door_Frame_Top", (3.28, 0.36, 0.18), (7.5, -13.98, 7.0), mullion_mat, bevel=0.01)

    # Hinged glass office door (hinge at X = 8.95, Y = -13.96 -> swings inward into room)
    door_hinge = bpy.data.objects.new("Door_Hinge", None)
    bpy.context.scene.collection.objects.link(door_hinge)
    door_hinge.location = (8.95, -13.96, 0.0)
    bpy.context.view_layer.update()
    door_parts = [
        mesh("GlassDoor_Stile_R", (0.16, 0.16, 6.85), (8.87, -13.96, 3.43), mullion_mat, bevel=0.01),
        mesh("GlassDoor_Stile_L", (0.16, 0.16, 6.85), (6.11, -13.96, 3.43), mullion_mat, bevel=0.01),
        mesh("GlassDoor_Rail_Bot", (2.76, 0.16, 0.22), (7.49, -13.96, 0.11), mullion_mat, bevel=0.01),
        mesh("GlassDoor_Rail_Top", (2.76, 0.16, 0.22), (7.49, -13.96, 6.74), mullion_mat, bevel=0.01),
        mesh("GlassDoor_Pane", (2.60, 0.05, 6.42), (7.49, -13.96, 3.43), door_glass, bevel=0),
        mesh("GlassDoor_Handle", (0.10, 0.26, 0.85), (6.28, -13.84, 3.2), handle_mat, shape="cylinder", bevel=0),
    ]
    for dp in door_parts:
        dp.parent = door_hinge
        dp.matrix_parent_inverse = door_hinge.matrix_world.inverted()

    # Crisp BLOXCORP wall sign on back wall (faces +Y toward Applicant's camera -> rot_z_deg=180)
    text("BLOXCORP_Sign", "BLOXCORP", 0.85, (-1.2, -13.80, 6.2), sign_mat, rot_z_deg=180.0)

    # Right wall (X = +10.0): deep navy/slate accent wall + BLOXCORP sign (faces -X -> rot_z_deg=90)
    mesh("Right_Wall", (0.3, 22.0, 9.0), (10.0, -3.0, 4.5), accent_wall, bevel=0.02)
    text("BLOXCORP_Side", "BLOXCORP", 0.72, (9.80, -0.2, 6.4), sign_mat, rot_z_deg=90.0)

    # Front & Left walls: floor-to-ceiling windows overlooking city skyline
    mesh("Front_Window_Sill", (20.0, 0.35, 0.65), (0, 8.0, 0.325), mullion_mat, bevel=0.01)
    mesh("Front_Window_Header", (20.0, 0.35, 0.7), (0, 8.0, 8.65), mullion_mat, bevel=0.01)
    for mx in (-9.85, -5.0, 0.0, 5.0, 9.85):
        mesh(f"Front_Mullion_{mx}", (0.24, 0.32, 8.0), (mx, 8.0, 4.65), mullion_mat, bevel=0.01)
    mesh("Front_Glass", (19.6, 0.04, 7.7), (0, 8.0, 4.5), glass, bevel=0)

    mesh("Left_Window_Sill", (0.35, 22.0, 0.65), (-10.0, -3.0, 0.325), mullion_mat, bevel=0.01)
    mesh("Left_Window_Header", (0.35, 22.0, 0.7), (-10.0, -3.0, 8.65), mullion_mat, bevel=0.01)
    for my in (-13.85, -8.5, -3.0, 2.5, 7.85):
        mesh(f"Left_Mullion_{my}", (0.32, 0.24, 8.0), (-10.0, my, 4.65), mullion_mat, bevel=0.01)
    mesh("Left_Glass", (0.04, 21.6, 7.7), (-10.0, -3.0, 4.5), glass, bevel=0)

    # Long warm-wood conference table in center (top at Z = 2.45)
    mesh("Conference_Table_Top", (12.8, 3.2, 0.22), (0.0, 0.0, 2.34), table_top_mat, bevel=0.04)
    for lx in (-4.8, 4.8):
        for ly in (-1.0, 1.0):
            mesh(f"Table_Leg_{lx}_{ly}", (0.22, 0.22, 2.23), (lx, ly, 1.115), table_leg_mat, shape="cylinder", bevel=0)

    # Linked CC0 office chairs (kk-chair_A faces -Y at rot_z=0, so Applicant faces +Y at 180, +Y row faces -Y at 0)
    world.load_kit_asset("kk-chair_A", loc=(0.0, -2.85, 0), rot_z=180.0, target_height=3.4, name="Chair_Applicant")
    world.load_kit_asset("kk-chair_A", loc=(-4.6, 2.85, 0), rot_z=0.0, target_height=3.4, name="Chair_Interviewer1")
    world.load_kit_asset("kk-chair_A", loc=(0.0, 2.85, 0), rot_z=0.0, target_height=3.4, name="Chair_Interviewer2")
    world.load_kit_asset("kk-chair_A", loc=(4.6, 2.85, 0), rot_z=0.0, target_height=3.4, name="Chair_Marcus")

    # Dark navy suit jacket draped over Marcus's empty chair on Shot 15
    chair_jacket = mesh("Marcus_Chair_Jacket", (1.65, 0.34, 1.35), (4.6, 3.25, 2.68), jacket_mat, bevel=0.06)

    # Linked CC0 potted green plants in corners
    world.load_kit_asset("kk-cactus_medium_A", loc=(-8.6, 6.8, 0), rot_z=25.0, target_height=3.6, name="Plant_NW")
    world.load_kit_asset("kk-cactus_medium_B", loc=(8.6, 6.8, 0), rot_z=-35.0, target_height=3.4, name="Plant_NE")
    world.load_kit_asset("kk-cactus_small_A", loc=(-8.6, -12.6, 0), rot_z=15.0, target_height=2.5, name="Plant_SW")

    # Linked CC0 wall frames on back & right walls
    world.load_kit_asset("kk-pictureframe_large_A", loc=(-5.8, -13.82, 4.9), rot_z=0.0, target_height=2.2, name="Frame_Back_L")
    world.load_kit_asset("kk-pictureframe_medium", loc=(9.82, -2.0, 4.9), rot_z=-90.0, target_height=1.8, name="Frame_Right_1")
    world.load_kit_asset("kk-pictureframe_medium", loc=(9.82, 2.2, 4.9), rot_z=-90.0, target_height=1.8, name="Frame_Right_2")

    # Contrast lighting (ZERO shadow-casting -> 0.0 wall shimmer)
    lamp("Ceiling_Key_Center", (0.0, -1.5, 8.4), (1.0, 0.94, 0.84), 280, "AREA", size=8.0, rot_deg=(15, 0, 0))
    lamp("Window_Sky_Fill_N", (0.0, 7.2, 5.0), (0.65, 0.82, 1.0), 200, "AREA", size=8.0, rot_deg=(-90, 0, 0))
    lamp("Window_Key_Warm_W", (-9.0, -1.0, 5.8), (1.0, 0.90, 0.74), 680, "AREA", size=6.0, rot_deg=(10, -75, 0))
    lamp("Back_Wall_Bounce", (0.0, -7.0, 6.5), (1.0, 0.92, 0.82), 90, "AREA", size=6.0, rot_deg=(35, 0, 0))
    return door_hinge, chair_jacket


def build_props():
    """Create the crisp APPLICATION sheets (Interviewer1 + Applicant walk-in) and kraft cardboard PIZZA BOX."""
    paper_mat = material("Application Paper", (0.96, 0.96, 0.93), roughness=0.68)
    ink_mat = material("Application Ink", (0.08, 0.10, 0.14), roughness=0.8)

    resume = mesh("Resume_Sheet", (1.02, 0.03, 1.28), (-4.6, 1.92, 2.72), paper_mat, bevel=0.002)
    resume_hdr = text("Resume_Title", "APPLICATION", 0.125, (-4.6, 1.90, 3.16), ink_mat, rot_z_deg=0.0)
    resume_hdr.parent = resume
    resume_hdr.matrix_parent_inverse = resume.matrix_world.inverted()

    app_paper = mesh("Applicant_Paper", (0.92, 0.03, 1.18), (7.5, -16.2, 2.6), paper_mat, bevel=0.002)
    app_hdr = text("Applicant_Paper_Title", "APPLICATION", 0.115, (7.5, -16.18, 3.0), ink_mat, rot_z_deg=180.0)
    app_hdr.parent = app_paper
    app_hdr.matrix_parent_inverse = app_paper.matrix_world.inverted()

    # Proper kraft-brown cardboard pizza box with red pizza graphic & cheese emblem on lid
    kraft_mat = material("Pizza Kraft Cardboard", (0.56, 0.39, 0.22), roughness=0.82)
    red_logo_mat = material("Pizza Box Red", (0.76, 0.05, 0.05), roughness=0.52)
    cheese_mat = material("Pizza Box Gold", (0.94, 0.72, 0.22), roughness=0.45)

    pizza_box = mesh("Pizza_Box", (1.68, 1.68, 0.26), (4.2, 0.2, 2.58), kraft_mat, bevel=0.015)
    pizza_red = mesh("Pizza_Box_Logo", (1.16, 1.16, 0.02), (4.2, 0.2, 2.72), red_logo_mat, shape="cylinder", bevel=0)
    pizza_red.parent = pizza_box
    pizza_red.matrix_parent_inverse = pizza_box.matrix_world.inverted()
    pizza_gold = mesh("Pizza_Box_Pie", (0.78, 0.78, 0.025), (4.2, 0.2, 2.728), cheese_mat, shape="cylinder", bevel=0)
    pizza_gold.parent = pizza_box
    pizza_gold.matrix_parent_inverse = pizza_box.matrix_world.inverted()
    return resume, app_paper, pizza_box


def build(duration):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = light.setup_scene(duration, 32, "RobloxDevResume")
    sun = light.mood("day_bright")
    sun.data.use_shadow = False  # Bright clean daylight with zero shadow shimmer
    sun.data.energy = 1.9
    setup_sky_gradient(scene)

    build_skyline()
    door_hinge, chair_jacket = build_office()
    resume, app_paper, pizza_box = build_props()
    return scene, door_hinge, chair_jacket, resume, app_paper, pizza_box
