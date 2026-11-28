from _common import bpy, EP, open_scene, save_scene, cuts
from engine import rig_helpers as rig, camera_helpers as camera
from math import radians, sin, pi
import json
from pathlib import Path
from engine.lipsync_dsp import talk_frame
from engine import qa_gate

open_scene()
bpy.context.preferences.filepaths.save_version = 0
sc = bpy.context.scene
sc.frame_end = cuts()["end_frame"]
b = [row["frame"] for row in cuts()["cuts"]]
def part(beat, fraction):
    return round(b[beat]+(b[beat+1]-b[beat])*fraction)

frames = [0,b[1],part(1,.68),part(2,.22),b[3],part(4,.40),part(4,.70),
          b[5],b[6],b[7],b[8],b[9]]
f = frames
end = sc.frame_end
pack = str(Path(EP)/"assets_cache"/"faces_layered")

def obj(name):
    return bpy.data.objects[name]

def keys(ob, prop, index, values, interpolation="BEZIER"):
    for fr,val in values:
        getattr(ob,prop)[index] = val
        ob.keyframe_insert(prop,index=index,frame=fr)
    for fc in ob.animation_data.action.fcurves:
        if fc.data_path == prop and fc.array_index == index:
            for k in fc.keyframe_points:
                k.interpolation = interpolation

def visibility(name, states):
    ob = obj(name)
    for fr,hidden in states:
        for prop in ("hide_render","hide_viewport"):
            setattr(ob,prop,hidden)
            ob.keyframe_insert(prop,frame=fr)

visibility("OPEN",[(0,False),(15,True),(18,False),(21,True)])
for name in ("Warning top","Warning bottom"):
    visibility(name,[(0,True),(21,False)])
for name,value in (("Minute",-22),("Hour",-5)):
    keys(obj(name),"rotation_euler",1,[(0,radians(value)),(f[1]+20,radians(value*.4)),(f[1]+44,0)])
for side in (-1,1):
    keys(obj(f"Front hinge {side}"),"rotation_euler",2,[(0,radians(31*side)),(f[2]+7,radians(31*side)),(f[2]+17,0)])
    keys(obj(f"Kitchen hinge {side}"),"rotation_euler",2,[(0,0),(f[8]+1,0),(f[8]+13,radians(-83*side)),(f[9],radians(-71*side))])
