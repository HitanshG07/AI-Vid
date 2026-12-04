"""V7.4 engine checks (run inside Blender):
    blender -b --factory-startup --python-exit-code 1 --python v74_check.py
RTX 4060 Cycles profile + EEVEE switch | compositor bloom/sat wiring | 45 deg fill + new moods |
drift_particles_fast = 2 objects + camera clearance | zone hiding | VFX helpers (gate 0, is_vfx) |
add_orbit no key on cuts + floor clamp | girl_long uniform tint + snug skull cap | pose BACK easing. Prints V74_OK."""
import json
import math
import os
import sys
import time

import bpy
from mathutils import Vector

V7 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, V7)
from engine import camera_helpers as cam, lighting_helpers as lit, qa_gate, rig_helpers as rig, vfx_helpers as vfx  # noqa: E402
from engine import world_helpers as world  # noqa: E402

bpy.ops.wm.read_factory_settings(use_empty=True)
report = {}

# 1. render profile
sc = lit.setup_scene(duration_sec=4.0, samples=16, name="v74_check")
if sc.render.engine == "CYCLES":
    c = sc.cycles
    assert sc.render.use_persistent_data and c.use_adaptive_sampling and abs(c.adaptive_threshold - 0.05) < 1e-6
    assert (c.max_bounces, c.diffuse_bounces, c.glossy_bounces, c.transmission_bounces, c.volume_bounces) == (2, 1, 1, 0, 0)
    assert c.transparent_max_bounces == 4 and not c.caustics_reflective and not c.caustics_refractive
    assert abs(c.sample_clamp_indirect - 3.0) < 1e-6 and c.denoiser == "OPTIX" and not c.use_animated_seed
report["engine"] = sc.render.engine
assert not sc.render.use_motion_blur
# 2. compositor: Render Layers -> Glare(FOG_GLOW) -> Hue/Sat -> Composite
nt = sc.node_tree
assert sc.use_nodes
glare = next(n for n in nt.nodes if n.type == "GLARE")
hs = next(n for n in nt.nodes if n.type == "HUE_SAT")
comp = next(n for n in nt.nodes if n.type == "COMPOSITE")
assert glare.glare_type == "FOG_GLOW" and abs(hs.inputs["Saturation"].default_value - 1.18) < 1e-6
assert hs.outputs["Image"].links[0].to_node == comp and glare.outputs["Image"].links[0].to_node == hs
lit.setup_scene(duration_sec=4.0, samples=8, engine="EEVEE")
assert sc.render.engine == "BLENDER_EEVEE_NEXT" and sc.eevee.taa_render_samples == 8 and sc.eevee.use_shadows
assert sc.view_settings.look == "AgX - Punchy" and any(n.type == "GLARE" for n in sc.node_tree.nodes)
lit.setup_scene(duration_sec=4.0, samples=16)                     # back to the Cycles default
assert {"sunny_vibrant", "magical_night"} <= set(lit.MOODS)
lit.mood("sunny_vibrant")

# 3. 45 deg sculpted fill
a = rig.spawn_rig("Mia", "Blocky", location=(0, 0, 0))
fill = lit.attach_character_fill_light(a)
to = fill.matrix_world.translation - rig.head_world(a)
to.z = 0
ang = math.degrees(rig.forward(a).angle(to.normalized()))
assert 40 < ang < 50 and not fill.data.use_shadow, ang

# 4. girl_long: uniform tint over every slot + snug skull cap, face clear
hair = rig.attach_hair(a, "girl_long", color_tint=(0.22, 0.12, 0.06), inner_fill=True)
assert all(s.material and s.material.get("hair_tint") for s in hair.material_slots), [s.material for s in hair.material_slots]
cap = next(o for o in a.children_recursive if o.name.endswith("_SkullCap"))
hlo, hhi = rig._head_bounds(a)
size = hhi - hlo
inv = a.matrix_world.inverted()
pts = [inv @ cap.matrix_world @ v.co for v in cap.data.vertices]
c0 = (hlo + hhi) / 2
gap = max(((p - c0).length for p in pts)) - 0.5 * max(size)          # snug: dome within ~10 % of the head
assert gap < 0.15 * max(size), gap
assert max(p.y for p in pts if p.z < c0.z + 0.25 * size.z) < c0.y + 0.15 * size.y     # never over the face
assert rig.hair_blocks_face(a, hair) == 0 and cap.parent_bone == "Head"
report["cap_gap"] = round(gap, 3)
# V7.4.2: chest clearance moves ONLY hanging front strands; crown/back/top vertices stay anchored on the head
to_rig = inv @ hair.matrix_world
jaw = hlo.z
before = [(to_rig @ v.co).copy() for v in hair.data.vertices]
push = rig.hair_chest_clear(a, hair)
after = [to_rig @ v.co for v in hair.data.vertices]
assert all((b_ - a_).length < 1e-6 for b_, a_ in zip(before, after) if b_.z >= jaw), "crown moved"
moved = sum(1 for b_, a_ in zip(before, after) if (b_ - a_).length > 1e-6)
assert (push == 0 and moved == 0) or (push > 0 and moved > 0), (push, moved)
report["hair_push"], report["hair_moved_verts"] = push, moved

