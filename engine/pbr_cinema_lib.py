"""
StudVerse V10 Cinema PBR, HDRI, Mist Pass & CC0 Prop Library (Blender 5.2.5 LTS)

Import inside Blender scripts to replace flat untextured procedural boxes with
real box-projected Poly Haven 1K PBR textures, 2K HDRI skies, 0-cost Compositor
Mist Pass depth haze, and real CC0 3D glTF town props.

Requires running once beforehand:
    python tools/fetch_cinema_assets.py
"""

import json
import math
from pathlib import Path

import bpy

ROOT = Path(__file__).resolve().parent.parent
MANIFEST_PATH = ROOT / "assets" / "cinema_library_manifest.json"
_MANIFEST_CACHE = None


def _manifest() -> dict:
    global _MANIFEST_CACHE
    if _MANIFEST_CACHE is None:
        if not MANIFEST_PATH.exists():
            raise FileNotFoundError(
                f"Missing {MANIFEST_PATH}. Run `python tools/fetch_cinema_assets.py` first."
            )
        _MANIFEST_CACHE = json.loads(MANIFEST_PATH.read_text(encoding="utf-8"))
    return _MANIFEST_CACHE


def _srgb_to_linear(c: float) -> float:
    return c / 12.92 if c <= 0.04045 else ((c + 0.055) / 1.055) ** 2.4


def hex_to_linear_rgba(hex_str: str) -> tuple:
    h = hex_str.lstrip("#")
    r, g, b = (int(h[i:i + 2], 16) / 255.0 for i in (0, 2, 4))
    return (_srgb_to_linear(r), _srgb_to_linear(g), _srgb_to_linear(b), 1.0)


def _load_img(rel_path: str, colorspace: str = "sRGB"):
    full = str((ROOT / rel_path).resolve())
    for img in bpy.data.images:
        if img.filepath == full:
            return img
    img = bpy.data.images.load(full, check_existing=True)
    try:
        img.colorspace_settings.name = colorspace
    except Exception:
        pass
    return img


