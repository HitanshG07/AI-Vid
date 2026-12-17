"""Rain (3 falling layers), reflective puddles, volumetric light cones. glTF-native: rain falls by animated
object translation over a vertically tiled streak volume (seamless loop). Rain never casts shadows."""
from __future__ import annotations

import math
import random

import bmesh  # type: ignore
import bpy  # type: ignore

from .blender_compat import set_interp
from .set_dressing_kit import flat

# name: (streak count, streak length, width, fall speed studs/s, alpha, volume half-depth band (y0, y1))
RAIN_LAYERS = {
    "rain_near": (1400, 1.5, 0.014, 42.0, 0.45, (-16.0, -3.0)),
    "rain_mid": (3000, 1.25, 0.012, 36.0, 0.38, (-3.0, 10.0)),
    "rain_far": (3600, 1.05, 0.012, 30.0, 0.28, (10.0, 34.0)),
}
RAIN_H = 24.0            # tile height (studs); the layer holds 2 stacked tiles and drops one tile per cycle


def rain(coll, x0, x1, frames, fps=30, exclude=(), seed=11, z0=0.0):
    """exclude: list of (xmin, xmax, ymin, ymax, z_roof) boxes where no rain falls (shelters, awnings)."""
    rnd = random.Random(seed)
    out = []
    for name, (count, ln, w, speed, alpha, (ya, yb)) in RAIN_LAYERS.items():
        bm = bmesh.new()
        uv = bm.loops.layers.uv.new("UVMap")
        placed = 0
        while placed < count:
            x, y = rnd.uniform(x0, x1), rnd.uniform(ya, yb)
            z = rnd.uniform(0, RAIN_H)
            if any(a <= x <= b and c <= y <= d for a, b, c, d, _roof in exclude):   # whole column: layer falls
                continue
            placed += 1
            for tile in (0, 1):
                zz = z0 + z + tile * RAIN_H
                a = rnd.uniform(0, math.pi)
                dx, dy = math.cos(a) * w, math.sin(a) * w
                vs = [bm.verts.new((x - dx, y - dy, zz)), bm.verts.new((x + dx, y + dy, zz)),
                      bm.verts.new((x + dx + 0.08, y + dy, zz + ln)), bm.verts.new((x - dx + 0.08, y - dy, zz + ln))]
                f = bm.faces.new(vs)
                for l, c in zip(f.loops, ((0, 0), (1, 0), (1, 1), (0, 1))):
                    l[uv].uv = c
        me = bpy.data.meshes.new(name)
        bm.to_mesh(me)
        bm.free()
        mat = flat(f"M_{name}", (0.78, 0.84, 0.92), rough=0.2, alpha=alpha, emit=(0.6, 0.66, 0.75), strength=0.35)
        mat.use_backface_culling = False
        me.materials.append(mat)
        ob = bpy.data.objects.new(name, me)
        coll.objects.link(ob)
        ob.visible_shadow = False                        # rain never casts shadows
        ob["v12_rain"] = True
        period = max(2, int(round(RAIN_H / speed * fps)))
        for c in range(0, frames // period + 2):
            f0 = c * period
            ob.location = (0, 0, 0)
            ob.keyframe_insert("location", index=2, frame=f0)
            ob.location = (0, 0, -RAIN_H * (period - 1) / period)
            ob.keyframe_insert("location", index=2, frame=f0 + period - 1)
        set_interp(ob, "location", "LINEAR")
        out.append(ob)
    return out


def puddles(coll, spots, seed=5):
    """spots: [(x, y, z, radius)]. Irregular mirror-dark discs just above the ground."""
    rnd = random.Random(seed)
    mat = flat("M_puddle", (0.03, 0.035, 0.045), rough=0.04, metal=0.0)
    out = []
    for i, (x, y, z, r) in enumerate(spots):
        bm = bmesh.new()
        c = bm.verts.new((0, 0, 0))
        ring = []
        for k in range(20):
            a = 2 * math.pi * k / 20
            rr = r * (0.75 + 0.35 * rnd.random()) * (1.0 + 0.4 * math.cos(a * 2 + i))
            ring.append(bm.verts.new((rr * math.cos(a), rr * 0.7 * math.sin(a), 0)))
        for k in range(20):
            bm.faces.new((c, ring[k], ring[(k + 1) % 20]))
        uv = bm.loops.layers.uv.new("UVMap")
        for f in bm.faces:
            for l in f.loops:
                l[uv].uv = (l.vert.co.x / 4 + 0.5, l.vert.co.y / 4 + 0.5)
        me = bpy.data.meshes.new(f"puddle_{i}")
        bm.to_mesh(me)
        bm.free()
        me.materials.append(mat)
        ob = bpy.data.objects.new(f"puddle_{i}", me)
        coll.objects.link(ob)
        ob.location = (x, y, z + 0.012)
        ob["v12_puddle"] = True
        out.append(ob)
    return out


def light_cone(coll, name, apex, height, radius, color=(1.0, 0.8, 0.5)):
    """Open cone under a lamp. Exported as an alpha-blended emissive mesh named vcone_*; the renderer swaps in an
    additive soft-falloff shader (fades with height and at grazing angles)."""
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=False, segments=24, radius1=radius, radius2=0.25, depth=height)
    uv = bm.loops.layers.uv.new("UVMap")
    for f in bm.faces:
        for l in f.loops:
            l[uv].uv = (0.5, (l.vert.co.z + height / 2) / height)
    me = bpy.data.meshes.new(f"vcone_{name}")
    bm.to_mesh(me)
    bm.free()
    mat = flat(f"M_vcone_{name}", color, emit=color, strength=0.6, alpha=0.06)
    mat.use_backface_culling = False
    me.materials.append(mat)
    ob = bpy.data.objects.new(f"vcone_{name}", me)
    coll.objects.link(ob)
    ob.location = (apex[0], apex[1], apex[2] - height / 2)
    ob.visible_shadow = False
    ob["v12_vcone"] = list(color)
    return ob
