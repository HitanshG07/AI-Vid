"""Stage 4: Cast, distinct Maya female outfit, Boy's red-flash hair, Maya's dual-layer red/blonde wig, 2 townsfolk."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from mathutils import Matrix  # noqa: E402
from _common import EP, open_scene, save_scene  # noqa: E402
from engine import lighting_helpers as lit, rig_helpers as rig  # noqa: E402


def _make_maya_female_outfit(out_dir):
    """Draw a distinct 585x559 female daytime outfit for Maya:
    coral-rose collared cardigan over cream blouse + gold belt + pleated navy skirt & coral-trimmed shoes.
    (Zero drawstring hoodie stripes!)"""
    os.makedirs(out_dir, exist_ok=True)
    TW, TH = rig.TW, rig.TH
    T = rig.TEMPLATE

    def _fill(buf, x0, y0, w, h, col):
        r0, r1 = max(0, TH - (y0 + h)), min(TH, TH - y0)
        c0, c1 = max(0, x0), min(TW, x0 + w)
        if r1 > r0 and c1 > c0:
            buf[r0:r1, c0:c1] = col

    def _save(buf, fname):
        p = os.path.abspath(os.path.join(out_dir, fname))
        im = bpy.data.images.new("_tmp_maya_outfit", width=TW, height=TH, alpha=True)
        im.pixels.foreach_set(buf.ravel())
        im.filepath_raw = p
        im.file_format = "PNG"
        im.save()
        bpy.data.images.remove(im)
        return p

    coral = (0.90, 0.30, 0.42, 1.0)
    coral_dark = (0.70, 0.18, 0.30, 1.0)
    cream = (0.98, 0.95, 0.88, 1.0)
    gold = (0.95, 0.78, 0.24, 1.0)
    navy = (0.14, 0.20, 0.38, 1.0)
    navy_pleat = (0.09, 0.13, 0.28, 1.0)

    # --- Shirt PNG: Coral cardigan + cream blouse V-placket + gold belt & buttons ---
    sh = np.zeros((TH, TW, 4), dtype=np.float32)
    for rect in T["torso"].values():
        _fill(sh, *rect, coral)
    fx, fy, fw, fh = T["torso"]["F"]
    # Cream inner blouse V-front
    _fill(sh, fx + 44, fy, 40, 26, cream)
    _fill(sh, fx + 50, fy + 26, 28, 28, cream)
    _fill(sh, fx + 56, fy + 54, 16, 44, cream)
    # Scalloped cream collar flaps
    _fill(sh, fx + 28, fy, 18, 18, cream)
    _fill(sh, fx + 82, fy, 18, 18, cream)
    # Gold cardigan buttons & waist belt
    for by in (fy + 34, fy + 56, fy + 78):
        _fill(sh, fx + 61, by, 6, 6, gold)
    _fill(sh, fx, fy + fh - 16, fw, 12, coral_dark)
    _fill(sh, fx + 52, fy + fh - 18, 24, 16, gold)
    # 3/4 sleeves (arms show skin at lower forearm + cream cuff trim!)
    for arm_key in ("right", "left"):
        for x, y, w, h in T[arm_key].values():
            _fill(sh, x, y, w, int(h * 0.64), coral)
            _fill(sh, x, y + int(h * 0.56), w, int(h * 0.08), cream)
    shirt_p = _save(sh, "shirt_maya_cardigan.png")

    # --- Pants/Skirt PNG: Navy pleated skirt top half + skin knees + cream socks & coral sneakers ---
    pa = np.zeros((TH, TW, 4), dtype=np.float32)
    for x, y, w, h in T["torso"].values():
        _fill(pa, x, y + int(h * 0.80), w, int(h * 0.20), navy)
    for arm_key in ("right", "left"):
        for x, y, w, h in T[arm_key].values():
            # Upper skirt section (45% of leg)
            _fill(pa, x, y, w, int(h * 0.46), navy)
            for px in range(x + 6, x + w - 4, 14):
                _fill(pa, px, y + 6, 4, int(h * 0.38), navy_pleat)
            _fill(pa, x, y + int(h * 0.42), w, 5, cream)
            # Lower cream socks + coral/white sneakers (skin shows cleanly on knees!)
            _fill(pa, x, y + int(h * 0.72), w, int(h * 0.14), cream)
            _fill(pa, x, y + int(h * 0.86), w, int(h * 0.10), coral)
            _fill(pa, x, y + h - 6, w, 6, cream)
    pants_p = _save(pa, "pants_maya_skirt.png")
    return shirt_p, pants_p


def _make_casual_jacket_outfit(out_dir, tag, primary, accent, pants_color, sweater_mode=False):
    """Draw clean everyday casual jacket / knit sweater PNGs (zero '+' medical cross icons)."""
    os.makedirs(out_dir, exist_ok=True)
    TW, TH = rig.TW, rig.TH
    T = rig.TEMPLATE
    p_col = (*primary[:3], 1.0)
    a_col = (*accent[:3], 1.0)
    dark_p = (*(max(0.0, v * 0.65) for v in primary[:3]), 1.0)
    leg_col = (*pants_color[:3], 1.0)
    dark_leg = (*(max(0.0, v * 0.62) for v in pants_color[:3]), 1.0)

    def _fill(buf, x0, y0, w, h, col):
        r0, r1 = max(0, TH - (y0 + h)), min(TH, TH - y0)
        c0, c1 = max(0, x0), min(TW, x0 + w)
        if r1 > r0 and c1 > c0:
            buf[r0:r1, c0:c1] = col

    def _save(buf, fname):
        p = os.path.abspath(os.path.join(out_dir, fname))
        im = bpy.data.images.new(f"_tmp_{tag}", width=TW, height=TH, alpha=True)
        im.pixels.foreach_set(buf.ravel())
        im.filepath_raw = p
        im.file_format = "PNG"
        im.save()
        bpy.data.images.remove(im)
        return p

    sh = np.zeros((TH, TW, 4), dtype=np.float32)
    for rect in T["torso"].values():
        _fill(sh, *rect, p_col)
    fx, fy, fw, fh = T["torso"]["F"]
    if sweater_mode:
        # Cozy colorblock knit sweater with cream collar & chest stripe
        _fill(sh, fx + 40, fy, 48, 12, a_col)
        _fill(sh, fx, fy + 44, fw, 22, a_col)
        _fill(sh, fx, fy + fh - 12, fw, 12, dark_p)
    else:
        # Open casual zip jacket over cream inner tee + clean hem & pockets
        _fill(sh, fx + 46, fy, 36, fh - 14, a_col)
        _fill(sh, fx + 62, fy + 6, 4, fh - 22, dark_p)
        _fill(sh, fx, fy + fh - 12, fw, 12, dark_p)
    for arm_key in ("right", "left"):
        for x, y, w, h in T[arm_key].values():
            _fill(sh, x, y, w, int(h * 0.84), p_col)
            _fill(sh, x, y + int(h * 0.72), w, int(h * 0.12), dark_p)
            if not sweater_mode:
                _fill(sh, x, y + int(h * 0.64), w, int(h * 0.06), a_col)
    shirt_p = _save(sh, f"shirt_{tag}.png")

    pa = np.zeros((TH, TW, 4), dtype=np.float32)
    for x, y, w, h in T["torso"].values():
        _fill(pa, x, y + int(h * 0.85), w, int(h * 0.15), dark_leg)
    for arm_key in ("right", "left"):
        for x, y, w, h in T[arm_key].values():
            _fill(pa, x, y, w, int(h * 0.86), leg_col)
            _fill(pa, x + w // 2 - 1, y + 6, 2, int(h * 0.78), dark_leg)
            _fill(pa, x, y + int(h * 0.86), w, int(h * 0.14), (0.14, 0.14, 0.16, 1.0))
            _fill(pa, x, y + h - 6, w, 6, (0.90, 0.90, 0.92, 1.0))
    pants_p = _save(pa, f"pants_{tag}.png")
    return shirt_p, pants_p


def _setup_boy_lie_hair(boy):
    """Wire Boy's charmer_brown hair so 'BoyLieRed' progressively lights ONLY distinct red streaks:
      - 0.00 -> 100% natural brown (zero red)
      - 0.35 -> 1 small bright red front-bang streak (~15%) while rest stays brown
      - 1.00 -> 2 larger bright red streaks (~35% front/side) while back/rest stays brown
    Inner _Fill cap stays dark brown so brown regions never glow red underneath."""
    hair = next(c for c in boy.children if c.name.endswith("_Hair") and c.type == "MESH")

    def _band(nt, src_sock, lo, hi):
        """Sharp band-pass mask: 1.0 inside [lo..hi], 0.0 outside."""
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.interpolation = "LINEAR"
        e0 = ramp.color_ramp.elements[0]
        e1 = ramp.color_ramp.elements[1]
        e0.position, e0.color = max(0.0, lo - 0.015), (0.0, 0.0, 0.0, 1.0)
        e1.position, e1.color = lo, (1.0, 1.0, 1.0, 1.0)
        e2 = ramp.color_ramp.elements.new(hi)
        e2.color = (1.0, 1.0, 1.0, 1.0)
        e3 = ramp.color_ramp.elements.new(min(1.0, hi + 0.015))
        e3.color = (0.0, 0.0, 0.0, 1.0)
        nt.links.new(src_sock, ramp.inputs["Fac"])
        return ramp.outputs["Color"]

    def _math(nt, op, a, b=None, clamp=False):
        n = nt.nodes.new("ShaderNodeMath")
        n.operation = op
        n.use_clamp = clamp
        if isinstance(a, (int, float)):
            n.inputs[0].default_value = float(a)
        else:
            nt.links.new(a, n.inputs[0])
        if b is not None:
            if isinstance(b, (int, float)):
                n.inputs[1].default_value = float(b)
            else:
                nt.links.new(b, n.inputs[1])
        return n.outputs["Value"]

    for i, slot in enumerate(hair.material_slots):
        slot.link = "OBJECT"
        m = (slot.material or hair.data.materials[i]).copy()
        m.name = f"{boy.name}_HairMat"
        slot.material = m
        nt = m.node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        base_in = bsdf.inputs["Base Color"]
        orig_sock = base_in.links[0].from_socket if base_in.is_linked else None

        val = nt.nodes.new("ShaderNodeValue")
        val.name = "BoyLieRed"
        val.outputs[0].default_value = 0.0

        tc = nt.nodes.new("ShaderNodeTexCoord")
        sep = nt.nodes.new("ShaderNodeSeparateXYZ")
        nt.links.new(tc.outputs["Generated"], sep.inputs["Vector"])

        # Front/bangs bias (Gen.Y toward +Y face front) and wider front+side bias
        y_front = nt.nodes.new("ShaderNodeValToRGB")
        y_front.color_ramp.elements[0].position, y_front.color_ramp.elements[0].color = 0.36, (0, 0, 0, 1)
        y_front.color_ramp.elements[1].position, y_front.color_ramp.elements[1].color = 0.56, (1, 1, 1, 1)
        nt.links.new(sep.outputs["Y"], y_front.inputs["Fac"])

        y_side = nt.nodes.new("ShaderNodeValToRGB")
        y_side.color_ramp.elements[0].position, y_side.color_ramp.elements[0].color = 0.20, (0, 0, 0, 1)
        y_side.color_ramp.elements[1].position, y_side.color_ramp.elements[1].color = 0.44, (1, 1, 1, 1)
        nt.links.new(sep.outputs["Y"], y_side.inputs["Fac"])

        # Slanted streak coordinates across bangs/sides
        u1 = _math(nt, "ADD", _math(nt, "MULTIPLY", sep.outputs["X"], 0.82),
                   _math(nt, "MULTIPLY", sep.outputs["Z"], 0.22), clamp=True)
        u2 = _math(nt, "SUBTRACT", _math(nt, "MULTIPLY", sep.outputs["X"], 0.90),
                   _math(nt, "MULTIPLY", sep.outputs["Z"], 0.16), clamp=True)

        # Streak 1 (~15% front bang streak), active from BoyLieRed >= 0.25
        s1_raw = _math(nt, "MULTIPLY", _band(nt, u1, 0.44, 0.57), y_front.outputs["Color"], clamp=True)
        g1 = _math(nt, "MULTIPLY", val.outputs[0], 4.0, clamp=True)
        s1 = _math(nt, "MULTIPLY", s1_raw, g1, clamp=True)

        # Streak 2 (~20% larger side/front streak), active only when BoyLieRed > 0.50 (S02-S04)
        s2_raw = _math(nt, "MULTIPLY", _band(nt, u2, 0.56, 0.75), y_side.outputs["Color"], clamp=True)
        g2 = _math(nt, "MULTIPLY", _math(nt, "SUBTRACT", val.outputs[0], 0.50, clamp=True), 4.0, clamp=True)
        s2 = _math(nt, "MULTIPLY", s2_raw, g2, clamp=True)

        streak_fac = _math(nt, "ADD", s1, s2, clamp=True)

        bw = nt.nodes.new("ShaderNodeRGBToBW")
        if orig_sock:
            nt.links.new(orig_sock, bw.inputs["Color"])
        else:
            bw.inputs["Color"].default_value = (0.35, 0.2, 0.12, 1.0)
        ramp = nt.nodes.new("ShaderNodeValToRGB")
        ramp.color_ramp.elements[0].position = 0.02
        ramp.color_ramp.elements[0].color = (0.42, 0.006, 0.006, 1.0)
        ramp.color_ramp.elements[1].position = 0.35
        ramp.color_ramp.elements[1].color = (0.90, 0.015, 0.015, 1.0)
        nt.links.new(bw.outputs["Val"], ramp.inputs["Fac"])

        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        nt.links.new(streak_fac, mix.inputs[0])
        if orig_sock:
            nt.links.new(orig_sock, mix.inputs[6])
        else:
            mix.inputs[6].default_value = (0.28, 0.16, 0.09, 1.0)
        nt.links.new(ramp.outputs["Color"], mix.inputs[7])
        nt.links.new(mix.outputs[2], base_in)

        em_mul = nt.nodes.new("ShaderNodeMath")
        em_mul.operation = "MULTIPLY"
        nt.links.new(streak_fac, em_mul.inputs[0])
        em_mul.inputs[1].default_value = 0.16
        bsdf.inputs["Emission Color"].default_value = (0.88, 0.01, 0.01, 1.0)
        nt.links.new(em_mul.outputs[0], bsdf.inputs["Emission Strength"])


def _scale_about_head(ob, arm, scale_factor):
    """Uniformly scale a Head-parented hair mesh around the rig's head centre without shifting Z."""
    hlo, hhi = rig._head_bounds(arm)
    hc_world = arm.matrix_world @ ((hlo + hhi) / 2)
    mw = ob.matrix_world.copy()
    scale_m = Matrix.Translation(hc_world) @ Matrix.Diagonal((scale_factor, scale_factor, scale_factor, 1.0)) @ Matrix.Translation(-hc_world)
    ob.matrix_world = scale_m @ mw


