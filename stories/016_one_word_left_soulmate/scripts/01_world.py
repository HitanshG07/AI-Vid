"""Build the episode's golden-hour town square and bus stop."""

import math
import random
import sys
from pathlib import Path

import bpy

EP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EP.parents[1] / "blender_v7"))
from engine import lighting_helpers as lights, world_helpers as world


def material(name, color, metallic=0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Metallic"].default_value = metallic
    shader.inputs["Roughness"].default_value = 0.48
    return mat


def block(name, xyz, size, mat, bevel=0.07):
    bpy.ops.mesh.primitive_cube_add(size=1, location=xyz)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = size
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    obj.data.materials.append(mat)
    if bevel:
        modifier = obj.modifiers.new("Rounded edges", "BEVEL")
        modifier.width = bevel
        modifier.segments = 2
        obj.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")
    return obj


def textured(mat, colors, axes=(1, 1, 1), masonry=False):
    tree = mat.node_tree
    coords = tree.nodes.new("ShaderNodeTexCoord")
    scale = tree.nodes.new("ShaderNodeVectorMath")
    scale.operation = "MULTIPLY"
    scale.inputs[1].default_value = axes
    tree.links.new(coords.outputs["Object"], scale.inputs[0])
    noise = tree.nodes.new("ShaderNodeTexNoise")
    noise.inputs["Scale"].default_value = 5 if masonry else 12
    tree.links.new(scale.outputs[0], noise.inputs["Vector"])
    ramp = tree.nodes.new("ShaderNodeValToRGB")
    for element, color in zip(ramp.color_ramp.elements, colors):
        element.color = (*color, 1)
    tree.links.new(noise.outputs["Fac"], ramp.inputs[0])
    shader = tree.nodes["Principled BSDF"]
    bump = tree.nodes.new("ShaderNodeBump")
    bump.inputs["Distance"].default_value = 0.035
    bump.inputs["Strength"].default_value = 0.45
    tree.links.new(bump.outputs[0], shader.inputs["Normal"])
    if masonry:
        brick = tree.nodes.new("ShaderNodeTexBrick")
        brick.inputs["Scale"].default_value = 1.25
        brick.inputs["Mortar Size"].default_value = 0.025
        brick.inputs["Mortar"].default_value = (0.18, 0.13, 0.10, 1)
        tree.links.new(scale.outputs[0], brick.inputs["Vector"])
        tree.links.new(ramp.outputs[0], brick.inputs["Color1"])
        brick.inputs["Color2"].default_value = (*colors[0], 1)
        tree.links.new(brick.outputs["Color"], shader.inputs["Base Color"])
        bump.invert = True
        tree.links.new(brick.outputs["Fac"], bump.inputs["Height"])
    else:
        tree.links.new(ramp.outputs[0], shader.inputs["Base Color"])
        tree.links.new(noise.outputs["Fac"], bump.inputs["Height"])
    return mat


def luminous(name, color, strength):
    mat = material(name, color)
    shader = mat.node_tree.nodes["Principled BSDF"]
    shader.inputs["Emission Color"].default_value = (*color, 1)
    shader.inputs["Emission Strength"].default_value = strength
    return mat


def sign(name, caption, position, size, mat):
    data = bpy.data.curves.new(name, "FONT")
    data.body, data.size, data.align_x, data.align_y = caption, size, "CENTER", "CENTER"
    ob = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(ob)
    ob.location = position
    ob.rotation_euler = (math.pi / 2, 0, math.pi)
    data.materials.append(mat)


def point_light(name, position, energy):
    data = bpy.data.lights.new(name, "POINT")
    data.color, data.energy, data.shadow_soft_size = (1, 0.52, 0.22), energy, 0.42
    data.use_shadow = False
    obj = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(obj)
    obj.location = position


bpy.ops.wm.read_factory_settings(use_empty=True)
scene = lights.setup_scene(25, samples=32, name="Episode 016")
sun = lights.mood("golden_hour")
sun.rotation_euler = tuple(map(math.radians, (63, -16, 142)))
sun.data.color, sun.data.energy, sun.data.angle = (1, 0.73, 0.45), 3.7, math.radians(1.8)
nodes = scene.world.node_tree.nodes
links = scene.world.node_tree.links
sky = nodes.new("ShaderNodeBackground")
sky.inputs["Strength"].default_value = 1.1
direction = nodes.new("ShaderNodeTexCoord")
separate = nodes.new("ShaderNodeSeparateXYZ")
links.new(direction.outputs["Normal"], separate.inputs[0])
height = nodes.new("ShaderNodeMath")
height.operation = "ABSOLUTE"
links.new(separate.outputs["Z"], height.inputs[0])
gradient = nodes.new("ShaderNodeValToRGB")
ramp = gradient.color_ramp
ramp.elements.remove(ramp.elements[1])
for index, (position, color) in enumerate(((0, (0.99, 0.35, 0.12, 1)), (0.09, (0.99, 0.61, 0.34, 1)),
                                            (0.24, (0.22, 0.42, 0.70, 1)), (0.52, (0.035, 0.14, 0.38, 1)))):
    stop = ramp.elements[0] if index == 0 else ramp.elements.new(position)
    stop.position, stop.color = position, color
links.new(height.outputs[0], gradient.inputs[0])
cloud_stretch = nodes.new("ShaderNodeVectorMath")
cloud_stretch.operation = "MULTIPLY"
cloud_stretch.inputs[1].default_value = (1.4, 1.4, 5.8)
links.new(direction.outputs["Normal"], cloud_stretch.inputs[0])
cloud = nodes.new("ShaderNodeTexNoise")
cloud.inputs["Scale"].default_value = 4.5
links.new(cloud_stretch.outputs[0], cloud.inputs["Vector"])
coverage = nodes.new("ShaderNodeValToRGB")
coverage.color_ramp.elements[0].position = 0.48
coverage.color_ramp.elements[1].position = 0.70
links.new(cloud.outputs["Fac"], coverage.inputs[0])
cloud_color = nodes.new("ShaderNodeMixRGB")
links.new(coverage.outputs[0], cloud_color.inputs[0])
links.new(gradient.outputs[0], cloud_color.inputs[1])
cloud_color.inputs[2].default_value = (1.0, 0.57, 0.31, 1)
links.new(cloud_color.outputs[0], sky.inputs["Color"])
nodes["Background"].inputs["Color"].default_value = (0.24, 0.43, 0.80, 1)
nodes["Background"].inputs["Strength"].default_value = 0.65
camera_ray = nodes.new("ShaderNodeLightPath")
mix = nodes.new("ShaderNodeMixShader")
links.new(camera_ray.outputs["Is Camera Ray"], mix.inputs[0])
links.new(nodes["Background"].outputs[0], mix.inputs[1])
links.new(sky.outputs[0], mix.inputs[2])
links.new(mix.outputs[0], nodes["World Output"].inputs["Surface"])
scene.render.engine = "CYCLES"
scene.cycles.device = "GPU"
scene.cycles.samples = 32
scene.cycles.use_denoising = True
scene.cycles.denoiser = "OPTIX"
scene.cycles.use_animated_seed = False
scene.render.image_settings.color_mode = "RGB"

stone = textured(material("Sandstone pavers", (0.45, 0.38, 0.32)),
                 ((0.19, 0.16, 0.13), (0.60, 0.49, 0.37)), (0.67, 0.67, 0.67), True)
asphalt = textured(material("Dark asphalt", (0.04, 0.05, 0.06)),
                   ((0.020, 0.026, 0.034), (0.10, 0.105, 0.12)))
steel = material("Teal enamel", (0.035, 0.22, 0.23), 0.22)
wood = textured(material("Oiled bench oak", (0.46, 0.22, 0.085)),
                ((0.11, 0.045, 0.018), (0.52, 0.26, 0.089)), (0.08, 1, 1))
glass = luminous("Warm shop glazing", (0.86, 0.37, 0.105), 0.85)
trim = material("Ivory masonry", (0.75, 0.64, 0.43))
ink = material("Deep window trim", (0.022, 0.046, 0.051), 0.18)
paint = material("Road markings", (0.80, 0.69, 0.44))
canvas = material("Striped awning cream", (0.79, 0.72, 0.49))
shade = material("Striped awning terracotta", (0.53, 0.074, 0.040))
block("Stone-paved square", (0, 8, -0.17), (90, 28.6, 0.34), stone)
block("Asphalt street", (0, -10.2, -0.35), (90, 8.8, 0.30), asphalt)
block("Opposite sidewalk", (0, -17.9, -0.17), (90, 6.6, 0.34), stone)
for x in range(-44, 45, 2):
    for y in (-6.38, -14.50):
        block("Chamfered curb block", (x, y, -0.08), (1.96, 0.36, 0.24), trim, 0.035)
for x in range(-43, 44, 4):
    block("Dashed center paint", (x, -10.35, -0.193), (2.2, 0.15, 0.014), paint, 0)

for i, rgb in enumerate(((0.35, 0.10, 0.052), (0.48, 0.26, 0.10), (0.10, 0.26, 0.23),
                         (0.36, 0.15, 0.09), (0.21, 0.29, 0.12))):
    x = (i - 2) * 8.4
    height = 9.0 + (i % 3) * 1.6
    facade = material(f"Facade {i + 1}", rgb)
    if i in (0, 1, 3):
        textured(facade, (tuple(v * .68 for v in rgb), tuple(v * 1.45 for v in rgb)), (1, 1, 1), True)
        tree = facade.node_tree
        coords = next(n for n in tree.nodes if n.type == "TEX_COORD")
        map_axes = tree.nodes.new("ShaderNodeVectorRotate")
        map_axes.rotation_type = "X_AXIS"
        map_axes.inputs["Angle"].default_value = math.pi / 2
        tree.links.new(coords.outputs["Object"], map_axes.inputs["Vector"])
        tree.links.new(map_axes.outputs[0], next(n for n in tree.nodes if n.type == "VECT_MATH").inputs[0])
    else:
        textured(facade, (tuple(v * .76 for v in rgb), tuple(v * 1.22 for v in rgb)))
    block(f"Shop building {i + 1}", (x, -18.2, height / 2), (8.05, 3.6, height), facade)
    block("Storefront cornice", (x, -16.32, height - 0.16), (8.35, 0.70, 0.39), trim)
    for dx in (-3.85, 3.85):
        block("Masonry pilaster", (x + dx, -16.34, 2.1), (0.34, 0.28, 4.2), trim)
    for dx in (-2.45, 0, 2.45):
        for z, width, tall in ((2.0, 1.94, 2.8), (6.13, 1.43, 2.07), (height - 1.25, 1.32, 1.13)):
            block("Window stone surround", (x + dx, -16.36, z), (width + .26, .23, tall + .25), trim)
            block("Amber display glass", (x + dx, -16.20, z), (width, .12, tall), glass)
            block("Dark window mullion", (x + dx, -16.10, z), (.075, .10, tall), ink, .01)
            block("Dark cross rail", (x + dx, -16.10, z - .12), (width, .10, .075), ink, .01)
            block("Stone window sill", (x + dx, -16.1, z - tall / 2 - .11), (width + .31, .45, .20), trim)
    for n in range(14):
        segment = block("Striped café cloth", (x - 3.25 + n * .50, -15.68, 3.66),
                        (.50, 1.58, .10), canvas if n % 2 else shade, .04)
        segment.rotation_euler.x = math.radians(-13)
        block("Striped cloth valance", (segment.location.x, -14.92, 3.39),
              (.50, .10, .41), canvas if n % 2 else shade, .085)
    block("Painted shop sign", (x, -16.22, 4.45), (5.5, .25, .71), ink, .12)
    sign("Shop lettering", ("BAKERY", "SUNSET CAFE", "FLOWER SHOP", "BOOKS", "MARKET")[i],
         (x, -16.07, 4.47), .55, canvas)
    for dx in (-3.2, 3.2):
        block("Hanging lantern", (x + dx, -15.92, 4.43), (.32, .37, .49), glass)
        block("Lantern cap", (x + dx, -15.92, 4.73), (.44, .46, .15), ink)
        point_light("Shop lantern pool", (x + dx, -15.49, 4.25), 85)

for x in (0.5, 9.5):
    for y in (-4.5, -1.5):
        block("Bus shelter post", (x, y, 3.65), (0.23, 0.23, 7.3), steel)
block("Bus shelter roof", (5, -3, 7.35), (9.55, 3.65, 0.30), steel)
block("Bus shelter signboard", (5, -1.44, 6.92), (8.9, 0.17, 0.63), steel)
sign("Route lettering", "07  /  TOWN SQUARE", (5, -1.34, 6.92), .40, canvas)
panel = material("Clear laminated shelter glass", (0.33, 0.59, 0.63))
pn = panel.node_tree.nodes
pk = panel.node_tree.links
transparent = pn.new("ShaderNodeBsdfTransparent")
mix_glass = pn.new("ShaderNodeMixShader")
mix_glass.inputs[0].default_value = 0.095
pk.new(transparent.outputs[0], mix_glass.inputs[1])
pk.new(pn["Principled BSDF"].outputs[0], mix_glass.inputs[2])
pk.new(mix_glass.outputs[0], pn["Material Output"].inputs[0])
for x in (2.05, 5.00, 7.95):
    block("Clear rear shelter panel", (x, -4.5, 3.66), (2.89, .048, 5.2), panel, 0)
    block("Shelter glazing safety stripe", (x, -4.45, 2.95), (2.90, .055, .070), canvas, 0)
for x in (0.48, 9.52):
    block("Clear end shelter panel", (x, -3.21, 3.68), (.048, 2.52, 5.18), panel, 0)
block("Shelter oak seat", (5, -3.90, 1.19), (6.15, .76, .19), wood)

bench_center = -7.85
for x in (-10.54, -5.17):
    block("Cast iron bench foot", (x, -1.58, .42), (.25, 1.02, .84), steel)
    block("Cast iron curved bench back support", (x, -2.16, 1.53), (.18, .24, 1.67), steel)
for y in (-1.92, -1.59, -1.26, -.93):
    block("Bench seat oak slat", (bench_center, y, .83), (7.12, .30, .15), wood)
for z in (1.44, 1.82, 2.20):
    block("Bench back oak slat", (bench_center, -2.10, z), (7.12, .16, .32), wood)

for x in (-10.4, -7.2, -3.3, 14.0):
    world.load_kit_asset("kits/kaykit-restaurant/table_round_A.gltf", (x, -5.0, 0), target_height=1.63)
    for j, dx in enumerate((-.99, .99)):
        world.load_kit_asset("kits/kaykit-restaurant/chair_A.gltf", (x + dx, -4.92, 0),
                             rot_z=90 - j * 180, target_height=1.40)
for x in (-13.4, 12.1):
    world.load_kit_asset("kits/kaykit-furniture/cactus_medium_A.gltf", (x, -4.1, 0), target_height=2.1)
world.load_kit_asset("vehicles/kenney/van.glb", (9.8, -12.1, -.19), rot_z=90, target_height=3.6,
                     name="Parked Kenney delivery van")

rng = random.Random(16)
leaf = [material("Canopy leaf " + str(i), rgb) for i, rgb in enumerate(
    ((.045, .16, .037), (.083, .25, .041), (.20, .35, .055), (.32, .42, .077)))]
petals = [material("Planter flower " + str(i), rgb) for i, rgb in enumerate(
    ((.85, .16, .12), (.95, .52, .13), (.68, .19, .31)))]


def cluster(name, at, scales, mat, subdivisions=2):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=subdivisions, radius=1, location=at)
    obj = bpy.context.object
    obj.name, obj.scale = name, scales
    obj.data.materials.append(mat)
    return obj


