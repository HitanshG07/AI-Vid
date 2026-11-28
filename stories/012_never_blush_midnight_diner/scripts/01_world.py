from _common import bpy, cuts, save_scene
from engine import lighting_helpers as light, world_helpers as world
from math import radians, sin, cos, pi

bpy.ops.wm.read_factory_settings(use_empty=True)
light.setup_scene(cuts()["duration_sec"] + .55)
bpy.context.preferences.filepaths.save_version = 0

def material(name, color, metal=0, glow=0):
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    mat.use_nodes = True
    shader = mat.node_tree.nodes.get("Principled BSDF")
    shader.inputs["Base Color"].default_value = (*color, 1)
    shader.inputs["Metallic"].default_value = metal
    shader.inputs["Roughness"].default_value = .28
    shader.inputs["Emission Color"].default_value = (*color, 1)
    shader.inputs["Emission Strength"].default_value = glow
    return mat

def finish(name, mat):
    ob = bpy.context.object
    ob.name = name
    ob.data.materials.append(mat)
    return ob

def box(name, loc, dim, mat, bevel=.06):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    ob = finish(name, mat)
    ob.dimensions = dim
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    if bevel:
        mod = ob.modifiers.new("Rounded edges", "BEVEL")
        mod.width, mod.segments = bevel, 3
        ob.modifiers.new("Weighted normals", "WEIGHTED_NORMAL")
    return ob

def cylinder(name, loc, radius, depth, mat, upright=True, top=None):
    bpy.ops.mesh.primitive_cone_add(radius1=radius, radius2=radius if top is None else top,
                                    depth=depth, location=loc, vertices=48,
                                    rotation=(0 if upright else pi/2,0,0))
    ob = finish(name, mat)
    for poly in ob.data.polygons:
        poly.use_smooth = len(poly.vertices) == 4
    return ob

def label(name, message, loc, size, mat):
    bpy.ops.object.text_add(location=loc, rotation=(pi/2,0,pi))
    ob = finish(name, mat)
    ob.data.body = message
    ob.data.size = size
    ob.data.align_x = "CENTER"
    ob.data.align_y = "CENTER"
    ob.data.extrude = .008
    return ob

def parent(ob, root):
    bpy.context.view_layer.update()
    transform = ob.matrix_world.copy()
    ob.parent = root
    ob.matrix_world = transform

def lamp(name, loc, energy, color, size):
    data = bpy.data.lights.new(name, "POINT")
    data.energy, data.color, data.shadow_soft_size = energy, color, size
    data.use_shadow = False
    ob = bpy.data.objects.new(name, data)
    bpy.context.collection.objects.link(ob)
    ob.location = loc

ink = material("Blue black enamel",(.017,.027,.043))
cream = material("Vanilla",(.83,.72,.59))
teal = material("Jade enamel",(.035,.37,.34))
red = material("Cherry vinyl",(.63,.025,.065))
steel = material("Brushed chrome",(.53,.59,.65),.82)
pink = material("Neon raspberry",(1,.035,.29),glow=3)
cyan = material("Neon mint",(.045,.85,.72),glow=2)
green = material("Safe",(.04,.7,.17),glow=1)
alarm = material("Danger",(.86,.014,.025),glow=1)
glass = material("Smoky entrance glass",(.25,.6,.75))
glass.surface_render_method = "DITHERED"
glass.node_tree.nodes.get("Principled BSDF").inputs["Alpha"].default_value = .065
street = material("Rain blue",(.024,.055,.1),glow=.25)
shake = material("Strawberry",(.95,.29,.46))
for x in range(-10,11,2):
    for y in range(-12,11,2):
        box("Ceramic tile",(x,y,-.12),(1.99,1.99,.24),cream if (x+y)%4 else ink,0)
