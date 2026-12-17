"""Baked light probe: a 360-degree Cycles panorama of the set from where the actors stand, used by render_v12 as the
image-based light instead of the bare sky. It carries what a rasterizer cannot compute: bounce light / colour bleed
(warm brick, lamp-lit cobbles), sky occlusion by buildings and awnings, and emissive windows lighting the street.

Direct lights are made invisible to the probe camera and actors / rain / light cones are hidden while baking, so
nothing is counted twice (three.js still renders the lamps, sun and actors itself).
"""
from __future__ import annotations

import math
from pathlib import Path

import bpy  # type: ignore

HIDE_TAGS = ("v12_rain", "v12_vcone", "v12_puddle")


def bake(ctx, point, out: Path, res=(256, 128), samples=96):
    sc = bpy.context.scene
    keep = {"engine": sc.render.engine, "cam": sc.camera, "x": sc.render.resolution_x, "y": sc.render.resolution_y,
            "pct": sc.render.resolution_percentage, "fmt": sc.render.image_settings.file_format,
            "view": sc.view_settings.view_transform}
    hidden = []
    for o in sc.objects:
        root = o
        while root.parent is not None:
            root = root.parent
        if any(o.get(t) for t in HIDE_TAGS) or root.get("v12_actor") or o.get("v12_prop") or \
                (o.parent and o.parent.get("v12_prop")):
            if not o.hide_render:
                o.hide_render = True
                hidden.append(o)
    lights = [o for o in sc.objects if o.type == "LIGHT"]
    vis = {o.name: o.visible_camera for o in lights}
    for o in lights:
        o.visible_camera = False
    cd = bpy.data.cameras.new("probe_cam")
    cd.type = "PANO"
    try:
        cd.panorama_type = "EQUIRECTANGULAR"
    except (AttributeError, TypeError):
        cd.cycles.panorama_type = "EQUIRECTANGULAR"
    cam = bpy.data.objects.new("probe_cam", cd)
    sc.collection.objects.link(cam)
    cam.location = point
    cam.rotation_euler = (math.pi / 2, 0, math.pi / 2)           # image centre looks along -X, as Blender's world map
    from .blender_compat import setup_cycles
    setup_cycles(sc, samples=samples, gpu=True)
    sc.camera = cam
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = res[0], res[1], 100
    sc.render.image_settings.file_format = "OPEN_EXR"
    sc.view_settings.view_transform = "Standard"                  # EXR stays scene-linear regardless
    out.parent.mkdir(parents=True, exist_ok=True)
    sc.render.filepath = str(out)
    bpy.ops.render.render(write_still=True)
    bpy.data.objects.remove(cam)
    bpy.data.cameras.remove(cd)
    for o in hidden:
        o.hide_render = False
    for o in lights:
        o.visible_camera = vis[o.name]
    sc.camera = keep["cam"]
    try:
        sc.render.engine = keep["engine"]
    except TypeError:
        pass
    sc.render.resolution_x, sc.render.resolution_y = keep["x"], keep["y"]
    sc.render.resolution_percentage = keep["pct"]
    sc.render.image_settings.file_format = keep["fmt"]
    sc.view_settings.view_transform = keep["view"]
    return out
