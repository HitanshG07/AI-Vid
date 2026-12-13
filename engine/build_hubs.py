"""Build the 5 V10 production hubs (Blender 5.2.5):
    blender -b --factory-startup --python engine/build_hubs.py -- [hub_name ...]
-> assets/hubs/<hub>.blend (<15 MB, no packed images). 1 stud = 0.28 m.

Each hub: rooms (floor, walls, ceiling, door/window holes, Alpha 0.14 glass with real rooms behind), exterior street,
props from a small block kit, MK_<name> marks (empties, -Y = facing), Col_IndoorExclude volumes over every room and
Col_WeatherOccluders for awnings/roofs, so weather from engine.vfx_v10 never falls indoors.
"""
import math
import os
import sys

import bpy

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)
from engine import vfx_v10 as vfx  # noqa: E402

WALL_H, WALL_T = 3.2, 0.2

PALETTE = {
    "floor_wood": (0.45, 0.3, 0.18), "floor_tile": (0.75, 0.75, 0.72), "wall_cream": (0.92, 0.86, 0.72),
    "wall_teal": (0.35, 0.62, 0.62), "wall_brick": (0.5, 0.22, 0.15), "ceiling": (0.95, 0.95, 0.93),
    "desk": (0.62, 0.45, 0.28), "metal": (0.55, 0.58, 0.62), "locker": (0.2, 0.42, 0.75), "board": (0.12, 0.25, 0.18),
    "grass": (0.25, 0.55, 0.22), "leaf": (0.2, 0.5, 0.2), "trunk": (0.35, 0.22, 0.12), "bench": (0.55, 0.35, 0.2),
    "sofa": (0.75, 0.3, 0.25), "rug": (0.6, 0.5, 0.75), "concrete": (0.55, 0.55, 0.55), "rail": (0.85, 0.2, 0.15),
    "awning": (0.85, 0.2, 0.2), "bin": (0.2, 0.45, 0.25), "bed": (0.3, 0.45, 0.8),
}


def mat(key):
    return vfx.edgewear_material(f"SV_{key}", PALETTE[key])


def box(name, size, loc, m, coll=None, rot_z=0.0):
    me = bpy.data.meshes.new(name)
    sx, sy, sz = (s / 2 for s in size)
    vs = [(x * sx, y * sy, z * sz) for x in (-1, 1) for y in (-1, 1) for z in (-1, 1)]
    fs = [(0, 1, 3, 2), (4, 6, 7, 5), (0, 4, 5, 1), (2, 3, 7, 6), (0, 2, 6, 4), (1, 5, 7, 3)]
    me.from_pydata(vs, [], fs)
    me.materials.append(m)
    o = bpy.data.objects.new(name, me)
    o.location, o.rotation_euler.z = loc, rot_z
    (coll or bpy.context.scene.collection).objects.link(o)
    return o


def coll(name):
    return vfx.collection(name)


def wall(name, a, b, m, holes=(), c=None):
    """Wall from a=(x,y) to b along an axis, with holes [(offset_along, width, z0, z1, 'glass'|'door')]."""
    (x0, y0), (x1, y1) = a, b
    length = math.hypot(x1 - x0, y1 - y0)
    ang = math.atan2(y1 - y0, x1 - x0)
    ux, uy = (x1 - x0) / length, (y1 - y0) / length
    cuts = sorted(holes)
    segs, pos = [], 0.0
    for off, w, z0, z1, kind in cuts:
        segs.append((pos, off - w / 2, 0, WALL_H))
        segs.append((off - w / 2, off + w / 2, z1, WALL_H))
        if z0 > 0:
            segs.append((off - w / 2, off + w / 2, 0, z0))
        if kind == "glass":
            mid = (off)
            box(f"{name}_glass{off:.1f}", (w, 0.03, z1 - z0), (x0 + ux * mid, y0 + uy * mid, (z0 + z1) / 2),
                vfx.glass_material(), c, ang)
        pos = off + w / 2
    segs.append((pos, length, 0, WALL_H))
    for i, (s0, s1, z0, z1) in enumerate(segs):
        if s1 - s0 < 0.01 or z1 - z0 < 0.01:
            continue
        mid = (s0 + s1) / 2
        box(f"{name}_{i}", (s1 - s0, WALL_T, z1 - z0), (x0 + ux * mid, y0 + uy * mid, (z0 + z1) / 2), m, c, ang)