keys(obj("Deadbolt"),"location",0,[(0,.21),(f[2]+17,.21),(f[2]+21,0)])
needle = [(49+4*sin(i*.48)) for i in range((f[7]+6)//7)]
keys(obj("Needle"),"rotation_euler",1,[(7*i,radians(a)) for i,a in enumerate(needle)]+
     [(f[7]+1,radians(-64)),(f[7]+14,radians(-54)),(f[7]+20,radians(-68)),(end,radians(-62))])
keys(obj("Shake glass"),"location",1,[(0,.75),(f[4]+14,.75),(f[4]+48,-.73)])
for ob in sc.objects:
    if ob.type == "LIGHT" and (ob.name.startswith("Warm") or ob.name == "Pulse spill"):
        normal = ob.data.energy
        levels = [(0,normal),
                  (f[7]-1,normal),(f[7]+7,normal*.45)]
        if ob.name == "Pulse spill":
            levels = [(0,0),(f[7]-1,0),(f[7]+1,415),(f[7]+17,120),(f[7]+23,275),(f[8],65)]
        for fr,energy in levels:
            ob.data.energy = energy
            ob.data.keyframe_insert("energy",frame=fr)

server,clara,waiter = (obj(n+"_rig") for n in ("Server","Clara","Waiter"))

rig.animate_idle_talk(server,0,f[9]-1,speaking=False,preserve_arms=True)
for dt,angle in ((0,56),(10,76),(21,54),(32,74),(44,56),(55,12)):
    rig.pose(server,f[1]+dt,bones={"Upperarm.R":(angle,0,0),"Lowerarm.R":(12,0,0)})
rig.pose(server,f[4],bones={"Upperarm.R":(0,0,0),"Lowerarm.R":(0,0,0)})
rig.animate_idle_talk(clara,0,end,speaking=False,preserve_arms=True)
# The stool supports Clara through the shake exchange. She stands during the kitchen reveal.
sit = {"Upperleg.R":(76,0,0),"Upperleg.L":(76,0,0),
       "Lowerleg.R":(-76,0,0),"Lowerleg.L":(-76,0,0)}
rise = f[8]+min(58,(f[9]-f[8])-6)
rig.pose(clara,0,bones=sit)
rig.pose(clara,rise-18,bones=sit)
rig.pose(clara,rise,bones={bone:(0,0,0) for bone in sit})
keys(clara,"location",2,[(0,.19),(rise-18,.19),(rise,0)])
qa_gate.allow("Clara_rig: floating*",frames=(0,rise))
for dt,angle in ((0,7),(12,68),(34,80),(49,8)):
    rig.pose(clara,f[4]+dt,bones={"Upperarm.R":(angle,0,0),"Lowerarm.R":(10,0,0)})
rig.auto_blink(server,0,f[6],every=83)
rig.eyes_schedule(server,[(f[6]+10,"wide")])
rig.auto_blink(clara,0,f[5],every=91)
wink = (f[5]+f[6]-19)//2
speech = round(cuts()["cuts"][9]["speech_start"]*24)
rig.eyes_schedule(clara,[(wink,"wink"),(wink+19,"normal"),(f[10]+7,"smug"),(speech,"wide")])
mouth_data = json.loads((Path(EP)/"audio"/"mouth.json").read_text())["frames"]
close_frame = round(cuts()["cuts"][9]["speech_end"]*24)
mouth_keys = [(speech,"stitched_closed")]
for fr in range(speech,min(close_frame,len(mouth_data))):
    shape = talk_frame(*mouth_data[fr])
    label = "stitched_" + shape
    if label != mouth_keys[-1][1]:
        mouth_keys.append((fr,label))
mouth_keys.append((close_frame,"stitched_closed"))
rig.mouth_schedule(clara,mouth_keys)
blush = rig._layer_masks(server,"decal")["blush"]
for fr,value in [(0,0),(f[6]+5,0),(f[7]-3,1)]:
    blush.default_value = value
    blush.keyframe_insert("default_value",frame=fr)

for child in waiter.children_recursive:
    if child.type == "MESH":
        visibility(child.name,[(0,True),(f[8]+13,False)])
rig.animate_idle_talk(waiter,0,f[8],speaking=False,preserve_arms=True)
rig.animate_walk(waiter,f[8]+17,f[9]-1,(0,-12.3),(3.3,-7.1),bob=.045)
waiter.location.x = -18
waiter.keyframe_insert("location",index=0,frame=0)
waiter.keyframe_insert("location",index=0,frame=f[8]+12)
xc = waiter.animation_data.action.fcurves.find("location",index=0)
for key in xc.keyframe_points:
    if key.co.x <= f[8]+12:
        key.interpolation = "CONSTANT"
# Cross the service aisle only after the entrance camera has cut.
catch = f[9]
route_end = catch+70
seal = f[10]-12
if seal <= route_end+22:
    raise ValueError("The caught line leaves too little room for the enclosure staging.")
rig.animate_walk(waiter,catch+49,catch+89,(3.3,-7.1),(5.3,4.4),bob=.04)
rig.face_target(waiter,(.85,4.65),catch+90)
rig.animate_walk(waiter,f[10]+5,f[10]+35,(5.3,4.4),(1.3,7.15),bob=.038)
rig.face_target(waiter,(-4.8,2.7),f[10]+36)
carry_bones = ("Upperarm.R","Upperarm.L","Lowerarm.R","Lowerarm.L")
for curve in list(waiter.animation_data.action.fcurves):
    if any(curve.data_path == f'pose.bones["{bone}"].rotation_euler' for bone in carry_bones):
        waiter.animation_data.action.fcurves.remove(curve)
for fr,tilt,arm in [(0,0,49),(catch+89,0,49),(seal-20,0,64),(seal-13,-8,145),(seal-6,-12,151),(seal,-29,69),(seal+4,-17,76),
                     (f[10]+38,0,57),(f[10]+52,-37,73),(f[11]-2,-24,65)]:
    rig.pose(waiter,fr,bones={"Uppertorso":(tilt,0,0),"Upperarm.R":(arm,0,0),
                              "Upperarm.L":(arm,0,0),"Lowerarm.R":(14,0,0),"Lowerarm.L":(14,0,0)})

rig._key_yaw(server,0,0)
rig._key_yaw(server,catch-6,0)
rig.animate_walk(server,catch,catch+25,(-4.8,-2.28),(3.78,-2.28),run=True,bob=.04)
rig.animate_walk(server,catch+26,catch+47,(3.78,-2.28),(3.78,4.65),run=True,bob=.04)
rig.animate_walk(server,catch+48,route_end,(3.78,4.65),(.85,4.65),run=True,bob=.04)
rig.face_target(server,(5.3,4.4),route_end+1)
guard = {"Uppertorso":(-8,0,0),"Upperarm.R":(68,0,-12),
         "Upperarm.L":(68,0,12),"Lowerarm.R":(29,0,0),"Lowerarm.L":(29,0,0)}
rig.pose(server,route_end+7,bones=guard)
rig.pose(server,seal-9,bones=guard)
rig.pose(server,seal,bones={"Uppertorso":(-32,0,0),"Head":(-17,0,0),
                           "Upperarm.R":(48,0,0),"Upperarm.L":(48,0,0)})
# Once the lid is opaque, park the captured actor offstage. His cap tags
# the same closed lid, which slides as a unit during the serve.
rig.pose(server,seal-8,xy=(.85,4.65))
for axis,visible,offstage in ((0,.85,-24),(1,4.65,-60)):
    for fr,value in ((seal+3,visible),(seal+4,offstage)):
        server.location[axis] = value
        server.keyframe_insert("location",index=axis,frame=fr)
    for key in server.animation_data.action.fcurves.find("location",index=axis).keyframe_points:
        if key.co.x == seal+3:
            key.interpolation = "CONSTANT"
for fr,scale in ((seal-13,1),(seal-4,.57)):
    server.scale = (scale,)*3
    server.keyframe_insert("scale",frame=fr)
# The tray follows the mean position of the hands and stays horizontal.
sc.frame_set(f[8])
chrome = bpy.data.materials["Brushed chrome"]
tray = bpy.data.objects.new("Cloche carrier",None)
sc.collection.objects.link(tray)
for bone in ("Hand.R","Hand.L"):
    c = tray.constraints.new("COPY_LOCATION")
    c.target, c.subtarget, c.influence = waiter,bone,1 if bone.endswith("R") else .5
bpy.context.view_layer.update()
def tray_mesh(name, radius, height, z, dome=False):
    if dome:
        bpy.ops.mesh.primitive_uv_sphere_add(segments=40,ring_count=20)
    else:
        bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=radius,depth=height)
    ob = bpy.context.object
    ob.name = name
    ob.parent = tray
    ob.location = (0,0,z)
    if dome:
        ob.scale = (radius,radius,height)
    ob.data.materials.append(chrome)
    for poly in ob.data.polygons:
        poly.use_smooth = True
tray_mesh("Silver platter",1.95,.11,.28)
tray_mesh("Cloche dome",1.46,.7,.45,True)
tray_mesh("Cloche knob",.17,.23,1.22)
for ob in tray.children:
    visibility(ob.name,[(0,True),(f[8]+13,False),(catch+90,True)])

# The entrance cloche is replaced on the action cut by a floor-supported
# service platter and a hemispherical lid that can enclose the full silhouette.
def mesh_object(name,verts,faces):
    mesh = bpy.data.meshes.new(name)
    mesh.from_pydata(verts,[],faces)
    mesh.update()
    ob = bpy.data.objects.new(name,mesh)
    sc.collection.objects.link(ob)
    ob.data.materials.append(chrome)
    for face in mesh.polygons:
        face.use_smooth = True
    return ob

from math import cos
radius,height,sides,rings = 2.65,3.15,64,20
verts = [(radius*cos(i*2*pi/sides)*cos(j*pi/(2*rings)),
          radius*sin(i*2*pi/sides)*cos(j*pi/(2*rings)),
          height*sin(j*pi/(2*rings))) for j in range(rings) for i in range(sides)]
verts.append((0,0,height))
faces = [(j*sides+i,j*sides+(i+1)%sides,(j+1)*sides+(i+1)%sides,(j+1)*sides+i)
         for j in range(rings-1) for i in range(sides)]
faces += [((rings-1)*sides+i,(rings-1)*sides+(i+1)%sides,len(verts)-1) for i in range(sides)]
lid = mesh_object("Enclosure lid",verts,faces)
rim = lid.modifiers.new("Rounded silver shell","SOLIDIFY")
rim.thickness = .045
bpy.ops.mesh.primitive_cylinder_add(vertices=64,radius=2.71,depth=.16)
base = bpy.context.object
base.name = "Enclosure platter base"
base.data.materials.append(chrome)
bevel = base.modifiers.new("Polished rim","BEVEL")
bevel.width,bevel.segments = .06,3
bpy.ops.mesh.primitive_uv_sphere_add(segments=24,ring_count=12)
knob = bpy.context.object
knob.name = "Enclosure knob"
knob.parent = lid
knob.location = (0,0,height)
knob.scale = (.23,.23,.14)
knob.data.materials.append(chrome)
for ob,start in ((base,seal-22),(lid,catch+90),(knob,catch+90)):
    visibility(ob.name,[(0,True),(start,False)])
for axis,path in enumerate(((.85,-2.15),(4.90,6.20))):
    for ob in (base,lid):
        move_start,move_end = (f[10]+16,f[10]+35) if axis==0 else (f[10]+5,f[10]+16)
        waypoints = [(0,path[0]),(move_start,path[0]),(move_end,path[1])]
        if ob == lid:
            initial = (3.6,4.65)[axis]
            waypoints = [(0,initial),(seal-10,initial),(seal-5,path[0]),*waypoints[1:]]
        keys(ob,"location",axis,waypoints)
keys(base,"location",2,[(0,.10)])
keys(server,"location",2,[(seal-7,0),(seal,.19)])
keys(lid,"location",2,[(0,2.15),(seal-19,2.15),(seal-9,4.75),(seal-5,4.75),
                       (seal,.19),(seal+2,.28),(seal+6,.19),
                       (f[10]+11,.19),(f[10]+14,.29),(f[10]+17,.19)])
keys(lid,"rotation_euler",1,[(0,.12),(seal-6,0),(seal,0),(f[10]+12,.026),
                            (f[10]+15,-.024),(f[10]+18,0)])
for fr,scale in ((seal-20,(.68,.68,.19)),(seal-8,(1,1,1))):
    lid.scale = scale
    lid.keyframe_insert("scale",frame=fr)
qa_gate.allow("*Server_rig face blocked by Enclosure lid",frames=(seal-4,seal+3))
hat = obj("Folded white soda cap").copy()
sc.collection.objects.link(hat)
hat.name = "Server cap on lid"
hat.parent,hat.parent_type = lid,"OBJECT"
hat.matrix_parent_inverse.identity()
hat.location = (0,-.14,height+.24)
hat.rotation_euler = (.17,.13,-.24)
hat.scale = (1.28,.48,.86)
hat.animation_data_clear()
visibility(hat.name,[(0,True),(seal+4,False)])

def fixed(index,name,pos,target,lens=36):
    sc.frame_set(f[index])
    cam = camera.make_camera(f"{index+1:02d} {name}",lens)
    cam.location = pos
    camera.look_at(cam,target)
    camera.cut_to(cam,f[index])
    return cam

def portrait(index,name,actor,side=0,scale=1):
    sc.frame_set(f[index])
    cam = camera.make_camera(f"{index+1:02d} {name}")
    camera.frame_shot(cam,actor,"closeup",side_deg=side,dist_scale=scale)
    camera.cut_to(cam,f[index])
    return cam

fixed(0,"Neon warning",(0,2,8.7),(0,-9.5,8.95),25)
fixed(1,"Midnight shift",(-7.65,6.1,6.9),(-4.95,-4.2,5.15),29)
fixed(2,"Deadbolt",(0,2,4.8),(0,10,3.9),27)
fixed(3,"Pulse green",(-.48,4.35,5.47),(-1.8,.6,4.55),40)
fixed(4,"Two straws",(-10.42,.37,5.7),(-4.62,.28,3.95),15)
portrait(5,"Clara winks",clara,-33,1.0)
portrait(6,"Server blushes",server,41,.9)
fixed(7,"Pulse red",(-.48,4.35,5.47),(-1.8,.6,4.55),42)
fixed(8,"Kitchen silhouette",(1.4,8.6,4.25),(2.25,-7.2,4.1),22)
action_camera = fixed(9,"Shield",(-7.75,-5.25,8.35),(-.55,-.4,3.65),15)
for fr,loc,aim in (
    (catch+1,(-7.75,-5.25,8.35),(-.55,-.4,3.65)),
    (catch+39,(-7.95,9.5,6.4),(1.05,2.2,4.35)),
):
    action_camera.location = loc
    camera.look_at(action_camera,aim)
    action_camera.keyframe_insert("location",frame=fr)
    action_camera.keyframe_insert("rotation_euler",frame=fr)
for curve in action_camera.animation_data.action.fcurves:
    for key in curve.keyframe_points:
        key.interpolation = "CONSTANT"
fixed(10,"The bow",(4.65,1.25,7.15),(-1.95,5.40,4.35),12)
# Follow the platter toward the bow, then meet the close-up camera.
for fr,yaw in ((f[10],180),(f[10]+22,295),(f[11]-10,295),(f[11],180)):
    rig._key_yaw(clara,fr,radians(yaw))
climax = portrait(11,"Main course",clara,16,.9)
target = rig.head_world(clara)
for fr,fac in [(f[11]+1,1),(round(cuts()["cuts"][9]["speech_end"]*24),.84)]:
    if fac != 1:
        climax.location = target+(climax.location-target)*fac
    climax.keyframe_insert("location",frame=fr)

camera.assert_no_key_on_cuts()
sc.frame_set(0)
save_scene()
