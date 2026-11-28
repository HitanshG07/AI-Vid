"""Stage 4: cast + wardrobe (3D catalog hair + 585x559 patterned outfits + rim lights). Run after 01."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from _common import EP, open_scene, save_scene  # noqa: E402
from engine import lighting_helpers as lit, rig_helpers as rig  # noqa: E402

open_scene()

# Remove any prior cast rigs so 02_cast.py is idempotent
for cname in ("Sam", "Toby", "Mimic"):
    col = bpy.data.collections.get(cname)
    if col:
        for obj in list(col.objects):
            bpy.data.objects.remove(obj, do_unlink=True)
        bpy.data.collections.remove(col)

outfit_dir = os.path.abspath(os.path.join(EP, "..", "..", "assets_cache", "outfits", "012"))
sam_shirt, sam_pants = rig.make_outfit_textures(
    "striped_hoodie", outfit_dir,
    primary=(0.14, 0.24, 0.44), accent=(0.78, 0.80, 0.86), pants_color=(0.12, 0.15, 0.24),
)
toby_shirt, toby_pants = rig.make_outfit_textures(
    "graphic_tee", outfit_dir,
    primary=(0.74, 0.16, 0.14), accent=(0.96, 0.82, 0.22), pants_color=(0.14, 0.15, 0.20),
)

# 1. Sam (big brother, dark-blue/grey striped hoodie + jeans + mafia_side_part_black hair + cool rim)
sam = rig.spawn_rig("Sam", "Blocky", location=(1.5, 2.5, 0.0), facing_deg=175.0)
rig.apply_outfit(sam, shirt=sam_shirt, pants=sam_pants, skin=(0.94, 0.78, 0.66))
sam_hair = rig.attach_hair(sam, "mafia_side_part_black")
rig.set_face(sam, "Concerned")
lit.attach_character_fill_light(sam, energy=75.0)
lit.attach_rim_light(sam, energy=32.0)

# 2. Toby (little brother, red graphic tee + dark pants + charmer_brown catalog hair — zero temple clipping)
toby = rig.spawn_rig("Toby", "Blocky", location=(-1.8, 4.6, 0.0), facing_deg=165.0)
toby.scale = (0.86, 0.86, 0.86)
rig.plant_on_ground(toby)
rig.apply_outfit(toby, shirt=toby_shirt, pants=toby_pants, skin=(0.95, 0.80, 0.68))
toby_hair = rig.attach_hair(toby, "charmer_brown")
rig.set_face(toby, "Classic Scared Noob")
lit.attach_character_fill_light(toby, energy=55.0)
lit.attach_rim_light(toby, energy=40.0)

# 3. Mimic (identical Toby outfit & charmer_brown hair, slightly desaturated pale skin)
mimic = rig.spawn_rig("Mimic", "Blocky", location=(-2.0, 11.5, 0.35), facing_deg=0.0)
mimic.scale = (0.86, 0.86, 0.86)
rig.apply_outfit(mimic, shirt=toby_shirt, pants=toby_pants, skin=(0.80, 0.80, 0.83))
mimic_hair = rig.attach_hair(mimic, "charmer_brown")
rig.set_face(mimic, "Awkward Grin")
lit.attach_character_fill_light(mimic, energy=55.0)
lit.attach_rim_light(mimic, energy=40.0)

for arm, h_ob in ((sam, sam_hair), (toby, toby_hair), (mimic, mimic_hair)):
    blocked = rig.hair_blocks_face(arm, h_ob)
    print(f"[HAIR CHECK] {arm.name}: hair_blocks_face={blocked}")
    assert blocked == 0, f"{arm.name}: hair blocks face ({blocked} verts)"

save_scene()
