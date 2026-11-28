"""Stage 3: world. blender -b --factory-startup --python-exit-code 1 --python scripts/01_world.py"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from _common import cuts, save_scene  # noqa: E402
from engine import lighting_helpers as lit, world_helpers as world  # noqa: E402

bpy.ops.wm.read_factory_settings(use_empty=True)          # stage 01 always starts clean
c = cuts()
lit.setup_scene(duration_sec=c["duration_sec"] + 0.5, samples=16, name=os.path.basename(os.path.dirname(os.path.dirname(__file__))))
lit.mood("day_bright")                                    # golden_hour | day_bright | night_horror | cozy_indoor
world.floor()
# world.link_asset(r"C:\AI-Vid\blender_v7\assets_cache\<set>.blend", collections=["Set"])   # link, never pack
# obj = ...; world.normalize_asset(obj, target_height=7.0)                                   # props on Z=0, stud scale
save_scene()
