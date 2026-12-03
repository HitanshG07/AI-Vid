"""V7.3 engine checks (run inside Blender):
    blender -b --factory-startup --python-exit-code 1 --python v73_check.py
acting presets pass the QA gate (no clipping / sinking / floating) | living camera never keys a cut frame |
dolly/track/ots geometry | impact bump settles | emotion-locked lip-sync | ceiling+floor cover every frustum |
2D emotion decals registered | long-hair chest nudge. Prints V73_OK."""
import json
import os
import sys
import tempfile

import bpy
from mathutils import Vector

V7 = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, V7)
from engine import camera_helpers as cam, lighting_helpers as lit, qa_gate, rig_helpers as rig, world_helpers as world  # noqa: E402

bpy.ops.wm.read_factory_settings(use_empty=True)
sc = lit.setup_scene(duration_sec=12.0, samples=4, name="v73_check")
assert sc.view_settings.look in ("AgX - Punchy", "AgX - Medium High Contrast"), sc.view_settings.look
report = {"engine": sc.render.engine}

# 1. every acting preset on its own actor, spread out so rig-to-rig never interferes; the gate must stay at 0
acts = {
    "Cross": lambda a: rig.animate_cross_arms(a, 0, 40),
    "Crouch": lambda a: rig.animate_crouch_pickup(a, 0, 40),
    "Fall": lambda a: rig.animate_fall_flat(a, 0, 40),
    "Sit": lambda a: rig.animate_sit_floor(a, 0, 40),
    "Lie": lambda a: rig.animate_lie_down(a, 0, 40),
    "Desk": lambda a: rig.animate_head_on_desk(a, 0, 40),
    "Peek": lambda a: rig.animate_peek_window(a, 0, 40),
    "Lean": lambda a: rig.animate_lean_shoulder(a, 0, 40),
    "Run": lambda a: rig.animate_panic_run(a, 0, 40, (a.location.x, 0), (a.location.x, 10)),
    "Crawl": lambda a: rig.animate_crawl(a, 0, 40, (a.location.x, 0), (a.location.x, 6)),
    "Idle": lambda a: rig.animate_idle_talk(a, 0, 120, speaking=False),
}
actors = {}
for i, (name, fn) in enumerate(acts.items()):
    a = rig.spawn_rig(name, "Blocky", location=(i * 20.0, 0, 0))
    fn(a)
    actors[name] = a
bpy.ops.mesh.primitive_cube_add(size=0.4, location=(actors["Crouch"].location.x + 0.4, 1.4, 0.2))
bottle = bpy.context.active_object
bottle.name = "Bottle"
b2 = rig.spawn_rig("Drinker", "Blocky", location=(-20.0, 0, 0))
rig.animate_drink_prop(b2, bottle, 2, 40)
assert bottle.constraints[0].type == "COPY_LOCATION" and not bottle.hide_render
sc.frame_set(20)                                         # the bottle is IN the visible hand mid-sip
grip = rig.part(b2, "Right Arm")
dg = bpy.context.evaluated_depsgraph_get()
ev = grip.evaluated_get(dg); me = ev.to_mesh()
gi = grip.vertex_groups["PropGrip"].index
pts = [ev.matrix_world @ v.co for v in me.vertices if any(g.group == gi for g in v.groups)]
ev.to_mesh_clear()
centre = sum(pts, Vector()) / len(pts)
assert (bottle.matrix_world.translation - centre).length < 0.05, (bottle.matrix_world.translation, centre)
issues = qa_gate.check(step=4, occlusion=False)
assert not issues, qa_gate.summarize(issues)[:8]
# the faceplant really lies flat, and the listener idle never freezes (keys every ~1 s)
sc.frame_set(40)
assert abs(abs(actors["Fall"].matrix_world.to_euler().x) - 1.5708) < 0.1
assert abs(rig._min_z(actors["Lie"], 40)) < 0.05 and abs(rig._min_z(actors["Fall"], 40)) < 0.05
idle_keys = {int(k.co.x) for fc in actors["Idle"].animation_data.action.fcurves for k in fc.keyframe_points}
assert len(idle_keys) >= 5, idle_keys
report["acts"] = len(acts) + 1

# 2. look_at_actor turns the body toward the target, eased (not snapped)
la, lb = rig.spawn_rig("LookA", "Blocky", location=(0, 30, 0)), rig.spawn_rig("LookB", "Blocky", location=(8, 30, 0))
rig.look_at_actor(la, lb, 10, ease_frames=6)
sc.frame_set(16)
assert rig.forward(la).dot(Vector((1, 0, 0))) > 0.95, rig.forward(la)
sc.frame_set(13)
assert 0.1 < rig.forward(la).dot(Vector((1, 0, 0))) < 0.97

