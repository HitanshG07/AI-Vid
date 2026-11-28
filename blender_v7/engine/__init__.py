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
