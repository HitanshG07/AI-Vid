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
    "leaf_dark": (0.12, 0.36, 0.14), "leaf_lite": (0.36, 0.62, 0.26),
}


def mat(key):
    m = vfx.edgewear_material(f"SV_{key}", PALETTE[key])
    if key == "wall_brick" and not any(n.type == "TEX_BRICK" for n in m.node_tree.nodes):
        nt = m.node_tree                                       # mortar lines: brick reads as brick, not a flat slab
        br = nt.nodes.new("ShaderNodeTexBrick"); br.inputs["Scale"].default_value = 2.2
        br.inputs["Color1"].default_value = (*PALETTE[key], 1)
        br.inputs["Color2"].default_value = (*(c * 0.72 for c in PALETTE[key]), 1)
        br.inputs["Mortar"].default_value = (0.62, 0.58, 0.52, 1); br.inputs["Mortar Size"].default_value = 0.025
        tc = nt.nodes.new("ShaderNodeTexCoord"); nt.links.new(tc.outputs["Object"], br.inputs["Vector"])
        grp = next(n for n in nt.nodes if n.type == "GROUP")
        nt.links.new(br.outputs["Color"], grp.inputs["Base Color"])
    return m


def flat(name, rgb):
    return vfx.edgewear_material(f"SV_{name}", rgb, 0.7)


POSTER_COLS = [((0.95, 0.85, 0.3), (0.85, 0.2, 0.2), (0.2, 0.45, 0.85)), ((0.25, 0.6, 0.85), (0.98, 0.95, 0.9), (0.95, 0.55, 0.15)),
               ((0.9, 0.35, 0.5), (0.98, 0.95, 0.9), (0.2, 0.6, 0.3)), ((0.98, 0.95, 0.9), (0.2, 0.3, 0.7), (0.9, 0.25, 0.2))]


def _on_wall(name, size, x, y, z, normal, c, m):
    """Thin box on a wall: size=(w, depth, h) in wall terms; normal 'N'|'S'|'E'|'W' = direction the face looks."""
    w, d, h = size
    if normal in ("N", "S"):
        return box(name, (w, d, h), (x, y + (d / 2 if normal == "N" else -d / 2), z), m, c)
    return box(name, (d, w, h), (x + (d / 2 if normal == "E" else -d / 2), y, z), m, c)


def poster(n, x, y, z, w, h, normal, k=0):
    """Framed poster: frame, header band, picture block, three text bars (strong edges at any distance)."""
    c = coll("Props"); bg, head, pic = POSTER_COLS[k % len(POSTER_COLS)]
    tx, ty = (1, 0) if normal in ("N", "S") else (0, 1)
    _on_wall(f"poster{n}_frame", (w + 0.06, 0.02, h + 0.06), x, y, z, normal, c, flat("poster_frame", (0.15, 0.12, 0.1)))
    _on_wall(f"poster{n}_bg", (w, 0.03, h), x, y, z, normal, c, flat(f"poster_bg{k % 4}", bg))
    _on_wall(f"poster{n}_head", (w * 0.9, 0.04, h * 0.2), x, y, z + h * 0.34, normal, c, flat(f"poster_head{k % 4}", head))
    _on_wall(f"poster{n}_pic", (w * 0.5, 0.04, h * 0.32), x - tx * w * 0.18, y - ty * w * 0.18, z + h * 0.02, normal, c,
             flat(f"poster_pic{k % 4}", pic))
    for i in range(3):
        _on_wall(f"poster{n}_txt{i}", (w * 0.78, 0.04, h * 0.035), x, y, z - h * (0.22 + i * 0.09), normal, c,
                 flat("poster_ink", (0.08, 0.08, 0.1)))


def corkboard(n, x, y, z, normal):
    c = coll("Props"); tx, ty = (1, 0) if normal in ("N", "S") else (0, 1)
    _on_wall(f"cork{n}", (1.6, 0.03, 1.0), x, y, z, normal, c, flat("cork", (0.62, 0.45, 0.28)))
    for i, (dx, dz, k) in enumerate(((-0.5, 0.2, 0), (-0.05, 0.25, 1), (0.45, 0.15, 2), (-0.35, -0.22, 3), (0.2, -0.2, 1))):
        _on_wall(f"cork{n}_note{i}", (0.34, 0.045, 0.4), x + tx * dx, y + ty * dx, z + dz, normal, c,
                 flat(f"note{k}", POSTER_COLS[k][0] if k else (0.98, 0.95, 0.9)))