for x, y, height in ((-12.7, -3.75, 7.3), (-4.7, -5.55, 8.8), (12.6, -4.4, 8.0), (17.7, -15.1, 9.0)):
    block("Stone tree planter", (x, y, .28), (2.2, 2.0, .56), trim, .15)
    block("Tree trunk", (x, y, height * .31), (.42, .46, height * .62), wood, .12)
    for i in range(13):
        a = i * 2.4
        s = rng.uniform(.84, 1.42)
        cluster("Layered foliage", (x + math.cos(a) * rng.uniform(.25, 1.65),
                                   y + math.sin(a) * rng.uniform(.25, 1.25), height - i * .21),
                (s * 1.26, s, s * .83), leaf[i % len(leaf)])
    for i in range(12):
        px, py = x + rng.uniform(-.96, .96), y + rng.uniform(-.8, .8)
        cluster("Planter greenery", (px, py, .63), (.27, .24, .19), leaf[i % 4], 1)
        cluster("Flower cluster", (px, py, .77), (.13, .13, .095), petals[i % 3], 1)
for x in (-11.4, -2.0, 10.8, 15.7):
    block("Streetlamp pedestal", (x, -5.75, .27), (.48, .48, .54), ink)
    block("Streetlamp iron upright", (x, -5.75, 3.0), (.13, .13, 5.7), ink, .05)
    block("Streetlamp overhang", (x + .47, -5.75, 5.73), (1.04, .13, .13), ink)
    block("Streetlamp warm lantern", (x + .94, -5.75, 5.39), (.33, .33, .51), glass, .07)
    block("Streetlamp lantern cap", (x + .94, -5.75, 5.67), (.46, .46, .11), ink)
    point_light("Streetlamp golden pool", (x + .94, -5.72, 5.26), 180)

fill = bpy.data.lights.new("Sky bounce", "AREA")
fill.energy = 350
fill.size = 15
fill.color = (0.77, 0.87, 1.0)
fill.use_shadow = False
bounce = bpy.data.objects.new(fill.name, fill)
scene.collection.objects.link(bounce)
bounce.location = (0, 8, 11)
bounce.rotation_euler.x = math.radians(-30)

world.assert_nothing_packed()
bpy.ops.wm.save_as_mainfile(filepath=str(EP / "world.blend"))
