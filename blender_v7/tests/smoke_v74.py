"""V7.4 smoke scene (run inside Blender): a 3 s sunny_vibrant town street (stylised clouds, striped awnings, drifting
leaves as ONE instanced object), Mia (girl_long uniform dark-brown hair + skull cap, anime eyes) and Leo, a god-ray,
a status window, floating hearts, BACK-eased acting with anticipation, two-speaker lip-sync, and 3 living-camera
cuts (dolly-in wide / orbit / low-angle push). Cycles 16 samples, persistent data. The QA gate must report 0.
    blender -b --factory-startup --python-exit-code 1 --python smoke_v74.py -- <out.blend> <mouth.json> <work_dir>
"""
import os
import sys
import time

import bpy
from mathutils import Vector

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
from engine import camera_helpers as cam, lighting_helpers as lit, qa_gate, rig_helpers as rig  # noqa: E402
from engine import vfx_helpers as vfx, world_helpers as world  # noqa: E402

T0 = time.time()
out, mouth_json, work = sys.argv[sys.argv.index("--") + 1:][:3]
bpy.ops.wm.read_factory_settings(use_empty=True)
sc = lit.setup_scene(duration_sec=3.0, samples=16, name="smoke_v74")
lit.mood("sunny_vibrant")
print("SMOKE74_ENGINE", sc.render.engine, sc.view_settings.look, "persistent", sc.render.use_persistent_data)

# --- street: warm pavement, sidewalk, two shop fronts with awnings, clouds in a bright sky
road = world.floor(size=120, color=(0.24, 0.26, 0.32))                  # blue-grey asphalt = contrast
world._box("Sidewalk", (0, -5.5, 0.06), (60, 4.0, 0.12), world._mat("Curb", (0.92, 0.72, 0.52), rough=0.8))
for i, (x, col, awn) in enumerate(((-9.0, (1.0, 0.55, 0.12), "#2EC4B6"), (0.5, (0.10, 0.55, 0.95), "#FF3B5C"),
                                   (10.0, (0.95, 0.25, 0.55), "#FFC300"))):
    world._box(f"Shop{i}", (x, -10.5, 6.0), (9.0, 6.0, 12.0), world._mat(f"ShopWall{i}", col, rough=0.7))
    world._box(f"ShopWin{i}", (x, -7.45, 3.0), (5.2, 0.1, 3.0), world._mat("ShopGlass", (0.75, 0.9, 1.0), emit=1.2, rough=0.1))
    world.add_striped_awning((x, -7.5, 5.6), width=6.4, color_a=awn, name=f"Awning{i}")
world.add_stylized_clouds(((-30, -60, 22), (30, -35, 32)), count=7)

# --- cast
mia = rig.spawn_rig("Mia", "Blocky", location=(-2.5, 0.4, 0), facing_deg=-35)     # cheated 3/4 toward the lens
leo = rig.spawn_rig("Leo", "Blocky", location=(2.5, 0.6, 0), facing_deg=35)
for a, style, col, hair, tint in ((mia, "band_tee", (0.95, 0.35, 0.55), "girl_long", (0.11, 0.055, 0.025)),
                                  (leo, "polo", (0.20, 0.55, 0.95), "messy_brown", None)):
    sh, pa = rig.make_outfit_textures(style, os.path.join(work, a.name), primary=col, accent=(1.0, 0.95, 0.75),
                                      pants_color=(0.16, 0.20, 0.32))
    rig.apply_outfit_template(a, sh, pa)
    h = rig.attach_hair(a, hair, color_tint=tint, inner_fill=True)
    if hair == "girl_long":
        print("SMOKE74_HAIR_PUSH", rig.hair_chest_clear(a, h))
    rig.layered_face(a, "anime_neutral" if a is mia else "neutral")
    lit.attach_character_fill_light(a)
    lit.attach_rim_light(a, color=(1.0, 0.85, 0.65))
rig.expression_schedule(mia, [(0, "anime_neutral"), (30, "anime_happy")])
rig.auto_blink(leo, 0, 71, every=40)

# acting: BACK-eased beats with anticipation
rig.pose(mia, 0, bones=rig.REST_ARMS)
rig.pose(mia, 10, bones={"Upperarm.R": (0, 0, -150), "Lowerarm.R": (30, 0, 0)}, easing="BACK")   # wave hi
rig.pose(mia, 26, bones=rig.REST_ARMS)
rig.animate_idle_talk(mia, 26, 71, speaking=True, preserve_arms=True)
rig.pose(leo, 30, bones=rig.REST_ARMS)
rig.pose(leo, 40, bones={"Upperarm.R": (80, 0, 0), "Lowerarm.R": (20, 0, 0)}, easing="BACK", anticipation=True)       # points
rig.pose(leo, 62, bones=rig.REST_ARMS)
rig.animate_idle_talk(leo, 0, 71, speaking=False, preserve_arms=True)

# --- cameras: 1.0 s each
c1, c2, c3 = cam.make_camera("CAM_S1_wide"), cam.make_camera("CAM_S2_orbit"), cam.make_camera("CAM_S3_low")
c1.data.lens = 24
c1.location = (0.0, 17.0, 4.8)
cam.look_at(c1, Vector((0.0, -0.5, 2.6)))
cam.add_dolly(c1, 0, 24, delta_dist=0.5, mode="in")
cam.add_orbit(c2, rig.head_world(mia) - Vector((0, 0, 0.7)), 24, 48, radius=7.5, height=0.5, start_deg=120, end_deg=165)
c2.data.lens = 40
cam.add_low_angle(c3, leo, 48, 72, dist=12.0, rise=1.0, side_deg=-12)
c3.data.lens = 24
cam.cut_to(c1, 0)
cam.cut_to(c2, 24)
cam.cut_to(c3, 48)
cam.assert_no_key_on_cuts()

# --- VFX + leaves (built after cameras so particles keep clear of every lens)
vfx.god_ray_beam((-6, -4, 24), (-2.5, 0.4, 6.2), radius_top=0.8, radius_bot=2.2, strength=0.35)   # ends above her head
vfx.floating_hearts(mia, 30, 70)
vfx.status_window(leo, "Quest Unlocked", ["Find the lost kitten", "Reward: 50 Robux"], f0=50, f1=71, side=-1.0, width=2.2, height=1.4)
world.drift_particles_fast("Leaves", ((-14, -9, 0.4), (14, 14, 13)), count=320, mode="leaves")

# --- dialogue: Mia talks shots 1-2, Leo answers in shot 3
rig.apply_dialogue_lipsync({"Mia": mia, "Leo": leo}, mouth_json, [("Mia", 0.0, 1.9), ("Leo", 2.0, 3.0)],
                           mood={"Mia": "happy"})
world.assert_nothing_packed()
issues = qa_gate.check(step=1)
print("SMOKE74_GATE", len(issues), qa_gate.summarize(issues)[:8])
bpy.ops.wm.save_as_mainfile(filepath=out)
print("SMOKE74_BUILD_S", round(time.time() - T0, 1))
print("SMOKE74_OK", out)
