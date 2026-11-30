"""Spawn 4 distinct Starter R6 rigs with tailored suit/blazer textures, female hairs, sunglasses, and PIZZA uniform."""
import bpy
import numpy as np
from engine import lighting_helpers as light
from engine import rig_helpers as rig


def attach(ob, arm, bone):
    bpy.context.view_layer.update()
    matrix = ob.matrix_world.copy()
    ob.parent = arm
    ob.parent_type = "BONE"
    ob.parent_bone = bone
    ob.matrix_world = matrix
    return ob


def paint_tailored_suit(shirt_path, suit_rgb, lapel_rgb, shirt_rgb, tie_rgb=None, buttons=True):
    """Paint crisp lapels, collared white shirt, necktie/blouse, and buttons onto the 585x559 torso front."""
    img = bpy.data.images.load(shirt_path, check_existing=False)
    W, H = img.size[0], img.size[1]  # 585, 559
    buf = np.array(img.pixels[:], dtype=np.float32).reshape(H, W, 4)

    # Torso front rect in top-down coords: x0=231, y0=74, w=128, h=128
    x0, y0, w, h = 231, 74, 128, 128
    cx = x0 + w // 2  # 295

    lapel_c = np.array([*lapel_rgb, 1.0], dtype=np.float32)
    inner_c = np.array([*shirt_rgb, 1.0], dtype=np.float32)
    btn_c = np.array([0.15, 0.16, 0.18, 1.0], dtype=np.float32)

    def _px(x, y, col):
        r = H - 1 - y
        if 0 <= r < H and 0 <= x < W:
            buf[r, x] = col

    def _tri_h(y_top, y_bot, x_left_fn, x_right_fn, col):
        for y in range(y_top, y_bot + 1):
            t = (y - y_top) / max(1, y_bot - y_top)
            xl = int(round(x_left_fn(t)))
            xr = int(round(x_right_fn(t)))
            r = H - 1 - y
            if 0 <= r < H:
                buf[r, max(0, xl):min(W, xr + 1)] = col

    # White shirt / blouse V-opening
    _tri_h(y0, y0 + 76, lambda t: cx - 28 * (1 - t), lambda t: cx + 28 * (1 - t), inner_c)
    # Tailored lapels flanking the V-opening
    _tri_h(y0, y0 + 76, lambda t: cx - 38 + 26 * t, lambda t: cx - 24 + 24 * t, lapel_c)
    _tri_h(y0, y0 + 76, lambda t: cx + 24 - 24 * t, lambda t: cx + 38 - 26 * t, lapel_c)

    if tie_rgb is not None:
        tie_c = np.array([*tie_rgb, 1.0], dtype=np.float32)
        # Tie knot + blade
        _tri_h(y0 + 2, y0 + 16, lambda t: cx - 7 + 3 * t, lambda t: cx + 7 - 3 * t, tie_c)
        _tri_h(y0 + 16, y0 + 72, lambda t: cx - 4 - 4 * t, lambda t: cx + 4 + 4 * t, tie_c)
        _tri_h(y0 + 72, y0 + 86, lambda t: cx - 8 * (1 - t), lambda t: cx + 8 * (1 - t), tie_c)

    if buttons:
        for by in (y0 + 84, y0 + 104):
            for dy in range(-3, 4):
                for dx in range(-3, 4):
                    if dx * dx + dy * dy <= 9:
                        _px(cx + dx, by + dy, btn_c)

    # Subtle pocket square / chest pocket
    for y in range(y0 + 36, y0 + 42):
        r = H - 1 - y
        buf[r, cx + 18:cx + 42] = inner_c

    img.pixels.foreach_set(buf.ravel())
    img.filepath_raw = shirt_path
    img.file_format = "PNG"
    img.save()
    bpy.data.images.remove(img)


