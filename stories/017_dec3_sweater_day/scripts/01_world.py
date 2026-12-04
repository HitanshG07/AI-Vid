"""Ep 017 world: Zone A sunset bonfire courtyard, Zone B winter hallway, Zone C snowy streetlamp path.

LAYOUT (studs, Z up, actor rig facing 0 = +Y):
  Zone A courtyard  x -45..45, y -30..30, facade wall at y=+19 ("CLASS OF 2026")
    BONFIRE_PIT centre (0, 3), ring outer radius 2.6 (collision bounds x -2.6..2.6, y 0.4..5.6)
    Walk lanes (all >= 3 studs from pit edge):
      FRONT_LANE  y = -4,  x -14..14   (pit edge y=0.4 -> 4.4 clear)
      LEFT_LANE   x = -8,  y -6..8     (pit edge x=-2.6 -> 5.4 clear)
      RIGHT_LANE  x = +8,  y -6..8
    Actor marks: Maya (-6, 3 faces +X), Leo/Chloe (+6, 3 faces -X); camera side = -Y.
    Crowd semicircle (02_cast.py): radius 11 about (0, 3), far side, angles 15..165 deg step 30.
  Zone B hallway    x 50..100, y -8..6, locker wall y=+5 (lockers face -Y), hall walk lane y = 0, x 62..88.
  Zone C snowy path x 100..150, walking track y=0, x 115..135 (20 studs), streetlamp at (123, 4.5).
"""

import math
import sys
from pathlib import Path

import bpy

EP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EP.parents[1] / "blender_v7"))
from engine import lighting_helpers as lights, world_helpers as world

SCENE_SEC = 80  # fixed for now; 03_animate resets from audio/cuts.json
PIT = (0.0, 3.0)


