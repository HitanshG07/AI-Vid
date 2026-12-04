"""Stage 02: Eli, Vance, Kid (0.78x) with hand-drawn 585x559 outfits, warm peach skin, face key + rim light,
plus 6 background students. Run after 01."""
import math
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
import numpy as np  # noqa: E402
from _common import EP, open_scene, save_scene  # noqa: E402
from engine import lighting_helpers as lit, rig_helpers as rig, world_helpers as world  # noqa: E402

open_scene()
W, H = rig.TW, rig.TH
YY, XX = np.indices((H, W))
WEAVE = 1 + 0.03 * np.sin(XX * 2.3) + 0.025 * np.sin(YY * 2.6)
PEACH = (1.0, 0.79, 0.64)
WARD = os.path.join(EP, "wardrobe")
os.makedirs(WARD, exist_ok=True)


def hexc(h):
    return tuple(int(h.lstrip("#")[i:i + 2], 16) / 255 for i in (0, 2, 4))


class Sheet:
    def __init__(self):
        self.img = np.zeros((H, W, 4), dtype=np.float32)

    def rect(self, x, y, w, h, rgb, weave=True):
        r, c = slice(y, y + h), slice(x, x + w)
        self.img[r, c, :3] = np.clip((WEAVE[r, c, None] if weave else 1) * np.array(rgb), 0, 1)
        self.img[r, c, 3] = 1

    def each(self, groups, fn):
        for g in groups:
            for face, (x, y, w, h) in rig.TEMPLATE[g].items():
                fn(g, face, x, y, w, h)

    def save(self, name):
        path = os.path.join(WARD, name + ".png")
        im = bpy.data.images.new(name, width=W, height=H, alpha=True)
        im.pixels.foreach_set(self.img[::-1].ravel())
        im.filepath_raw, im.file_format = path, "PNG"
        im.save()
        bpy.data.images.remove(im)
        return path


def eli_shirt():
    s = Sheet()
    navy, navy_d, tee, stripe, cord = hexc("#33415C"), hexc("#26314A"), hexc("#ECEFF2"), hexc("#5C6B80"), hexc("#E8E1D0")
    s.each(("torso", "left", "right"), lambda g, f, x, y, w, h: (s.rect(x, y, w, h, navy), s.rect(x, y + h - 12, w, 12, navy_d)))
    x, y, w, h = rig.TEMPLATE["torso"]["F"]
    s.rect(x + 40, y, 48, 46, tee)                     # striped tee showing at the open neck
    for dy in range(4, 46, 9):
        s.rect(x + 40, y + dy, 48, 4, stripe)
    s.rect(x + 36, y, 4, 50, navy_d)
    s.rect(x + 88, y, 4, 50, navy_d)
    for cx in (50, 76):                                # hoodie drawstrings
        s.rect(x + cx, y + 8, 3, 40, cord)
    s.rect(x + 22, y + 72, 84, 4, navy_d)              # kangaroo pocket
    s.rect(x + 22, y + 76, 84, 26, hexc("#2E3B54"))
    return s.save("Eli_shirt")


def eli_pants():
    s = Sheet()
    olive, olive_d, shoe, sole = hexc("#6B7045"), hexc("#565A36"), hexc("#E04E39"), hexc("#F4F4F4")

    def paint(g, f, x, y, w, h):
        s.rect(x, y, w, h, olive)
        if g == "torso":
            s.rect(x, y + h - 10, w, 10, hexc("#2B2B2B"))
        else:
            s.rect(x + 8, y + 48, w - 16, 24, olive_d)
            s.rect(x, y + h - 16, w, 12, shoe)
            s.rect(x, y + h - 4, w, 4, sole)
    s.each(("torso", "left", "right"), paint)
    return s.save("Eli_pants")


def vance_shirt():
    s = Sheet()
    white, gold, gold_d, navy = hexc("#F8F6F0"), hexc("#E8B923"), hexc("#B88A10"), hexc("#1B2A49")
    s.each(("torso",), lambda g, f, x, y, w, h: (s.rect(x, y, w, h, white), s.rect(x, y + h - 12, w, 12, gold)))
    s.each(("left", "right"), lambda g, f, x, y, w, h: (s.rect(x, y, w, h, gold), s.rect(x, y + h - 22, w, 6, white),
                                                      s.rect(x, y + h - 16, w, 16, white)))
    x, y, w, h = rig.TEMPLATE["torso"]["F"]
    for dy in range(20):                               # gold-trim collar V
        inset = dy // 2
        s.rect(x + 42 + inset, y + dy, 44 - 2 * inset, 1, gold)
    s.rect(x + 62, y + 20, 4, h - 32, gold_d)
    for dy in (34, 56, 78):
        s.rect(x + 61, y + dy, 6, 6, navy)
    s.rect(x + 12, y + 28, 34, 34, gold)               # varsity "V" patch
    s.rect(x + 16, y + 32, 26, 26, navy)
    for k in range(9):
        s.rect(x + 18 + k, y + 36 + k * 2, 3, 3, gold)
        s.rect(x + 37 - k, y + 36 + k * 2, 3, 3, gold)
    return s.save("Vance_shirt")


