"""Rebuild the timed shots for the clerk-swap version of Episode 013."""
import importlib
import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

EP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(EP.parents[1]/"blender_v7"), str(EP/"scripts")]
from engine import camera_helpers as camera
from engine import rig_helpers as rig
from engine import world_helpers

world = importlib.import_module("01_world")
cast = importlib.import_module("02_cast")
edit = json.loads((EP/"audio/cuts.json").read_text(encoding="utf-8"))
cuts = edit["cuts"]
b = [row["frame"] for row in cuts]
end = edit["end_frame"]
words = json.loads((EP/"audio/words.json").read_text(encoding="utf-8"))


def word_frame(word, low, high):
    return next(round(row["start"]*24) for row in words
                if low <= round(row["start"]*24) < high
                and row["word"].strip(".,!?").lower() == word)


swap = word_frame("instantly",b[4],b[5])
reaction = b[6]-34
freeze = word_frame("froze",b[8],b[9])
panic = freeze-12
wall_start = word_frame("invisible",b[8],b[9])
wall_end = round(next(w["end"] for w in words
                      if w["word"].lower() == "register." and w["start"] > cuts[8]["t0"])*24)
open_start = word_frame("rang",b[9],b[10])
tap = word_frame("clicked",b[4],swap)
scene, streetlight, doors, candy = world.build(edit["duration_sec"])
player,clerk,visitor,player_uniform,clerk_uniform,pack,wardrobe = cast.build(EP/"assets_cache",world)


def key(target, prop, frame, value, interpolation="CONSTANT"):
    setattr(target, prop, value)
    target.keyframe_insert(prop,frame=frame)
    owner = target.id_data
    path = target.path_from_id(prop) if target != owner else prop
    for track in owner.animation_data.action.fcurves:
        if track.data_path == path:
            for point in track.keyframe_points:
                if round(point.co.x) == frame:
                    point.interpolation = interpolation


anchors = {}


def place(actor, frame, xy, yaw):
    anchors.setdefault(actor.name,set()).add(frame)
    key(actor,"location",frame,(*xy,0))
    key(actor,"rotation_euler",frame,(0,0,math.radians(yaw)))


def show(items,frame,visible):
    for item in items:
        key(item,"scale",frame,(1,1,1) if visible else (.0001,)*3)


place(player,0,(-80,-22),180)
place(clerk,0,(-1.35,-2.52),0)
place(visitor,0,(70,55),180)
place(player,b[1],(-2.35,1.58),-151)
place(clerk,b[1],(-1.35,-2.52),0)
place(player,b[3],(-8.5,5.0),180)
place(player,b[4],(-1.18,1.55),180)
place(clerk,b[4],(-3.3,-3.1),0)
stand = {"Upperleg.R":(0,0,0),"Upperleg.L":(0,0,0),"Uppertorso":(0,0,0)}
rig.pose(clerk,0,bones={**stand,"Head":(-6,0,0)})
rig.pose(player,0,bones=stand)
rig.pose(clerk,b[1]+15,bones={"Head":(-8,0,0)})
for frame,shoulder,elbow in ((b[2]-8,10,-15),(b[2]+7,88,-6),(b[2]+27,88,-6),(b[3]-3,6,-12)):
    rig.pose(clerk,frame,bones={"Upperarm.R":(shoulder,0,-4),"Lowerarm.R":(elbow,0,0)})
key(clerk,"location",b[2]+7,(-1.35,-2.52,0),"LINEAR")
place(clerk,b[2]+27,(-1.35,-1.86),0)
rig.pose(player,tap-11,bones={"Upperarm.R":(0,0,0)})
rig.pose(player,tap,preset="point")
rig.pose(player,swap,bones={"Upperarm.R":(0,0,0)})
place(player,swap,(-.72,-3.10),0)
place(clerk,swap,(.67,3.01),10)
for actor,tilt in ((clerk,-25),(player,-22)):
    rig.pose(actor,swap,bones={**stand,"Head":(0,0,0),"Upperarm.R":(5,0,-6),
                              "Upperarm.L":(5,0,6),"Lowerarm.R":(-12,0,0),"Lowerarm.L":(-12,0,0)})
    rig.pose(actor,swap+17,bones={"Head":(tilt,0,0)})
    rig.pose(actor,swap+42,bones={"Head":(tilt,3,0)})
    rig.pose(actor,swap+63,bones={"Head":(-2,0,0)})
    rig.pose(actor,b[6]-1,bones=stand)