box("Ceiling",(0,-2,10.95),(22,29,.3),cream)
box("Kitchen floor",(0,-14,-.15),(22,5,.3),ink,0)
for x in (-11,11):
    box("Side wall",(x,-1,5),(.3,26,10),teal)
    box("Side chrome",(x,-1,3.2),(.4,26,.12),steel)
for x in (-7.4,7.4):
    box("Kitchen wall",(x,-10,5),(7.8,.35,10),red)
box("Kitchen transom",(0,-10,9.65),(7,.4,2.7),ink)
box("Kitchen far wall",(0,-16,5),(22,.35,10),teal)
for x in (-7.4,7.4):
    box("Entrance wing",(x,10,5),(7.8,.35,10),teal)
box("Entrance transom",(0,10,9.3),(7,.4,3),ink)
box("Rainy street",(0,15,4),(24,.2,10),street)
for x in range(-10,12,2):
    box("Distant storefront",(x,14,2.8),(1.7,.2,5.6),ink)
    box("Lit street window",(x,13.8,3.2),(1.2,.03,.55),cyan)
for i in range(30):
    x = (i * 1.37) % 15 - 7.5
    z = (i * 2.13) % 7 + .6
    streak = box("Rain streak",(x,12,z),(.019,.02,.45),street,0)
    streak.rotation_euler.y = -.19

for side in (-1,1):
    for zone,y in (("Kitchen",-10),("Front",10)):
        root = bpy.data.objects.new(f"{zone} hinge {side}",None)
        bpy.context.collection.objects.link(root)
        root.location = (side*3.45,y,0)
        x = side*1.72
        for z in (.28,7.36):
            parent(box(f"{zone} rail",(x,y,z),(3.4,.18,.22),steel),root)
        for edge in (.13,3.33):
            parent(box(f"{zone} stile",(edge*side,y,3.83),(.16,.18,7.2),steel),root)
        if zone == "Kitchen":
            parent(box("Swinging enamel door",(x,y,2.45),(3.3,.15,4.75),teal),root)
            parent(box("Door kick plate",(x,y+.10,.62),(3.25,.1,.7),steel),root)
        if zone == "Front":
            parent(box("Entrance glass",(x,y,3.83),(3.25,.03,6.93),glass,0),root)
        parent(box("Door handle",(side*.38,y+.18,3.32),(.12,.24,.82),steel),root)
box("Deadbolt housing",(0,9.77,3.8),(.53,.16,.26),ink)
box("Deadbolt",(0,9.63,3.8),(.37,.17,.12),steel)

box("Service counter",(-3.8,0,1.45),(10.4,2.1,2.9),red,.22)
box("Countertop",(-3.8,0,3.02),(10.6,2.4,.24),cream,.14)
for z in (.3,2.55,2.89):
    box("Counter chrome",(-3.8,0,z),(10.5,2.18,.1),steel)
for x in (-7.8,-4.8,-1.8):
    cylinder("Stool foot",(x,2.55,.1),.69,.2,steel)
    cylinder("Stool stem",(x,2.55,1.04),.19,1.84,steel)
    cylinder("Stool footrest",(x,2.48,1.04),.74,.085,steel)
    cylinder("Stool cushion",(x,2.55,2.04),.83,.33,red)

for y in (-4.6,1,6.6):
    for offset in (-1.7,1.7):
        box("Booth base",(8.4,y+offset,.65),(3.3,1.43,1.3),ink,.13)
        box("Tufted seat",(8.4,y+offset,1.48),(3.3,1.43,.42),red,.18)
        back = y + offset*1.35
        box("Booth backrest",(8.4,back,2.55),(3.3,.5,2.5),red,.18)
        for x in (7.2,7.8,8.4,9,9.6):
            box("Booth stitching",(x,back,2.75),(.035,.52,1.45),cream)
    box("Booth neon",(10.78,y,4.7),(.15,4.5,.12),pink)
    world.load_kit_asset("kits/kaykit-restaurant/table_round_A.gltf",(8.4,y,0),target_height=2.65)