def vance_pants():
    s = Sheet()
    denim, seam, shoe = hexc("#22324F"), hexc("#C9A227"), hexc("#F4F4F4")

    def paint(g, f, x, y, w, h):
        s.rect(x, y, w, h, denim)
        if g != "torso":
            s.rect(x + 5, y + 8, 1, h - 26, seam)
            s.rect(x, y + h - 14, w, 14, shoe)
            s.rect(x, y + h - 10, w, 3, hexc("#E8B923"))
    s.each(("torso", "left", "right"), paint)
    return s.save("Vance_pants")


def kid_shirt():
    s = Sheet()
    yellow, yellow_d, zip_c, white = hexc("#FFC93C"), hexc("#E0A800"), hexc("#3D405B"), hexc("#FFFFFF")
    s.each(("torso", "left", "right"), lambda g, f, x, y, w, h: (s.rect(x, y, w, h, yellow), s.rect(x, y + h - 10, w, 10, yellow_d)))
    x, y, w, h = rig.TEMPLATE["torso"]["F"]
    s.rect(x + 62, y, 4, h, zip_c)
    for dy in range(18, h - 12, 20):
        s.rect(x, y + dy, w, 3, yellow_d)
    s.rect(x + 14, y + 30, 22, 8, white)               # reflective strip
    s.rect(x + 92, y + 30, 22, 8, white)
    return s.save("Kid_shirt")


def kid_pants():
    s = Sheet()
    blue, shoe = hexc("#3A6EA5"), hexc("#2B2D42")

    def paint(g, f, x, y, w, h):
        s.rect(x, y, w, h, blue)
        if g != "torso":
            s.rect(x, y + h - 14, w, 14, shoe)
    s.each(("torso", "left", "right"), paint)
    return s.save("Kid_pants")


def lin(h):
    """sRGB hex -> linear RGB (shader RGB nodes are linear; raw sRGB values render washed-out Roblox-yellow)."""
    return tuple(c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4 for c in hexc(h))


def character(name, hair, tint, shirt, pants, scale=1.0, xy=(0, 0), skin=PEACH):
    arm = rig.spawn_rig(name, location=(*xy, 0))
    arm.scale = (scale,) * 3
    rig.apply_outfit_template(arm, shirt, pants, skin=skin)
    hob = rig.attach_hair(arm, hair, color_tint=tint, inner_fill=True)
    if rig.hair_blocks_face(arm, hob):
        raise SystemExit(f"{name}: {hair} blocks the face")
    rig.layered_face(arm, "anime_neutral")
    lit.attach_character_fill_light(arm, energy=55, side_deg=45).data.use_shadow = False
    lit.attach_rim_light(arm).data.use_shadow = False
    return arm


character("Eli", "short_wavy_brown", lin("#3B2314"), eli_shirt(), eli_pants(), xy=(-3, 6), skin=lin("#F3C6A5"))
character("Vance", "vintage_50s_brown", (1.9, 1.5, 0.75), vance_shirt(), vance_pants(), xy=(3, 6))
character("Kid", "beanie_hat", (1.6, 1.25, 0.25), kid_shirt(), kid_pants(), scale=0.78, xy=(0, 9))

# 6 background students: sidewalk spectators by default (03 moves them per shot), >= 4.5 studs apart.
crowd_spots = [(-14, 9.0, 180), (-9.5, 10.0, 190), (9.5, 10.0, 170), (14, 9.0, 180), (-19, 9.5, 185), (19, 9.5, 175)]
world.spawn_background_crowd(crowd_spots, hair_pool=("brown_hair_classic", "mafia_side_part_black", "short_wavy_brown",
                                                      "side_part_black", "curly_beach_black", "ponytail_black"),
                             out_dir=WARD, seed=18)
save_scene()
