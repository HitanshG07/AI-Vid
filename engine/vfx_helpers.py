"""V7.4 lightweight cinema VFX (fast in Cycles + EEVEE, no volumetrics). Every object made here is tagged
ob["is_vfx"] = True, so qa_gate never treats it as a body part or a face occluder.

2D comic accents (camera-facing emissive cards, BACK-overshoot pop-in, parented to the actor):
    floating_hearts(arm, f0, f1)   music_notes(arm, f0, f1)   shock_marks(arm, f0, f1, kind="!"|"?")
    sparkle_burst(loc, f0, f1, color="#FFD700")
3D:
    god_ray_beam(start, end, radius_top, radius_bot, color, strength)   status_window(arm, title, lines, ...)
    shockwave_ring(loc, f0, f1, ...)   aura_glow(arm, f0, f1, ...)   rain_streaks_fast(bounds, count, ...)
    wet_ground_material()
Generated card textures are cached as PNGs in assets_cache/vfx/ (never packed).
"""
import math

import bpy

from .bl52_compat import fcurves_of, find_fcurve
from mathutils import Vector

from . import ROOT
from .rig_helpers import body_parts, forward, head_world
from . import world_helpers as world

VFX_DIR = ROOT / "blender_v7" / "assets_cache" / "vfx"


def _tag(ob):
    ob["is_vfx"] = True
    ob.visible_shadow = False
    return ob


def _hex(c):
    if isinstance(c, str):
        c = c.lstrip("#")
        return tuple(int(c[i:i + 2], 16) / 255 for i in (0, 2, 4))
    return tuple(c[:3])


def _link(ob):
    bpy.context.scene.collection.objects.link(ob)
    return _tag(ob)


# ---------------------------------------------------------------- card textures (numpy masks -> cached PNG)
def _card_png(kind, color, size=256):
    import numpy as np
    VFX_DIR.mkdir(parents=True, exist_ok=True)
    rgb = _hex(color)
    safe = {"!": "exclaim", "?": "question"}.get(kind, kind)              # Windows filenames: no ? or !
    path = VFX_DIR / f"{safe}_{''.join(f'{int(v * 255):02x}' for v in rgb)}.png"
    if path.exists():
        return str(path)
    y, x = np.mgrid[0:size, 0:size]
    u, v = (x / size - 0.5) * 2.4, (y / size - 0.5) * 2.4            # v up (row 0 = bottom)
    if kind == "heart":
        mask = (u ** 2 + (v * 1.15) ** 2 - 1) ** 3 - u ** 2 * (v * 1.15) ** 3 <= 0
    elif kind == "note":
        mask = ((u + 0.25) ** 2 / 0.16 + (v + 0.55) ** 2 / 0.09 <= 1) | ((np.abs(u - 0.08) < 0.08) & (v > -0.55) & (v < 0.85)) \
            | ((u > 0.08) & (u < 0.6) & (v > 0.55 - (u - 0.08) * 0.6) & (v < 0.85 - (u - 0.08) * 0.6))
    elif kind == "!":
        mask = ((np.abs(u) < 0.2) & (v > -0.25) & (v < 1.05)) | (u ** 2 + (v + 0.75) ** 2 < 0.05)
    elif kind == "?":
        r = np.hypot(u, v - 0.45)
        mask = ((r > 0.32) & (r < 0.58) & ((v > 0.45) | (u > 0))) | ((np.abs(u) < 0.13) & (v > -0.35) & (v < 0.0)) \
            | (u ** 2 + (v + 0.75) ** 2 < 0.04)
    else:                                                               # sparkle: 4-point star
        mask = np.abs(u) ** 0.5 + np.abs(v) ** 0.5 < 1.0
    img = np.zeros((size, size, 4), dtype=np.float32)
    # dark outline (dilated mask) under the coloured fill, comic style
    pad = np.zeros_like(mask)
    for dx in (-6, 0, 6):
        for dy in (-6, 0, 6):
            pad |= np.roll(np.roll(mask, dx, axis=1), dy, axis=0)
    img[pad] = (0.06, 0.05, 0.10, 1.0)
    img[mask] = (*rgb, 1.0)
    bi = bpy.data.images.new(f"_vfx_{kind}", width=size, height=size, alpha=True)
    bi.pixels.foreach_set(img.ravel())
    bi.filepath_raw, bi.file_format = str(path), "PNG"
    bi.save()
    bpy.data.images.remove(bi)
    return str(path)


