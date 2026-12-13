"""StudVerse V10 Blender engine. Shared constants (importable inside and outside Blender)."""
import os
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
# Pinned portable Blender 5.2.5 LTS; override with env AIVID_BLENDER.
BLENDER_EXE = os.environ.get("AIVID_BLENDER", str(ROOT / "tools" / "blender-5.2.5" / "blender.exe"))
BLENDER_ARGS = ["--gpu-backend", "opengl"]      # V10: OpenGL only, never vulkan
CHUNK_FRAMES = 300                              # frames per Blender subprocess (keeps each process short)

FPS = 30
RES = (1080, 1920)
R6_HEIGHT = 5.1          # studs (1 Blender unit = 1 stud), measured from Starter Rigs
PREVIEW_PCT, PREVIEW_SAMPLES = 25, 2
FINAL_SAMPLES = 16


def sec_to_frame(sec: float) -> int:
    """Scenes start at frame 0 = t 0.0 s (set by lighting_helpers.setup_scene)."""
    return round(sec * FPS)


def assert_story_dir(episode_dir):
    """Owner rule: stories live directly in <repo>/stories/<ID>_<slug>/."""
    p = Path(episode_dir).resolve()
    if p.parent != ROOT / "stories":
        raise RuntimeError(f"{p} is not directly under {ROOT / 'stories'} (owner rule)")
    return p


# V7.4: engine.vfx_helpers (lazy: it needs bpy, and this package is also imported outside Blender)
def __getattr__(name):
    if name == "vfx_helpers":
        from importlib import import_module
        return import_module(".vfx_helpers", __name__)
    raise AttributeError(name)
