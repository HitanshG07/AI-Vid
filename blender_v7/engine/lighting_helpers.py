"""Scene setup (Cycles OptiX default / Eevee Next fallback, 1080x1920, 24 fps), mood presets, HDRI, per-character fill lights."""
import math
import os

import bpy
from mathutils import Vector

from . import FPS, RES
from .rig_helpers import forward, head_world

MOODS = {
    #            sun energy, sun color,          sun rot (deg),  world color,          world strength
    "golden_hour": (3.0, (1.0, 0.72, 0.45), (65, 0, 120), (0.95, 0.65, 0.45), 0.6),
    "day_bright": (4.0, (1.0, 0.97, 0.92), (40, 0, 30), (0.55, 0.70, 1.0), 1.0),
    "night_horror": (0.4, (0.55, 0.65, 1.0), (60, 0, 200), (0.02, 0.03, 0.07), 0.25),
    "cozy_indoor": (1.2, (1.0, 0.78, 0.55), (50, 0, 60), (0.35, 0.25, 0.18), 0.5),
}


def use_optix(sc=None):
    """Cycles on the OptiX GPU (RTX 4060) with the OptiX denoiser. Returns False (scene untouched) when no OptiX
    device exists, so callers can fall back to Eevee. Set OPTIX_CACHE_PATH before launching Blender (render_helpers
    does) so kernels compile once."""
    sc = sc or bpy.context.scene
    try:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        prefs.compute_device_type = "OPTIX"
        prefs.refresh_devices()
        devs = [d for d in prefs.devices if d.type == "OPTIX"]
    except (KeyError, TypeError, AttributeError):
        return False
    if not devs:
        return False
    for d in prefs.devices:
        d.use = d.type == "OPTIX"
    sc.render.engine = "CYCLES"
    sc.cycles.device = "GPU"
    sc.cycles.use_denoising = True
    sc.cycles.denoiser = "OPTIX"
    sc.cycles.use_animated_seed = False      # static noise pattern = no shimmer on a still set
    return True


def setup_scene(duration_sec, samples=16, name=None, engine="CYCLES"):
    """1080x1920 @ 24 fps, frame 0 = 0.0 s. V7.3 default: Cycles OptiX + AgX - Punchy (Eevee Next fallback / opt-in)."""
    sc = bpy.context.scene
    if name:
        sc.name = name
    sc.render.resolution_x, sc.render.resolution_y = RES
    sc.render.resolution_percentage = 100
    sc.render.fps = FPS
    sc.frame_start = 0
    sc.frame_end = max(1, math.ceil(duration_sec * FPS) - 1)
    sc.eevee.taa_render_samples = samples
    sc.eevee.use_shadows = True
    if not (engine == "CYCLES" and use_optix(sc)):
        sc.render.engine = "BLENDER_EEVEE_NEXT"
    sc.cycles.samples = samples
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Punchy"
    except TypeError:
        sc.view_settings.look = "AgX - Medium High Contrast"
    return sc


def _world():
    sc = bpy.context.scene
    if not sc.world:
        sc.world = bpy.data.worlds.new("World")
    sc.world.use_nodes = True
    return sc.world


def mood(name):
    """Sun + flat world colour for one of MOODS. Ensures punchy AgX contrast for daytime moods."""
    sc = bpy.context.scene
    energy, col, rot, wcol, wstr = MOODS[name]
    sun = bpy.data.objects.get("KeySun") or bpy.data.objects.new("KeySun", bpy.data.lights.new("KeySun", "SUN"))
    if sun.name not in sc.collection.objects:
        sc.collection.objects.link(sun)
    sun.data.energy, sun.data.color = energy, col
    sun.data.angle = math.radians(3)
    sun.rotation_euler = [math.radians(a) for a in rot]
    bg = _world().node_tree.nodes["Background"]
    bg.inputs["Color"].default_value = (*wcol, 1)
    bg.inputs["Strength"].default_value = wstr
    sc.view_settings.view_transform = "AgX"
    if name in ("day_bright", "golden_hour"):
        if sc.view_settings.look in ("None", "NONE", "", "AgX - Medium High Contrast"):
            sc.view_settings.look = "AgX - Punchy"
    elif sc.view_settings.look in ("None", "NONE", ""):
        sc.view_settings.look = "AgX - Medium High Contrast"
    return sun


def load_hdri(path, strength=1.0, rotation_deg=0.0):
    """Environment HDRI by absolute path (never packed: keeps scene.blend small)."""
    w = _world()
    nt = w.node_tree
    env = nt.nodes.get("HDRI") or nt.nodes.new("ShaderNodeTexEnvironment")
    env.name = "HDRI"
    env.image = bpy.data.images.load(os.path.abspath(path), check_existing=True)
    mapping = nt.nodes.get("HDRI_map") or nt.nodes.new("ShaderNodeMapping")
    mapping.name = "HDRI_map"
    coord = nt.nodes.get("HDRI_coord") or nt.nodes.new("ShaderNodeTexCoord")
    coord.name = "HDRI_coord"
    mapping.inputs["Rotation"].default_value[2] = math.radians(rotation_deg)
    nt.links.new(coord.outputs["Generated"], mapping.inputs["Vector"])
    nt.links.new(mapping.outputs["Vector"], env.inputs["Vector"])
    bg = nt.nodes["Background"]
    nt.links.new(env.outputs["Color"], bg.inputs["Color"])
    bg.inputs["Strength"].default_value = strength
    return env


def attach_character_fill_light(rig, energy=60.0, color=(1.0, 0.85, 0.7), size=2.0):
    """Soft warm area light in front of and above the face, parented to the rig so it follows."""
    name = f"{rig.name}_fill"
    lamp = bpy.data.objects.new(name, bpy.data.lights.new(name, "AREA"))
    bpy.context.scene.collection.objects.link(lamp)
    lamp.data.energy, lamp.data.color, lamp.data.size = energy, color, size
    lamp.data.use_shadow = False
    head = head_world(rig)
    lamp.location = head + forward(rig) * 3.5 + Vector((0, 0, 1.5))
    lamp.rotation_euler = (head - lamp.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()
    mw = lamp.matrix_world.copy()
    lamp.parent = rig
    lamp.matrix_world = mw
    return lamp


def attach_rim_light(rig, energy=55.0, color=(0.55, 0.72, 1.0), size=2.2):
    """Cool shadow-free rim light behind and above the head so dark hair separates from dark walls."""
    name = f"{rig.name}_rim"
    lamp = bpy.data.objects.new(name, bpy.data.lights.new(name, "AREA"))
    bpy.context.scene.collection.objects.link(lamp)
    lamp.data.energy, lamp.data.color, lamp.data.size = energy, color, size
    lamp.data.use_shadow = False
    head = head_world(rig)
    lamp.location = head - forward(rig) * 3.0 + Vector((0, 0, 2.2))
    lamp.rotation_euler = (head - lamp.location).to_track_quat("-Z", "Y").to_euler()
    bpy.context.view_layer.update()
    mw = lamp.matrix_world.copy()
    lamp.parent = rig
    lamp.matrix_world = mw
    return lamp