# 5. BACK easing + anticipation
rig.pose(a, 10, bones=rig.REST_ARMS)
rig.pose(a, 22, bones={"Upperarm.R": (80, 0, 0)}, easing="BACK", anticipation=True)
fc = a.animation_data.action.fcurves.find('pose.bones["Upperarm.R"].rotation_euler', index=0)
assert any(int(k.co.x) == 19 and k.interpolation == "BACK" for k in fc.keyframe_points)   # segment INTO frame 22
dip = next(k for k in fc.keyframe_points if int(k.co.x) == 19)
assert math.degrees(dip.co.y) < 3, math.degrees(dip.co.y)          # counter-dip goes the other way first
rig.pose(a, 40, bones=rig.REST_ARMS)

# 6. cameras: orbit keys only inside the shot, floor clamp everywhere
b = rig.spawn_rig("Leo", "Blocky", location=(4, 0, 0), facing_deg=180)
c1, c2, c3 = cam.make_camera("CAM_1"), cam.make_camera("CAM_2"), cam.make_camera("CAM_3")
cam.frame_shot(c1, a, "closeup")
cam.add_orbit(c2, (2, 0, 2.5), 32, 64, radius=9, height=1.5, start_deg=-60, end_deg=60)
cam.add_low_angle(c3, a, 64, 95)
cam.cut_to(c1, 0)
cam.cut_to(c2, 32)
cam.cut_to(c3, 64)
cam.assert_no_key_on_cuts()
c4 = cam.make_camera("CAM_dig")
c4.location = (0, -8, -3)
cam.add_dolly(c4, 0, 20, delta_dist=2.0, mode="out")
assert min(cam.min_cam_z(cx, 0, 95) for cx in (c2, c3, c4)) >= cam.CAM_MIN_Z - 1e-6
cam.follow_actor_face(c1, a, 0, 31)
bpy.data.objects.remove(c4)

# 7. instanced particles: <= 2 objects, clearance held, freeze works
n0 = len(bpy.data.objects)
t = time.time()
em = world.drift_particles_fast("Leaves", ((-12, -12, 0.5), (12, 12, 12)), count=300, mode="leaves", freeze_at_frame=60)
report["particles_build_s"] = round(time.time() - t, 2)
assert len(bpy.data.objects) - n0 == 2, len(bpy.data.objects) - n0
assert em["particle_points"] > 100 and world.particles_clear_of_cams(em, 3.5)
fcz = em.animation_data.action.fcurves.find("location", index=2)
assert abs(fcz.evaluate(60) - fcz.evaluate(90)) < 1e-6                # time-stop holds mid-air
dg = bpy.context.evaluated_depsgraph_get()
inst = sum(1 for i in dg.object_instances if i.is_instance and i.parent and i.parent.name == em.name)
assert inst == em["particle_points"], (inst, em["particle_points"])

# 8. zone hiding
za, zb = bpy.data.collections.new("ZoneStreet"), bpy.data.collections.new("ZoneShop")
for i, z in enumerate((za, zb)):
    sc.collection.children.link(z)
    ob = world._box(f"ZoneProp{i}", (30 + i * 4, 30, 1), (1, 1, 1), world._mat("ZoneMat", (0.5, 0.5, 0.5)))
    sc.collection.objects.unlink(ob)
    z.objects.link(ob)
world.hide_inactive_zones({"street": za, "shop": zb}, [(0, 31, "street"), (32, 63, "shop"), (64, 95, "street+shop")])
sa, sb = za.objects[0], zb.objects[0]
sc.frame_set(10); assert not sa.hide_render and sb.hide_render
sc.frame_set(40); assert sa.hide_render and not sb.hide_render
sc.frame_set(70); assert not sa.hide_render and not sb.hide_render

# 9. VFX: all tagged, gate stays 0 even with an aura on + beam/panel in front of faces
before = set(bpy.data.objects)
vfx.floating_hearts(a, 4, 40)
vfx.music_notes(b, 4, 40)
vfx.shock_marks(b, 10, 40, "?")
vfx.sparkle_burst((2, 0, 3), 20, 40)
vfx.god_ray_beam((0, 0, 14), (0, 0, 0), 0.6, 2.4)
panel = vfx.status_window(a, "Level Up", ["STR +5", "LUCK +99"], f0=6, f1=60)
vfx.shockwave_ring((2, 0, 0), 30, 50)
vfx.aura_glow(a, 0, 95)
rain = vfx.rain_streaks_fast(((-10, -10, 0), (10, 10, 14)), count=150)
new = [o for o in bpy.data.objects if o not in before]
assert all(o.get("is_vfx") for o in new if not o.name.endswith("_proto")), [o.name for o in new if not o.get("is_vfx")]
texts = [o for o in panel.children if o.type == "FONT"]
assert len(texts) == 3 and all(o.data.body for o in texts)
issues = qa_gate.check(step=4)
assert not issues, qa_gate.summarize(issues)[:6]
world.assert_nothing_packed()
report["vfx_objects"] = len(new)
print("V74_OK", json.dumps(report))
