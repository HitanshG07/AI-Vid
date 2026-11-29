"""Build the corner store set using linked dressing and procedural finishes."""
import math
import bpy

from engine import lighting_helpers as light
from engine import world_helpers as world


def material(name, color, emission=0):
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    node = mat.node_tree.nodes.get("Principled BSDF")
    node.inputs["Base Color"].default_value = (*color, 1)
    node.inputs["Roughness"].default_value = .65
    node.inputs["Emission Color"].default_value = (*color, 1)
    node.inputs["Emission Strength"].default_value = emission
    return mat


def mesh(name, dimensions, location, mat, shape="cube", bevel=.035):
    if shape == "cube":
        bpy.ops.mesh.primitive_cube_add(size=1, location=location)
    elif shape == "sphere":
        bpy.ops.mesh.primitive_uv_sphere_add(segments=40, ring_count=24, radius=.5, location=location)
    else:
        bpy.ops.mesh.primitive_cone_add(vertices=12, radius1=.5, radius2=.17, depth=1, location=location)
    ob = bpy.context.object
    ob.name, ob.dimensions = name, dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    ob.data.materials.append(mat)
    for face in ob.data.polygons:
        face.use_smooth = shape == "sphere"
    if bevel and shape == "cube":
        mod = ob.modifiers.new("Soft edges", "BEVEL")
        mod.width, mod.segments = bevel, 2
        ob.modifiers.new("Face normals", "WEIGHTED_NORMAL")
    return ob


def text(name, body, size, xyz, mat, outward=True):
    curve = bpy.data.curves.new(name, "FONT")
    curve.body, curve.size, curve.align_x, curve.align_y = body, size, "CENTER", "CENTER"
    ob = bpy.data.objects.new(name, curve)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = xyz
    ob.rotation_euler = (math.pi/2, 0, math.pi if outward else 0)
    curve.materials.append(mat)
    return ob


def lamp(name, xyz, color, watts, kind="POINT"):
    data = bpy.data.lights.new(name, kind)
    data.color, data.energy, data.use_shadow = color, watts, False
    if kind == "POINT":
        data.shadow_soft_size = .15
    ob = bpy.data.objects.new(name, data)
    bpy.context.scene.collection.objects.link(ob)
    ob.location = xyz
    return ob


