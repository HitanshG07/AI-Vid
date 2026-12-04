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
    # V7.4: near-white warm sun + soft sky fill = clean bright shadows; the camera still sees a deep blue sky
    "sunny_vibrant": (4.5, (1.0, 0.96, 0.90), (42, 0, 35), (0.60, 0.80, 1.0), 0.90),   # V7.4.1: warm skin in shade
    # V7.4: cool moonlight key over a deep royal-indigo sky (never muddy brown); pair with a warm rim light
    "magical_night": (1.1, (0.62, 0.72, 1.0), (55, 0, 210), (0.05, 0.06, 0.18), 0.45),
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
    # V7.4 RTX 4060 stylised profile: blocky toys need ~2 bounces, never caustics; ~2-3x faster per frame
    sc.render.use_persistent_data = True     # BVH + textures stay in VRAM across frames
    sc.cycles.use_adaptive_sampling = True
    sc.cycles.adaptive_threshold = 0.05
    sc.cycles.max_bounces = 2
    sc.cycles.diffuse_bounces = 1
    sc.cycles.glossy_bounces = 1
    sc.cycles.transmission_bounces = 0
    sc.cycles.volume_bounces = 0
    sc.cycles.transparent_max_bounces = 4
    sc.cycles.caustics_reflective = False
    sc.cycles.caustics_refractive = False
    sc.cycles.sample_clamp_indirect = 3.0
    return True


def setup_compositor(sc=None, bloom=True, sat=1.18):
    """Render Layers -> Glare (FOG_GLOW bloom on emissives/windows) -> Hue/Sat (saturation lift) -> Composite.
    Idempotent (rebuilds the tree). bloom=False skips the glare; sat=1.0 = neutral."""
    sc = sc or bpy.context.scene
    sc.use_nodes = True
    nt = sc.node_tree
    nt.nodes.clear()
    rl = nt.nodes.new("CompositorNodeRLayers")
    out = nt.nodes.new("CompositorNodeComposite")
    src = rl.outputs["Image"]
    if bloom:
        g = nt.nodes.new("CompositorNodeGlare")
        g.glare_type, g.quality, g.threshold, g.size, g.mix = "FOG_GLOW", "MEDIUM", 2.2, 7, -0.35   # only true emissives bloom
        nt.links.new(src, g.inputs["Image"])
        src = g.outputs["Image"]
    hs = nt.nodes.new("CompositorNodeHueSat")
    hs.inputs["Saturation"].default_value = sat
    hs.inputs["Value"].default_value = 1.02
    nt.links.new(src, hs.inputs["Image"])
    nt.links.new(hs.outputs["Image"], out.inputs["Image"])
    return nt


def setup_scene(duration_sec, samples=16, name=None, engine="CYCLES", bloom=True, sat=1.18):
    """1080x1920 @ 24 fps, frame 0 = 0.0 s. Default: Cycles OptiX (V7.4 fast stylised profile) + AgX - Punchy +
    compositor bloom/saturation. engine="EEVEE" = Blender 4.2 EEVEE Next rush mode (same look + compositor)."""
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
    sc.render.use_motion_blur = False        # hard cuts must never ghost-smear
    setup_compositor(sc, bloom=bloom, sat=sat)
    sc.view_settings.view_transform = "AgX"
    try:
        sc.view_settings.look = "AgX - Punchy"
    except TypeError:
        sc.view_settings.look = "AgX - Medium High Contrast"
    return sc


# What the CAMERA sees as sky (lighting still uses the MOODS world colour/strength): a bright fill world reads
# near-white on screen under AgX, so daytime moods show a deeper saturated blue sky instead.
CAMERA_SKY = {"sunny_vibrant": ((0.10, 0.42, 1.0), 0.85), "day_bright": ((0.16, 0.45, 0.95), 0.8)}


def _camera_sky(nt, bg, sky):
    """Background -> (Light Path: camera ray ? sky colour : fill) -> World Output. sky=None removes the split."""
    out = next(n for n in nt.nodes if n.type == "OUTPUT_WORLD")
    for n in [n for n in nt.nodes if n.name in ("CamSky", "CamSkyMix", "CamSkyPath")]:
        nt.nodes.remove(n)
    if not sky:
        nt.links.new(bg.outputs[0], out.inputs["Surface"])
        return
    col, strength = sky
    cam_bg = nt.nodes.new("ShaderNodeBackground")
    cam_bg.name = "CamSky"
    cam_bg.inputs["Color"].default_value = (*col, 1)
    cam_bg.inputs["Strength"].default_value = strength
    lp, mix = nt.nodes.new("ShaderNodeLightPath"), nt.nodes.new("ShaderNodeMixShader")
    lp.name, mix.name = "CamSkyPath", "CamSkyMix"
    nt.links.new(lp.outputs["Is Camera Ray"], mix.inputs[0])
    nt.links.new(bg.outputs[0], mix.inputs[1])
    nt.links.new(cam_bg.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])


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
    nt = _world().node_tree
    bg = nt.nodes["Background"]
    bg.inputs["Color"].default_value = (*wcol, 1)
    bg.inputs["Strength"].default_value = wstr
    _camera_sky(nt, bg, CAMERA_SKY.get(name))
    sc.view_settings.view_transform = "AgX"
    if name in ("day_bright", "golden_hour", "sunny_vibrant"):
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


def attach_character_fill_light(rig, energy=60.0, color=(1.0, 0.90, 0.78), size=2.0, side_deg=45.0):
    """Soft warm area light 45 deg off the face axis (never dead-front: that flattens blocky faces) and above the face,
    parented to the rig so it follows. side_deg=0 restores the old front fill."""
    name = f"{rig.name}_fill"
    lamp = bpy.data.objects.new(name, bpy.data.lights.new(name, "AREA"))
    bpy.context.scene.collection.objects.link(lamp)
    lamp.data.energy, lamp.data.color, lamp.data.size = energy, color, size
    lamp.data.use_shadow = False
    head = head_world(rig)
    f, a = forward(rig), math.radians(side_deg)
    d = Vector((f.x * math.cos(a) - f.y * math.sin(a), f.x * math.sin(a) + f.y * math.cos(a), 0))
    lamp.location = head + d * 3.5 + Vector((0, 0, 1.5))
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
