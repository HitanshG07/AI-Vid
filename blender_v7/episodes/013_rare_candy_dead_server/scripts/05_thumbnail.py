"""Render the thumbnail from a single dressed Blender frame."""
import importlib
import json
import math
import sys
from pathlib import Path
import bpy

EP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(EP.parents[1]),str(EP/"scripts")]
from engine import camera_helpers as camera
from engine import rig_helpers as rig

world = importlib.import_module("01_world")
scene = bpy.context.scene
take = json.loads((EP/"audio/cuts.json").read_text(encoding="utf-8"))
frame = take["cuts"][10]["frame"]
scene.frame_set(frame)
player = bpy.data.objects["Player_rig"]
clerk = bpy.data.objects["Clerk_rig"]
visitor = bpy.data.objects["Visitor_rig"]
for actor,xyz,yaw in (
    (player,(1.22,-2.65,0),0),
    (clerk,(-2.20,-5.6,0),-46),
    (visitor,(70,45,0),0),
):
    actor.animation_data_clear()
    actor.location = xyz
    actor.rotation_euler.z = math.radians(yaw)
rig.pose(clerk,frame,bones={"Upperarm.L":(45,0,0),"Upperarm.R":(-35,0,0),
                          "Upperleg.L":(-25,0,0),"Upperleg.R":(24,0,0)})
lead = bpy.data.objects["Candy"]
lead.animation_data_clear()
lead.location = (.15,-.07,3.55)
lead.scale = (1.33,)*3
frame_mat = world.material("Door frame",(.062,.070,.079))
glass = world.material("Open doorway",(.035,.15,.34),.7)
chalk = world.material("Thumbnail lettering",(.015,.018,.021))
white = world.material("Thumbnail bubble",(.89,.89,.89))
for mat,value in ((chalk,.012),(white,.72)):
    nodes = mat.node_tree.nodes
    emission = nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value = (value,value,value,1)
    mat.node_tree.links.new(emission.outputs[0],nodes["Material Output"].inputs["Surface"])
for x in (-3.8,-1.3):
    world.mesh("Door frame",(0.17,.20,5.2),(x,-6.35,2.60),frame_mat)
world.mesh("Night doorway",(2.5,.06,5.19),(-2.55,-6.52,2.60),glass)
world.mesh("Lintel",(2.7,.18,.18),(-2.55,-6.37,5.27),frame_mat)
world.lamp("Light at the door",(-2.55,-6.01,4.93),(1,.57,.21),230)
world.mesh("Chat bubble",(2.27,.12,.64),(1.18,-2.29,6.20),white,bevel=.13)
world.text("Click it","CLICK IT",.38,(1.18,-2.19,6.20),chalk)

sign = bpy.data.objects["Open sign at register"]
sign.animation_data_clear()
sign.location = (-1.28,-6.85,7)
scene.frame_set(frame)
bpy.context.view_layer.update()
cam = camera.make_camera("Thumbnail",24.5)
cam.location = (.20,7.05,5.72)
camera.look_at(cam,(.05,-1.53,4.50))
for marker in list(scene.timeline_markers):
    scene.timeline_markers.remove(marker)
scene.camera = cam
for node in scene.node_tree.nodes:
    if node.type == "GLARE":
        node.threshold = 2.2
scene.eevee.taa_render_samples = 32
scene.render.image_settings.file_format = "JPEG"
scene.render.image_settings.quality = 95
scene.render.filepath = str(EP/"output/thumbnail.jpg")
bpy.ops.render.render(write_still=True)