def room(name, x0, y0, x1, y1, floor="floor_tile", walls="wall_cream", holes=None):
    """Closed room with ceiling; holes: {'S'|'N'|'W'|'E': [(offset, width, z0, z1, kind)]}."""
    c = coll(f"Room_{name}")
    holes = holes or {}
    box(f"{name}_floor", (x1 - x0, y1 - y0, 0.1), ((x0 + x1) / 2, (y0 + y1) / 2, -0.05), mat(floor), c)
    box(f"{name}_ceiling", (x1 - x0, y1 - y0, 0.12), ((x0 + x1) / 2, (y0 + y1) / 2, WALL_H + 0.06), mat("ceiling"), c)
    wm = mat(walls)
    wall(f"{name}_S", (x0, y0), (x1, y0), wm, holes.get("S", ()), c)
    wall(f"{name}_N", (x0, y1), (x1, y1), wm, holes.get("N", ()), c)
    wall(f"{name}_W", (x0, y0), (x0, y1), wm, holes.get("W", ()), c)
    wall(f"{name}_E", (x1, y0), (x1, y1), wm, holes.get("E", ()), c)
    vol = box(f"{name}_indoor", (x1 - x0, y1 - y0, WALL_H + 0.2), ((x0 + x1) / 2, (y0 + y1) / 2, WALL_H / 2), mat("ceiling"),
              coll(vfx.INDOOR))
    vol.hide_render = True; vol.display_type = "WIRE"
    bpy.ops.object.light_add(type="AREA", location=((x0 + x1) / 2, (y0 + y1) / 2, WALL_H - 0.15))
    L = bpy.context.object; L.name = f"{name}_ceiling_light"; L.data.energy = 28 * (x1 - x0) * (y1 - y0) / 10
    L.data.color = (1.0, 0.9, 0.78)
    L.data.shape, L.data.size, L.data.size_y = "RECTANGLE", (x1 - x0) * 0.6, (y1 - y0) * 0.6
    return c


def mark(name, x, y, facing_deg=0.0):
    """Actor mark. facing 0 = actor faces -Y (toward a camera placed at -Y)."""
    e = bpy.data.objects.new(f"MK_{name}", None)
    e.empty_display_type, e.empty_display_size = "SINGLE_ARROW", 0.4
    e.location = (x, y, 0); e.rotation_euler.z = math.radians(facing_deg)
    coll("Marks").objects.link(e)
    return e


# ---------------------------------------------------------------- prop kit
def desk(n, x, y, r=0.0):
    c = coll("Props")
    box(f"desk{n}_top", (1.1, 0.6, 0.05), (x, y, 0.74), mat("desk"), c, r)
    for i, (dx, dy) in enumerate(((-0.5, -0.25), (0.5, -0.25), (-0.5, 0.25), (0.5, 0.25))):
        box(f"desk{n}_leg{i}", (0.05, 0.05, 0.72), (x + dx, y + dy, 0.36), mat("metal"), c, r)
    box(f"chair{n}_seat", (0.45, 0.45, 0.05), (x, y + 0.55, 0.45), mat("desk"), c, r)
    box(f"chair{n}_back", (0.45, 0.05, 0.45), (x, y + 0.78, 0.7), mat("desk"), c, r)


def tree(n, x, y, h=4.0):
    c = coll("Props")
    box(f"tree{n}_trunk", (0.35, 0.35, h * 0.45), (x, y, h * 0.225), mat("trunk"), c)
    box(f"tree{n}_crown", (2.0, 2.0, h * 0.55), (x, y, h * 0.72), mat("leaf"), c)
    box(f"tree{n}_crown2", (1.4, 1.4, 0.8), (x, y, h * 1.05), mat("leaf"), c)


def bench(n, x, y, r=0.0):
    c = coll("Props")
    box(f"bench{n}_seat", (1.6, 0.45, 0.08), (x, y, 0.45), mat("bench"), c, r)
    box(f"bench{n}_back", (1.6, 0.08, 0.4), (x, y + 0.22, 0.72), mat("bench"), c, r)
    for i, dx in enumerate((-0.7, 0.7)):
        box(f"bench{n}_leg{i}", (0.08, 0.4, 0.45), (x + dx, y, 0.22), mat("metal"), c, r)