def _make_red_hair_mat(mat, name):
    """Turn girl_long's blonde texture into rich saturated crimson red."""
    m = mat.copy()
    m.name = name
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    base_in = bsdf.inputs["Base Color"]
    orig_sock = base_in.links[0].from_socket if base_in.is_linked else None
    bw = nt.nodes.new("ShaderNodeRGBToBW")
    if orig_sock:
        nt.links.new(orig_sock, bw.inputs["Color"])
    ramp = nt.nodes.new("ShaderNodeValToRGB")
    ramp.color_ramp.elements[0].position = 0.15
    ramp.color_ramp.elements[0].color = (0.40, 0.005, 0.008, 1.0)
    ramp.color_ramp.elements[1].position = 0.85
    ramp.color_ramp.elements[1].color = (0.88, 0.015, 0.015, 1.0)
    nt.links.new(bw.outputs["Val"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], base_in)
    bsdf.inputs["Roughness"].default_value = 0.55
    bsdf.inputs["Emission Color"].default_value = (0.85, 0.01, 0.01, 1.0)
    bsdf.inputs["Emission Strength"].default_value = 0.10
    return m


def _make_blonde_wig_mat(mat, name):
    """Rich gleaming golden blonde wig material."""
    m = mat.copy()
    m.name = name
    nt = m.node_tree
    bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
    base_in = bsdf.inputs["Base Color"]
    orig_sock = base_in.links[0].from_socket if base_in.is_linked else None
    if orig_sock:
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type, mix.blend_type = "RGBA", "MULTIPLY"
        mix.inputs[0].default_value = 0.72
        nt.links.new(orig_sock, mix.inputs[6])
        mix.inputs[7].default_value = (1.0, 0.82, 0.24, 1.0)
        nt.links.new(mix.outputs[2], base_in)
    bsdf.inputs["Roughness"].default_value = 0.42
    bsdf.inputs["Emission Color"].default_value = (1.0, 0.82, 0.24, 1.0)
    bsdf.inputs["Emission Strength"].default_value = 0.04
    return m