def clock(n, x, y, z, normal):
    c = coll("Props")
    _on_wall(f"clock{n}", (0.42, 0.04, 0.42), x, y, z, normal, c, flat("clock_rim", (0.1, 0.1, 0.12)))
    _on_wall(f"clock{n}_face", (0.36, 0.05, 0.36), x, y, z, normal, c, flat("clock_face", (0.98, 0.97, 0.94)))
    _on_wall(f"clock{n}_h", (0.03, 0.06, 0.14), x, y, z + 0.05, normal, c, flat("poster_ink", (0.08, 0.08, 0.1)))


def window_frame(n, x, y, z, w, h, normal):
    """Mullions + sill around a glass hole."""
    c = coll("Props"); m = flat("window_frame", (0.95, 0.95, 0.92)); tx, ty = (1, 0) if normal in ("N", "S") else (0, 1)
    for k, dz in enumerate((-h / 2, 0, h / 2)):
        _on_wall(f"win{n}_h{k}", (w + 0.1, 0.06, 0.07), x, y, z + dz, normal, c, m)
    for k, du in enumerate((-w / 2, 0, w / 2)):
        _on_wall(f"win{n}_v{k}", (0.07, 0.06, h), x + tx * du, y + ty * du, z, normal, c, m)
    _on_wall(f"win{n}_sill", (w + 0.3, 0.16, 0.06), x, y, z - h / 2 - 0.05, normal, c, flat("sill", (0.55, 0.55, 0.55)))


def wainscot(n, x0, x1, y, normal, rgb):
    c = coll("Props")
    _on_wall(f"wainscot{n}", (x1 - x0, 0.03, 0.9), (x0 + x1) / 2, y, 0.45, normal, c, flat(f"wainscot{n}", rgb))
    _on_wall(f"wainscot{n}_rail", (x1 - x0, 0.06, 0.06), (x0 + x1) / 2, y, 0.92, normal, c, flat("rail_wood", (0.45, 0.3, 0.18)))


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
    L = bpy.context.object; L.name = f"{name}_ceiling_light"; L.data.energy = 34 * (x1 - x0) * (y1 - y0) / 10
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
    for k, (dx, dy, dz, s) in enumerate(((-0.9, -0.6, 0.55, 0.8), (0.85, -0.7, 0.75, 0.7), (-0.3, -1.0, 0.95, 0.6),
                                         (0.6, 0.8, 0.6, 0.75), (-0.8, 0.7, 0.85, 0.6), (0.2, -0.95, 0.5, 0.55))):
        box(f"tree{n}_leaf{k}", (s, s, s), (x + dx, y + dy, h * dz + 0.6), mat("leaf_dark" if k % 2 else "leaf_lite"), c)


def bench(n, x, y, r=0.0):
    c = coll("Props")
    box(f"bench{n}_seat", (1.6, 0.45, 0.08), (x, y, 0.45), mat("bench"), c, r)
    for k, z in enumerate((0.58, 0.72, 0.86)):                 # slatted back (reads as a bench, not a plank)
        box(f"bench{n}_back{k}", (1.6, 0.06, 0.1), (x, y + 0.22, z), mat("bench"), c, r)
    for k, dx in enumerate((-0.7, 0.0, 0.7)):
        box(f"bench{n}_post{k}", (0.06, 0.06, 0.5), (x + dx, y + 0.25, 0.7), mat("metal"), c, r)
    for i, dx in enumerate((-0.7, 0.7)):
        box(f"bench{n}_leg{i}", (0.08, 0.4, 0.45), (x + dx, y, 0.22), mat("metal"), c, r)


def lamp(n, x, y):
    c = coll("Props")
    box(f"lamp{n}_pole", (0.12, 0.12, 3.6), (x, y, 1.8), mat("metal"), c)
    box(f"lamp{n}_head", (0.5, 0.3, 0.15), (x, y, 3.6), vfx.sign_material("SV_LampGlow", (1.0, 0.85, 0.55), 1.1), c)
    bpy.ops.object.light_add(type="POINT", location=(x, y, 3.4)); bpy.context.object.data.energy = 150
    bpy.context.object.data.use_custom_distance = True        # 150 W lamp: 0 px beyond 8 m (measured 65 dB); its cube
    bpy.context.object.data.cutoff_distance = 8.0             # shadow map no longer re-renders for far actors
    bpy.context.object.data.color = (1.0, 0.8, 0.55)