def lamp(n, x, y):
    c = coll("Props")
    box(f"lamp{n}_pole", (0.12, 0.12, 3.6), (x, y, 1.8), mat("metal"), c)
    box(f"lamp{n}_head", (0.5, 0.3, 0.15), (x, y, 3.6), vfx.sign_material("SV_LampGlow", (1.0, 0.85, 0.55), 1.1), c)
    bpy.ops.object.light_add(type="POINT", location=(x, y, 3.4)); bpy.context.object.data.energy = 150
    bpy.context.object.data.color = (1.0, 0.8, 0.55)


def street(x0, y0, x1, y1):
    road = box("street", (x1 - x0, y1 - y0, 0.1), ((x0 + x1) / 2, (y0 + y1) / 2, -0.06), vfx.puddle_material())
    vfx.add_puddle_probe(max(x1 - x0, y1 - y0), 0.015)
    return road


def sky(strength=0.6, color=(0.45, 0.55, 0.7)):
    w = bpy.data.worlds.new("SV_Sky"); bpy.context.scene.world = w
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (*color, 1); bg.inputs["Strength"].default_value = strength
    bpy.ops.object.light_add(type="SUN", rotation=(math.radians(50), 0, math.radians(35)))
    bpy.context.object.data.energy = 2.2


# ---------------------------------------------------------------- hubs
def hub_school_campus():
    sky(0.6, (0.38, 0.55, 0.85))
    room("classroom", -5, 0, 5, 8, "floor_tile", "wall_cream",
         {"S": [(2.5, 1.6, 0.9, 2.4, "glass"), (5.0, 1.6, 0.9, 2.4, "glass"), (7.5, 1.2, 0.0, 2.2, "door")]})
    box("whiteboard", (3.5, 0.06, 1.2), (0, 7.85, 1.6), mat("board"), coll("Props"))
    box("teacher_desk", (1.8, 0.8, 0.78), (0, 6.3, 0.39), mat("desk"), coll("Props"))
    n = 0
    for x in (-3, 0, 3):
        for y in (2.0, 3.8):
            desk(n, x, y); n += 1
    room("hallway", -5, 8.2, 5, 11, "floor_tile", "wall_teal", {"S": [(7.5, 1.2, 0.0, 2.2, "door")]})
    for i in range(8):
        box(f"locker{i}", (0.55, 0.5, 2.0), (-4.4 + i * 0.6, 10.6, 1.0), mat("locker"), coll("Props"))
    street(-14, -14, 14, 0)
    awn = box("entrance_awning", (3.0, 2.0, 0.15), (2.5, -1.0, 2.6), vfx.edgewear_material("SV_awning", PALETTE["awning"]),
              coll(vfx.OCCLUDERS))
    for i, (x, y) in enumerate(((-9, -6), (9, -7), (-6, -11))):
        tree(i, x, y)
    bench(0, -3.5, -5.0); bench(1, 5.5, -5.0)
    lamp(0, -2, -8); lamp(1, 7, -9)
    # building mass around the classroom: side wings, upper floor, roof trim, grass strips, door frame accents
    pc = coll("Props")
    box("wing_L", (8, 11.2, 6.8), (-9.2, 5.6, 3.4), mat("wall_brick"), pc)
    box("wing_R", (8, 11.2, 6.8), (9.2, 5.6, 3.4), mat("wall_brick"), pc)
    box("upper_floor", (10.4, 11.2, 3.4), (0, 5.6, 5.1), mat("wall_cream"), pc)
    box("roof_trim", (26.6, 11.6, 0.3), (0, 5.6, 6.95), mat("wall_teal"), pc)
    for i, x in enumerate((-9.2, 9.2, 0)):
        for j, dx in enumerate((-2, 0, 2)):
            box(f"upper_win{i}_{j}", (1.2, 0.05, 1.2), (x + dx, -0.03, 5.0), vfx.glass_material(), pc)
    box("sign_school", (4.0, 0.1, 0.7), (0, -0.08, 3.65), vfx.sign_material("SV_Sign_School", (0.95, 0.75, 0.15), 1.0), pc)
    for i, x in enumerate((-10, 10)):
        box(f"grass{i}", (8, 6, 0.05), (x, -4, -0.005), mat("grass"), pc)
    mark("class_front", 0, 5.4, 180); mark("class_desk_a", -3, 2.5, 0); mark("class_desk_b", 3, 2.5, 0)
    mark("class_door_in", 2.5, 0.8, 0); mark("hall_lockers", -1, 9.6, 0)
    mark("yard_awning", 2.5, -1.0, 0); mark("yard_center", 0, -5.5, 0); mark("yard_puddle", -2, -7.5, 0)
    mark("yard_bench", -3.5, -4.6, 0)


