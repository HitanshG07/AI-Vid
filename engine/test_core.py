"""python -m engine.test_core  (no Blender needed)"""
from engine import FPS, ROOT, assert_story_dir, CHUNK_FRAMES
from engine.render_helpers import chunks

assert FPS == 30
assert chunks(0, 899) == [(0, 299), (300, 599), (600, 899)]
assert chunks(1, 300) == [(1, 300)] and chunks(5, 5) == [(5, 5)]
assert chunks(0, 1000)[-1] == (900, 1000) and CHUNK_FRAMES == 300
assert_story_dir(ROOT / "stories" / "020_x")
try:
    assert_story_dir(ROOT / "engine" / "020_x"); raise SystemExit("story dir rule not enforced")
except RuntimeError:
    pass
print("engine core OK")
