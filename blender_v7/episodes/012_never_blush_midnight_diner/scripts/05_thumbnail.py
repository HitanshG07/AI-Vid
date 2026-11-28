"""Render the dedicated, uncaptioned portrait composition."""
from _common import bpy, EP, open_scene
from engine import rig_helpers as rig, camera_helpers as cam
from pathlib import Path
from math import radians

open_scene()
sc = bpy.context.scene
reveal = next(m.frame for m in sc.timeline_markers if m.camera and m.camera.name.startswith("09 "))
frame = reveal + 25
sc.frame_set(frame)
sc.timeline_markers.clear()
for name, position, yaw in (
    ("Server",(-3.78,2.45,0),17),("Clara",(-5.55,-.4,0),-6),("Waiter",(-.68,-8.8,0),14)
):
    actor = bpy.data.objects[name+"_rig"]
    actor.animation_data_clear()
    actor.location = position
    actor.rotation_euler.z = radians(yaw)
    for bone in actor.pose.bones:
        if bone.name in rig.POSES["idle"]:
            bone.rotation_euler = (0,0,0)
    if name == "Clara":
        rig.eyes_schedule(actor,[(frame,"wink")])
        rig.mouth_schedule(actor,[(frame,"smile")])
        bpy.data.objects["Shake glass"].animation_data_clear()
        bpy.data.objects["Shake glass"].location = (-4.45,.9,3.64)
    if name == "Server":
        rig.eyes_schedule(actor,[(frame,"wide")])
        rig._key_layer(actor,"decal",[(frame,"blush")])
for side in (-1,1):
    ob = bpy.data.objects[f"Kitchen hinge {side}"]
    ob.animation_data_clear()
    ob.rotation_euler.z = radians(-80*side)

for ob in sc.objects:
    if ob.name.startswith(("Register ", "Analog ", "Needle", "Gauge title")):
        ob.hide_render = True

shot = cam.make_camera("Thumbnail",27)
shot.location = (-6.95,9.65,5.8)
cam.look_at(shot,(-3.6,-2.8,5.6))
sc.camera = shot
sc.render.resolution_percentage = 100
sc.eevee.taa_render_samples = 16
sc.render.image_settings.file_format = "JPEG"
sc.render.image_settings.quality = 96
out = Path(EP)/"output"
out.mkdir(exist_ok=True)
sc.render.filepath = str(out/"thumbnail.jpg")
bpy.ops.render.render(write_still=True)
