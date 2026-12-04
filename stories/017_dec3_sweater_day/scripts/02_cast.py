"""Ep 017 cast: Maya, Leo, Chloe (Blocky Starter Rigs; girls are skirt/hair-coded, the rig has no female body) + 6 crowd.

Variant shirts: each lead keeps a second shirt PNG in wardrobe/. Variant materials are built here, left unassigned
(fake user) so 03_animate swaps slot materials on cut frames. Sweater materials expose a "SweaterDesat" HueSat node
(Saturation 1 -> 0 for the grey state) and Principled Emission Strength (0 = off) for the gold trim glow.
"""

import math
import sys
from pathlib import Path

import bpy
import numpy as np

EP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EP.parents[1] / "blender_v7"))
from engine import lighting_helpers as lighting, rig_helpers as rig
from engine import world_helpers as world

bpy.ops.wm.open_mainfile(filepath=str(EP / "world.blend"))
W, H = rig.TW, rig.TH
YY, XX = np.indices((H, W))
WEAVE = 1 + 0.03 * np.sin(XX * 2.3) + 0.025 * np.sin(YY * 2.6)
FOLDER = EP / "wardrobe"
FOLDER.mkdir(exist_ok=True)
GOLD = (1.0, 0.72, 0.15)


def hexc(h):
    return tuple(int(h.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))


class Sheet:
    """One 585x559 Roblox template bitmap with simple painting helpers."""

    def __init__(self):
        self.img = np.zeros((H, W, 4), dtype=np.float32)

    def rect(self, x, y, w, h, rgb, weave=True):
        rows, cols = slice(y, y + h), slice(x, x + w)
        tex = WEAVE[rows, cols, None] if weave else 1
        self.img[rows, cols, :3] = np.clip(tex * np.array(rgb), 0, 1)
        self.img[rows, cols, 3] = 1

    def faces(self, group, fn):
        for face, (x, y, w, h) in rig.TEMPLATE[group].items():
            fn(face, x, y, w, h)

    def save(self, path):
        image = bpy.data.images.new(path.stem, width=W, height=H, alpha=True)
        image.pixels.foreach_set(self.img[::-1].ravel())
        image.filepath_raw, image.file_format = str(path), "PNG"
        image.save()
        bpy.data.images.remove(image)
        return str(path)


def knit_burgundy():
    """Oversized burgundy knit with gold trim at collar, cuffs and hem (the trim is what glows)."""
    s, wine, wine_d, gold = Sheet(), hexc("#7A1E34"), hexc("#5A1426"), hexc("#E6B347")
    for g in ("torso", "left", "right"):
        s.faces(g, lambda f, x, y, w, h: (s.rect(x, y, w, h, wine), s.rect(x, y + h - 14, w, 5, gold),
                                          s.rect(x, y + h - 9, w, 9, wine_d)))
    x, y, w, h = rig.TEMPLATE["torso"]["F"]
    for cx in range(16, w - 10, 20):                       # cable-knit ribs
        s.rect(x + cx, y + 14, 4, h - 34, wine_d)
    s.rect(x + 36, y, 56, 8, gold)                          # collar trim
    s.rect(x + 36, y + 8, 56, 6, wine_d)
    return s


def cardigan_blue():
    s, blue, blue_d, tee, btn = Sheet(), hexc("#A9C8EE"), hexc("#86AAD6"), hexc("#F6F6F6"), hexc("#F3E9D2")
    for g in ("left", "right"):
        s.faces(g, lambda f, x, y, w, h: (s.rect(x, y, w, h, blue), s.rect(x, y + h - 10, w, 10, blue_d)))
    s.faces("torso", lambda f, x, y, w, h: (s.rect(x, y, w, h, blue), s.rect(x, y + h - 10, w, 10, blue_d)))
    x, y, w, h = rig.TEMPLATE["torso"]["F"]
    s.rect(x + 36, y, 56, h - 10, tee)                      # white tee showing
    s.rect(x + 32, y, 4, h - 10, blue_d)
    s.rect(x + 92, y, 4, h - 10, blue_d)
    for dy in (24, 52, 80):
        s.rect(x + 28, y + dy, 5, 5, btn)
    return s


def pants_jeans_dark():
    s, denim, seam, shoe = Sheet(), hexc("#1F2D45"), hexc("#B78A4E"), hexc("#E8E8E8")
    for g in ("torso", "left", "right"):
        def paint(f, x, y, w, h, g=g):
            s.rect(x, y, w, h, denim)
            if g != "torso":
                s.rect(x + 4, y + 8, 1, h - 26, seam)
                s.rect(x, y + h - 14, w, 14, shoe)
        s.faces(g, paint)
    return s


