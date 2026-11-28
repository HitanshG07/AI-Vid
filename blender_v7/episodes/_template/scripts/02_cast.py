"""Stage 4: cast + wardrobe. Run after 01."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
from _common import open_scene, save_scene  # noqa: E402
from engine import lighting_helpers as lit, rig_helpers as rig  # noqa: E402

open_scene()
hero = rig.spawn_rig("Hero", "Blocky", location=(0, 0, 0), facing_deg=0)   # faces +Y at 0 deg
rig.apply_outfit(hero, shirt_color=(0.2, 0.4, 0.8), pants_color=(0.15, 0.15, 0.2))  # or shirt=/pants= 585x559 PNGs
rig.set_face(hero, "Friendly Smile")                                         # assets_cache/faces/Roblox HD Faces/*.png
lit.attach_character_fill_light(hero)
save_scene()
