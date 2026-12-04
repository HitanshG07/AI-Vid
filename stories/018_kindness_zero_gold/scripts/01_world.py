"""Stage 01: Zone A "StudVerse Town Street" (reusable) + Zone B bright school hallway (x = 300).

Street runs along X. Shops face -Y (front at y = 12), sidewalk y 2..12, asphalt y -10..2, crosswalk at x = 0.
Cameras live on the street side looking +Y. Characters face +Y at yaw 0 (yaw 180 = toward camera).
"""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from _common import cuts, save_scene  # noqa: E402
from engine import lighting_helpers as lit, world_helpers as world  # noqa: E402

HALL_X = 300.0
bpy.ops.wm.read_factory_settings(use_empty=True)
c = cuts()
lit.setup_scene(duration_sec=c["duration_sec"] + 0.5, samples=16, name="Episode 018", engine="CYCLES", bloom=True, sat=1.18)
lit.mood("sunny_vibrant")


def hexc(h):
    v = [int(h.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4)]
    return tuple(x / 12.92 if x <= 0.04045 else ((x + 0.055) / 1.055) ** 2.4 for x in v)


def mat(name, color, rough=0.5, metal=0.0, emit=0.0):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*color, 1)
    b.inputs["Roughness"].default_value = rough
    b.inputs["Metallic"].default_value = metal
    if emit:
        b.inputs["Emission Color"].default_value = (*color, 1)
        b.inputs["Emission Strength"].default_value = emit
    m.diffuse_color = (*color, 1)
    return m


def brick(name, base, mortar, scale=2.2):
    m = mat(name, base, 0.8)
    t = m.node_tree
    b = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    tc = t.nodes.new("ShaderNodeTexCoord")
    br = t.nodes.new("ShaderNodeTexBrick")
    br.inputs["Scale"].default_value = scale
    br.inputs["Mortar Size"].default_value = 0.018
    br.inputs["Color1"].default_value = (*base, 1)
    br.inputs["Color2"].default_value = (*[v * 0.8 for v in base], 1)
    br.inputs["Mortar"].default_value = (*mortar, 1)
    rot = t.nodes.new("ShaderNodeVectorRotate")
    rot.rotation_type, rot.inputs["Angle"].default_value = "X_AXIS", math.pi / 2
    t.links.new(tc.outputs["Object"], rot.inputs["Vector"])
    t.links.new(rot.outputs[0], br.inputs["Vector"])
    t.links.new(br.outputs["Color"], b.inputs["Base Color"])
    return m


def noise_mat(name, a, b_col, scale=14, rough=0.8):
    m = mat(name, a, rough)
    t = m.node_tree
    b = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    nz = t.nodes.new("ShaderNodeTexNoise")
    nz.inputs["Scale"].default_value = scale
    rp = t.nodes.new("ShaderNodeValToRGB")
    rp.color_ramp.elements[0].color, rp.color_ramp.elements[1].color = (*a, 1), (*b_col, 1)
    t.links.new(nz.outputs["Fac"], rp.inputs[0])
    t.links.new(rp.outputs[0], b.inputs["Base Color"])
    return m


def glass_mat(name, tint, alpha=0.35):
    m = mat(name, tint, 0.05)
    t = m.node_tree
    out = next(n for n in t.nodes if n.type == "OUTPUT_MATERIAL")
    b = next(n for n in t.nodes if n.type == "BSDF_PRINCIPLED")
    tr = t.nodes.new("ShaderNodeBsdfTransparent")
    mx = t.nodes.new("ShaderNodeMixShader")
    mx.inputs[0].default_value = alpha
    t.links.new(tr.outputs[0], mx.inputs[1])
    t.links.new(b.outputs[0], mx.inputs[2])
    t.links.new(mx.outputs[0], out.inputs["Surface"])
    m.surface_render_method = "BLENDED"                  # EEVEE Next: smooth glass, never dithered TV-static
    return m


def box(name, loc, size, m, bevel=0.04, rot_z=0.0):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.name, o.dimensions = name, size
    o.rotation_euler.z = math.radians(rot_z)
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    o.data.materials.append(m)
    if bevel:
        bv = o.modifiers.new("Bevel", "BEVEL")
        bv.width, bv.segments = bevel, 2
    return o


def cyl(name, loc, r, h, m, verts=20):
    bpy.ops.mesh.primitive_cylinder_add(vertices=verts, radius=r, depth=h, location=loc)
    o = bpy.context.object
    o.name = name
    o.data.materials.append(m)
    bpy.ops.object.shade_smooth()
    return o