def street(x0, y0, x1, y1):
    road = box("street", (x1 - x0, y1 - y0, 0.1), ((x0 + x1) / 2, (y0 + y1) / 2, -0.06), vfx.puddle_material())
    vfx.add_puddle_probe(max(x1 - x0, y1 - y0), 0.015)
    return road


def sky(strength=0.3, color=(0.5, 0.62, 0.85)):
    w = bpy.data.worlds.new("SV_Sky"); bpy.context.scene.world = w
    bg = next(n for n in w.node_tree.nodes if n.type == "BACKGROUND")
    bg.inputs["Color"].default_value = (*color, 1); bg.inputs["Strength"].default_value = strength
    bpy.ops.object.light_add(type="SUN", rotation=(math.radians(50), 0, math.radians(35)))
    bpy.context.object.data.energy = 4.5
    bpy.context.object.data.color = (1.0, 0.9, 0.78)
    bpy.context.object.data.shadow_maximum_resolution = 0.004   # 1 mm -> 4 mm: -25% s/f on wides, >= 44 dB PSNR (measured)


# ---------------------------------------------------------------- hubs
def hub_school_campus():
    sky(0.3, (0.5, 0.62, 0.85))
    room("classroom", -5, 0, 5, 8, "floor_tile", "wall_cream",
         {"S": [(2.5, 1.6, 0.9, 2.4, "glass"), (5.0, 1.6, 0.9, 2.4, "glass"), (7.5, 1.5, 0.0, 2.2, "door")]})   # 1.5 m: a walking R6 (1.12 m) clears it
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
    lamp(0, 1.2, -11.5); lamp(1, 7, -9)                  # lamp0 clear of the yard_puddle sightline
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
    # --- set dressing (Stage 3 blank-wall fix): every wall a camera can see behind a face carries detail
    for i, (x0, x1) in enumerate(((-4.9, -3.4), (-1.6, -0.9), (0.9, 1.6), (3.3, 4.9))):    # classroom S wall, inside
        wainscot(f"cS{i}", x0, x1, 0.1, "N", (0.55, 0.72, 0.75))
    wainscot("cN", -4.9, 4.9, 7.9, "S", (0.55, 0.72, 0.75))
    for xw, nm in ((-4.9, "E"), (4.9, "W")):
        _on_wall(f"wains_{nm}", (7.8, 0.03, 0.9), xw, 4.0, 0.45, nm, coll("Props"), flat("wainscotcN", (0.55, 0.72, 0.75)))
    k = 0
    for (x, y, z, w, h, nrm) in ((-3.6, 7.9, 1.75, 0.8, 1.1, "S"), (3.6, 7.9, 1.75, 0.8, 1.1, "S"),
                                 (-4.9, 1.6, 1.7, 0.7, 1.0, "E"), (-4.9, 5.8, 1.7, 0.7, 1.0, "E"),
                                 (4.9, 2.0, 1.7, 0.7, 1.0, "W"), (4.9, 6.2, 1.7, 0.7, 1.0, "W"),
                                 (-4.2, 0.1, 1.7, 0.6, 0.9, "N"), (4.2, 0.1, 1.7, 0.6, 0.9, "N")):
        poster(f"c{k}", x, y, z, w, h, nrm, k); k += 1
    corkboard("cW", -4.9, 3.7, 1.75, "E"); corkboard("cE", 4.9, 4.1, 1.75, "W")
    clock("c", 0, 7.9, 2.65, "S")
    for i, x in enumerate((-2.5, 0.0)):
        window_frame(f"cS{i}", x, 0.1, 1.65, 1.6, 1.5, "N")
        window_frame(f"oS{i}", x, -0.1, 1.65, 1.6, 1.5, "S")
    box("shelf", (1.6, 0.35, 1.2), (-4.7 + 0.18, 6.9, 0.6), flat("shelf", (0.5, 0.33, 0.2)), coll("Props"), math.radians(90))
    for i in range(6):
        box(f"book{i}", (0.22, 0.06 + 0.02 * (i % 2), 0.3), (-4.5, 6.4 + i * 0.18, 1.36), flat(f"book{i % 4}", POSTER_COLS[i % 4][i % 3]),
            coll("Props"), math.radians(90))
    # exterior facade (seen behind yard close-ups): base band, notice board, posters, wall lamps, drainpipes, ground-floor wing windows
    wainscot("oS", -4.9, 1.8, -0.1, "S", (0.45, 0.45, 0.48))
    corkboard("o", -4.15, -0.1, 1.6, "S")
    for j, (x, z) in enumerate(((-1.2, 1.55), (4.2, 1.6))):
        poster(f"o{j}", x, -0.1, z, 0.6, 0.95, "S", j + 1)
    for j, x in enumerate((-12.2, -10.4, -8.6, -6.8, 6.8, 8.6, 10.4, 12.2)):
        window_frame(f"w{j}", x, -0.02, 1.7, 1.4, 1.5, "S")
        box(f"wing_glass{j}", (1.4, 0.03, 1.5), (x, -0.03, 1.7), vfx.glass_material(), coll("Props"))
    for j, x in enumerate((-5.25, 5.25)):
        box(f"drainpipe{j}", (0.12, 0.12, 6.6), (x, -0.12, 3.3), mat("metal"), coll("Props"))
    trim = flat("door_trim", (0.25, 0.32, 0.4))                         # entrance door frame + sign (behind awning shots)
    for j, dx in enumerate((-0.82, 0.82)):
        box(f"door_jamb{j}", (0.14, 0.26, 2.3), (2.5 + dx, -0.03, 1.15), trim, coll("Props"))
    box("door_head", (1.78, 0.26, 0.14), (2.5, -0.03, 2.27), trim, coll("Props"))
    box("door_leaf", (0.06, 1.1, 2.15), (2.5 + 0.88, 0.62, 1.08), flat("door_leaf", (0.62, 0.42, 0.24)), coll("Props"),
        math.radians(-15))
    box("door_leaf_win", (0.07, 0.4, 0.6), (2.5 + 0.88, 0.62, 1.55), flat("house_glass", (0.12, 0.16, 0.22)), coll("Props"),
        math.radians(-15))
    box("door_mat", (1.2, 0.7, 0.02), (2.5, -0.5, 0.01), flat("door_mat", (0.3, 0.2, 0.18)), coll("Props"))
    poster("door_sign", 1.3, -0.1, 1.55, 0.45, 0.6, "S", 3)
    for j, x in enumerate((-3.2, 4.0)):
        box(f"walllamp{j}", (0.3, 0.18, 0.22), (x, -0.2, 2.75), vfx.sign_material("SV_LampGlow", (1.0, 0.85, 0.55), 1.0), coll("Props"))
    for j, x in enumerate((-12.2, -10.4, -8.6, -6.8, 6.8, 8.6, 10.4, 12.2)):    # wing upper floor windows
        window_frame(f"wu{j}", x, -0.02, 4.6, 1.4, 1.3, "S")
        box(f"wing_glass_u{j}", (1.4, 0.03, 1.3), (x, -0.03, 4.6), vfx.glass_material(), coll("Props"))
    # far side of the street (behind every yard close-up, which looks south): railing + a row of houses
    for i in range(29):
        box(f"fence_post{i}", (0.08, 0.08, 1.1), (-14 + i, -14.4, 0.55), mat("metal"), coll("Props"))
    for k, z in enumerate((0.45, 1.0)):
        box(f"fence_rail{k}", (28.2, 0.06, 0.06), (0, -14.4, z), mat("metal"), coll("Props"))
    for i, (x, h, m) in enumerate(((-13, 7.0, "wall_brick"), (-6.6, 5.6, "wall_cream"), (0, 6.8, "wall_teal"),
                                   (6.6, 5.4, "wall_brick"), (13, 6.4, "wall_cream"))):
        box(f"house{i}", (6.2, 5.0, h), (x, -19.0, h / 2), mat(m), coll("Props"))
        box(f"house{i}_roof", (6.6, 5.4, 0.3), (x, -19.0, h + 0.15), mat("concrete"), coll("Props"))
        for r, z in enumerate((1.6, 4.2)):
            for cdx in (-1.8, 0.0, 1.8):
                window_frame(f"h{i}_{r}_{cdx:+.0f}", x + cdx, -16.5, z, 1.1, 1.1, "N")
                box(f"h{i}_glass{r}{cdx:+.0f}", (1.1, 0.03, 1.1), (x + cdx, -16.49, z), flat("house_glass", (0.12, 0.16, 0.22)),
                    coll("Props"))
        poster(f"h{i}", x - 2.6, -16.5, 1.6, 0.5, 0.7, "N", i)
    for side, xf, nrm in ((-1, -16.5, "E"), (1, 16.5, "W")):               # west + east rows close the yard
        for i, (y, h, m) in enumerate(((-11.0, 6.0, "wall_cream"), (-4.6, 7.2, "wall_brick"), (1.8, 5.8, "wall_teal"))):
            x = xf + side * 2.5
            box(f"side{side}_{i}", (5.0, 6.2, h), (x, y, h / 2), mat(m), coll("Props"))
            box(f"side{side}_{i}_roof", (5.4, 6.6, 0.3), (x, y, h + 0.15), mat("concrete"), coll("Props"))
            for r, z in enumerate((1.6, 4.2)):
                for dy in (-1.8, 0.0, 1.8):
                    window_frame(f"s{side}_{i}_{r}_{dy:+.0f}", xf, y + dy, z, 1.1, 1.1, nrm)
                    _on_wall(f"s{side}_{i}_g{r}{dy:+.0f}", (1.1, 0.03, 1.1), xf, y + dy, z, nrm, coll("Props"),
                             flat("house_glass", (0.12, 0.16, 0.22)))
    mark("class_front", 0, 5.4, 180); mark("class_desk_a", -1.5, 2.6, 0); mark("class_desk_b", 1.5, 2.6, 0)   # aisles: clear of chairs (y 2.3-2.8 at x +-3)
    mark("class_door_in", 2.5, 0.8, 0); mark("hall_lockers", -1, 9.6, 0)
    mark("yard_awning", 2.5, -1.0, 0); mark("yard_center", 0, -5.5, 0); mark("yard_puddle", -2, -7.5, 0)
    mark("yard_bench", -3.5, -5.8, 0)                     # in front of the bench: bench reads behind the actor
    # street furniture right behind the puddle mark (close-up backgrounds within DOF range)
    pc = coll("Props")
    box("bin0", (0.5, 0.5, 0.9), (-3.4, -9.3, 0.45), mat("bin"), pc); box("bin0_lid", (0.56, 0.56, 0.08), (-3.4, -9.3, 0.94), mat("metal"), pc)
    for k in range(5):
        box(f"bikerack{k}", (0.05, 0.6, 0.75), (-5.0 + k * 0.35, -9.9, 0.38), mat("metal"), pc)
    box("bikerack_rail", (1.5, 0.05, 0.05), (-4.3, -9.9, 0.74), mat("metal"), pc)
    box("bike_frame", (1.1, 0.05, 0.08), (-4.45, -9.75, 0.55), mat("rail"), pc)
    for k, dx in enumerate((-0.45, 0.45)):
        bpy.ops.mesh.primitive_cylinder_add(vertices=20, radius=0.3, depth=0.04, location=(-4.45 + dx, -9.75, 0.32),
                                            rotation=(math.pi / 2, 0, 0))
        w = bpy.context.object; w.name = f"bike_wheel{k}"; w.data.materials.append(flat("tyre", (0.06, 0.06, 0.07)))
        for c0 in list(w.users_collection):
            c0.objects.unlink(w)
        pc.objects.link(w)
    for k, dx in enumerate((-0.85, 0.85)):                   # school notice board on posts, head height, SW of the puddle
        box(f"notice_post{k}", (0.08, 0.08, 2.5), (-4.6 + dx, -9.3, 1.25), mat("metal"), pc)
    box("notice_roof", (2.0, 0.35, 0.08), (-4.6, -9.3, 2.52), mat("wall_teal"), pc)
    corkboard("street", -4.6, -9.26, 1.75, "N")
    # bus stop on the west edge of the yard (behind bench-mark close-ups): dark posts, roof, high-contrast timetable
    for k, dy in enumerate((-1.0, 1.0)):
        box(f"busstop_post{k}", (0.09, 0.09, 2.4), (-6.2, -4.4 + dy, 1.2), flat("post_dark", (0.08, 0.09, 0.1)), pc)
    box("busstop_roof", (0.9, 2.3, 0.1), (-6.3, -4.4, 2.42), flat("post_dark", (0.08, 0.09, 0.1)), pc)
    _on_wall("busstop_back", (2.0, 0.03, 1.5), -6.55, -4.4, 1.45, "E", pc, flat("busstop_glass", (0.55, 0.65, 0.7)))
    poster("busstop", -6.5, -4.65, 1.6, 0.7, 1.0, "E", 3)
    poster("busstop2", -6.5, -3.85, 1.7, 0.5, 0.7, "E", 0)
    box("busstop_sign", (0.05, 0.5, 0.5), (-6.2, -5.55, 2.25), flat("bus_sign", (0.1, 0.35, 0.75)), pc)
    poster("street_sign", -0.6, -9.64, 1.95, 0.55, 0.55, "N", 1)
    box("sign_post", (0.07, 0.07, 2.2), (-0.6, -9.68, 1.1), mat("metal"), pc)


def hub_town_square():
    sky()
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
    sky()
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
    sky()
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
    sky()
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