def store(x):
    plaster = material("Dusty stucco", (.23,.19,.15))
    brick = material("Charcoal trim", (.065,.076,.087))
    road = material("Asphalt", (.07,.078,.1))
    sidewalk = material("Concrete", (.29,.29,.28))
    boards = [material("Wood %d"%i, (.15+i*.022,.086+i*.013,.048+i*.008)) for i in range(4)]
    for index,board in enumerate(boards):
        tree = board.node_tree
        wood = tree.nodes["Principled BSDF"]
        coords = tree.nodes.new("ShaderNodeTexCoord")
        stretch = tree.nodes.new("ShaderNodeVectorMath")
        stretch.operation = "MULTIPLY"
        stretch.inputs[1].default_value = (1.2,46,5)
        tree.links.new(coords.outputs["Generated"],stretch.inputs[0])
        grain = tree.nodes.new("ShaderNodeTexNoise")
        grain.inputs["Scale"].default_value = 3.1
        grain.inputs["Detail"].default_value = 2
        tree.links.new(stretch.outputs[0],grain.inputs["Vector"])
        tone = tree.nodes.new("ShaderNodeValToRGB")
        tone.color_ramp.elements[0].color = (.09+index*.017,.046+index*.009,.025+index*.005,1)
        tone.color_ramp.elements[1].color = (.21+index*.023,.115+index*.015,.06+index*.009,1)
        tree.links.new(grain.outputs["Fac"],tone.inputs[0])
        tree.links.new(tone.outputs["Color"],wood.inputs["Base Color"])
    cream = material("Painted lettering", (.83,.75,.51), .3)
    neon = material("Open neon", (1,.11,.025), 5)
    mesh("Street", (80,38,.25), (x,19,-.22), road)
    mesh("Pavement", (50,7,.18), (x,11,-.1), sidewalk)
    for j in range(16):
        mesh("Floorboard", (14,.935,.18), (x,-6.5+j*.935,-.094), boards[j%4], bevel=.012)
    for xx in (-7,7):
        if xx < 0:
            mesh("Side wall", (.22,15,8), (x+xx,.5,4), plaster)
        else:
            for y, length in ((-4.5,5),(5.3,5.4)):
                mesh("Side wall", (.22,length,8), (x+xx,y,4), plaster)
            mesh("Exit header", (.22,3.7,1.2), (x+xx,.35,7.4), brick)
    mesh("Back wall", (14,.22,8), (x,-7,4), plaster)
    mesh("Roof", (15,15.5,.35), (x,.5,8), brick)
    mesh("Front lintel", (14,.38,1.7), (x,8,7.15), brick)
    for xx in (-6.8,-2.3,2.3,6.8):
        mesh("Storefront mullion", (.23,.3,6.5), (x+xx,8,3.25), brick)
    for xx in (-4.55,4.55):
        mesh("Storefront sill", (4.4,.3,.65), (x+xx,8,.325), brick)
    text("Fascia", "CORNER MARKET", .91, (x,8.23,7.22), cream)
    mesh("Neon backplate", (2.25,.12,.9), (x+4.5,8,5.28), brick)
    text("Open sign outside", "OPEN", .65, (x+4.5,8.08,5.27), neon)
    text("Open sign inside", "OPEN", .6, (x+4.5,7.92,5.27), neon, False)
    text("Open sign at register", "OPEN", .76, (x,-6.85,7), neon)
    for xx in (-5.5,5.4):
        world.load_kit_asset("kk-shelf_B_large_decorated", (x+xx,-5.9,0), target_height=4.8)
        for j in range(3):
            world.load_kit_asset("kk-jar_A_small", (x+xx+(j-1)*.48,-5.48,4.8), target_height=.42)
    world.load_kit_asset("kk-shelf_B_large_decorated",(x+1.90,-6.35,0),target_height=4.15)
    for j in range(4):
        world.load_kit_asset("kk-jar_A_small",(x+1.12+j*.48,-5.95,4.15),target_height=.40)
    for yy in (-4.15,-1.65,2.5):
        world.load_kit_asset("kk-shelf_B_large_decorated",(x+5.95,yy,0),rot_z=-90,target_height=4.3)
        for offset in (-.36,.3):
            world.load_kit_asset("kk-jar_A_small",(x+5.77,yy+offset,4.3),target_height=.38)
    for xx in (-2.7,0,2.7):
        world.load_kit_asset("kk-kitchencounter_straight_A", (x+xx,-.65,0), target_height=3)
    mesh("Checkout slab", (8.1,1.9,.16), (x,-.65,3.06), brick)

    mesh("Exit light box", (.14,2,.56), (x+6.86,1.35,6.42), material("Exit glow", (.08,1,.34), 4))
    mesh("Streetlight pole", (.19,.19,6.4), (x+4.8,9.65,3.2), brick)
    mesh("Streetlight crossbar", (1.35,.2,.18), (x+4.19,9.65,6.36), brick)
    mesh("Streetlight diffuser", (.65,.48,.14), (x+3.62,9.65,6.20), material("Amber lamp", (1,.52,.13), 5))
    pole = lamp("Streetlight", (x+3.62,9.65,6.05), (1,.57,.19), 1250)
    lamp("Neon spill", (x+4.5,7.6,5.2), (1,.18,.07), 90)
    lamp("Exit spill", (x+6.5,1.35,5.8), (.19,1,.5), 260)
    lamp("Interior amber", (x,-2,6.9), (.84,.72,.62), 682)
    lamp("Interior blue bounce", (x-4,2,6.6), (.39,.53,1), 494)
    glass = material("Front window glass",(.26,.47,.61))
    glass.surface_render_method = "BLENDED"
    shader = glass.node_tree.nodes["Principled BSDF"]
    shader.inputs["Alpha"].default_value = .08
    shader.inputs["Roughness"].default_value = .19
    mesh("Front display glass",(4.4,.025,5.68),(x+4.55,8,3.50),glass,bevel=0)
    doors = []
    for side in (-1,1):
        hinge_x = x+side*2.24
        hinge = bpy.data.objects.new("Glass door hinge",None)
        bpy.context.scene.collection.objects.link(hinge)
        hinge.location = (hinge_x,8.02,0)
        bpy.context.view_layer.update()
        for dx,dz,size in (
            (0,2.91,(.12,.14,5.82)),
            (-side*2.19,2.91,(.12,.14,5.82)),
            (-side*1.095,.07,(2.2,.14,.14)),
            (-side*1.095,5.76,(2.2,.14,.14)),
            (-side*1.83,2.71,(.28,.19,.10)),
        ):
            frame = mesh("Glazed door frame",size,(hinge_x+dx,8.02,dz),brick)
            frame.parent = hinge
            frame.matrix_parent_inverse = hinge.matrix_world.inverted()
        doors.append((hinge,side))
    return pole,doors


