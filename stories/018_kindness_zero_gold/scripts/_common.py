"""Shared bits for this episode's Blender stage scripts (01-03)."""
import json
import os
import sys

import bpy

EP = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
BLEND = os.path.join(EP, "scene.blend")
sys.path.insert(0, os.path.abspath(os.path.join(EP, "..", "..", "blender_v7")))   # stories/<ep> -> AI-Vid/blender_v7


def open_scene():
    if os.path.exists(BLEND):
        bpy.ops.wm.open_mainfile(filepath=BLEND)
    else:
        bpy.ops.wm.read_factory_settings(use_empty=True)


def save_scene():
    from engine import world_helpers
    world_helpers.assert_nothing_packed()
    bpy.ops.wm.save_as_mainfile(filepath=BLEND)


def cuts():
    with open(os.path.join(EP, "audio", "cuts.json"), encoding="utf-8") as f:
        return json.load(f)