for asset,x in (("workplan",-6),("hote",5),("shelftockage",7)):
    world.load_kit_asset(f"kits/styloo-kitchen/{asset}.glb",(x,-14,0),target_height=4)
world.load_kit_asset("kits/kaykit-restaurant/stove_multi_decorated.gltf",(4,-13.4,0),target_height=3.4)
world.load_kit_asset("kits/kaykit-restaurant/menu.gltf",(-7,0,3.14),target_height=.72)

box("Sign cabinet",(0,-9.68,9),(7.5,.3,1.95),ink,.2)
for z in (8.15,9.85):
    box("Neon border",(0,-9.45,z),(7.05,.13,.08),pink)
label("OPEN","OPEN",(0,-9.44,9),1.29,cyan)
label("Warning top","DO NOT BLUSH",(0,-9.44,9.35),.65,pink)
label("Warning bottom","AFTER MIDNIGHT",(0,-9.44,8.65),.59,pink)

cylinder("Wall clock",(-5.25,-9.62,6.75),1.27,.27,steel,False)
cylinder("Clock face",(-5.25,-9.43,6.75),1.13,.13,cream,False)
for i in range(12):
    a = i*pi/6
    box("Clock tick",(-5.25+sin(a)*.99,-9.34,6.75+cos(a)*.99),(.07,.05,.09),ink)
label("Midnight numeral","12",(-5.25,-9.32,7.49),.29,ink)
for name,l in (("Minute",.82),("Hour",.52)):
    pivot = bpy.data.objects.new(name,None)
    bpy.context.collection.objects.link(pivot)
    pivot.location = (-5.25,-9.28,6.75)
    parent(box(name+" hand",(-5.25,-9.28,6.75+l/2),(.073,.04,l),ink),pivot)

box("Register base",(-1.8,0,3.4),(2.55,1.65,.52),steel)
box("Register dial housing",(-1.8,-.08,4.54),(2.38,1.14,2.15),teal,.25)
cylinder("Analog dial",(-1.8,.55,4.7),.96,.14,ink,False)
for i in range(15):
    a = radians(-74 + 148*i/14)
    ob = box("Analog tick",(-1.8+sin(a)*.8,.66,4.43+cos(a)*.8),(.1,.04,.17),green if i>=7 else alarm)
    ob.rotation_euler.y = a
pivot = bpy.data.objects.new("Needle",None)
bpy.context.collection.objects.link(pivot)
pivot.location = (-1.8,.72,4.43)
parent(box("Needle blade",(-1.8,.72,4.79),(.064,.045,.72),cream),pivot)
label("Gauge title","PULSE",(-1.8,.68,4.10),.3,cream)

cup = cylinder("Shake glass",(-4.8,.75,3.64),.26,1,shake,top=.43)
for name,z,r in (("Glass rim",4.13,.44),("Glass foot",3.19,.33)):
    parent(cylinder(name,(-4.8,.75,z),r,.09,cream),cup)
for i in range(4):
    parent(cylinder("Whipped swirl",(-4.8,.75,4.19+i*.09),.36-i*.075,.12,cream,top=.29-i*.067),cup)
for i in (-1,1):
    for j in range(9):
        straw = cylinder("Striped straw",(-4.8+i*(.16+j*.015),.75,4.33+j*.067),.037,.072,red if j%2 else cream)
        straw.rotation_euler.y = i*.2
        parent(straw,cup)

for x in (-7,0,7):
    for y in (-7,-1,6):
        lamp(f"Warm {x} {y}",(x,y,7.9),580,(1,.67,.43),2.1)
lamp("Kitchen silhouette",(0,-12.5,5.2),1450,(.1,.95,1),1.9)
lamp("Teal dining room",(7,3,5.5),360,(.1,.9,1),1.4)
lamp("Pink dining room",(-6,-4,5.4),330,(1,.11,.36),1.7)
lamp("Pulse spill",(-1.8,1.4,5.4),0,(1,.009,.023),.9)
save_scene()