# 3. living camera: dolly / track / bump only key inside shots; cut frames stay clean
c1, c2, c3 = cam.make_camera("CAM_1"), cam.make_camera("CAM_2"), cam.make_camera("CAM_3")
cam.frame_shot(c1, la, "closeup")
assert c1.data.dof.use_dof and abs(c1.data.dof.aperture_fstop - 2.8) < 1e-6
d_close = (c1.location - rig.head_world(la)).length
c1b = cam.make_camera("CAM_1b")
cam.frame_shot(c1b, la, "closeup", dist_scale=1.0)            # tighter request is clamped to >= 1.18
assert abs((c1b.location - rig.head_world(la)).length - d_close) < 1e-4
bpy.data.objects.remove(c1b)
p0 = c1.location.copy()
cam.add_dolly(c1, 0, 24, delta_dist=0.45, mode="in")
sc.frame_set(23)
assert abs((c1.location - p0).length - 0.45) < 0.01 and (c1.location - rig.head_world(la)).length < d_close
cam.frame_ots(c2, lb, la, f0=24)
v = (rig.head_world(lb) - c2.location).normalized()
assert v.dot((rig.head_world(lb) - rig.head_world(la)).normalized()) > 0.8     # looking past the listener at the speaker
cam.frame_shot(c3, lb, "medium")
q0 = c3.location.copy()
cam.add_track(c3, 48, 72, delta_xy=(0.8, 0.0))
cam.add_impact_bump(c3, 56, amplitude=0.10, duration_frames=6)
sc.frame_set(71)
assert abs(c3.location.x - q0.x - 0.8) < 0.02
cam.cut_to(c1, 0)
cam.cut_to(c2, 24)
cam.cut_to(c3, 48)
cam.assert_no_key_on_cuts()
assert cam.shake_mad(c1, 1, 23) <= 1.5, cam.shake_mad(c1, 1, 23)              # smooth dolly is not shake
shaky = cam.make_camera("CAM_shake")
cam.add_shake(shaky, 0, 23, amplitude=0.4)          # heavy handheld shake
assert cam.shake_mad(shaky, 2, 22) > 1.5, cam.shake_mad(shaky, 2, 22)            # continuous shake is caught
bpy.data.objects.remove(shaky)

# 4. emotion-locked lip-sync: a sad speaker never smiles / grins mid-sentence; a silent actor rests
tmp = tempfile.mkdtemp()
mj = os.path.join(tmp, "mouth.json")
frames = [[0, 0, 0]] * 4 + [[0.8, 0.9, 0.0], [0.6, 0.0, 0.0], [1.0, 0.0, 0.0], [0.5, 0.0, 0.5], [0.3, 0, 0]] * 8 + [[0, 0, 0]] * 8
json.dump({"fps": 24, "frames": frames}, open(mj, "w"))
for a in (la, lb):
    rig.layered_face(a, "neutral")
n = rig.apply_dialogue_lipsync({"LookA": la, "LookB": lb}, mj, [("LookA", 4 / 24, 43 / 24)], mood={"LookA": "sad"})
assert n["LookA"] > 5 and n["LookB"] == 1, n
masks = rig._layer_masks(la, "mouth")
seen = set()
for fr in range(0, 52):
    sc.frame_set(fr)
    on = [k for k, sock in masks.items() if sock.default_value > 0.5]
    assert len(on) == 1, (fr, on)
    seen.add(on[0])
assert seen <= {"sad", "o", "a"} and len(seen) >= 2, seen
assert rig.mood_viseme("e", "sad") == "a" and rig.mood_viseme("closed", "sad") == "closed"

# 5. 2D emotion decals: registered in the pack, swappable on and off (no 3D tear meshes)
_, pack = rig._face_pack()
assert set(pack["decals"]) >= {"tears_blue", "blush_heavy", "sweat_drop", "angry_vein", "stitched_grin"}, pack["decals"]
assert all(os.path.exists(os.path.join(rig.FACES_LAYERED, f)) for f in pack["decals"].values())
assert pack["faces"]["crying"][2] == "tears_blue"
rig.decal_schedule(la, [(0, "tears_blue"), (20, None)])
dm = rig._layer_masks(la, "decal")
sc.frame_set(5)
assert dm["tears_blue"].default_value == 1.0
sc.frame_set(25)
assert all(s.default_value == 0.0 for s in dm.values())
assert not [o for o in bpy.data.objects if "Tear" in o.name]

# 6. ceiling + floor cover every camera's frustum (no sky void at the top/bottom of 9:16)
low = cam.make_camera("CAM_low")
low.location = (0, 22, 0.8)
cam.look_at(low, Vector((0, 30, 7)))                        # low hero angle staring up at the ceiling
fl, ce = world.add_ceiling_and_floor_safe(center=(0, 30), size=(20, 20), height=11.0)
for c in (c1, c2, c3, low):
    assert world.covers_frustum(fl, c) and world.covers_frustum(ce, c), c.name
report["ceiling_half_extent"] = round(max(v.co.x for v in ce.data.vertices), 1)

# 7. long front hair: a fake strand slab through the chest is nudged clear
hk = rig.spawn_rig("HairKid", "Blocky", location=(0, -30, 0))
bpy.context.view_layer.update()
tor = rig.part(hk, "Torso")
tc = sum((tor.matrix_world @ Vector(c) for c in tor.bound_box), Vector()) / 8
bpy.ops.mesh.primitive_cube_add(size=1, location=(tc.x, tc.y + 0.3, tc.z + 0.2))
strand = bpy.context.active_object
strand.scale = (1.2, 0.2, 1.6)
bpy.ops.object.transform_apply(scale=True)
push = rig.hair_chest_clear(hk, strand)
assert 0 < push <= 0.6 and rig.hair_chest_clear(hk, strand) == 0.0, push
report["hair_push"] = push

# 8. set dressing helpers build without packing anything; crowd outfits never repeat
world.add_string_lights((-6, 40, 9), (6, 40, 9))
world.add_wall_posters((0, 39.8, 4), 10, count=4)
world.add_locker_bank((-6, 44, 0), count=4)
world.add_bus_interior((40, 40, 0), rows=3)
crowd = world.spawn_background_crowd([(60 + i * 4, 60, 180) for i in range(5)], out_dir=os.path.join(tmp, "crowd"),
                                     start=0, end=48, look_at=la)
shirts = {next(n.image.filepath for s in rig.part(a, "Torso").material_slots for n in s.material.node_tree.nodes
               if n.type == "TEX_IMAGE" and n.image and "shirt" in n.image.filepath) for a in crowd}
assert len(shirts) == len(crowd) and not any("graphic_tee" in s for s in shirts), shirts
world.assert_nothing_packed()
print("V73_OK", json.dumps(report))