def ball(name, loc, scale, m, sub=2):
    bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=sub, radius=1, location=loc)
    o = bpy.context.object
    o.name, o.scale = name, scale
    o.data.materials.append(m)
    bpy.ops.object.shade_smooth()
    return o


def sign(name, body, loc, size, m, rot_z=0.0):
    cu = bpy.data.curves.new(name, "FONT")
    cu.body, cu.size, cu.align_x, cu.align_y, cu.extrude = body, size, "CENTER", "CENTER", 0.04
    f = "C:/Windows/Fonts/arialbd.ttf"
    if os.path.exists(f):
        cu.font = bpy.data.fonts.load(f, check_existing=True)
    o = bpy.data.objects.new(name, cu)
    bpy.context.collection.objects.link(o)
    o.location, o.rotation_euler = loc, (math.pi / 2, 0, math.radians(rot_z))
    cu.materials.append(m)
    return o


# ================================================================ Zone A: StudVerse Town Street
sidewalk = noise_mat("Warm sidewalk", hexc("#D9CFC0"), hexc("#C4B8A6"), 9)
asphalt = noise_mat("Asphalt", hexc("#3A3F47"), hexc("#2C3037"), 22)
white = mat("Crosswalk white", hexc("#F7F7F2"), 0.6)
curb = mat("Curb stone", hexc("#B9B4AA"), 0.7)
box("Sidewalk", (0, 7, -0.15), (140, 10, 0.3), sidewalk, 0)
box("Asphalt street", (0, -4, -0.2), (140, 12, 0.3), asphalt, 0)
box("Far sidewalk", (0, -14, -0.15), (140, 8, 0.3), sidewalk, 0)
box("Ground apron", (0, -40, -0.25), (300, 44, 0.3), sidewalk, 0)
for y in (2.0, -10.0):
    box("Curb", (0, y, 0.0), (140, 0.4, 0.3), curb, 0.05)
for i in range(7):                                     # zebra crosswalk at x = 0
    box("Crosswalk stripe", (0, -9 + i * 1.6, -0.03), (6.0, 0.8, 0.04), white, 0)
for x in range(-66, 67, 6):
    if abs(x) > 4:
        box("Lane dash", (x, -4, -0.03), (2.6, 0.2, 0.04), mat("Lane yellow", hexc("#F2C230")) if x == -66 else
            bpy.data.materials["Lane yellow"], 0)

SHOPS = (("BAKERY", "#C8553D", "#F28F3B", "#FFFFFF"), ("CAFE", "#3E7CB1", "#2EC4B6", "#FFFFFF"),
         ("BOOKS", "#7A5C3E", "#FFD23F", "#2B2D42"), ("MARKET", "#5B8E55", "#FF6B6B", "#FFFFFF"))
