"""Every Blender-version-specific call lives here (slotted actions, glTF kwargs, AgX, Cycles denoise)."""
from __future__ import annotations

import bpy  # type: ignore


def fcurves(id_owner):
    """F-curves of an ID's action for Blender 4.4+ slotted actions and legacy actions."""
    ad = getattr(id_owner, "animation_data", None)
    act = ad.action if ad else None
    if act is None:
        return []
    if hasattr(act, "layers") and len(getattr(act, "layers", [])):
        out = []
        slot = getattr(ad, "action_slot", None)
        for layer in act.layers:
            for strip in layer.strips:
                for cb in strip.channelbags:
                    if slot is None or cb.slot == slot:
                        out.extend(cb.fcurves)
        return out
    return list(getattr(act, "fcurves", []))


def set_interp(obj, data_path, interp="CONSTANT"):
    for fc in fcurves(obj):
        if fc.data_path == data_path:
            for k in fc.keyframe_points:
                k.interpolation = interp


def set_agx(scene, look="None", exposure=0.0):
    vs = scene.view_settings
    vs.view_transform = "AgX"
    try:
        vs.look = look
    except TypeError:
        vs.look = "None"
    vs.exposure = exposure
    vs.gamma = 1.0
    scene.display_settings.display_device = "sRGB"


def setup_cycles(scene, samples=128, gpu=True):
    try:
        scene.render.engine = "CYCLES"
    except TypeError:
        pass
    c = scene.cycles
    c.samples = samples
    c.use_denoising = True
    try:
        c.denoiser = "OPTIX" if gpu else "OPENIMAGEDENOISE"
    except TypeError:
        c.denoiser = "OPENIMAGEDENOISE"
    if gpu:
        prefs = bpy.context.preferences.addons["cycles"].preferences
        for kind in ("OPTIX", "CUDA"):
            try:
                prefs.compute_device_type = kind
                prefs.get_devices()
                for d in prefs.devices:
                    d.use = d.type != "CPU"
                if any(d.use for d in prefs.devices):
                    c.device = "GPU"
                    break
            except TypeError:
                continue
    c.max_bounces = 6


def gltf_export(path, **overrides):
    """Unified single-clip GLB; only kwargs this Blender's exporter knows are passed."""
    kw = dict(filepath=str(path), export_format="GLB", use_selection=False, export_apply=True,
              export_yup=True, export_texcoords=True, export_normals=True, export_materials="EXPORT",
              export_cameras=False, export_lights=True, export_animations=True, export_animation_mode="SCENE",
              export_anim_scene_split_object=False, export_force_sampling=True, export_frame_range=True,
              export_bake_animation=False, export_optimize_animation_size=True, export_skins=False,
              export_image_format="JPEG", export_jpeg_quality=86, export_image_quality=86,
              export_extras=True, export_import_convert_lighting_mode="COMPAT", export_try_sparse_sk=False)
    kw.update(overrides)
    valid = set(bpy.ops.export_scene.gltf.get_rna_type().properties.keys())
    bpy.ops.export_scene.gltf(**{k: v for k, v in kw.items() if k in valid})