def pants_charcoal():
    s, ch, dark, shoe = Sheet(), hexc("#3A3D44"), hexc("#26282E"), hexc("#5A3A22")
    for g in ("torso", "left", "right"):
        def paint(f, x, y, w, h, g=g):
            s.rect(x, y, w, h, ch)
            if g == "torso":
                s.rect(x, y + h - 10, w, 10, dark)
            else:
                s.rect(x + w // 2, y + 10, 1, h - 30, dark)
                s.rect(x, y + h - 14, w, 14, shoe)
        s.faces(g, paint)
    return s


def tee_white_long():
    s, white, grey = Sheet(), hexc("#F4F4F4"), hexc("#D5D9DE")
    for g in ("torso", "left", "right"):
        s.faces(g, lambda f, x, y, w, h: (s.rect(x, y, w, h, white), s.rect(x, y + h - 8, w, 8, grey)))
    x, y, w, h = rig.TEMPLATE["torso"]["F"]
    s.rect(x + 46, y, 36, 8, grey)                          # crew neck
    return s


def puffer_cream():
    s, cream, seam, zip_ = Sheet(), hexc("#F3E6CC"), hexc("#D8C7A4"), hexc("#B8B8B8")
    for g in ("torso", "left", "right"):
        def quilt(f, x, y, w, h):
            s.rect(x, y, w, h, cream)
            for dy in range(14, h, 18):
                s.rect(x, y + dy, w, 3, seam)
        s.faces(g, quilt)
    x, y, w, h = rig.TEMPLATE["torso"]["F"]
    s.rect(x + 62, y, 4, h, zip_)
    s.rect(x + 44, y, 40, 8, hexc("#FFF8EA"))               # collar
    return s


def skirt_plaid(c1="#9B2335", c2="#3B1020", c3="#E8D9B0", leg=(0.98, 0.86, 0.78)):
    s, red, dark, line, skin, boot = Sheet(), hexc(c1), hexc(c2), hexc(c3), leg, hexc("#3A2A22")
    for g in ("torso", "left", "right"):
        def paint(f, x, y, w, h, g=g):
            if g == "torso":
                s.rect(x, y, w, h, red)
                return
            s.rect(x, y, w, 52, red)
            for px in range(0, w, 14):
                s.rect(x + px, y, 3, 52, dark)
            for py in range(0, 52, 14):
                s.rect(x, y + py, w, 2, line)
            s.rect(x, y + 52, w, h - 52, skin, weave=False)
            s.rect(x, y + h - 22, w, 10, hexc("#F2F2F2"))   # tights/socks
            s.rect(x, y + h - 12, w, 12, boot)
        s.faces(g, paint)
    return s


def variant_materials(arm, png, prefix, skin):
    """Torso/arm materials for an alternate shirt, unassigned, with desaturation + emission hooks."""
    out = {}
    for key, tag in (("Torso", "Torso"), ("Right Arm", "RArm"), ("Left Arm", "LArm")):
        region = {"Torso": "torso", "Right Arm": "right", "Left Arm": "left"}[key]
        ob = rig.part(arm, key)
        if not ob.data.uv_layers.get("RobloxTemplate"):
            rig._template_uv(ob, region)
        m = rig._outfit_material(f"{prefix}_{tag}", png, skin)
        nt = m.node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        mix = bsdf.inputs["Base Color"].links[0].from_node
        hs = nt.nodes.new("ShaderNodeHueSaturation")
        hs.name = hs.label = "SweaterDesat"
        nt.links.new(mix.outputs[2], hs.inputs["Color"])
        nt.links.new(hs.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(mix.outputs[2], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 0.0
        m.use_fake_user = True
        out[tag] = m
    return out


def desat_hook(arm, prefix_only=None):
    """Same SweaterDesat + emission hooks on the shirt that is already applied (variant 1 knit)."""
    for key, tag in (("Torso", "Torso"), ("Right Arm", "RArm"), ("Left Arm", "LArm")):
        m = rig.part(arm, key).material_slots[0].material
        nt = m.node_tree
        bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
        mix = bsdf.inputs["Base Color"].links[0].from_node
        hs = nt.nodes.new("ShaderNodeHueSaturation")
        hs.name = hs.label = "SweaterDesat"
        nt.links.new(mix.outputs[2], hs.inputs["Color"])
        nt.links.new(hs.outputs["Color"], bsdf.inputs["Base Color"])
        nt.links.new(mix.outputs[2], bsdf.inputs["Emission Color"])
        bsdf.inputs["Emission Strength"].default_value = 0.0
        m.name = f"Sweater_burgundy_Leo_{tag}"


def character(name, hair, tint, skin, shirt, pants, shirt2, loc, face, long_hair=False, flat_hair=None):
    arm = rig.spawn_rig(name, location=loc, facing_deg=face)
    rig.apply_outfit_template(arm, shirt.save(FOLDER / f"{name}_shirt.png"), pants.save(FOLDER / f"{name}_pants.png"), skin=skin)
    p2 = shirt2.save(FOLDER / f"{name}_shirt_v2.png")
    hair_ob = rig.attach_hair(arm, hair, color_tint=tint, inner_fill=True)
    if long_hair:
        print(f"{name}: hair_chest_clear push", rig.hair_chest_clear(arm, hair_ob, max_push=0.12))
    if flat_hair:       # one uniform hair colour on every material slot (keeps the alpha cut-outs, drops the strand colours)
        for ob in (hair_ob, *hair_ob.children):
            for slot in ob.material_slots:
                if not slot.material:
                    continue
                m = slot.material.copy()
                slot.link, slot.material = "OBJECT", m
                bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
                for l in list(bsdf.inputs["Base Color"].links):
                    m.node_tree.links.remove(l)
                bsdf.inputs["Base Color"].default_value = (*flat_hair, 1)
        if hair == "girl_long":       # snug rounded shell over the bald back of the skull (zero gap, nothing protruding)
            import mathutils
            lo, hi = rig._head_bounds(arm)
            bpy.ops.mesh.primitive_cube_add(size=1)
            shell = bpy.context.object
            shell.name = f"{name}_HairShell"
            dims = ((hi.x - lo.x) * 1.05, (hi.y - lo.y) * 0.55 + 0.03, (hi.z - lo.z) * 1.04)
            ctr = ((hi.x + lo.x) / 2, lo.y + dims[1] / 2 - 0.03, (hi.z + lo.z) / 2 + 0.01)
            shell.matrix_world = arm.matrix_world @ mathutils.Matrix.Translation(ctr) @ mathutils.Matrix.Diagonal((*dims, 1.0))
            bv = shell.modifiers.new("Round", "BEVEL")
            bv.width, bv.segments = 0.22, 3
            sm = bpy.data.materials.new(f"{name}_HairShell")
            sm.use_nodes = True
            nb = next(n for n in sm.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
            nb.inputs["Base Color"].default_value = (*flat_hair, 1)
            nb.inputs["Roughness"].default_value = 0.6
            shell.data.materials.append(sm)
            bpy.context.view_layer.update()
            mw = shell.matrix_world.copy()
            shell.parent, shell.parent_type, shell.parent_bone = arm, "BONE", "Head"
            bpy.context.view_layer.update()
            shell.matrix_world = mw
    blocked = rig.hair_blocks_face(arm, hair_ob)
    if blocked:
        raise SystemExit(f"{name}: {hair} blocks the face ({blocked} verts)")
    rig.layered_face(arm)
    fill = lighting.attach_character_fill_light(arm, energy=36, size=2.8)
    fill.data.use_shadow = False
    rim = lighting.attach_rim_light(arm, energy=55, color=(1.0, 0.6, 0.3), size=2.2)
    rim.data.use_shadow = False
    return arm, p2


SK_MAYA, SK_LEO, SK_CHLOE = (0.85, 0.64, 0.48), (0.93, 0.76, 0.63), (0.98, 0.87, 0.80)
maya, p2 = character("Maya", "girl_long", (0.10, 0.05, 0.025), SK_MAYA, cardigan_blue(), skirt_plaid("#1F6B5C", "#0E2F2A", "#F0E6C8", SK_MAYA),
                     knit_burgundy(), (-6, 3, 0), -90, long_hair=True, flat_hair=(0.045, 0.022, 0.012))
variant_materials(maya, p2, "Sweater_burgundy", SK_MAYA)    # -> Sweater_burgundy_Torso / _RArm / _LArm
leo, p2 = character("Leo", "charmer_brown", (0.30, 0.22, 0.17), SK_LEO, knit_burgundy(), pants_charcoal(),
                    tee_white_long(), (6, 3, 0), 90)
desat_hook(leo)                                              # Leo's active knit: Sweater_burgundy_Leo_*
variant_materials(leo, p2, "Tee_white_long", SK_LEO)
chloe, _ = character("Chloe", "girl_long", (1.5, 1.15, 0.6), SK_CHLOE, puffer_cream(), skirt_plaid(),
                     cardigan_blue(), (10, -2, 0), 63, long_hair=True, flat_hair=(0.58, 0.48, 0.27))

# crowd: 6 extras on a semicircle (radius 11) about the bonfire, far side, winter palette, no duplicate outfits
world.PALETTE = [(0.55, 0.12, 0.22), (0.12, 0.30, 0.55), (0.10, 0.38, 0.28), (0.85, 0.85, 0.88),
                 (0.30, 0.30, 0.36), (0.80, 0.45, 0.15), (0.45, 0.20, 0.55), (0.20, 0.55, 0.60)]
PX, PY, R = 0.0, 3.0, 11.0
crowd_pos = []
for deg in (15, 45, 75, 105, 135, 165):
    x, y = PX + R * math.cos(math.radians(deg)), PY + R * math.sin(math.radians(deg))
    face = math.degrees(math.atan2(-(PX - x), PY - y))
    crowd_pos.append((round(x, 2), round(y, 2), round(face, 1)))
extras = world.spawn_background_crowd(crowd_pos, hair_pool=("beanie_black", "bucket_hat", "pigtails_black", "curly_hair_a",
                                                            "side_part_black", "beanie_hat"), seed=11)
print("crowd", crowd_pos)

world.assert_nothing_packed()
bpy.ops.wm.save_as_mainfile(filepath=str(EP / "cast.blend"))