def hub_town_square():
    sky(0.9, (0.5, 0.6, 0.75))
    street(-16, -16, 16, 16)
    box("fountain_base", (4, 4, 0.6), (0, 0, 0.3), mat("concrete"), coll("Props"))
    box("fountain_top", (1.2, 1.2, 1.6), (0, 0, 1.1), mat("concrete"), coll("Props"))
    room("shop", -12, 6, -4, 12, "floor_wood", "wall_brick", {"S": [(2.5, 2.5, 0.8, 2.6, "glass"), (6.0, 1.2, 0.0, 2.2, "door")]})
    room("cafe", 4, 6, 12, 12, "floor_wood", "wall_cream", {"S": [(2.0, 2.5, 0.8, 2.6, "glass"), (5.5, 1.2, 0.0, 2.2, "door")]})
    box("shop_awning", (8, 1.6, 0.15), (-8, 5.2, 2.8), vfx.edgewear_material("SV_awning", PALETTE["awning"]), coll(vfx.OCCLUDERS))
    for i in range(4):
        tree(i, -10 + i * 6.5, -9)
        lamp(i, -10 + i * 6.5, -4)
    bench(0, -4, -2); bench(1, 4, -2)
    mark("square_center", 0, -3, 0); mark("shop_window", -9.5, 4.6, 0); mark("cafe_door", 9.5, 4.6, 0)
    mark("fountain_left", -2.8, -1, 0); mark("fountain_right", 2.8, -1, 0); mark("cafe_inside", 8, 9, 0)


def hub_cozy_interiors():
    sky(0.5, (0.6, 0.55, 0.5))
    room("living", -5, 0, 3, 7, "floor_wood", "wall_cream", {"S": [(2.0, 2.0, 0.8, 2.4, "glass")], "E": [(3.5, 1.0, 0.0, 2.2, "door")]})
    room("bedroom", 3.2, 0, 9, 7, "floor_wood", "wall_teal", {"S": [(3.0, 1.6, 0.9, 2.3, "glass")], "W": [(3.5, 1.0, 0.0, 2.2, "door")]})
    room("kitchen", -5, 7.2, 3, 12, "floor_tile", "wall_cream", {"S": [(4.0, 1.2, 0.0, 2.2, "door")]})
    p = coll("Props")
    box("sofa_seat", (2.4, 0.9, 0.45), (-2, 5.6, 0.22), mat("sofa"), p); box("sofa_back", (2.4, 0.25, 0.6), (-2, 6.05, 0.7), mat("sofa"), p)
    box("rug", (3, 2, 0.02), (-2, 3.8, 0.01), mat("rug"), p); box("tv", (1.6, 0.1, 0.9), (-2, 0.3, 1.4), mat("board"), p)
    box("coffee_table", (1.2, 0.6, 0.4), (-2, 3.8, 0.2), mat("desk"), p)
    box("bed", (1.6, 2.2, 0.55), (7.5, 5.4, 0.28), mat("bed"), p); box("pillow", (1.2, 0.4, 0.15), (7.5, 6.3, 0.62), mat("ceiling"), p)
    box("counter", (6, 0.7, 0.9), (-1, 11.4, 0.45), mat("desk"), p); box("fridge", (0.8, 0.7, 1.9), (2.2, 11.3, 0.95), mat("metal"), p)
    street(-12, -10, 14, -0.2)
    mark("sofa", -2, 5.0, 0); mark("living_center", -1, 2.5, 0); mark("bed_side", 6.2, 4.5, 90); mark("kitchen", -1, 10.4, 0)


