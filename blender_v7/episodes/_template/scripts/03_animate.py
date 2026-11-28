"""Stage 5: shots + animation, cut on audio/cuts.json frames. Run after 02."""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import bpy  # noqa: E402
from _common import cuts, open_scene, save_scene  # noqa: E402
from engine import camera_helpers as cam, rig_helpers as rig  # noqa: E402

open_scene()
hero = bpy.data.objects["Hero_rig"]
c = cuts()["cuts"]                      # [{beat, t0, frame}, ...]
for i, beat in enumerate(c):
    shot = cam.make_camera(f"CAM_B{beat['beat']:02d}")
    cam.frame_shot(shot, hero, "medium" if i % 2 else "closeup")
    cam.cut_to(shot, beat["frame"])     # hard cut on the word; move cameras only from frame+1
    rig.pose(hero, beat["frame"], preset="idle")
cam.assert_no_key_on_cuts()
save_scene()