place(clerk,reaction,(4.9,3.01),10)
place(player,b[6],(-30,-22),0)
place(clerk,b[6],(.67,3.01),10)
rig.animate_walk(clerk,b[7],b[8]-1,(.67,3.01),(.35,15.6),run=True,bob=0)
place(clerk,b[8],(65,35),0)
place(player,b[8],(-3.61,-3.1),0)
impact = wall_start
rig.animate_walk(player,b[8]+6,impact,(-4.50,-3.05),(-4.50,-2.46),bob=0)
place(player,b[8],(-4.50,-3.05),0)
place(player,impact,(-4.50,-2.46),0)
rig.pose(player,impact,bones={**stand,"Upperarm.R":(78,0,-9),"Upperarm.L":(78,0,9),
                             "Lowerarm.R":(-7,0,0),"Lowerarm.L":(-7,0,0)})
rig.pose(player,wall_end,bones={"Upperarm.R":(83,0,-9),"Upperarm.L":(83,0,9)})
rig.pose(player,panic-1,bones={"Upperarm.R":(0,0,0),"Upperarm.L":(0,0,0)})
place(player,panic,(-.58,-3.05),0)
rig.pose(player,panic,bones={"Head":(-6,0,0)})
rig.pose(player,freeze,bones={"Head":(0,0,0)},interpolation="CONSTANT")
place(player,b[9],(-4.1,-2.9),0)
place(player,b[10],(-.58,-3.05),0)
place(visitor,b[9],(70,55),180)
walk_start = open_start+9
walk_end = min(walk_start+84,b[10]-14)
rig.animate_walk(visitor,walk_start,walk_end,(.72,9.9),(.72,2.8),bob=0)
place(visitor,walk_end,(.72,2.8),180)
rig.pose(visitor,walk_end,bones=stand)
rig.pose(visitor,walk_end+15,bones={"Head":(-13,-6,0)})
for hinge,side in doors:
    opened = math.radians(side*108)
    for frame,angle in ((0,opened),(b[3]-2,0),(b[4]+4,0),(b[4]+19,opened),
                        (b[9]-1,0),(open_start-5,0),(open_start+8,opened)):
        key(hinge,"rotation_euler",frame,(0,0,angle),"LINEAR" if frame in (b[4]+4,open_start-5) else "CONSTANT")
place(visitor,b[10],(4.7,3.24),180)
show(player_uniform,0,False)
show(player_uniform,swap,True)
show(clerk_uniform,0,True)
show(clerk_uniform,swap,False)
show(pack,0,True)
show(pack,swap,False)
for actor,wearing in ((player,False),(clerk,True)):
    for socket in wardrobe[actor.name]:
        key(socket,"default_value",0,float(wearing))
        key(socket,"default_value",swap,float(not wearing))
    hair = bpy.data.objects[actor.name+"_Hair"]
    size = hair.scale.copy()
    key(hair,"scale",0,size*.0001 if wearing else size)
    key(hair,"scale",swap,size if wearing else size*.0001)
rig.eyes_schedule(clerk,[(0,"tired"),(swap,"white"),(word_frame("normal",b[5],b[6]),"normal")])
rig.mouth_schedule(clerk,[(0,"sad"),(swap,"smile")])
rig.eyes_schedule(player,[(0,"normal"),(swap,"wide"),(freeze,"white")])
rig.mouth_schedule(player,[(0,"closed"),(swap,"o"),(freeze,"frozen")])
rig.eyes_schedule(visitor,[(0,"normal"),(walk_end-4,"wide")])
rig.mouth_schedule(visitor,[(0,"closed"),(walk_end-4,"smile")])

def speech(i):
    return tuple(round(cuts[i][name]*24) for name in ("speech_start","speech_end"))


mouth = str(EP/"audio/mouth.json")
rig.apply_lipsync(clerk,mouth,speaking=[speech(3)],rest="sad")
rig.apply_lipsync(clerk,mouth,speaking=[speech(6)],rest="smile")
for actor,color in ((clerk,(.57,.63,.73,1)),(player,(.91,.96,1,1))):
    tree = rig._face_material(actor).node_tree
    mask = next(node for node in tree.nodes if node.label == "eyes:white")
    shader = next(node for node in tree.nodes if node.type == "BSDF_PRINCIPLED")
    strength = tree.nodes.new("ShaderNodeMath")
    strength.operation = "MULTIPLY"
    strength.inputs[1].default_value = 1.5 if actor is clerk else 2.1
    tree.links.new(mask.outputs[0],strength.inputs[0])
    shader.inputs["Emission Color"].default_value = color
    tree.links.new(strength.outputs[0],shader.inputs["Emission Strength"])

