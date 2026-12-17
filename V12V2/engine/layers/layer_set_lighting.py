"""L3 set + lighting: dual-mode HDRI world, PBR 3-plane street kit, practical lights, lit interiors, marks.

Kits are functions keyed by story.set.kit. A kit returns marks {name: (x, y, z, yaw)} and shelter boxes (no rain).
"""
from __future__ import annotations

import math
from pathlib import Path

import bpy  # type: ignore

from .. import hero_props_v12 as props
from .. import set_dressing_kit as kit
from .. import vfx_presets as vfx
from ..gltf_r6_rig_v12 import ASSETS, srgb_to_linear

HDRI_DIR = ASSETS / "hdri"
BLUR_DIR = Path(__file__).resolve().parents[2] / "assets" / "hdri_blur"


def blurred_hdri(name: str, size=(256, 128)) -> Path:
    """Pre-blurred low-res copy of a 2K EXR for IBL (dual-mode: sharp for camera rays, blurred for lighting)."""
    import numpy as np
    out = BLUR_DIR / f"{name}_blur.exr"
    if out.exists():
        return out
    BLUR_DIR.mkdir(parents=True, exist_ok=True)
    src = bpy.data.images.load(str(HDRI_DIR / f"{name}.exr"))
    w, h = src.size
    px = np.empty(w * h * 4, np.float32)
    src.pixels.foreach_get(px)
    px = px.reshape(h, w, 4)
    sw, sh = size
    px = px.reshape(sh, h // sh, sw, w // sw, 4).mean(axis=(1, 3))          # box downsample
    for _ in range(3):                                                         # separable blur, wraps in x
        px = (np.roll(px, 1, 1) + px * 2 + np.roll(px, -1, 1)) / 4
        px = (np.concatenate([px[:1], px[:-1]]) + px * 2 + np.concatenate([px[1:], px[-1:]])) / 4
    img = bpy.data.images.new(out.stem, sw, sh, alpha=True, float_buffer=True)
    img.pixels.foreach_set(px.astype(np.float32).ravel())
    img.filepath_raw = str(out)
    img.file_format = "OPEN_EXR"
    img.save()
    bpy.data.images.remove(img)
    bpy.data.images.remove(src)
    return out


def world(scene, hdri: str, strength: float, rot_deg: float):
    """Camera rays see the sharp 2K EXR; every other ray sees the pre-blurred copy (same for three.js)."""
    w = bpy.data.worlds.new("V12_World")
    scene.world = w
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()
    out = nt.nodes.new("ShaderNodeOutputWorld")
    coord = nt.nodes.new("ShaderNodeTexCoord")
    mapping = nt.nodes.new("ShaderNodeMapping")
    mapping.inputs["Rotation"].default_value = (0, 0, math.radians(rot_deg))
    nt.links.new(coord.outputs["Generated"], mapping.inputs["Vector"])
    sharp = nt.nodes.new("ShaderNodeTexEnvironment")
    sharp.image = bpy.data.images.load(str(HDRI_DIR / f"{hdri}.exr"), check_existing=True)
    blur = nt.nodes.new("ShaderNodeTexEnvironment")
    blur.image = bpy.data.images.load(str(blurred_hdri(hdri)), check_existing=True)
    for t in (sharp, blur):
        nt.links.new(mapping.outputs["Vector"], t.inputs["Vector"])
    bg_s, bg_b = nt.nodes.new("ShaderNodeBackground"), nt.nodes.new("ShaderNodeBackground")
    nt.links.new(sharp.outputs["Color"], bg_s.inputs["Color"])
    nt.links.new(blur.outputs["Color"], bg_b.inputs["Color"])
    for b in (bg_s, bg_b):
        b.inputs["Strength"].default_value = strength
    lp = nt.nodes.new("ShaderNodeLightPath")
    mix = nt.nodes.new("ShaderNodeMixShader")
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs["Fac"])
    nt.links.new(bg_b.outputs["Background"], mix.inputs[1])
    nt.links.new(bg_s.outputs["Background"], mix.inputs[2])
    nt.links.new(mix.outputs["Shader"], out.inputs["Surface"])
    return {"hdri_sharp": f"hdri/{hdri}.exr", "hdri_blur": f"V12V2/assets/hdri_blur/{hdri}_blur.exr",
            "strength": strength, "rotation_deg": rot_deg}