def build_sunglasses(actor, world):
    """Fit dark sunglasses cleanly onto Applicant's Head bone."""
    x, y, z = actor.location
    frame_mat = world.material("Shades Frame", (0.04, 0.04, 0.05), roughness=0.25, metallic=0.3)
    lens_mat = world.material("Shades Lens", (0.02, 0.02, 0.03), roughness=0.08, metallic=0.1)
    fy = y + 0.60
    ez = z + 4.54
    parts = [
        world.mesh("Shades_Lens_L", (0.44, 0.06, 0.26), (x - 0.27, fy, ez), lens_mat, bevel=0.015),
        world.mesh("Shades_Lens_R", (0.44, 0.06, 0.26), (x + 0.27, fy, ez), lens_mat, bevel=0.015),
        world.mesh("Shades_Bridge", (0.20, 0.06, 0.08), (x, fy, ez + 0.04), frame_mat, bevel=0.008),
        world.mesh("Shades_Arm_L", (0.05, 0.72, 0.07), (x - 0.50, y + 0.26, ez + 0.03), frame_mat, bevel=0.006),
        world.mesh("Shades_Arm_R", (0.05, 0.72, 0.07), (x + 0.50, y + 0.26, ez + 0.03), frame_mat, bevel=0.006),
    ]
    return [attach(p, actor, "Head") for p in parts]


def build_pizza_uniform(actor, world):
    """Deep saturated red pizza-delivery apron + cap with white PIZZA text for Shot 15."""
    x, y, z = actor.location
    # Marcus faces -Y at spawn (facing_deg=180), so front is y - offset
    apron_red = world.material("Pizza Apron Red", (0.75, 0.04, 0.04), roughness=0.52)
    apron_white = world.material("Pizza Text White", (0.98, 0.98, 0.98), roughness=0.45, emission=0.15)
    cap_red = world.material("Pizza Cap Red", (0.75, 0.04, 0.04), roughness=0.48)

    items = [
        ("Pizza_Apron_Bib", (1.44, 0.08, 1.76), (x, y - 0.56, z + 3.00), apron_red, "Uppertorso"),
        ("Pizza_Apron_Pocket", (0.94, 0.05, 0.44), (x, y - 0.61, z + 2.50), apron_white, "Uppertorso"),
        ("Pizza_Cap_Crown", (1.28, 1.28, 0.42), (x, y, z + 5.02), cap_red, "Head"),
        ("Pizza_Cap_Brim", (1.18, 0.58, 0.10), (x, y - 0.74, z + 4.86), apron_white, "Head"),
    ]
    obs = [attach(world.mesh(name, size, loc, mat, bevel=0.02), actor, bone)
           for name, size, loc, mat, bone in items]

    # Crisp white "PIZZA" text on apron & cap
    apron_txt = world.text("Pizza_Apron_Text", "PIZZA", 0.26, (x, y - 0.62, z + 3.40), apron_white, rot_z_deg=0.0)
    cap_txt = world.text("Pizza_Cap_Text", "PIZZA", 0.20, (x, y - 0.67, z + 5.04), apron_white, rot_z_deg=0.0)
    obs.append(attach(apron_txt, actor, "Uppertorso"))
    obs.append(attach(cap_txt, actor, "Head"))
    return obs