for frame, pos in (
    (0,(0,-.68,3.43)),(b[2]+7,(0,-.68,3.43)),
    (b[2]+27,(0,-.04,3.43)),(b[10],(0,-.04,3.43)),
):
    key(candy,"location",frame,pos,"LINEAR")

for name in ("Candy cherry","Candy gold"):
    strength = bpy.data.materials[name].node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
    initial = strength.default_value
    for f in range(0,end,15):
        key(strength,"default_value",f,initial*(1.26 if f%30 else .77),"SINE")

flash = world.lamp("Curse flash",(0,1.17,4.95),(1,.12,.014),0)
for f,value in ((0,0),(swap-3,2200),(swap-2,3200),(swap-1,1700),(swap,0)):
    key(flash.data,"energy",f,value)
for f,color in ((swap-3,(1,.07,.01)),(swap-2,(1,.29,.025)),(swap-1,(1,.57,.11))):
    key(flash.data,"color",f,color)

for actor_name,xy in (("Player",(-.72,-3.10)),("Clerk",(.67,3.01))):
    for color,level,height in (((1,.035,.008),2.7,1.3),((1,.37,.025),3.3,2.0)):
        mat = world.material(f"{actor_name} swap band {height}",color,level)
        bpy.ops.mesh.primitive_torus_add(major_segments=40,minor_segments=8,
                                         location=(*xy,height),major_radius=1.60,minor_radius=.032)
        band = bpy.context.object
        band.name = f"{actor_name} swap ring {height}"
        band.data.materials.append(mat)
        key(band,"scale",0,(.00001,)*3)
        key(band,"scale",swap,(.86,.86,1),"LINEAR")
        key(band,"scale",swap+7,(1.3,1.3,1))
        key(band,"scale",swap+8,(.00001,)*3)
        emission = mat.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
        key(emission,"default_value",swap,level,"LINEAR")
        key(emission,"default_value",swap+8,0)

red = world.material("Barrier red",(.82,.012,.033),2.4)
grid = []
for z in (.70,1.45,2.20,2.95,3.70,4.45,5.2):
    grid.append(world.mesh("Barrier horizontal",(2.5,.028,.023),(-4.50,-.58,z),red,bevel=0))
for x in (-5.81,-5.18,-4.56,-3.94,-3.31):
    edge = x in (-5.81,-3.31)
    height = 4.5 if edge else 2.8
    grid.append(world.mesh("Barrier vertical",(.023,.028,height),(x,-.58,.70+height/2),red,bevel=0))
for object in grid:
    object.hide_render = True
    object.keyframe_insert("hide_render",frame=0)
    object.hide_render = False
    object.keyframe_insert("hide_render",frame=impact)
    object.hide_render = True
    object.keyframe_insert("hide_render",frame=wall_end+1)