def _setup_maya_dual_hair(maya):
    """Two layered girl_long meshes parented to Maya's Head bone."""
    inner = rig.attach_hair(maya, "girl_long", inner_fill=True)
    inner.name = "Maya_InnerRedHair"
    for i, slot in enumerate(inner.material_slots):
        slot.link = "OBJECT"
        slot.material = _make_red_hair_mat(inner.data.materials[i], f"{maya.name}_RedHairMat")
    inner_fill = next(c for c in inner.children if c.name.endswith("_Fill"))
    inner_fill.name = "Maya_InnerRedHair_Fill"
    f_bsdf = next(n for n in inner_fill.material_slots[0].material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    f_bsdf.inputs["Base Color"].default_value = (0.72, 0.01, 0.01, 1.0)
    f_bsdf.inputs["Emission Color"].default_value = (0.80, 0.01, 0.01, 1.0)
    f_bsdf.inputs["Emission Strength"].default_value = 0.08
    _scale_about_head(inner, maya, 0.90)

    outer = rig.attach_hair(maya, "girl_long", inner_fill=True)
    outer.name = "Maya_BlondeWig"
    for i, slot in enumerate(outer.material_slots):
        slot.link = "OBJECT"
        slot.material = _make_blonde_wig_mat(outer.data.materials[i], f"{maya.name}_BlondeWigMat")
    outer_fill = next(c for c in outer.children if c.name.endswith("_Fill"))
    outer_fill.name = "Maya_BlondeWig_Fill"
    of_bsdf = next(n for n in outer_fill.material_slots[0].material.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    of_bsdf.inputs["Base Color"].default_value = (0.85, 0.65, 0.16, 1.0)
    _scale_about_head(outer, maya, 1.04)
    bpy.context.view_layer.update()


def main():
    open_scene()
    outfit_dir = os.path.join(EP, "outfit")

    # 1. Boy (Narrator): Screen LEFT (+X), pastel sky-blue striped hoodie + dark jeans
    boy = rig.spawn_rig("Boy", "Blocky", location=(2.45, -2.2, 0), facing_deg=0)
    sh_b, pa_b = rig.make_outfit_textures(
        "striped_hoodie", os.path.join(outfit_dir, "boy"),
        primary=(0.30, 0.60, 0.90), accent=(0.97, 0.97, 0.99), pants_color=(0.14, 0.20, 0.36),
    )
    rig.apply_outfit_template(boy, sh_b, pa_b)
    rig.attach_hair(boy, "charmer_brown", inner_fill=True)
    _setup_boy_lie_hair(boy)
    rig.layered_face(boy, "neutral")
    lit.attach_character_fill_light(boy, energy=16.0)

    # 2. Maya (Girlfriend): Screen RIGHT (-X), distinct female coral cardigan + cream blouse + pleated skirt
    maya = rig.spawn_rig("Maya", "Blocky", location=(-2.45, -2.2, 0), facing_deg=0)
    sh_m, pa_m = _make_maya_female_outfit(os.path.join(outfit_dir, "maya"))
    rig.apply_outfit_template(maya, sh_m, pa_m)
    _setup_maya_dual_hair(maya)
    rig.layered_face(maya, "happy")
    lit.attach_character_fill_light(maya, energy=16.0)

    # 3. Background Townsfolk (2 R6 rigs admiring Maya in Shot 04 — clean casual jacket & sweater, zero '+' crosses)
    tA = rig.spawn_rig("TownsfolkA", "Blocky", location=(50.0, 50.0, 0), facing_deg=0)
    sh_a, pa_a = _make_casual_jacket_outfit(
        os.path.join(outfit_dir, "townA"), "townA",
        primary=(0.18, 0.56, 0.36), accent=(0.96, 0.94, 0.88), pants_color=(0.18, 0.20, 0.26), sweater_mode=False,
    )
    rig.apply_outfit_template(tA, sh_a, pa_a)
    rig.attach_hair(tA, "short_wavy_brown", inner_fill=True)
    rig.layered_face(tA, "happy")
    lit.attach_character_fill_light(tA, energy=14.0)

    tB = rig.spawn_rig("TownsfolkB", "Blocky", location=(-50.0, 50.0, 0), facing_deg=0)
    sh_b2, pa_b2 = _make_casual_jacket_outfit(
        os.path.join(outfit_dir, "townB"), "townB",
        primary=(0.56, 0.36, 0.78), accent=(0.98, 0.94, 0.86), pants_color=(0.16, 0.20, 0.30), sweater_mode=True,
    )
    rig.apply_outfit_template(tB, sh_b2, pa_b2)
    rig.attach_hair(tB, "brown_bun", inner_fill=True)
    rig.layered_face(tB, "happy")
    lit.attach_character_fill_light(tB, energy=14.0)

    save_scene()
    print("CAST_OK:", [o.name for o in bpy.data.objects if o.type == "ARMATURE"])


if __name__ == "__main__":
    main()