def candy():
    red = material("Candy cherry", (.78,.007,.017), 1.13)
    gold = material("Candy gold", (1,.29,.009), 1.65)
    root = mesh("Candy", (1.05,.64,.55), (0,-.68,3.43), red, "sphere")
    bpy.context.view_layer.update()
    for side in (-1,1):
        wrap = mesh("Foil twist", (.4,.45,.5), (side*.68,-.68,3.43), gold, "cone")
        wrap.rotation_euler.y = side*math.pi/2
        bpy.context.view_layer.update()
        wrap.parent = root
        wrap.matrix_parent_inverse = root.matrix_world.inverted()
    curve = bpy.data.curves.new("Gold swirl", "CURVE")
    curve.dimensions, curve.bevel_depth, curve.bevel_resolution = "3D", .037, 3
    line = curve.splines.new("POLY")
    line.points.add(64)
    for i, p in enumerate(line.points):
        t = i/64
        a = 4.8*math.pi*t
        xx, zz = .49*t*math.cos(a), .244*t*math.sin(a)
        yy = .323*math.sqrt(1-(xx/.525)**2-(zz/.275)**2)
        p.co = (xx, yy, zz, 1)
    stripe = bpy.data.objects.new("Gold swirl", curve)
    bpy.context.scene.collection.objects.link(stripe)
    stripe.parent = root
    curve.materials.append(gold)
    reverse = stripe.copy()
    reverse.data = stripe.data.copy()
    bpy.context.scene.collection.objects.link(reverse)
    reverse.rotation_euler.z = math.pi
    return root


def build(duration):
    bpy.ops.wm.read_factory_settings(use_empty=True)
    scene = light.setup_scene(duration, 32, "Rare Candy")
    scene.world = bpy.data.worlds.new("Midnight blue")
    scene.world.use_nodes = True
    scene.world.node_tree.nodes["Background"].inputs[0].default_value = (.034,.062,.15,1)
    scene.world.node_tree.nodes["Background"].inputs[1].default_value = .39
    pole,doors = store(0)
    scene.use_nodes = True
    nodes = scene.node_tree.nodes
    nodes.clear()
    source = nodes.new("CompositorNodeRLayers")
    glow = nodes.new("CompositorNodeGlare")
    glow.glare_type, glow.quality, glow.threshold = "FOG_GLOW", "HIGH", 1.45
    output = nodes.new("CompositorNodeComposite")
    scene.node_tree.links.new(source.outputs["Image"],glow.inputs["Image"])
    scene.node_tree.links.new(glow.outputs["Image"],output.inputs["Image"])
    return scene, pole, doors, candy()