def hexc(h):
    c = [int(h.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(v / 12.92 if v <= 0.04045 else ((v + 0.055) / 1.055) ** 2.4 for v in c)


def material(name, color, rough=0.6, emit=0.0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    b = next(n for n in mat.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    if emit:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = emit
    return mat


def block(name, xyz, size, mat, bevel=0.0, rot_z=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=xyz)
    o = bpy.context.object
    o.name = name
    o.dimensions = size
    o.rotation_euler.z = math.radians(rot_z)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(mat)
    if bevel:
        m = o.modifiers.new("Bevel", "BEVEL")
        m.width, m.segments = bevel, 2
    return o


def cyl(name, xyz, r, depth, mat, verts=16, rot=(0, 0, 0)):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=depth, location=xyz, rotation=rot)
    o = bpy.context.object
    o.name = name
    o.data.materials.append(mat)
    return o


def cone(name, xyz, r, depth, mat, verts=8):
    bpy.ops.mesh.primitive_cone_add(vertices=verts, radius1=r, depth=depth, location=xyz)
    o = bpy.context.object
    o.name = name
    o.data.materials.append(mat)
    return o


def label(name, body, xyz, size, mat):
    d = bpy.data.curves.new(name, "FONT")
    d.body, d.size, d.align_x, d.align_y, d.extrude = body, size, "CENTER", "CENTER", 0.05
    font = Path("C:/Windows/Fonts/arialbd.ttf")
    if font.exists():
        d.font = bpy.data.fonts.load(str(font), check_existing=True)
    ob = bpy.data.objects.new(name, d)
    bpy.context.collection.objects.link(ob)
    ob.location, ob.rotation_euler = xyz, (math.pi / 2, 0, 0)
    d.materials.append(mat)
    return ob


def point(name, xyz, energy, color, shadow, radius=0.4):
    d = bpy.data.lights.new(name, "POINT")
    d.energy, d.color, d.shadow_soft_size, d.use_shadow = energy, color, radius, shadow
    o = bpy.data.objects.new(name, d)
    bpy.context.collection.objects.link(o)
    o.location = xyz
    return o


def area(name, xyz, size, energy, color, rot=(0, 0, 0)):
    d = bpy.data.lights.new(name, "AREA")
    d.energy, d.size, d.color, d.use_shadow = energy, size, color, False
    o = bpy.data.objects.new(name, d)
    bpy.context.collection.objects.link(o)
    o.location, o.rotation_euler = xyz, tuple(map(math.radians, rot))
    return o


def noise(idblock, path, strength, scale):
    """Add a noise F-modifier to every fcurve of `path` (the property must be keyed first)."""
    for i, fc in enumerate(c for c in idblock.animation_data.action.fcurves if c.data_path == path):
        m = fc.modifiers.new("NOISE")
        m.strength, m.scale, m.phase = strength, scale, i * 7.3 + len(idblock.name)


def wobble(ob, prop, strength, scale):
    ob.keyframe_insert(prop, frame=0)
    ob.keyframe_insert(prop, frame=1)
    noise(ob, prop, strength, scale)


bpy.ops.wm.read_factory_settings(use_empty=True)
scene = lights.setup_scene(SCENE_SEC, samples=32, name="Episode 017")
scene.view_settings.view_transform = "AgX"
scene.view_settings.look = "AgX - Punchy"
lights.use_optix(scene)
scene.cycles.samples = 32
scene.render.image_settings.color_mode = "RGB"

# ---------------- sunset sky: warm horizon -> cool blue zenith
sun = lights.mood("golden_hour")   # also creates the World
wt = scene.world.node_tree
for n in list(wt.nodes):
    if n.type not in ("OUTPUT_WORLD", "BACKGROUND"):
        wt.nodes.remove(n)
bg = next(n for n in wt.nodes if n.type == "BACKGROUND")
tc = wt.nodes.new("ShaderNodeTexCoord")
sep = wt.nodes.new("ShaderNodeSeparateXYZ")
ramp = wt.nodes.new("ShaderNodeValToRGB")
wt.links.new(tc.outputs["Generated"], sep.inputs[0])
wt.links.new(sep.outputs["Z"], ramp.inputs["Fac"])
wt.links.new(ramp.outputs["Color"], bg.inputs["Color"])
ramp.color_ramp.elements[0].position = 0.0
ramp.color_ramp.elements[0].color = (*hexc("#FF5A00"), 1)
ramp.color_ramp.elements[1].position = 0.55
ramp.color_ramp.elements[1].color = (*hexc("#1B2E9A"), 1)
ramp.color_ramp.elements.new(0.22).color = (*hexc("#C21E5A"), 1)
bg.inputs["Strength"].default_value = 1.15

SNOW = material("Snow", (0.85, 0.90, 1.0), 0.8)
sb = next(n for n in SNOW.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
sb.inputs["Emission Color"].default_value = (0.55, 0.75, 1.0, 1)
sb.inputs["Emission Strength"].default_value = 0.35
SNOW_B = SNOW
BRICK = material("Facade brick", hexc("#8A4B3A"), 0.8)
TRIM = material("Facade trim", hexc("#E8DFD0"), 0.7)
STONE = material("Stone ring", hexc("#6B6A6E"), 0.9)
CHAR = material("Charred log", hexc("#1E1410"), 0.95)
BARK = material("Bark", hexc("#4A3524"), 0.9)
PINE = material("Pine green", hexc("#1F4A3A"), 0.8)
IRON = material("Dark iron", hexc("#22252B"), 0.4)
WOOD = material("Fence wood", hexc("#7A5A3E"), 0.8)
WINDOW = material("Warm window", hexc("#FFC46B"), 0.3, emit=3.0)
SIGN = material("Sign gold", hexc("#FFD36B"), 0.3, emit=2.5)



def flame_mat(name, color, strength):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    for n in list(nt.nodes):
        if n.type != "OUTPUT_MATERIAL":
            nt.nodes.remove(n)
    e = nt.nodes.new("ShaderNodeEmission")
    e.inputs["Color"].default_value = (*color, 1)
    e.inputs["Strength"].default_value = strength
    nt.links.new(e.outputs[0], next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL").inputs["Surface"])
    return m


FLAME_O = flame_mat("Flame orange", (1.0, 0.30, 0.02), 1.1)
FLAME_Y = flame_mat("Flame yellow", (1.0, 0.65, 0.05), 1.4)
FLAME_R = flame_mat("Flame red core", (1.0, 0.06, 0.01), 1.0)
EMBER = material("Ember", hexc("#FF7A1A"), 0.5, emit=30.0)
FLAKE = material("Snowflake", hexc("#FFFFFF"), 0.5, emit=1.3)


def pine(name, x, y, h=7.0):
    cyl(f"{name}_trunk", (x, y, 0.8), 0.35, 1.6, BARK, 8)
    for i, (r, z) in enumerate(((2.4, 2.4), (1.9, 3.8), (1.3, 5.1))):
        cone(f"{name}_c{i}", (x, y, z), r, h * 0.35, PINE)
        cone(f"{name}_snow{i}", (x, y, z + 0.35), r * 0.8, h * 0.28, SNOW)


def emitter(name, loc, size, count, life, vel_z, grav, scale, mat, start):
    bpy.ops.mesh.primitive_plane_add(size=size, location=loc)
    em = bpy.context.object
    em.name = name
    em.hide_render = True            # emitter plane never renders; only the instanced bits do
    bpy.ops.mesh.primitive_ico_sphere_add(radius=1, subdivisions=1, location=(0, 0, -50))
    inst = bpy.context.object
    inst.name = name + "_bit"
    inst.data.materials.append(mat)
    ps = em.modifiers.new(name, "PARTICLE_SYSTEM").particle_system.settings
    ps.count, ps.frame_start, ps.frame_end, ps.lifetime = count, start, SCENE_SEC * 24, life
    ps.normal_factor = 0.0
    ps.object_align_factor = (0, 0, vel_z)
    ps.effector_weights.gravity = grav
    ps.render_type, ps.instance_object, ps.particle_size, ps.size_random = "OBJECT", inst, scale, 0.5
    ps.use_dynamic_rotation = False
    return em


# ================= Zone A: courtyard
block("A snow ground", (0, -30, -0.1), (96, 160, 0.2), SNOW, 0)
block("A snow ground tint", (0, -18, -0.08), (110, 20, 0.2), SNOW_B, 0)
FY = 19
block("Facade wall", (0, FY, 8), (44, 1.2, 16), BRICK, 0)
block("Facade base trim", (0, FY - 0.7, 0.6), (44, 0.3, 1.2), TRIM, 0)
block("Facade roofline", (0, FY - 0.3, 16.2), (45, 1.8, 0.8), TRIM, 0)
block("Facade snow cap", (0, FY - 0.3, 16.8), (45, 1.9, 0.5), SNOW, 0.1)
block("Door frame", (0, FY - 0.6, 3.7), (5.8, 0.2, 7.6), TRIM, 0)
block("Facade door", (0, FY - 0.7, 3.5), (5, 0.3, 7), material("Door", hexc("#FFB347"), 0.4, emit=1.0), 0)
for x in (-16, -10, 10, 16):
    for z in (5.5, 11):
        block("Facade window", (x, FY - 0.7, z), (3, 0.2, 3.2), WINDOW, 0)
        block("Window sill snow", (x, FY - 0.8, z - 1.7), (3.4, 0.5, 0.3), SNOW, 0.08)
block("Sign board", (0, FY - 0.8, 13.6), (20, 0.4, 3.0), material("Banner navy", hexc("#1B2A55"), 0.5), 0.05)
label("Sign text", "CLASS OF 2026", (0, FY - 1.15, 13.6), 1.7, SIGN)
block("Door step", (0, FY - 1.9, 0.25), (6.4, 2.4, 0.5), TRIM, 0)
for sx in (-22, 22):  # side wings so the courtyard feels enclosed
    block("Courtyard wing", (sx, 6, 6), (1.2, 26, 12), BRICK, 0)
    block("Wing snow cap", (sx, 6, 12.2), (1.6, 26.4, 0.5), SNOW, 0.1)

# bonfire: stone ring, logs, layered flames
px, py = PIT
for i in range(12):
    a = i / 12 * 2 * math.pi
    block(f"Ring stone {i}", (px + 2.1 * math.cos(a), py + 2.1 * math.sin(a), 0.4), (1.0, 0.8, 0.8), STONE, 0.1,
          rot_z=math.degrees(a) + 90)
cyl("Pit ash", (px, py, 0.05), 1.8, 0.1, CHAR)
for i, a in enumerate((0, 60, 120, 180, 240, 300)):
    cyl(f"Charred log {i}", (px, py, 0.7 + 0.18 * (i % 2)), 0.28, 3.0, CHAR, 8,
        rot=(0, math.radians(80 - 8 * (i % 2)), math.radians(a)))
import random
rg = random.Random(5)
TONGUE = (((1.0, 0.30, 0.02), 1.4), ((1.0, 0.65, 0.05), 1.7), ((1.0, 0.45, 0.03), 1.4), ((1.0, 0.85, 0.25), 1.9), ((1.0, 0.08, 0.01), 1.2))
for i in range(14):
    ang, rad = rg.uniform(0, math.tau), rg.uniform(0.0, 0.95)
    h = rg.uniform(2.6, 5.8) * (1.0 - 0.25 * rad)
    col, st = TONGUE[i % 5]
    m = flame_mat(f"Flame tongue {i}", col, st)
    f = cone(f"Flame {i}", (px + rad * math.cos(ang), py + rad * math.sin(ang), 1.0 + h / 2), rg.uniform(0.35, 0.95), h, m, 7)
    f.rotation_euler.z = i * 0.7
    wobble(f, "scale", 0.14 + 0.02 * (i % 4), 4 + (i * 3) % 7)
    wobble(f, "rotation_euler", 0.10, 6 + (i * 5) % 9)
    em = next(n for n in m.node_tree.nodes if n.type == "EMISSION")      # each tongue flickers on its own
    em.inputs["Strength"].keyframe_insert("default_value", frame=0)
    em.inputs["Strength"].keyframe_insert("default_value", frame=1)
    noise(m.node_tree, 'nodes["Emission"].inputs[1].default_value', st * 0.6, 3 + i % 4)
    f.location.x += 0.0
core = bpy.ops.mesh.primitive_uv_sphere_add(segments=16, ring_count=8, radius=1.15, location=(px, py, 1.7))
core = bpy.context.object
core.name = "Fire core"
core.scale = (1.0, 1.0, 1.25)
core.data.materials.append(flame_mat("Flame core", (1.0, 0.85, 0.35), 2.6))
wobble(core, "scale", 0.10, 5)
# heat halo: soft emissive sphere, transparent at its rim
hm = bpy.data.materials.new("Heat halo")
hm.use_nodes = True
nt = hm.node_tree
for n in list(nt.nodes):
    if n.type != "OUTPUT_MATERIAL":
        nt.nodes.remove(n)
em = nt.nodes.new("ShaderNodeEmission")
em.inputs["Color"].default_value = (1.0, 0.38, 0.05, 1)
em.inputs["Strength"].default_value = 1.6
tr = nt.nodes.new("ShaderNodeBsdfTransparent")
lw = nt.nodes.new("ShaderNodeLayerWeight")
lw.inputs["Blend"].default_value = 0.25
mx = nt.nodes.new("ShaderNodeMixShader")
mx.inputs[0].default_value = 0.93      # mostly transparent: a faint warm haze, never an opaque dome
nt.links.new(em.outputs[0], mx.inputs[1])
nt.links.new(tr.outputs[0], mx.inputs[2])
nt.links.new(mx.outputs[0], next(n for n in nt.nodes if n.type == "OUTPUT_MATERIAL").inputs["Surface"])
bpy.ops.mesh.primitive_uv_sphere_add(segments=24, ring_count=12, radius=3.6, location=(px, py, 3.2))
halo = bpy.context.object
halo.name = "Heat halo"
halo.data.materials.append(hm)
halo.visible_shadow = False
wobble(halo, "scale", 0.05, 8)
# snow drifts along the facade and wings
for i, x in enumerate(range(-20, 21, 5)):
    bpy.ops.mesh.primitive_uv_sphere_add(segments=12, ring_count=6, location=(x + (i % 2), FY - 2.2 - (i % 3) * 0.6, 0))
    d = bpy.context.object
    d.name = f"Snow drift {i}"
    d.scale = (2.8 + (i % 3), 1.3, 0.5 + 0.15 * (i % 2))
    d.data.materials.append(SNOW)
key = point("Bonfire key", (px, py, 3.0), 2800, hexc("#FF6A10"), True, radius=1.2)
key.data.keyframe_insert("energy", frame=0)
key.data.keyframe_insert("energy", frame=1)
noise(key.data, "energy", 1300, 3)
face_fire = point("Face firelight", (px, py - 11.5, 5.0), 1500, hexc("#FF8A30"), False, radius=0.8)
face_fire.data.keyframe_insert("energy", frame=0)
face_fire.data.keyframe_insert("energy", frame=1)
noise(face_fire.data, "energy", 600, 4)

area("Facade glow", (0, FY - 4, 4), 14, 900, hexc("#FFB060"), (90, 0, 0))
sun.rotation_euler = tuple(map(math.radians, (78, 0, 150)))
sun.data.color, sun.data.energy = hexc("#FF9A4A"), 1.2
sun.data.use_shadow = False
area("Cool sky fill", (0, -12, 14), 30, 2400, hexc("#4C7BFF"), (0, 0, 0))



def drift_loop(name, n, box, period, fall, wind, mat, size, seed):
    """Keyed, looping instances (particle systems do not survive frame_set jumps): LINEAR keys + CYCLES modifier."""
    r = random.Random(seed)
    sph = bpy.data.meshes.new(name)
    import bmesh
    bm = bmesh.new()
    bmesh.ops.create_icosphere(bm, subdivisions=1, radius=1.0)
    bm.to_mesh(sph)
    bm.free()
    sph.materials.append(mat)
    for i in range(n):
        ob = bpy.data.objects.new(f"{name}_{i}", sph)
        bpy.context.scene.collection.objects.link(ob)
        s0 = r.uniform(*size)
        ob.scale = (s0,) * 3
        x, y = r.uniform(box[0], box[1]), r.uniform(box[2], box[3])
        per = int(period * r.uniform(0.8, 1.3))
        ph = -r.randint(0, per)
        top = box[5]
        z0 = top if fall else box[4]
        ob["drift"] = [x, y, z0, -(top - box[4]) if fall else (top - box[4]), wind[0] * per / 100.0, wind[1] * per / 100.0, per, ph]
        for k, fr in enumerate((ph, ph + per)):
            ob.location = (x + wind[0] * k * per / 100.0 + r.uniform(-.2, .2) * k, y + wind[1] * k * per / 100.0,
                           z0 - (top - box[4]) * k if fall else z0 + (top - box[4]) * k)
            ob.keyframe_insert("location", frame=fr)
            ob.scale = (s0 * (1.0 if (fall or k == 0) else 0.15),) * 3
            ob.keyframe_insert("scale", frame=fr)
        for fc in ob.animation_data.action.fcurves:
            for kp in fc.keyframe_points:
                kp.interpolation = "LINEAR"
            fc.modifiers.new("CYCLES")


drift_loop("Snowflake A", 320, (-17, 17, -20, 12, 0.0, 17.0), 150, True, (3.0, 0.6), FLAKE, (0.025, 0.048), 21)
drift_loop("Ember", 70, (px - 1.2, px + 1.2, py - 1.2, py + 1.2, 1.5, 12.5), 70, False, (4.0, 1.5), EMBER, (0.07, 0.14), 22)

for x, y in ((-30, 10), (-34, -4), (30, 9), (35, -6), (-26, -16), (27, -15)):
    pine(f"A pine {x}_{y}", x, y)
for x in range(-20, 21, 4):
    block("Rail post", (x, -22, 1.1), (0.3, 0.3, 2.2), WOOD, 0)
    block("Rail snow", (x, -22, 2.3), (0.5, 0.5, 0.2), SNOW, 0.05)
block("Fence rail", (0, -22, 1.6), (40, 0.2, 0.2), WOOD, 0)

# ================= Zone B: winter hallway (x 50..100)
HX = 75
hall_wall = material("Hall wall", hexc("#D8DEE8"), 0.7)
trim_b = material("Hall trim", hexc("#2B3340"), 0.6)
oak = material("Honey oak", hexc("#C68B59"), 0.4)
block("Hall back wall", (HX, 5.9, 5.5), (52, 0.6, 11), hall_wall, 0)
block("Hall wall dado", (HX, 5.5, 0.6), (52, 0.2, 1.2), trim_b, 0)
block("Hall end wall L", (49.5, 0, 5.5), (0.6, 14, 11), hall_wall, 0)
block("Hall end wall R", (100.5, 0, 5.5), (0.6, 14, 11), hall_wall, 0)
block("Hall front wall", (HX, -8, 5.5), (52, 0.4, 11), hall_wall, 0)
world.add_locker_bank((98, 5.0, 0), count=20, rot_z=180, color=(0.18, 0.40, 0.72), name="HallLockers")
for dx in (-10, 10):
    world.add_string_lights((HX + dx - 8, 2.5, 9.3), (HX + dx + 8, 2.5, 9.3), count=14, sag=0.7, name=f"HallLights{dx}")
world.add_wall_posters((HX, 5.4, 4.2), 18, count=4, normal_deg=180, z=9.0, seed=3, name="HallPosters")
snow_win = material("Snow window", hexc("#BFD8F5"), 0.2, emit=1.2)
for x in (60, 90):
    block("Hall window frost", (x, 5.55, 6.5), (3.5, 0.1, 3.0), snow_win, 0)
block("Hall table top", (HX + 18, 1.0, 2.4), (5.0, 2.2, 0.18), oak, 0.05)
for dx in (-1.9, 1.9):
    block("Hall table leg", (HX + 18 + dx, 1.0, 1.17), (0.25, 1.8, 2.34), trim_b, 0)
for dx in (-1.2, 1.2):
    world.load_kit_asset("kits/kaykit-restaurant/chair_A.gltf", (HX + 18 + dx, -1.2, 0), rot_z=0, target_height=2.8)
# TODO: 03_animate re-calls add_ceiling_and_floor_safe with the real cameras (delete HallRoom_* first).
world.add_ceiling_and_floor_safe(center=(HX, 0), size=(52, 14), height=11.0, cams=None,
                                 floor_color=(0.45, 0.40, 0.36), ceiling_color=(0.93, 0.92, 0.9), name="HallRoom")

# ================= Zone C: snowy path under a warm streetlamp (x 100..150)
CX = 125
block("C snow ground", (CX, -30, -0.1), (48, 160, 0.2), SNOW, 0)
block("C walking strip", (CX, 0, 0.0), (20, 5, 0.12), material("Packed snow", hexc("#DCE6F4"), 0.7), 0.05)
lamp_x = CX - 2
cyl("Lamp pole", (lamp_x, 4.5, 4.5), 0.18, 9.0, IRON, 8)
block("Lamp head", (lamp_x, 4.5, 9.2), (1.0, 1.0, 0.8), IRON, 0.05)
block("Lamp glass", (lamp_x, 4.5, 9.0), (0.7, 0.7, 0.6), material("Lamp glass", hexc("#FFC773"), 0.2, emit=25.0), 0)
block("Lamp snow cap", (lamp_x, 4.5, 9.75), (1.2, 1.2, 0.2), SNOW, 0.05)
point("Lamp warm rim", (lamp_x, 3.5, 8.6), 1400, hexc("#FFB45E"), False, radius=0.5)
area("C cool fill", (CX, -8, 10), 20, 600, hexc("#7FA2E0"), (30, 0, 0))
for x in range(CX - 24, CX + 25, 4):
    block("C fence post", (x, 9, 1.1), (0.3, 0.3, 2.2), WOOD, 0)
    block("C fence snow", (x, 9, 2.3), (0.5, 0.5, 0.2), SNOW, 0.05)
block("C fence rail", (CX, 9, 1.6), (48, 0.2, 0.2), WOOD, 0)
for x, y in ((CX - 18, 13), (CX - 8, 14), (CX + 10, 13), (CX + 20, 15), (CX + 26, -10), (CX - 24, -9)):
    pine(f"C pine {x}", x, y)
drift_loop("Snowflake C", 260, (CX - 18, CX + 18, -16, 9, 0.0, 16.0), 150, True, (3.0, 0.6), FLAKE, (0.025, 0.048), 23)

# Zone C twilight dome: indigo top -> soft amber-peach horizon, camera-visible only (casts no light or shadow)
bpy.ops.mesh.primitive_uv_sphere_add(segments=48, ring_count=24, radius=55, location=(CX, 0, 0))
dome = bpy.context.object
dome.name = "C twilight dome"
dm = bpy.data.materials.new("C twilight")
dm.use_nodes = True
dn = dm.node_tree
for n in list(dn.nodes):
    if n.type != "OUTPUT_MATERIAL":
        dn.nodes.remove(n)
tcn, sp, rp, de = (dn.nodes.new(t) for t in ("ShaderNodeTexCoord", "ShaderNodeSeparateXYZ", "ShaderNodeValToRGB", "ShaderNodeEmission"))
dn.links.new(tcn.outputs["Generated"], sp.inputs[0])
dn.links.new(sp.outputs["Z"], rp.inputs["Fac"])
dn.links.new(rp.outputs["Color"], de.inputs["Color"])
dn.links.new(de.outputs[0], next(n for n in dn.nodes if n.type == "OUTPUT_MATERIAL").inputs["Surface"])
de.inputs["Strength"].default_value = 1.0
rp.color_ramp.elements[0].position, rp.color_ramp.elements[0].color = 0.5, (0.85, 0.50, 0.28, 1)     # horizon: amber-peach
rp.color_ramp.elements[1].position, rp.color_ramp.elements[1].color = 0.82, (0.015, 0.02, 0.12, 1)  # zenith: deep indigo-navy
rp.color_ramp.elements.new(0.6).color = (0.30, 0.17, 0.30, 1)                                        # dusky mauve between
dome.data.materials.append(dm)
for a in ("visible_shadow", "visible_diffuse", "visible_glossy", "visible_transmission", "visible_volume_scatter"):
    setattr(dome, a, False)

world.assert_nothing_packed()
bpy.ops.wm.save_as_mainfile(filepath=str(EP / "world.blend"))