def light(coll, name, kind, loc, color, energy, aim=None, spot_deg=70, shadow=True, radius=0.25):
    ld = bpy.data.lights.new(name, kind)
    ld.color = srgb_to_linear(color)
    ld.energy = energy
    ld.use_shadow = shadow
    if kind in ("POINT", "SPOT"):
        ld.shadow_soft_size = radius
    if kind == "SPOT":
        ld.spot_size = math.radians(spot_deg)
        ld.spot_blend = 0.6
    if kind == "SUN":
        ld.angle = math.radians(3)
    ob = bpy.data.objects.new(name, ld)
    coll.objects.link(ob)
    ob.location = loc
    if aim is not None:
        from ..camera_presets import look_rotation
        ob.rotation_euler = look_rotation(loc, aim)
    ob["v12_shadow"] = bool(shadow)
    return ob


def _mirror_group(objs, coll, y, name):
    """Turn a facade built facing -Y at y=0 into one facing +Y at world y."""
    piv = bpy.data.objects.new(name, None)
    coll.objects.link(piv)
    for o in objs:
        if o.parent is None:
            o.parent = piv
    piv.location = (0, y, 0)
    piv.rotation_euler.z = math.pi
    return piv


def kit_bus_stop_street(ctx, coll):
    s = ctx.story["set"]
    st = kit.street(coll, -60, 60, 0.0, 14.0, 8.0)
    z = st["walk_z"]
    # midground: shelter + lamps + bench planter; background: facades + skyline; foreground framing via marks
    shelter = props.bus_shelter("bus_shelter", coll)
    shelter.location = (-9.0, 4.0, z)
    for o in shelter.children_recursive:
        o["v12_set"] = True
    kit.facade("bld_cafe", coll, -26, -6, 8.0, floors=4, seed=1, shop={"sign": "CAFE", "awning": (0.7, 0.15, 0.12)})
    kit.facade("bld_mid", coll, -6, 8, 8.0, floors=5, seed=2, lit=0.4)
    kit.facade("bld_books", coll, 8, 30, 8.0, floors=4, seed=3,
               shop={"sign": "BOOKS", "awning": (0.12, 0.32, 0.5), "glow": (1.0, 0.85, 0.62)})
    across = kit.facade("bld_across", coll, -30, 30, 0.0, floors=5, seed=4, lit=0.3,
                        shop={"sign": "FLOWERS", "awning": (0.2, 0.45, 0.25)})
    _mirror_group(across, coll, -22.0, "across_street")
    kit.skyline(coll, y=70)
    lamps = []
    for i, x in enumerate((-13.0, 13.0)):
        lp = props.streetlamp(f"streetlamp_{i}", coll)
        lp.location = (x, 1.2, z)
        lamps.append((x, 1.2, z + lp["v12_lamp_z"]))
    plants = []
    for i, (x, y) in enumerate(((-6.5, 6.6), (6.5, 6.6), (-20, 6.4))):
        p = props.potted_plant(f"planter_{i}", coll)
        p.location = (x, y, z)
        plants.append(p)
    L = ctx.collection("L3_set")
    lights = [light(L, "key_moon", "SUN", (20, -30, 40), (0.55, 0.68, 1.0), 0.9, aim=(0, 0, 0), shadow=True),
              light(L, "shelter_glow", "POINT", (-9.0, 4.0, z + 6.4), (1.0, 0.84, 0.62), 3750, shadow=True, radius=1.5)]
    for i, p in enumerate(lamps):
        lights.append(light(L, f"lamp_{i}", "SPOT", p, (1.0, 0.7, 0.38), 13000, aim=(p[0], p[1] - 0.5, 0),
                            spot_deg=80, shadow=True, radius=0.4))
    for i, x in enumerate((-16.0, 19.0)):
        lights.append(light(L, f"shop_{i}", "POINT", (x, 9.0, 2.6), (1.0, 0.78, 0.5), 3500, shadow=False, radius=1.0))
    shelter_box = (-14.5, -3.5, 1.4, 7.2, 9.0)
    awnings = [(-26, -6, 5.5, 8.0, 7.0), (8, 30, 5.5, 8.0, 7.0)]
    rain_spots = [(-8, -2.5, 0, 1.6), (5, -6, 0, 2.2), (11, -1.8, 0, 1.3), (-15, -8, 0, 2.6), (2.5, 3.6, z, 0.9),
                  (-3.5, -4.0, 0, 1.4)]
    marks = {"shelter_l": (-10.6, 3.3, z, 180), "shelter_r": (-7.4, 3.3, z, 180),
             "leo_spot": (0.6, 1.6, z, 195), "mia_spot": (8.4, 2.6, z, 200), "mia_share": (5.7, 1.7, z, 165)}
    return {"marks": marks, "no_rain": [shelter_box] + awnings, "lamps": lamps, "puddles": rain_spots,
            "lights": [l.name for l in lights], "ground_z": z, "x_range": (-34, 34),
            "wet_road": (-60.0, 60.0, -21.0, -0.35, 0.0),
            # character-free "world" views (subject: "world", view: <name>)
            "views": {"street_high": {"pos": (-4.0, -34.0, 15.0), "aim": (3.0, 6.0, 5.0), "focal": 35},
                      "lamp_rain": {"pos": (10.5, -3.5, z + 1.4), "aim": (13.0, 1.2, z + 8.5), "focal": 35},
                      "rain_street_low": {"pos": (-2.0, -9.0, 0.6), "aim": (6.0, 4.0, 2.5), "focal": 35},
                      "busstop_sign": {"pos": (-14.0, -4.5, 7.6), "aim": (-15.0, 2.2, 8.0), "focal": 85}}}