trim = mat("Shop trim cream", hexc("#F1E9D8"), 0.6)
dark = mat("Window frame dark", hexc("#2B2D42"), 0.4)
interior = mat("Warm interior", hexc("#F6C58B"), 0.7, emit=0.9)
shelf = mat("Shelf wood", hexc("#9C6B3E"), 0.6)
goods = [mat(f"Goods {i}", hexc(h), 0.5) for i, h in enumerate(("#E63946", "#F4A261", "#2A9D8F", "#E9C46A", "#8E7DBE"))]
glass = glass_mat("Shop glass", hexc("#CFE8F5"), 0.25)
upper_glass = mat("Upper glass", hexc("#6F93AD"), 0.08)   # solid glossy tint, no alpha = zero noise
neon = mat("Sign glow", hexc("#FFF4D6"), 0.3, emit=3.5)
for i, (label, wall_hex, awn_a, awn_b) in enumerate(SHOPS):
    x = -19.5 + i * 13.0
    facade = brick(f"{label} brick", hexc(wall_hex), hexc("#E8DCC8")) if i != 1 else \
        noise_mat(f"{label} wood siding", hexc(wall_hex), tuple(v * 0.85 for v in hexc(wall_hex)), 3)
    W = 12.4
    box(f"{label} pillar L", (x - W / 2 + 0.9, 12.3, 4.5), (1.8, 0.6, 9.0), facade)
    box(f"{label} pillar R", (x + W / 2 - 0.9, 12.3, 4.5), (1.8, 0.6, 9.0), facade)
    box(f"{label} upper wall", (x, 12.3, 7.6), (W, 0.6, 2.8), facade)
    box(f"{label} kick panel", (x - 1.2, 12.3, 0.6), (6.4, 0.6, 1.2), facade)
    box(f"{label} upper storey", (x, 15, 12.0), (W, 6.0, 6.0), facade)
    box(f"{label} cornice", (x, 12.0, 15.1), (W + 0.6, 1.2, 0.5), trim)
    box(f"{label} cornice lip", (x, 11.6, 14.75), (W + 0.4, 0.5, 0.25), trim)
    for dx in (-3.2, 0, 3.2):                          # upper windows with sills
        box("Upper window", (x + dx, 11.98, 11.8), (1.8, 0.12, 2.4), upper_glass, 0)
        box("Upper window frame", (x + dx, 12.02, 11.8), (2.1, 0.08, 2.7), dark, 0.02)
        box("Upper sill", (x + dx, 11.85, 10.45), (2.3, 0.4, 0.18), trim)
    box(f"{label} interior back", (x, 15.6, 3.6), (W - 1.6, 0.3, 6.0), interior, 0)
    box(f"{label} interior floor", (x, 14.0, 0.02), (W - 1.6, 3.4, 0.04), shelf, 0)
    for z in (1.6, 3.2, 4.8):                          # shelves visible through the glass
        box("Shelf", (x - 1.2, 15.2, z), (6.0, 0.6, 0.12), shelf)
        for k in range(5):
            box("Shelf goods", (x - 3.6 + k * 1.2, 15.15, z + 0.35), (0.7, 0.45, 0.6), goods[(k + i + int(z)) % 5])
    box(f"{label} shop window", (x - 1.2, 12.25, 3.6), (6.4, 0.1, 4.8), glass, 0)
    box(f"{label} window frame top", (x - 1.2, 12.0, 6.05), (6.8, 0.5, 0.2), dark, 0.02)
    box(f"{label} window frame bottom", (x - 1.2, 11.9, 1.2), (6.8, 0.7, 0.2), trim, 0.03)
    box(f"{label} mullion", (x - 1.2, 12.2, 3.6), (0.12, 0.12, 4.8), dark, 0)
    box(f"{label} door", (x + 3.6, 12.35, 2.9), (2.2, 0.2, 5.8), dark, 0.03)
    box(f"{label} door glass", (x + 3.6, 12.22, 3.6), (1.5, 0.06, 3.4), glass, 0)
    cyl(f"{label} door knob", (x + 2.85, 12.1, 2.8), 0.12, 0.2, trim).rotation_euler.x = math.pi / 2
    box(f"{label} sign board", (x, 11.85, 7.75), (7.4, 0.3, 1.5), dark, 0.06)
    sign(f"{label} sign", label, (x, 11.66, 7.75), 1.05, neon)
    world.add_striped_awning((x - 1.2, 12.0, 6.45), width=7.2, color_a=awn_a, color_b=awn_b, depth=2.4, rot_z=180,
                             name=f"{label} awning")

# Street furniture
iron = mat("Iron green", hexc("#24433A"), 0.4, 0.5)
oak = mat("Bench oak", hexc("#B07A45"), 0.5)
lamp_glow = mat("Lamp glow", hexc("#FFE6A8"), 0.2, emit=4.0)
red = mat("Hydrant red", hexc("#D62828"), 0.35)
for x in (-26, -13, 13, 26):                       # streetlamps
    cyl("Lamp post", (x, 3.0, 4.2), 0.16, 8.4, iron)
    box("Lamp arm", (x, 2.5, 8.3), (0.2, 1.2, 0.2), iron)
    ball("Lamp globe", (x, 1.9, 8.0), (0.45, 0.45, 0.55), lamp_glow)
for x in (-9.5, 17.0):                             # benches
    for dz, dy in ((1.3, 0), (2.3, 0.45)):
        box("Bench slat", (x, 9.6 + dy, dz), (4.2, 0.45 if dz < 2 else 0.18, 0.18 if dz < 2 else 0.9), oak)
    for dx in (-1.8, 1.8):
        box("Bench leg", (x + dx, 9.7, 0.6), (0.2, 0.9, 1.2), iron)
cyl("Hydrant body", (-4.5, 3.4, 0.9), 0.38, 1.8, red)
ball("Hydrant cap", (-4.5, 3.4, 1.85), (0.42, 0.42, 0.3), red)
cyl("Hydrant nozzle", (-4.5, 3.0, 1.2), 0.14, 0.5, red).rotation_euler.x = math.pi / 2
bark = mat("Bark", hexc("#6B4A2F"), 0.8)
leaf = [mat(f"Leaf {i}", hexc(h), 0.6) for i, h in enumerate(("#3FA34D", "#5CC461", "#2E8B3E", "#8BD45A"))]
import random  # noqa: E402
rng = random.Random(18)
for x in (-32, 6.5, 32):                           # trees in planters
    box("Tree planter", (x, 9.2, 0.4), (2.4, 2.4, 0.8), trim)
    cyl("Tree trunk", (x, 9.2, 3.6), 0.35, 6.0, bark)
    for k in range(9):
        a = k * 2.4
        s = rng.uniform(1.1, 1.7)
        ball("Tree foliage", (x + math.cos(a) * 1.2, 9.2 + math.sin(a) * 0.9, 7.2 + (k % 3) * 0.7), (s, s, s * 0.85),
             leaf[k % 4])
