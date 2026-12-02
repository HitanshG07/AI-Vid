"""Build the episode's cast, wardrobe, and hair fit."""

import sys
from pathlib import Path

import bpy
import numpy as np
from mathutils import Vector

EP = Path(__file__).resolve().parents[1]
V7 = EP.parents[1] / "blender_v7"
sys.path.insert(0, str(V7))
from engine import lighting_helpers as lighting, rig_helpers as rig
from engine import world_helpers as world

bpy.ops.wm.open_mainfile(filepath=str(EP / "world.blend"))


def wardrobe(name, primary, denim, cardigan):
    directory = EP / "wardrobe"
    directory.mkdir(exist_ok=True)
    w, h = rig.TW, rig.TH
    yy, xx = np.indices((h, w))
    weave = 1 + 0.032 * np.sin(xx * 2.1) + 0.028 * np.sin(yy * 2.4) + 0.03 * np.sin((xx + yy) * .37)
    fleece = np.zeros((h, w, 4), dtype=np.float32)
    jeans = np.zeros_like(fleece)
    white = (.91, .88, .80)
    edge = tuple(c * .57 for c in primary)
    trim = tuple(min(c * 1.24, 1) for c in primary)
    stitch = (.60, .42, .26)
    belt = (.25, .10, .08)

    def rect(img, x, y, width, height, rgb):
        rows = slice(y, y + height)
        cols = slice(x, x + width)
        img[rows, cols, :3] = np.clip(weave[rows, cols, None] * rgb, 0, 1)
        img[rows, cols, 3] = 1

    def disc(img, x, y, radius, rgb):
        mask = (xx - x) ** 2 + (yy - y) ** 2 <= radius ** 2
        img[mask] = (*rgb, 1)

    for group, faces in rig.TEMPLATE.items():
        for face, (x, y, width, height) in faces.items():
            rect(fleece, x, y, width, height, primary)
            rect(jeans, x, y, width, height, denim)
            if group == "torso":
                rect(fleece, x, y + height - 12, width, 12, edge)
                for seam in (4, width - 6):
                    rect(fleece, x + seam, y + 3, 2, height - 9, trim)
                rect(jeans, x, y + height - 11, width, 11, belt)
            else:
                rect(fleece, x, y + height - 15, width, 15, edge)
                for seam in (3, width - 5):
                    rect(fleece, x + seam, y + 3, 2, height - 16, trim)
                    rect(jeans, x + seam, y + 8, 1, height - 18, stitch)
                for fold in (36, 39, 78):
                    if fold < height - 14:
                        rect(jeans, x + 9, y + fold, width - 18, 2, tuple(c * .78 for c in denim))
                rect(jeans, x, y + height - 16, width, 16, (.08, .09, .095))
                rect(jeans, x, y + height - 4, width, 4, white)

    x, y, width, _ = rig.TEMPLATE["torso"]["F"]
    if cardigan:
        rect(fleece, x + 59, y + 14, 10, 93, edge)
        for dy in range(24):
            inset = dy // 2
            rect(fleece, x + 38 + inset, y + dy, 24 - inset, 1, white)
            rect(fleece, x + 66, y + dy, 24 - inset, 1, white)
        for dy in (32, 54, 76, 98):
            disc(fleece, x + 64, y + dy, 4, (.49, .23, .16))
            disc(fleece, x + 64, y + dy - 1, 2, (.94, .70, .51))
        rect(fleece, x, y + 109, width, 12, belt)
        rect(fleece, x + 55, y + 109, 18, 12, (.78, .52, .21))
        rect(fleece, x + 59, y + 112, 10, 6, belt)
    else:
        for dy in range(112):
            inset = min(14, dy // 5)
            rect(fleece, x + 44 + inset, y + dy, 40 - 2 * inset, 1, white)
        for seam in (43, 83):
            rect(fleece, x + seam, y + 9, 3, 107, edge)
        for cord in (50, 76):
            rect(fleece, x + cord, y + 13, 2, 34, white)
            disc(fleece, x + cord + 1, y + 47, 2, (.70, .59, .42))
        for dy in range(32, 110, 4):
            rect(fleece, x + 46, y + dy, 2, 2, (.75, .64, .47))
    for pocket in (20, 90):
        rect(fleece, x + pocket, y + 81, 18, 3, edge)
        rect(fleece, x + pocket, y + 84, 16, 2, trim)

    paths = []
    for label, bitmap in (("shirt", fleece), ("pants", jeans)):
        image = bpy.data.images.new(name + " " + label, width=w, height=h, alpha=True)
        image.pixels.foreach_set(bitmap[::-1].ravel())
        path = directory / f"{name}_{label}.png"
        image.filepath_raw, image.file_format = str(path), "PNG"
        image.save()
        bpy.data.images.remove(image)
        paths.append(str(path))
    return paths


def fit_long_hair(arm, hair, scale):
    bpy.context.view_layer.update()
    fit = hair.matrix_world.copy()
    fit.translation += Vector((0, 0.18 * scale, 0.09 * scale))
    hair.matrix_world = fit
    bpy.context.view_layer.update()
    to_rig = arm.matrix_world.inverted() @ hair.matrix_world
    to_mesh = to_rig.inverted()
    mesh = hair.data.copy()
    mesh.name = arm.name + " long hair clearance"
    for vertex in mesh.vertices:
        point = to_rig @ vertex.co
        blend = max(0, min(1, (4.82 - point.z) / .55))
        radius = ((point.x / 1.48) ** 2 + (point.y / .94) ** 2) ** .5
        if blend and 0 < radius < 1:
            # A rounded clearance envelope keeps the connected side
            # strands outside the jacket as they wrap around the shoulders.
            factor = 1 + (1 / radius - 1) * blend ** 2 * (3 - 2 * blend)
            point.x *= factor
            point.y *= factor
            vertex.co = to_mesh @ point
    mesh.update()
    hair.data = mesh
    for child in hair.children:
        if child.name.endswith("_Fill"):
            child.data = mesh


def character(name, hair, shirt, pants, scale=1):
    arm = rig.spawn_rig(name)
    arm.scale = (scale,) * 3
    rig.apply_outfit_template(arm, *wardrobe(name, shirt, pants, hair == "girl_long"))
    hair_object = rig.attach_hair(arm, hair, inner_fill=True)
    if hair == "girl_long":
        fit_long_hair(arm, hair_object, scale)
    rig.layered_face(arm)
    lamp = lighting.attach_character_fill_light(arm, energy=36, size=2.8)
    lamp.data.use_shadow = False
    return arm


boy = character("Boy", "charmer_brown", (0.69, 0.29, 0.07), (0.08, 0.17, 0.27))
lily = character("Lily", "girl_long", (0.68, 0.32, 0.46), (0.19, 0.36, 0.43))
young_boy = character("Young Boy", "charmer_brown", (0.69, 0.41, 0.08), (0.13, 0.32, 0.25), 0.78)
young_lily = character("Young Lily", "girl_long", (0.59, 0.30, 0.59), (0.19, 0.33, 0.56), 0.78)


world.assert_nothing_packed()
bpy.ops.wm.save_as_mainfile(filepath=str(EP / "cast.blend"))