def hub_park_alley():
    sky(0.7, (0.4, 0.5, 0.62))
    box("grass", (24, 18, 0.1), (0, 4, -0.04), mat("grass"), coll("Props"))
    street(-12, -12, 12, -5)
    for i, (x, y) in enumerate(((-8, 2), (-3, 8), (4, 6), (9, 1), (-9, 10), (7, 11))):
        tree(i, x, y, 4.5)
    bench(0, -2, 1.5); bench(1, 3, 1.5)
    for i in range(3):
        lamp(i, -8 + i * 8, -4.5)
    box("alley_wall_L", (0.4, 10, 5), (-12.5, -8, 2.5), mat("wall_brick"), coll("Props"))
    box("alley_wall_R", (0.4, 10, 5), (12.5, -8, 2.5), mat("wall_brick"), coll("Props"))
    box("dumpster", (1.8, 1.0, 1.2), (-10.5, -10, 0.6), mat("bin"), coll("Props"))
    room("park_shelter", -2, 4, 3, 7, "floor_wood", "wall_cream", {"S": [(2.5, 3.5, 0.0, 2.6, "door")]})
    mark("bench_left", -2, 1.0, 0); mark("bench_right", 3, 1.0, 0); mark("path_center", 0, -2, 0)
    mark("alley", -9, -9, 0); mark("shelter", 0.5, 5.2, 0)


def hub_rooftop_bridge():
    sky(1.0, (0.55, 0.6, 0.78))
    box("roof_deck", (14, 12, 0.3), (0, 0, 9.85), mat("concrete"), coll("Props"))
    box("bridge", (4, 14, 0.25), (0, 13, 9.9), mat("metal"), coll("Props"))
    for i, x in enumerate((-2, 2)):
        box(f"bridge_rail{i}", (0.1, 14, 1.0), (x, 13, 10.5), mat("rail"), coll("Props"))
    for i, (x, y, w, d) in enumerate(((-7, 0, 0.2, 12), (7, 0, 0.2, 12), (0, -6, 14, 0.2))):
        box(f"parapet{i}", (w, d, 1.0), (x, y, 10.5), mat("concrete"), coll("Props"))
    room("stair_hut", -5, -4, -2, -1, "floor_tile", "wall_brick", {"N": [(1.5, 1.0, 0.0, 2.2, "door")]})
    for o in coll("Room_stair_hut").objects:
        o.location.z += 10
    for o in coll(vfx.INDOOR).objects:
        if o.name.startswith("stair_hut"):
            o.location.z += 10
    for o in bpy.data.objects:
        if o.name.startswith("stair_hut_ceiling_light"):
            o.location.z += 10
    box("water_tank", (2, 2, 2.5), (4.5, 3.5, 11.25), mat("metal"), coll("Props"))
    box("ground", (60, 60, 0.1), (0, 0, -0.05), mat("concrete"), coll("Props"))
    for i in range(6):
        box(f"bldg{i}", (6, 6, 6 + i * 3), (-20 + i * 8, 22, 3 + i * 1.5), mat("wall_brick"), coll("Props"))
    mark("roof_center", 0, 0, 0); mark("roof_edge", 0, -4.8, 0); mark("bridge_mid", 0, 13, 0); mark("tank", 3, 2, 0)
    for m_ in [o for o in bpy.data.objects if o.name.startswith("MK_")]:
        m_.location.z = 10.0


HUBS = {f.__name__: f for f in (hub_school_campus, hub_town_square, hub_cozy_interiors, hub_park_alley, hub_rooftop_bridge)}


def build(name):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    from engine.bl52_compat import setup_scene
    setup_scene(bpy.context.scene)
    coll(vfx.OCCLUDERS); coll(vfx.INDOOR); coll("Marks"); coll("Props")
    HUBS[name]()
    out = os.path.join(ROOT, "assets", "hubs", f"{name}.blend")
    bpy.ops.wm.save_as_mainfile(filepath=out, compress=True)
    return out


def check(path, name):
    size_mb = os.path.getsize(path) / 1e6
    assert size_mb < 15, f"{name} {size_mb:.1f} MB"
    assert not any(i.packed_file for i in bpy.data.images), "packed images"
    marks = [o for o in bpy.data.objects if o.name.startswith("MK_")]
    assert len(marks) >= 4, "too few marks"
    rooms = [c for c in bpy.data.collections if c.name.startswith("Room_")]
    for c in rooms:
        assert any("ceiling" in o.name for o in c.objects) and any("floor" in o.name for o in c.objects), c.name
    assert bpy.data.collections[vfx.INDOOR].objects, "no indoor volumes"
    print(f"HUB_OK {name} {size_mb:.2f}MB objects={len(bpy.data.objects)} marks={len(marks)} rooms={len(rooms)}")


if __name__ == "__main__":
    args = sys.argv[sys.argv.index("--") + 1:] if "--" in sys.argv else []
    for n in (args or list(HUBS)):
        p = build(n)
        check(p, n)