for x in (-24.5, -11.5, 1.5, 14.5, 27.0):
    world.load_kit_asset("kits/kaykit-furniture/cactus_medium_A.gltf", (x, 11.0, 0), target_height=2.4)
world.load_kit_asset("vehicles/kenney/delivery.glb", (40.0, -6.5, 0), rot_z=-90, target_height=7.0,
                     name="Delivery truck")
world.add_stylized_clouds(((-70, 40, 26), (70, 110, 42)), count=9, seed=18)

# ================================================================ Zone B: school hallway (x = 300)
H = HALL_X
wall = mat("Hall wall cream", hexc("#F4F1EA"), 0.7)
mint = mat("Hall mint band", hexc("#9ED9CC"), 0.6)
tile = noise_mat("Hall tiles", hexc("#E8E3D9"), hexc("#D4CCC0"), 3, 0.25)
box("Hall tile floor", (H, 0, 0.01), (60, 24, 0.02), tile, 0)
for x0, x1 in ((H - 30, H - 10), (H - 4, H + 4), (H + 10, H + 30)):      # back wall with window gaps
    box("Hall back wall", ((x0 + x1) / 2, 6.3, 6), (x1 - x0, 0.6, 12), wall, 0)
for xc in (H - 7, H + 7):
    box("Hall wall under window", (xc, 6.3, 1.5), (6, 0.6, 3), wall, 0)
    box("Hall wall over window", (xc, 6.3, 10.5), (6, 0.6, 3), wall, 0)
    for z in (3.0, 9.0):
        box("Window frame", (xc, 6.0, z), (6.2, 0.3, 0.25), dark, 0.02)
    for dx in (-3.0, 0, 3.0):
        box("Window frame", (xc + dx, 6.0, 6.0), (0.25, 0.3, 6.2), dark, 0.02)
sky = mat("Window sky", hexc("#7EC8FF"), 0.5, emit=1.4)
box("Sky behind windows", (H, 40, 12), (90, 0.2, 40), sky, 0)
box("Lawn outside", (H, 22, -0.05), (90, 32, 0.1), mat("Lawn", hexc("#6CC24A"), 0.8), 0)
for k, x in enumerate((H - 9, H - 5, H + 5, H + 9.5)):
    cyl("Outside trunk", (x, 16 + k % 2 * 3, 2.5), 0.35, 5, bark)
    ball("Outside foliage", (x, 16 + k % 2 * 3, 6.2), (2.2, 2.2, 1.9), leaf[k % 4])
box("Hall mint band", (H, 5.95, 1.2), (60, 0.1, 2.4), mint, 0)
world.add_locker_bank((H - 26, 5.4, 0), count=6, rot_z=180, color=hexc("#2457A7"), name="Lockers L")
world.add_locker_bank((H + 13, 5.4, 0), count=6, rot_z=180, color=hexc("#E4572E"), name="Lockers R")
world.add_wall_posters((H, 5.9, 0), 6.5, count=2, normal_deg=270, z=10.6, seed=18, name="Posters mid")
world.add_wall_posters((H - 20, 5.9, 0), 14, count=3, normal_deg=270, z=9.0, seed=7, name="Posters L")
world.add_string_lights((H - 28, 5.6, 11.0), (H + 28, 5.6, 11.0), count=26, sag=0.5)

# ---------------------------------------------------------------- zone collections (for hide_inactive_zones)
zones = {n: bpy.data.collections.new(n) for n in ("ZoneA", "ZoneB")}
for coll in zones.values():
    bpy.context.scene.collection.children.link(coll)
for ob in list(bpy.context.scene.objects):
    if ob.type in ("CAMERA",) or ob.name == "KeySun" or ob.parent is not None:
        continue
    target = zones["ZoneB"] if ob.matrix_world.translation.x > 150 else zones["ZoneA"]
    for col in list(ob.users_collection):
        col.objects.unlink(ob)
    target.objects.link(ob)
    for child in ob.children_recursive:
        for col in list(child.users_collection):
            col.objects.unlink(child)
        target.objects.link(child)
save_scene()