def _card_material(name, png, strength=2.5):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    tex = nt.nodes.new("ShaderNodeTexImage")
    tex.image = bpy.data.images.load(png, check_existing=True)
    em, tr = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeBsdfTransparent")
    mix, out = nt.nodes.new("ShaderNodeMixShader"), nt.nodes.new("ShaderNodeOutputMaterial")
    em.inputs["Strength"].default_value = strength
    nt.links.new(tex.outputs["Color"], em.inputs["Color"])
    nt.links.new(tex.outputs["Alpha"], mix.inputs[0])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


def _active_cam(frame):
    sc = bpy.context.scene
    ms = sorted((m for m in sc.timeline_markers if m.camera and m.frame <= frame), key=lambda m: m.frame)
    return ms[-1].camera if ms else sc.camera


def _card(name, kind, color, size, loc, f0, f1, rise=0.6, delay=0, parent=None):
    """Camera-facing emissive card: BACK-overshoot pop-in at f0 + delay, gentle rise, pop-out at f1."""
    me = bpy.data.meshes.new(name)
    h = size / 2
    me.from_pydata([(-h, 0, -h), (h, 0, -h), (h, 0, h), (-h, 0, h)], [], [(0, 1, 2, 3)])
    uv = me.uv_layers.new()
    for loop, co in zip(uv.data, ((0, 0), (1, 0), (1, 1), (0, 1))):
        loop.uv = co
    me.materials.append(_card_material(f"{name}_mat", _card_png(kind, color)))
    ob = _link(bpy.data.objects.new(name, me))
    ob.location = loc
    cam = _active_cam(f0)
    if cam:
        c = ob.constraints.new("TRACK_TO")
        c.target, c.track_axis, c.up_axis = cam, "TRACK_NEGATIVE_Y", "UP_Z"
    a = f0 + delay
    for fr, sc_ in ((a - 1, 0.0), (a, 0.05), (a + 4, 1.0), (max(a + 5, f1 - 4), 1.0), (f1, 0.0)):
        ob.scale = (sc_,) * 3
        ob.keyframe_insert("scale", frame=fr)
    for fr, dz in ((a, 0.0), (f1, rise)):
        ob.location = Vector(loc) + Vector((0, 0, dz))
        ob.keyframe_insert("location", index=2, frame=fr)
    for fc in fcurves_of(ob.animation_data.action):
        for k in fc.keyframe_points:
            if fc.data_path == "scale" and int(k.co.x) == a:
                k.interpolation, k.easing, k.back = "BACK", "EASE_OUT", 2.0
    if parent is not None:
        bpy.context.view_layer.update()
        mw = ob.matrix_world.copy()
        ob.parent = parent
        ob.matrix_parent_inverse = parent.matrix_world.inverted()
        ob.matrix_world = mw
    return ob


def _beside_head(arm, side=0.45, up=0.9):
    h, f = head_world(arm), forward(arm)
    right = Vector((f.y, -f.x, 0))
    return h + right * side + Vector((0, 0, up)) + f * 0.3


def floating_hearts(arm, f0, f1, color="#FF4F8B", count=3):
    """Little hearts pop beside the head and float up (crush / love beats)."""
    return [_card(f"{arm.name}_heart{i}", "heart", color, 0.45 - 0.06 * i,       # hug the crown: stays in 9:16 close-ups
                  _beside_head(arm, 0.30 + 0.22 * i, 0.85 + 0.25 * (i % 2)), f0, f1, rise=0.5, delay=i * 4, parent=arm)
            for i in range(count)]