# shared actor marks so any story's blocking (leo_spot / mia_spot / mia_share pair 5.1 studs apart) runs on every kit
def _std_marks(z, x0=0.6, y=1.6):
    return {"leo_spot": (x0, y, z, 195), "mia_spot": (x0 + 7.8, y + 1.0, z, 200), "mia_share": (x0 + 5.1, y + 0.1, z, 165),
            "left_a": (x0 - 6.0, y + 0.5, z, 180), "left_b": (x0 - 1.2, y + 0.5, z, 180)}


def _street(ctx, coll, night):
    """Shared street layout for day_street / night_street (no shelter: an open shopping street)."""
    st = kit.street(coll, -60, 60, 0.0, 14.0, 8.0)
    z = st["walk_z"]
    lit = 0.45 if night else 0.0
    kit.facade("ds_bakery", coll, -28, -8, 8.0, floors=4, seed=11, lit=lit,
               shop={"sign": "BAKERY", "awning": (0.75, 0.42, 0.12), "glow": (1.0, 0.82, 0.55)})
    kit.facade("ds_mid", coll, -8, 6, 8.0, floors=5, seed=12, lit=lit)
    kit.facade("ds_toys", coll, 6, 30, 8.0, floors=4, seed=13, lit=lit,
               shop={"sign": "TOYS", "awning": (0.2, 0.5, 0.62), "glow": (1.0, 0.88, 0.66)})
    across = kit.facade("ds_across", coll, -30, 30, 0.0, floors=5, seed=14, lit=lit * 0.8,
                        shop={"sign": "MARKET", "awning": (0.3, 0.55, 0.28)})
    _mirror_group(across, coll, -22.0, "ds_across_street")
    kit.skyline(coll, y=70, seed=15)
    lamps = []
    for i, x in enumerate((-16.0, 15.0, 26.0)):                 # clear of the actor marks (x -5..9)
        lp = props.streetlamp(f"ds_lamp_{i}", coll)
        lp.location = (x, 1.2, z)
        lamps.append((x, 1.2, z + lp["v12_lamp_z"]))
    for i, (x, y) in enumerate(((-5.5, 6.6), (11.0, 6.6), (-21, 6.4))):
        props.potted_plant(f"ds_planter_{i}", coll).location = (x, y, z)
    b = props.bench("ds_bench", coll, 5.0)
    b.location, b.rotation_euler.z = (-9.0, 6.0, z), math.pi
    views = {"street_high": {"pos": (-4.0, -34.0, 15.0), "aim": (3.0, 6.0, 5.0), "focal": 35},
             "street_low": {"pos": (-2.0, -9.0, 0.6), "aim": (6.0, 4.0, 2.5), "focal": 35},
             "lamp_up": {"pos": (13.0, -3.5, z + 1.4), "aim": (15.0, 1.2, z + 8.5), "focal": 35},
             "shop_sign": {"pos": (-18.0, -6.0, 6.0), "aim": (-18.0, 7.0, 5.9), "focal": 85}}
    return z, lamps, views