barrier_strength = red.node_tree.nodes["Principled BSDF"].inputs["Emission Strength"]
for frame in range(impact,wall_end+1,5):
    key(barrier_strength,"default_value",frame,2.8 if ((frame-impact)//5)%2 else .75,"SINE")


def shot(name,f,xyz,aim,lens=35):
    cam = camera.make_camera(name,lens)
    cam.location = xyz
    camera.look_at(cam,aim)
    camera.cut_to(cam,f)
    return cam


def move(cam,f,xyz,aim):
    key(cam,"location",f,xyz,"LINEAR")
    camera.look_at(cam,aim)
    key(cam,"rotation_euler",f,cam.rotation_euler.copy(),"LINEAR")


def closeup(name,f,actor,side,aim_offset=0):
    scene.frame_set(f)
    bpy.context.view_layer.update()
    cam = camera.make_camera(name)
    camera.frame_shot(cam,actor,"closeup",side_deg=side,dist_scale=.98)
    aim = rig.head_world(actor)-Vector((0,0,.66+aim_offset))
    camera.look_at(cam,aim)
    camera.cut_to(cam,f)
    return cam,aim


# Pose helpers also set interpolation on keys at the same frame.
# Reassert hold interpolation on cuts and planted stops after posing.
for actor in (player,clerk,visitor):
    for track in actor.animation_data.action.fcurves:
        if track.data_path in {"location","rotation_euler"}:
            for point in track.keyframe_points:
                if round(point.co.x) in anchors[actor.name]:
                    point.interpolation = "CONSTANT"

scene.frame_set(0)
hook = shot("01 Candy and crying clerk",0,(1.14,5.35,5.28),(-.65,-1.28,4.00),36)
move(hook,1,hook.location.copy(),(-.65,-1.28,4.00))
move(hook,b[1]-1,(.92,4.85,5.18),(-.65,-1.27,4.00))
push_cut = b[2]-48
shop_wide = shot("02A Corner-store wide",b[1],(2.1,7.44,6.08),(-.64,-1.01,4.10),19)
move(shop_wide,b[1]+1,shop_wide.location.copy(),(-.64,-1.01,4.10))
move(shop_wide,push_cut-1,(1.68,6.79,5.86),(-.64,-1.01,4.07))
push_cam = shot("02B Clerk pushes candy",push_cut,(5.17,2.03,5.32),(-1.42,-.43,3.86),23)
move(push_cam,push_cut+1,push_cam.location.copy(),(-1.42,-.43,3.86))
move(push_cam,b[3]-1,(4.97,1.91,5.22),(-1.42,-.45,3.86))
closeup("03 Please",b[3],clerk,13)
click_camera = shot("04 The click",b[4],(2.56,1.83,5.3),(-.40,.11,3.58),38)
scene.frame_set(tap)
bpy.context.view_layer.update()
target = click_camera.matrix_world.inverted() @ candy.matrix_world.translation
target *= -1.1 / target.z
# The cursor tip lands near the visible wrapper edge, adjacent to the reaching hand.
target += Vector((.032,-.013,0))
cursor_points = ((0,0),(.007,-.091),(.028,-.069),(.047,-.102),
                 (.061,-.095),(.043,-.064),(.074,-.060))
for name,color,scale,depth in (
    ("Cursor outline",(.009,.009,.009),1.16,-.0009),
    ("White click cursor",(1,1,1),1,0),
):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata([(x*scale,y*scale,depth) for x,y in cursor_points],[],[tuple(range(7))])
    cursor = bpy.data.objects.new(name,mesh)
    scene.collection.objects.link(cursor)
    cursor.parent = click_camera
    cursor.data.materials.append(world.material(name,color,1.6))
    key(cursor,"scale",0,(.00001,)*3)
    key(cursor,"scale",max(b[4],tap-7),(1,)*3)
    key(cursor,"location",max(b[4],tap-7),target+Vector((.085,-.06,0)),"LINEAR")
    key(cursor,"location",tap,target)
    key(cursor,"scale",tap,(.79,)*3)
    key(cursor,"scale",tap+3,(1,)*3)
    key(cursor,"scale",swap,(.00001,)*3)
shot("05A Apron swap",swap,(.10,7.37,5.72),(.28,-.95,3.80),20.5)
rig.pose(player,reaction,bones={"Head":(-20,0,0)})
rig.pose(player,b[6]-2,bones={"Head":(-7,0,0)})
reaction_cam,_ = closeup("05B Trapped player reaction",reaction,player,-17)
reaction_cam.data.lens = 39
closeup("06 Finally free",b[6],clerk,-15)
shot("07 Night escape",b[7],(-5.85,12.45,4.7),(1.0,8.6,2.65),21)
shot("08 Invisible barrier",b[8],(-6.44,2.62,5.12),(-4.46,-1.68,3.08),25)
closeup("09 Frozen smile",panic,player,-11)
shot("10 The next visitor",b[9],(-3.57,-5.81,5.68),(.72,4.5,3.48),30)
neon = bpy.data.objects["Open sign at register"]
key(neon,"location",0,neon.location.copy())
key(neon,"location",b[10],neon.location+Vector((0,0,.72)))
cam,aim = closeup("11 Curse loop",b[10],player,8,aim_offset=-.70)
cam.data.lens = 44
start = cam.location.copy()
move(cam,b[10]+1,start,aim)
move(cam,end,start.lerp(aim,.25),aim)
for track in cam.animation_data.action.fcurves:
    for point in track.keyframe_points:
        point.interpolation = "BEZIER"
        point.handle_left_type = point.handle_right_type = "AUTO_CLAMPED"

for data in bpy.data.lights:
    data.use_shadow = False
scene.frame_end = end
camera.assert_no_key_on_cuts()
world_helpers.assert_nothing_packed()
scene.frame_set(0)
bpy.context.preferences.filepaths.save_version = 0
bpy.ops.wm.save_as_mainfile(filepath=str(EP/"scene.blend"))
print("PACK CHECK PASSED", (EP/"scene.blend").stat().st_size, flush=True)