def make_pbr_material(
    name: str,
    tex_alias: str,
    uv_scale: float = 0.25,
    tint_hex: str = None,
    tint_mix: float = 0.35,
    roughness_mult: float = 1.0,
    normal_strength: float = 0.9,
    wet_puddle: float = 0.0,
    wet_puddle_scale: float = 0.08,
):
    """
    Build a box-projected Blender 5.2 Principled BSDF material from a Poly Haven 1K PBR set.
    Uses Object-space BOX projection so buildings, archways, cliffs, and streets never stretch
    even without manual UV unwrapping.

    wet_puddle: 0.0 (dry) to 1.0 (heavy storm puddles with 0.06 specular roughness patches).
    """
    if name in bpy.data.materials:
        return bpy.data.materials[name]

    entry = _manifest()["textures"][tex_alias]
    maps = entry["maps"]

    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nt = mat.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputMaterial")
    bsdf = nt.nodes.new("ShaderNodeBsdfPrincipled")
    nt.links.new(bsdf.outputs["BSDF"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Scale"].default_value = (uv_scale, uv_scale, uv_scale)
    nt.links.new(tc.outputs["Object"], mp.inputs["Vector"])

    # 1. Base Color (with optional subtle tint for Mediterranean plaster / roof color variation)
    if "Diffuse" in maps:
        t_diff = nt.nodes.new("ShaderNodeTexImage")
        t_diff.image = _load_img(maps["Diffuse"], "sRGB")
        t_diff.projection = "BOX"
        t_diff.projection_blend = 0.25
        nt.links.new(mp.outputs["Vector"], t_diff.inputs["Vector"])
        col_out = t_diff.outputs["Color"]

        if tint_hex:
            mix = nt.nodes.new("ShaderNodeMix")
            mix.data_type = "RGBA"
            mix.blend_type = "MULTIPLY"
            mix.inputs[0].default_value = tint_mix
            mix.inputs[7].default_value = hex_to_linear_rgba(tint_hex)
            nt.links.new(col_out, mix.inputs[6])
            col_out = mix.outputs[2]

        if wet_puddle > 0.01:
            # Darken wet stone slightly where puddles form
            dark = nt.nodes.new("ShaderNodeHueSaturation")
            dark.inputs["Value"].default_value = max(0.58, 1.0 - 0.35 * wet_puddle)
            dark.inputs["Saturation"].default_value = 1.0 + 0.15 * wet_puddle
            nt.links.new(col_out, dark.inputs["Color"])
            col_out = dark.outputs["Color"]

        nt.links.new(col_out, bsdf.inputs["Base Color"])

    # 2. Roughness (+ optional animated/procedural wet specular puddles!)
    if "Rough" in maps:
        t_r = nt.nodes.new("ShaderNodeTexImage")
        t_r.image = _load_img(maps["Rough"], "Non-Color")
        t_r.projection = "BOX"
        t_r.projection_blend = 0.25
        nt.links.new(mp.outputs["Vector"], t_r.inputs["Vector"])

        mul = nt.nodes.new("ShaderNodeMath")
        mul.operation = "MULTIPLY"
        mul.use_clamp = True
        mul.inputs[1].default_value = roughness_mult
        nt.links.new(t_r.outputs["Color"], mul.inputs[0])
        r_out = mul.outputs["Value"]

        if wet_puddle > 0.01:
            p_noise = nt.nodes.new("ShaderNodeTexNoise")
            p_noise.inputs["Scale"].default_value = wet_puddle_scale
            p_noise.inputs["Detail"].default_value = 4.0
            nt.links.new(tc.outputs["Object"], p_noise.inputs["Vector"])

            ramp = nt.nodes.new("ShaderNodeValToRGB")
            ramp.color_ramp.elements[0].position = max(0.20, 0.62 - 0.30 * wet_puddle)
            ramp.color_ramp.elements[0].color = (0.06, 0.06, 0.06, 1.0)
            ramp.color_ramp.elements[1].position = min(0.85, 0.72 - 0.22 * wet_puddle)
            ramp.color_ramp.elements[1].color = (1.0, 1.0, 1.0, 1.0)
            nt.links.new(p_noise.outputs["Fac"], ramp.inputs["Fac"])

            pmul = nt.nodes.new("ShaderNodeMath")
            pmul.operation = "MULTIPLY"
            pmul.use_clamp = True
            nt.links.new(r_out, pmul.inputs[0])
            nt.links.new(ramp.outputs["Color"], pmul.inputs[1])
            r_out = pmul.outputs["Value"]

            bsdf.inputs["Coat Weight"].default_value = 0.65 * wet_puddle
            bsdf.inputs["Coat Roughness"].default_value = 0.05

        nt.links.new(r_out, bsdf.inputs["Roughness"])

    # 3. OpenGL Normal Map
    if "nor_gl" in maps:
        t_n = nt.nodes.new("ShaderNodeTexImage")
        t_n.image = _load_img(maps["nor_gl"], "Non-Color")
        t_n.projection = "BOX"
        t_n.projection_blend = 0.25
        nt.links.new(mp.outputs["Vector"], t_n.inputs["Vector"])

        nmap = nt.nodes.new("ShaderNodeNormalMap")
        nmap.inputs["Strength"].default_value = normal_strength * (1.0 - 0.35 * wet_puddle)
        nt.links.new(t_n.outputs["Color"], nmap.inputs["Color"])
        nt.links.new(nmap.outputs["Normal"], bsdf.inputs["Normal"])

    return mat


def set_hdri_world(
    scene,
    hdri_alias: str,
    strength: float = 0.85,
    rot_z_deg: float = 0.0,
    tint_hex: str = None,
    tint_mix: float = 0.25,
    world_name: str = None,
):
    """Configure a Blender 5.2 World shader using a real 2K Poly Haven .exr HDRI sky."""
    rel = _manifest()["hdris"][hdri_alias]["file"]
    wname = world_name or f"World_{hdri_alias}"
    w = bpy.data.worlds.get(wname) or bpy.data.worlds.new(wname)
    w.use_nodes = True
    nt = w.node_tree
    nt.nodes.clear()

    out = nt.nodes.new("ShaderNodeOutputWorld")
    bg = nt.nodes.new("ShaderNodeBackground")
    bg.inputs["Strength"].default_value = strength
    nt.links.new(bg.outputs["Background"], out.inputs["Surface"])

    tc = nt.nodes.new("ShaderNodeTexCoord")
    mp = nt.nodes.new("ShaderNodeMapping")
    mp.inputs["Rotation"].default_value = (0.0, 0.0, math.radians(rot_z_deg))
    nt.links.new(tc.outputs["Generated"], mp.inputs["Vector"])

    env = nt.nodes.new("ShaderNodeTexEnvironment")
    env.image = _load_img(rel, "Linear Rec.709")
    nt.links.new(mp.outputs["Vector"], env.inputs["Vector"])
    col_out = env.outputs["Color"]

    if tint_hex:
        mix = nt.nodes.new("ShaderNodeMix")
        mix.data_type = "RGBA"
        mix.blend_type = "MULTIPLY"
        mix.inputs[0].default_value = tint_mix
        mix.inputs[7].default_value = hex_to_linear_rgba(tint_hex)
        nt.links.new(col_out, mix.inputs[6])
        col_out = mix.outputs[2]

    nt.links.new(col_out, bg.inputs["Color"])
    scene.world = w
    return w


def setup_cinema_compositor(
    scene,
    mist_start: float = 28.0,
    mist_depth: float = 180.0,
    mist_color_hex: str = "#8FA6BC",
    mist_factor: float = 0.30,
    hue_sat: float = 1.16,
    glare_threshold: float = 1.8,
):
    """
    Blender 5.2.5 LTS Compositor (via scene.compositing_node_group):
    - 0-cost Eevee Mist Pass for rich atmospheric perspective
    - AgX color punch (Hue/Sat) + Fog Glow bloom for lanterns & rainbow prism beams
    """
    vl = scene.view_layers[0]
    vl.use_pass_mist = True
    if scene.world:
        scene.world.mist_settings.start = mist_start
        scene.world.mist_settings.depth = mist_depth
        scene.world.mist_settings.falloff = "QUADRATIC"

    ng = scene.compositing_node_group
    if ng is None:
        ng = bpy.data.node_groups.new("StudVerse_Cinema_Comp", "CompositorNodeTree")
        scene.compositing_node_group = ng
    ng.nodes.clear()

    # Ensure Group Output socket exists (Blender 5.x compositing_node_group requirement)
    if not any(it.in_out == "OUTPUT" for it in ng.interface.items_tree):
        ng.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")

    rl = ng.nodes.new("CompositorNodeRLayers")
    out = ng.nodes.new("NodeGroupOutput")

    # Mist blend (Blender 5.2 ShaderNodeMath/Mix with CompositorNode fallback)
    try:
        mist_mul = ng.nodes.new("ShaderNodeMath")
    except RuntimeError:
        mist_mul = ng.nodes.new("CompositorNodeMath")
    mist_mul.operation = "MULTIPLY"
    mist_mul.inputs[1].default_value = mist_factor
    ng.links.new(rl.outputs["Mist"], mist_mul.inputs[0])

    try:
        mist_mix = ng.nodes.new("ShaderNodeMix")
        mist_mix.data_type = "RGBA"
        mist_mix.blend_type = "MIX"
        mist_mix.inputs[7].default_value = hex_to_linear_rgba(mist_color_hex)
        ng.links.new(mist_mul.outputs[0], mist_mix.inputs[0])
        ng.links.new(rl.outputs["Image"], mist_mix.inputs[6])
        mist_out = mist_mix.outputs[2]
    except RuntimeError:
        mist_mix = ng.nodes.new("CompositorNodeMixRGB")
        mist_mix.blend_type = "MIX"
        mist_mix.inputs[2].default_value = hex_to_linear_rgba(mist_color_hex)
        ng.links.new(mist_mul.outputs[0], mist_mix.inputs[0])
        ng.links.new(rl.outputs["Image"], mist_mix.inputs[1])
        mist_out = mist_mix.outputs[0]

    # Glare (FOG_GLOW — Blender 5.2 input-socket safe, matching engine/bl52_compat.py)
    glare = ng.nodes.new("CompositorNodeGlare")
    for sock, val in (("Type", "Fog Glow"), ("Threshold", glare_threshold), ("Strength", 0.70)):
        if sock in glare.inputs:
            glare.inputs[sock].default_value = val
    for attr, val in (("glare_type", "FOG_GLOW"), ("quality", "HIGH"), ("threshold", glare_threshold), ("mix", -0.30), ("size", 7)):
        if hasattr(glare, attr):
            try:
                setattr(glare, attr, val)
            except Exception:
                pass
    ng.links.new(mist_out, glare.inputs["Image"])

    # Hue/Saturation cinema punch
    hsv = ng.nodes.new("CompositorNodeHueSat")
    hsv.inputs["Saturation"].default_value = hue_sat
    if "Value" in hsv.inputs:
        hsv.inputs["Value"].default_value = 1.02
    ng.links.new(glare.outputs["Image"], hsv.inputs["Image"])
    ng.links.new(hsv.outputs["Image"], out.inputs[0])

    return ng, mist_mul, mist_mix


def import_polyhaven_prop(
    prop_alias: str,
    name: str = None,
    location=(0.0, 0.0, 0.0),
    rotation_z_deg: float = 0.0,
    scale: float = 3.57,  # 1 meter = ~3.57 Roblox studs (1 / 0.28)
    collection=None,
):
    """
    Import a Poly Haven CC0 glTF prop scaled cleanly into StudVerse 1-stud space.
    Returns the parent Empty holding all imported meshes for easy placement/keyframing.
    """
    rel = _manifest()["props"][prop_alias]["gltf"]
    full = str((ROOT / rel).resolve())
    before = set(bpy.data.objects)
    bpy.ops.import_scene.gltf(filepath=full)
    imported = [o for o in bpy.data.objects if o not in before]

    root_emp = bpy.data.objects.new(name or f"PH_{prop_alias}", None)
    (collection or bpy.context.scene.collection).objects.link(root_emp)
    root_emp.location = location
    root_emp.rotation_euler = (0.0, 0.0, math.radians(rotation_z_deg))
    root_emp.scale = (scale, scale, scale)

    for obj in imported:
        if obj.parent is None:
            obj.parent = root_emp
        if collection and obj.name not in collection.objects:
            collection.objects.link(obj)
    return root_emp