def kit_day_street(ctx, coll):
    z, lamps, views = _street(ctx, coll, night=False)
    L = ctx.collection("L3_set")
    lights = [light(L, "key_sun", "SUN", (-25, -30, 45), (1.0, 0.94, 0.84), 4.0, aim=(0, 0, 0), shadow=True)]
    return {"marks": _std_marks(z), "no_rain": [], "lamps": [], "puddles": [], "lights": [l.name for l in lights],
            "ground_z": z, "x_range": (-34, 34), "wet_road": None, "views": views}


def kit_night_street(ctx, coll):
    z, lamps, views = _street(ctx, coll, night=True)
    L = ctx.collection("L3_set")
    lights = [light(L, "key_moon", "SUN", (20, -30, 40), (0.5, 0.64, 1.0), 0.6, aim=(0, 0, 0), shadow=True)]
    for i, p in enumerate(lamps):
        lights.append(light(L, f"lamp_{i}", "SPOT", p, (1.0, 0.68, 0.36), 15000, aim=(p[0], p[1] - 0.5, 0),
                            spot_deg=80, shadow=True, radius=0.4))
    for i, x in enumerate((-18.0, 18.0)):
        lights.append(light(L, f"shop_{i}", "POINT", (x, 9.0, 2.6), (1.0, 0.78, 0.5), 4000, shadow=False, radius=1.0))
    puddles = [(-8, -2.5, 0, 1.6), (5, -6, 0, 2.2), (11, -1.8, 0, 1.3), (-15, -8, 0, 2.6), (-3.5, -4.0, 0, 1.4)]
    return {"marks": _std_marks(z), "no_rain": [(-28, -8, 5.5, 8.0, 7.0), (6, 30, 5.5, 8.0, 7.0)], "lamps": lamps,
            "puddles": puddles, "lights": [l.name for l in lights], "ground_z": z, "x_range": (-34, 34),
            "wet_road": (-60.0, 60.0, -21.0, -0.35, 0.0), "views": views}


