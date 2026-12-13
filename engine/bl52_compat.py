"""Blender 5.2 LTS API shims for StudVerse V10 (import inside Blender only).

    setup_scene(scene)                          EEVEE, AgX Punchy, 30 fps, 1080x1920, 512 MB shadow pool
    bind_slotted_action(obj, action, track=None, blend="REPLACE", start=1)   5.x slotted actions (+ optional NLA strip)
    fcurves_of(id_or_action, obj=None)          channelbag fcurves (5.x) — replaces action.fcurves
    setup_compositor_nodes(scene)               scene.compositing_node_group (never scene.use_nodes/node_tree)
    add_movie_strip(scene, path, channel, frame)  VSE strip via scene.sequence_editor.strips (5.x)
"""
import bpy
from bpy_extras import anim_utils

FPS, RES = 30, (1080, 1920)


def setup_scene(sc, samples=32):
    sc.render.engine = "BLENDER_EEVEE"
    sc.render.fps, sc.render.fps_base = FPS, 1.0
    sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = *RES, 100
    sc.eevee.taa_render_samples = samples
    sc.eevee.shadow_pool_size = "512"
    sc.eevee.use_volumetric_shadows = False
    sc.eevee.use_raytracing = True               # screen-space GI/reflections: stops sky light washing interiors
    sc.view_settings.view_transform = "AgX"
    sc.view_settings.look = "AgX - Punchy"      # look enum is dynamic per view transform; assign directly
    return sc


def bind_slotted_action(obj, action, track=None, blend="REPLACE", start=1):
    """Assign `action` to `obj` through a 5.x action slot. With `track`, push it as an NLA strip instead
    (strip.action_slot set explicitly) using blend_type `blend` (REPLACE locomotion, COMBINE acting/idle)."""
    ad = obj.animation_data or obj.animation_data_create()
    slot = next((s for s in action.slots if s.target_id_type == "OBJECT"), None) or \
        action.slots.new(id_type="OBJECT", name=obj.name)
    if track is None:
        ad.action = action
        ad.action_slot = slot
        return slot
    tr = ad.nla_tracks.get(track) or ad.nla_tracks.new()
    tr.name = track
    strip = tr.strips.new(action.name, int(start), action)
    strip.action_slot = slot
    strip.blend_type = blend
    return strip


def fcurves_of(action, obj=None):
    """All fcurves of `action` for its first slot (or obj's slot). 5.x stores them in layers/strips/channelbags."""
    slot = (obj.animation_data.action_slot if obj and obj.animation_data else None) or \
        (action.slots[0] if action.slots else None)
    if slot is None:
        return []
    return list(anim_utils.action_ensure_channelbag_for_slot(action, slot).fcurves)


def find_fcurve(action, data_path, index=0, id_obj=None):
    """5.x replacement for action.fcurves.find(path, index=i); None when absent or action is None."""
    if action is None:
        return None
    return next((fc for fc in fcurves_of(action, id_obj) if fc.data_path == data_path and fc.array_index == index), None)


def set_constant_interp(action, obj=None):
    for fc in fcurves_of(action, obj):
        for k in fc.keyframe_points:
            k.interpolation = "CONSTANT"


def setup_compositor_nodes(sc, glare_threshold=2.2, glare_mix=-0.35, sat=1.18, value=1.02):
    """Blender 5.x compositor (scene.compositing_node_group): Render Layers -> Glare FOG_GLOW (only true
    emissives bloom) -> Hue/Sat (saturation lift) -> group output. Rebuilt on each call."""
    old = sc.compositing_node_group
    tree = bpy.data.node_groups.new(f"{sc.name}_Comp", "CompositorNodeTree")
    tree.interface.new_socket("Image", in_out="OUTPUT", socket_type="NodeSocketColor")
    rl = tree.nodes.new("CompositorNodeRLayers")
    glare = tree.nodes.new("CompositorNodeGlare")
    for sock, val in (("Type", "Fog Glow"), ("Threshold", glare_threshold), ("Strength", 1.0 + glare_mix)):
        if sock in glare.inputs:
            glare.inputs[sock].default_value = val
    for attr, val in (("glare_type", "FOG_GLOW"), ("threshold", glare_threshold), ("mix", glare_mix)):
        if hasattr(glare, attr):
            setattr(glare, attr, val)
    hs = tree.nodes.new("CompositorNodeHueSat")
    hs.inputs["Saturation"].default_value = sat
    hs.inputs["Value"].default_value = value
    out = tree.nodes.new("NodeGroupOutput")
    tree.links.new(rl.outputs["Image"], glare.inputs["Image"])
    tree.links.new(glare.outputs["Image"], hs.inputs["Image"])
    tree.links.new(hs.outputs["Image"], out.inputs[0])
    sc.compositing_node_group = tree
    if old and old.users == 0:
        bpy.data.node_groups.remove(old)
    return tree


def set_modifier_input(mod, name, value):
    """Geometry Nodes modifier input by socket *name* (5.x: mod.properties.inputs.<identifier>.value)."""
    sid = next(i.identifier for i in mod.node_group.interface.items_tree
               if getattr(i, "in_out", "") == "INPUT" and i.name == name)
    getattr(mod.properties.inputs, sid).value = value


def add_movie_strip(sc, path, channel=1, frame=1):
    se = sc.sequence_editor or sc.sequence_editor_create()
    coll = se.strips if hasattr(se, "strips") else se.sequences
    return coll.new_movie(name=bpy.path.basename(path), filepath=path, channel=channel, frame_start=frame)


def _selftest():
    sc = setup_scene(bpy.context.scene)
    assert sc.render.fps == 30 and sc.render.engine == "BLENDER_EEVEE" and sc.view_settings.look == "AgX - Punchy"
    bpy.ops.mesh.primitive_cube_add()
    ob = bpy.context.object
    act = bpy.data.actions.new("T")
    bind_slotted_action(ob, act)
    ob.location.x = 0; ob.keyframe_insert("location", frame=1)
    ob.location.x = 2; ob.keyframe_insert("location", frame=10)
    set_constant_interp(ob.animation_data.action, ob)
    fcs = fcurves_of(ob.animation_data.action, ob)
    assert find_fcurve(ob.animation_data.action, "location", 0, ob) and find_fcurve(None, "x") is None
    assert fcs and all(k.interpolation == "CONSTANT" for fc in fcs for k in fc.keyframe_points)
    act2 = bpy.data.actions.new("Wave")
    strip = bind_slotted_action(ob, act2, track="acting", blend="COMBINE", start=5)
    assert strip.blend_type == "COMBINE" and strip.action_slot is not None
    tree = setup_compositor_nodes(sc)
    assert sc.compositing_node_group == tree and any(n.bl_idname == "CompositorNodeHueSat" for n in tree.nodes)
    print("BL52_COMPAT_OK")


if __name__ == "__main__":
    _selftest()