def music_notes(arm, f0, f1, color="#3A86FF", count=2):
    """Music notes bob up beside the head (humming / happy / dancing)."""
    return [_card(f"{arm.name}_note{i}", "note", color, 0.42, _beside_head(arm, -0.32 - 0.22 * i, 0.85 + 0.25 * i),
                  f0, f1, rise=0.7, delay=i * 5, parent=arm) for i in range(count)]


def shock_marks(arm, f0, f1, kind="!", color=None):
    """Big '!' (shock) or '?' (confusion) pops above the head with a BACK overshoot."""
    color = color or ("#FF3B30" if kind == "!" else "#FFD60A")
    return _card(f"{arm.name}_mark", kind, color, 0.62, _beside_head(arm, 0.25, 1.15), f0, f1, rise=0.12, parent=arm)


def sparkle_burst(loc, f0, f1, color="#FFD700", count=6, radius=1.4):
    """Sparkles burst outward from loc (reveal / magic / win)."""
    out = []
    for i in range(count):
        a = 2 * math.pi * i / count
        ob = _card(f"Sparkle_{f0}_{i}", "sparkle", color, 0.42, Vector(loc), f0, f1, rise=0.0, delay=i % 2)
        for fr, r in ((f0, 0.2), (f1, radius)):
            ob.location = Vector(loc) + Vector((math.cos(a) * r, 0.0, math.sin(a) * r))
            ob.keyframe_insert("location", frame=fr)
        out.append(ob)
    return out


# ---------------------------------------------------------------- 3D VFX
def _glow_material(name, color, strength, transparency=0.6):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    em, tr = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeBsdfTransparent")
    mix, out = nt.nodes.new("ShaderNodeMixShader"), nt.nodes.new("ShaderNodeOutputMaterial")
    em.inputs["Color"].default_value = (*_hex(color), 1)
    em.inputs["Strength"].default_value = strength
    mix.inputs[0].default_value = 1.0 - transparency
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    return m


def god_ray_beam(start, end, radius_top=0.6, radius_bot=2.2, color="#FFE8A3", strength=0.35, name="GodRay"):
    """Soft translucent light cone from start (narrow, e.g. a window/sky) to end (wide, on the hero)."""
    import bmesh
    s, e = Vector(start), Vector(end)
    axis = e - s
    bm = bmesh.new()
    bmesh.ops.create_cone(bm, cap_ends=False, segments=24, radius1=radius_top, radius2=radius_bot, depth=axis.length)
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    for p in me.polygons:
        p.use_smooth = True
    me.materials.append(_glow_material(f"{name}_mat", color, strength * 10, transparency=0.88))
    ob = _link(bpy.data.objects.new(name, me))
    ob.location = (s + e) / 2
    ob.rotation_euler = axis.to_track_quat("-Z", "Y").to_euler()       # cone radius1 at -Z end = start
    return ob


def _emissive_mat(name, color, strength):
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*_hex(color), 1)
    b.inputs["Emission Color"].default_value = (*_hex(color), 1)
    b.inputs["Emission Strength"].default_value = strength
    return m


def _text(name, body, size, color, strength, parent, loc, align="LEFT"):
    cu = bpy.data.curves.new(name, type="FONT")
    cu.body, cu.size, cu.align_x = body, size, align
    cu.extrude = 0.004
    ob = _link(bpy.data.objects.new(name, cu))
    ob.data.materials.append(_emissive_mat(f"{name}_mat", color, strength))
    ob.parent = parent
    ob.location = loc
    ob.rotation_euler = (math.radians(90), 0, 0)                       # text plane = panel's XZ plane
    return ob