def kit_warm_interior(ctx, coll):
    """Cozy cafe room, open fourth wall toward -Y (the lens side). Dusk-blue windows, warm pendants, a lit back room
    through the door (never a black void). Floor top z = 0.25 like the street kits."""
    z = 0.25
    wood, plaster = kit.pbr("M_wood", "wood_planks"), kit.pbr("M_stone_wall_in", "stone_wall")   # grey stone keeps the room from going all-orange
    dark = kit.pbr("M_wood_dark", "wood_planks")
    kit.box("in_floor", (36, 50, 0.5), (0, -6, 0), wood, coll, tile=4)      # apron toward the lens: no void under wides
    kit.box("in_ceiling", (36, 26, 0.4), (0, 6, 13.2), plaster, coll, tile=6)
    kit.box("in_wall_l", (0.6, 26, 13), (-18, 6, 6.5), plaster, coll, tile=6)
    kit.box("in_wall_r", (0.6, 26, 13), (18, 6, 6.5), plaster, coll, tile=6)
    # back wall with a door gap x in [3, 7] and two window gaps
    for nm, x0, x1 in (("a", -18, -12), ("b", -8, -4), ("c", 0, 3), ("d", 7, 10), ("e", 14, 18)):
        kit.box(f"in_back_{nm}", (x1 - x0, 0.6, 13), ((x0 + x1) / 2, 19, 6.5), plaster, coll, tile=6)
    for nm, x0, x1 in (("w1", -12, -8), ("w2", -4, 0), ("w3", 10, 14)):
        kit.box(f"in_back_{nm}_lo", (x1 - x0, 0.6, 3.5), ((x0 + x1) / 2, 19, 1.75), plaster, coll, tile=6)
        kit.box(f"in_back_{nm}_hi", (x1 - x0, 0.6, 3.0), ((x0 + x1) / 2, 19, 11.5), plaster, coll, tile=6)
        pane = kit.box(f"in_{nm}_pane", (x1 - x0, 0.1, 6.5), ((x0 + x1) / 2, 19.25, 6.75),
                       kit.flat("M_window_dusk", (0.25, 0.38, 0.62), emit=(0.3, 0.45, 0.75), strength=1.4), coll)
        pane["v12_emissive"] = True
        kit.box(f"in_{nm}_mull", (0.15, 0.2, 6.5), ((x0 + x1) / 2, 19.0, 6.75), dark, coll, tile=2)
    kit.box("in_door_head", (4, 0.6, 5.0), (5, 19, 10.5), plaster, coll, tile=6)
    # back room seen through the door: floor + warm wall (lit, not a void)
    kit.box("in_back_room_floor", (8, 6, 0.5), (5, 22.5, 0), wood, coll, tile=4)
    br = kit.box("in_back_room_wall", (8, 0.4, 9), (5, 25.5, 4.5),
                 kit.flat("M_backroom_glow", (1.0, 0.8, 0.55), emit=(1.0, 0.75, 0.48), strength=1.2), coll)
    br["v12_emissive"] = True
    for sx in (-1, 1):
        kit.box(f"in_back_room_side{sx}", (0.4, 6, 9), (5 + sx * 4, 22.5, 4.5), plaster, coll, tile=6)
    kit.box("in_back_room_ceiling", (8, 6, 0.4), (5, 22.5, 9.2), plaster, coll, tile=6)
    # furniture: counter, tables, bench, shelves, plants
    kit.box("in_counter", (10, 2.2, 3.4), (-9, 15.5, 1.95), dark, coll, tile=2)
    kit.box("in_counter_top", (10.4, 2.6, 0.25), (-9, 15.5, 3.75), wood, coll, tile=2)
    for i, (x, y) in enumerate(((-11, 6), (11, 7), (12, 13))):
        kit.box(f"in_table{i}_top", (3.2, 3.2, 0.25), (x, y, 2.9), wood, coll, tile=2)
        kit.box(f"in_table{i}_leg", (0.4, 0.4, 2.7), (x, y, 1.6), dark, coll, tile=2)
    b = props.bench("in_bench", coll, 5.0)
    b.location, b.rotation_euler.z = (13.5, 17.0, z), math.pi
    for i, zz in enumerate((5.5, 7.5, 9.5)):
        kit.box(f"in_shelf{i}", (6, 1.0, 0.25), (-15, 18.2, zz), dark, coll, tile=2)
    for i, (x, y) in enumerate(((-16, 16), (16, 3))):
        props.potted_plant(f"in_plant{i}", coll).location = (x, y, z)
    sign = kit.text_mesh("in_menu_sign", "OPEN", 1.2, (-9, 18.6, 7.5),
                         kit.flat("M_sign_neon", (1.0, 0.6, 0.35), emit=(1.0, 0.55, 0.3), strength=4.0), coll)
    sign["v12_emissive"] = True
    L = ctx.collection("L3_set")
    lights = []
    pend = kit.flat("M_pendant", (1.0, 0.85, 0.6), emit=(1.0, 0.8, 0.5), strength=10.0)
    for i, (x, y) in enumerate(((-9, 8), (2, 6), (11, 9))):
        cord = kit.box(f"in_pendant{i}_cord", (0.06, 0.06, 3.0), (x, y, 11.6), dark, coll)
        shade = kit.box(f"in_pendant{i}_shade", (0.9, 0.9, 0.6), (x, y, 10.0), pend, coll)
        shade["v12_emissive"] = True
        lights.append(light(L, f"pendant_{i}", "POINT", (x, y, 9.4), (1.0, 0.86, 0.68), 2000, shadow=True, radius=0.4))
    lights.append(light(L, "window_fill", "SPOT", (-2, 26, 8), (0.5, 0.64, 1.0), 16000, aim=(0, 6, 2),
                        spot_deg=70, shadow=True, radius=1.5))
    lights.append(light(L, "back_room", "POINT", (5, 23, 6), (1.0, 0.76, 0.48), 1500, shadow=False, radius=1.0))
    views = {"room_wide": {"pos": (0.0, -16.0, 7.0), "aim": (0.0, 12.0, 4.0), "focal": 35},
             "door_glow": {"pos": (5.0, 8.0, 4.0), "aim": (5.0, 25.0, 4.0), "focal": 50},
             "window_dusk": {"pos": (-6.0, 10.0, 5.0), "aim": (-6.0, 19.0, 7.0), "focal": 50},
             "menu_sign": {"pos": (-9.0, 11.0, 7.5), "aim": (-9.0, 18.6, 7.5), "focal": 85}}
    return {"marks": _std_marks(z), "no_rain": [], "lamps": [], "puddles": [], "lights": [l.name for l in lights],
            "ground_z": z, "x_range": (-17, 17), "wet_road": None, "views": views,
            "env_extra": {"bounce_gain": 2.0, "ground_sky": 1.0, "probe_gain": 1.0}}   # per-kit viewer constants (interior sweep 2026-12-17)


KITS = {"bus_stop_street": kit_bus_stop_street, "day_street": kit_day_street, "night_street": kit_night_street,
        "warm_interior": kit_warm_interior}


def build(ctx):
    s = ctx.story["set"]
    coll = ctx.collection("L3_set")
    env = world(bpy.context.scene, s.get("hdri", "storm_overcast"), float(s.get("hdri_strength", 0.4)),
                float(s.get("hdri_rotation", 0)))
    out = KITS[s["kit"]](ctx, coll)
    env.update(out.pop("env_extra", {}))
    if out.get("wet_road"):
        x0, x1, y0, y1, zr = out["wet_road"]          # three.js planar reflector extent (Y-up: z = -y)
        env["wet"] = {"center": [(x0 + x1) / 2, zr, -(y0 + y1) / 2], "size": [x1 - x0, y1 - y0]}
    env.update({"fog": s.get("fog", {"color": [0.36, 0.41, 0.5], "density": 0.011}),
                "exposure": float(s.get("exposure", 0.0))})
    out["env"] = env
    out["batched_groups"] = kit.batch_static(coll)
    for o in coll.all_objects:
        o["v12_layer"] = "L3"
    ctx.set = out
    return out