def build(asset_dir, world):
    # Seated positions around the conference table (table Y in [-1.6, 1.6], top Z = 2.45)
    applicant = rig.spawn_rig("Applicant", location=(0.0, -2.75, 0.0), facing_deg=0)
    interviewer1 = rig.spawn_rig("Interviewer1", location=(-4.6, 2.75, 0.0), facing_deg=180)
    interviewer2 = rig.spawn_rig("Interviewer2", location=(0.0, 2.75, 0.0), facing_deg=180)
    marcus = rig.spawn_rig("Marcus", location=(4.6, 2.75, 0.0), facing_deg=180)

    bpy.context.view_layer.update()
    for actor in (applicant, interviewer1, interviewer2, marcus):
        rig.plant_on_ground(actor)

    cast_specs = [
        # (actor, suit_col, lapel_col, inner_shirt_col, tie_col, pants_col, hair)
        (applicant,    (0.46, 0.30, 0.18), (0.34, 0.21, 0.12), (0.96, 0.96, 0.97), (0.12, 0.14, 0.18), (0.22, 0.16, 0.11), "charmer_brown"),
        (interviewer1, (0.10, 0.11, 0.14), (0.18, 0.20, 0.24), (0.97, 0.97, 0.98), None,               (0.09, 0.10, 0.13), "girl_long"),
        (interviewer2, (0.56, 0.14, 0.18), (0.42, 0.09, 0.12), (0.97, 0.94, 0.90), None,               (0.16, 0.16, 0.20), "pigtails_black"),
        (marcus,       (0.11, 0.15, 0.25), (0.07, 0.10, 0.18), (0.96, 0.96, 0.98), (0.72, 0.10, 0.10), (0.10, 0.12, 0.17), "side_part_black"),
    ]

    for actor, suit_col, lapel_col, inner_col, tie_col, pants_col, hair in cast_specs:
        shirt, pants = rig.make_outfit_textures(
            "work_shirt", str(asset_dir / actor.name),
            primary=suit_col, accent=inner_col, pants_color=pants_col
        )
        paint_tailored_suit(shirt, suit_col, lapel_col, inner_col, tie_rgb=tie_col)
        rig.apply_outfit_template(actor, shirt, pants)
        hair_ob = rig.attach_hair(actor, hair, inner_fill=True)
        if actor is interviewer2 and hair_ob is not None:
            # Lift bangs slightly so angry/wide eyes & eyebrows are 100% clear
            bpy.context.view_layer.update()
            mw = hair_ob.matrix_world.copy()
            mw.translation.z += 0.24
            hair_ob.matrix_world = mw
        rig.layered_face(actor, "neutral")
        # Balanced contrast fill & crisp rim light behind characters (use_shadow = False)
        light.attach_character_fill_light(actor, energy=14)
        light.attach_rim_light(actor, energy=28)

    shades = build_sunglasses(applicant, world)
    pizza_uniform = build_pizza_uniform(marcus, world)

    # Pizza-shirt shader toggle on Marcus (switches from navy suit to deep red pizza shirt in Shot 15)
    pizza_shirt, _ = rig.make_outfit_textures(
        "graphic_tee", str(asset_dir / "Marcus_pizza"),
        primary=(0.75, 0.04, 0.04), accent=(0.98, 0.98, 0.98), pants_color=(0.10, 0.12, 0.17)
    )
    pizza_img = bpy.data.images.load(pizza_shirt, check_existing=True)
    marcus_switches = []
    for part in ("Torso", "Right Arm", "Left Arm"):
        nodes = rig.part(marcus, part).data.materials[0].node_tree
        base_tex = next(n for n in nodes.nodes if n.type == "TEX_IMAGE")
        uv = base_tex.inputs[0].links[0].from_socket
        alt_tex = nodes.nodes.new("ShaderNodeTexImage")
        alt_tex.image = pizza_img
        alt_tex.interpolation = "Closest"
        nodes.links.new(uv, alt_tex.inputs[0])
        mat_mix = next(n for n in nodes.nodes if n.type == "MIX")
        for dest, chan in ((0, "Alpha"), (7, "Color")):
            tog = nodes.nodes.new("ShaderNodeMixRGB")
            nodes.links.new(base_tex.outputs[chan], tog.inputs[1])
            nodes.links.new(alt_tex.outputs[chan], tog.inputs[2])
            nodes.links.new(tog.outputs[0], mat_mix.inputs[dest])
            marcus_switches.append(tog.inputs[0])

    return applicant, interviewer1, interviewer2, marcus, shades, pizza_uniform, marcus_switches