def status_window(arm, title, lines, color="#4CC9F0", f0=0, f1=48, width=2.6, height=1.7, side=1.0):
    """Glowing arched holographic UI panel beside/in front of a character (never over the face) with vector-sharp
    native FONT text (title + lines) and a BACK pop-in / pop-out. Returns the panel; text objects are its children."""
    import bmesh
    name = f"{arm.name}_Status"
    bm = bmesh.new()
    seg = 16
    verts = []
    for i in range(seg + 1):                                           # gently arched (curved toward the viewer)
        t = i / seg - 0.5
        x, y = t * width, -0.25 * (1 - (2 * t) ** 2)
        verts.append((bm.verts.new((x, y, -height / 2)), bm.verts.new((x, y, height / 2))))
    for i in range(seg):
        bm.faces.new((verts[i][0], verts[i + 1][0], verts[i + 1][1], verts[i][1]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    me.materials.append(_glow_material(f"{name}_mat", color, 1.6, transparency=0.55))
    panel = _link(bpy.data.objects.new(name, me))
    h, f = head_world(arm), forward(arm)
    right = Vector((f.y, -f.x, 0))
    panel.location = h + f * 1.6 + right * side * 1.70 + Vector((0, 0, 0.1))   # clear of hair/ears
    cam = _active_cam(f0)                                              # readable side (-Y) faces the shot camera
    look = (cam.matrix_world.translation - panel.location) if cam else f
    panel.rotation_euler = (0, 0, math.atan2(look.x, -look.y))
    edge = _emissive_mat(f"{name}_edge", "#FFFFFF", 4.0)
    for z in (-height / 2, height / 2):
        bar = world._box(f"{name}_bar{int(z > 0)}", (0, -0.3, z), (width, 0.03, 0.05), edge, parent=panel)
        _tag(bar)
    fit = lambda txt, big: min(big, (width - 0.3) / (0.62 * max(1, len(txt))))   # never overflow the panel
    _text(f"{name}_title", title.upper(), fit(title, 0.26), "#FFFFFF", 5.0, panel, (-width / 2 + 0.15, -0.3, height / 2 - 0.42))
    for i, line in enumerate(lines[:4]):
        _text(f"{name}_l{i}", line, fit(line, 0.17), "#E8FBFF", 3.0, panel, (-width / 2 + 0.18, -0.3, height / 2 - 0.75 - i * 0.26))
    for fr, s in ((f0 - 1, 0.0), (f0, 0.05), (f0 + 5, 1.0), (max(f0 + 6, f1 - 4), 1.0), (f1, 0.0)):
        panel.scale = (s, s, s)
        panel.keyframe_insert("scale", frame=fr)
    for fc in fcurves_of(panel.animation_data.action):
        for k in fc.keyframe_points:
            if int(k.co.x) == f0:
                k.interpolation, k.easing, k.back = "BACK", "EASE_OUT", 1.6
    return panel


def shockwave_ring(loc, f0, f1, color="#FFD700", max_radius=8.0, name="Shockwave"):
    """Flat glowing ring expanding from loc and fading (impacts, power-ups, reveals)."""
    import bmesh
    bm = bmesh.new()
    seg = 48
    outer, inner = [], []
    for i in range(seg):
        a = 2 * math.pi * i / seg
        outer.append(bm.verts.new((math.cos(a), math.sin(a), 0)))
        inner.append(bm.verts.new((0.86 * math.cos(a), 0.86 * math.sin(a), 0)))
    for i in range(seg):
        j = (i + 1) % seg
        bm.faces.new((inner[i], outer[i], outer[j], inner[j]))
    me = bpy.data.meshes.new(name)
    bm.to_mesh(me)
    bm.free()
    mat = _glow_material(f"{name}_mat", color, 6.0, transparency=0.2)
    me.materials.append(mat)
    ob = _link(bpy.data.objects.new(name, me))
    ob.location = Vector(loc) + Vector((0, 0, 0.08))
    em = next(n for n in mat.node_tree.nodes if n.type == "EMISSION")
    for fr, r, s in ((f0 - 1, 0.0, 0.0), (f0, 0.3, 6.0), (f1, max_radius, 0.0)):
        ob.scale = (r, r, 1)
        ob.keyframe_insert("scale", frame=fr)
        em.inputs["Strength"].default_value = s
        em.inputs["Strength"].keyframe_insert("default_value", frame=fr)
    return ob


def _rim_material(name, color, strength):
    """V7.4.3 silhouette-only glow: Layer Weight Facing -> fully transparent where the shell faces the camera,
    bright emission only at grazing edges, so the clothes underneath keep their true colour."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    nt = m.node_tree
    nt.nodes.clear()
    lw, ramp = nt.nodes.new("ShaderNodeLayerWeight"), nt.nodes.new("ShaderNodeValToRGB")
    em, tr = nt.nodes.new("ShaderNodeEmission"), nt.nodes.new("ShaderNodeBsdfTransparent")
    mix, out = nt.nodes.new("ShaderNodeMixShader"), nt.nodes.new("ShaderNodeOutputMaterial")
    lw.inputs["Blend"].default_value = 0.5
    ramp.color_ramp.elements[0].position, ramp.color_ramp.elements[1].position = 0.55, 0.9
    em.inputs["Color"].default_value = (*_hex(color), 1)
    em.inputs["Strength"].default_value = strength
    nt.links.new(lw.outputs["Facing"], ramp.inputs["Fac"])
    nt.links.new(ramp.outputs["Color"], mix.inputs[0])
    nt.links.new(tr.outputs[0], mix.inputs[1])
    nt.links.new(em.outputs[0], mix.inputs[2])
    nt.links.new(mix.outputs[0], out.inputs["Surface"])
    m.surface_render_method = "BLENDED"
    return m


def aura_glow(arm, f0, f1, color="#FFD700", thickness=0.09, strength=5.0):
    """Inflated glowing shell (V7.4.3: transparent centre, gold rim on the silhouette only) around every body part (copies follow the pose via their armature
    modifier + a Displace push). Visible only f0..f1, with a soft pulse."""
    mat = _rim_material(f"{arm.name}_aura_mat", color, strength)
    out = []
    for p in body_parts(arm):
        if p.get("is_vfx") or "Hair" in p.name or "SkullCap" in p.name:
            continue
        ob = p.copy()
        ob.name = f"{arm.name}_Aura_{len(out)}"
        for col in p.users_collection:
            col.objects.link(ob)
        _tag(ob)
        for slot in ob.material_slots:
            slot.link, slot.material = "OBJECT", mat
        if ob.animation_data:                              # copied rig parts carry visibility drivers that beat keys
            for dp in ("hide_render", "hide_viewport"):
                ob.driver_remove(dp)
        d = ob.modifiers.new("AuraPush", "DISPLACE")
        d.strength, d.mid_level = thickness, 0.0
        for fr, hide in ((0, True), (f0, False), (f1, True)):
            ob.hide_render = ob.hide_viewport = hide
            ob.keyframe_insert("hide_render", frame=fr)
            ob.keyframe_insert("hide_viewport", frame=fr)
        out.append(ob)
    em = next(n for n in mat.node_tree.nodes if n.type == "EMISSION")
    fr, hi = f0, True
    while fr <= f1:
        em.inputs["Strength"].default_value = strength * (1.0 if hi else 0.55)
        em.inputs["Strength"].keyframe_insert("default_value", frame=fr)
        fr += 8
        hi = not hi
    return out


def rain_streaks_fast(bounds, count=220, freeze_at_frame=None, cams=None, name="Rain"):
    """Instanced thin translucent rain streaks (ONE Geometry Nodes object) via world.drift_particles_fast."""
    mat = _glow_material(f"{name}_mat", (0.78, 0.86, 1.0), 0.8, transparency=0.7)
    em = world.drift_particles_fast(name, bounds, count=count, material=mat, radius_range=(0.018, 0.028),
                                    cam_clearance=2.0, mode="rain", freeze_at_frame=freeze_at_frame, cams=cams)
    return _tag(em)


def wet_ground_material(color=(0.18, 0.19, 0.22), name="WetGround"):
    """Glossy wet street (Roughness 0.18) for rain scenes: puddle-bright reflections without extra geometry."""
    m = bpy.data.materials.new(name)
    m.use_nodes = True
    b = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    b.inputs["Base Color"].default_value = (*color[:3], 1)
    b.inputs["Roughness"].default_value = 0.18
    return m
