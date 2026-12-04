"""AI-Vid V7 Blender engine. Shared constants (importable inside and outside Blender)."""
import os
from pathlib import Path

V7 = Path(__file__).resolve().parent.parent
ROOT = V7.parent
# Pinned Blender 4.2 LTS; override with env AIVID_BLENDER if it ever moves.
BLENDER_EXE = os.environ.get("AIVID_BLENDER", r"C:\Program Files\Blender Foundation\Blender 4.2\blender.exe")

FPS = 24
RES = (1080, 1920)
R6_HEIGHT = 5.1          # studs (1 Blender unit = 1 stud), measured from Starter Rigs
PREVIEW_PCT, PREVIEW_SAMPLES = 25, 2
FINAL_SAMPLES = 16


def sec_to_frame(sec: float) -> int:
    """Scenes start at frame 0 = t 0.0 s (set by lighting_helpers.setup_scene)."""
    return round(sec * FPS)


def assert_story_dir(episode_dir):
    """Owner rule: stories live in C:\AI-Vid\stories\<ID>_<slug>\, never blender_v7/episodes/ (template only)."""
    p = Path(episode_dir).resolve()
    if "episodes" in p.parts and p.name != "_template":
        raise RuntimeError(f"{p} is under blender_v7/episodes - move it to {ROOT / 'stories' / p.name} (owner rule)")
    return p


# V7.4: engine.vfx_helpers (lazy: it needs bpy, and this package is also imported outside Blender)
def __getattr__(name):
    if name == "vfx_helpers":
        from importlib import import_module
        return import_module(".vfx_helpers", __name__)
    raise AttributeError(name)
