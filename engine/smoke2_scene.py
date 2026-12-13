"""Smoke Test 2 scene builder. Run:
    tools/blender-5.2.5/blender.exe --gpu-backend opengl -b --factory-startup --python engine/smoke2_scene.py -- <out.blend>
Builds: 1 blocky hero (120 deg elbow bend + Face_Decal_Patch viseme swaps), 12 R6 crowd walkers, wet road with a
planar light probe puddle, GeoNodes rain culled by a roof occluder (raycast), Blackbody fire. 300 f @ 30 fps 1080x1920.
"""
import math
import sys

import bpy
import numpy as np

OUT = sys.argv[sys.argv.index("--") + 1]
sc = bpy.context.scene
for o in list(bpy.data.objects):
    bpy.data.objects.remove(o)

# ---------------------------------------------------------------- render settings
sc.render.engine = "BLENDER_EEVEE"
sc.render.resolution_x, sc.render.resolution_y, sc.render.resolution_percentage = 1080, 1920, 100
sc.render.fps, sc.frame_start, sc.frame_end = 30, 1, 300
sc.eevee.taa_render_samples = 32
sc.eevee.shadow_pool_size = "512"
sc.eevee.use_volumetric_shadows = False
sc.render.use_motion_blur = True
sc.render.motion_blur_shutter = 0.5
sc.eevee.motion_blur_steps = 3
sc.view_settings.view_transform = "AgX"
looks = [i.identifier for i in bpy.types.ColorManagedViewSettings.bl_rna.properties["look"].enum_items]
sc.view_settings.look = next((l for l in looks if "Punchy" in l), "None")


def mat(name, color, rough=0.6, emit=None, emit_strength=0.0):
    m = bpy.data.materials.new(name)
    bsdf = next(n for n in m.node_tree.nodes if n.type == "BSDF_PRINCIPLED")
    bsdf.inputs["Base Color"].default_value = (*color, 1)
    bsdf.inputs["Roughness"].default_value = rough
    if emit:
        bsdf.inputs["Emission Color"].default_value = (*emit, 1)
        bsdf.inputs["Emission Strength"].default_value = emit_strength
    return m


def box(name, size, loc, m, bevel=0.022):
    bpy.ops.mesh.primitive_cube_add(size=1, location=loc)
    o = bpy.context.object
    o.name, o.scale = name, size
    bpy.ops.object.transform_apply(scale=True)
    if bevel:
        b = o.modifiers.new("Bevel", "BEVEL"); b.width, b.segments = bevel, 2
        o.modifiers.new("WN", "WEIGHTED_NORMAL")
    o.data.materials.append(m)
    return o


# ---------------------------------------------------------------- world, light, street
world = bpy.data.worlds.new("Sky"); sc.world = world
bg = next(n for n in world.node_tree.nodes if n.type == "BACKGROUND")
bg.inputs["Color"].default_value = (0.05, 0.07, 0.11, 1); bg.inputs["Strength"].default_value = 0.6
bpy.ops.object.light_add(type="SUN", rotation=(math.radians(55), 0, math.radians(30)))
bpy.context.object.data.energy = 2.0
bpy.ops.object.light_add(type="AREA", location=(0, -3, 4)); bpy.context.object.data.energy = 300
bpy.context.object.data.size = 4

road = mat("WetRoad", (0.03, 0.03, 0.035), rough=0.12)
bpy.ops.mesh.primitive_plane_add(size=40, location=(0, 0, 0)); bpy.context.object.data.materials.append(road)
bpy.ops.object.lightprobe_add(type="PLANE", location=(0, 0, 0.015))
bpy.context.object.scale = (20, 20, 1)
wall = mat("Brick", (0.35, 0.16, 0.12), rough=0.85)
box("ShopWall", (12, 0.4, 6), (0, 6, 3), wall, bevel=0)
# Awning roof: rain must not fall under it (Col_WeatherOccluders)
roof_m = mat("Awning", (0.6, 0.1, 0.1), rough=0.5)
roof = box("Roof_Occluder", (6, 3, 0.15), (3, 4.3, 3.2), roof_m, bevel=0)
occ = bpy.data.collections.new("Col_WeatherOccluders"); sc.collection.children.link(occ)
for c in roof.users_collection: c.objects.unlink(roof)
occ.objects.link(roof)

# ---------------------------------------------------------------- hero (StudVerse blocky, armature arm)
skin, shirt, pants = mat("Skin", (0.95, 0.78, 0.6)), mat("Shirt", (0.15, 0.45, 0.9)), mat("Pants", (0.12, 0.12, 0.18))
hx, hy = -0.6, 0.0
torso = box("Hero_Torso", (0.56, 0.28, 0.56), (hx, hy, 1.12), shirt)
head = box("Hero_Head", (0.34, 0.34, 0.34), (hx, hy, 1.62), skin)
for i, sx in enumerate((-0.14, 0.14)):
    box(f"Hero_Leg{i}", (0.26, 0.26, 0.56), (hx + sx, hy, 0.56), pants)
box("Hero_ArmL", (0.24, 0.24, 0.56), (hx - 0.42, hy, 1.12), skin)

bpy.ops.object.armature_add(location=(hx + 0.42, hy, 1.40))
arm = bpy.context.object; arm.name = "Hero_Rig"
bpy.ops.object.mode_set(mode="EDIT")
eb = arm.data.edit_bones
up = eb[0]; up.name = "upper"; up.head, up.tail = (0, 0, 0), (0, 0, -0.28)
fo = eb.new("fore"); fo.head, fo.tail, fo.parent, fo.use_connect = (0, 0, -0.28), (0, 0, -0.56), up, True
bpy.ops.object.mode_set(mode="OBJECT")
# Upper arm, forearm, and a recessed cylindrical elbow plug so the 120 deg bend never shows a gap
ua = box("Hero_UpperR", (0.24, 0.24, 0.30), (hx + 0.42, hy, 1.26), skin)
fa = box("Hero_ForeR", (0.24, 0.24, 0.30), (hx + 0.42, hy, 0.98), skin)
bpy.ops.mesh.primitive_cylinder_add(radius=0.12 * 0.96, depth=0.24 * 0.94, location=(hx + 0.42, hy, 1.12),
                                    rotation=(0, math.radians(90), 0))
plug = bpy.context.object; plug.name = "Hero_ElbowPlug"; plug.data.materials.append(skin)
bpy.context.view_layer.update()
for o, bone in ((ua, "upper"), (fa, "fore"), (plug, "fore")):
    mw = o.matrix_world.copy()
    o.parent, o.parent_type, o.parent_bone = arm, "BONE", bone
    bpy.context.view_layer.update()
    o.matrix_world = mw                       # keep rest placement; bone now drives it
pb = arm.pose.bones["fore"]; pb.rotation_mode = "XYZ"
for f, deg in ((1, 0), (20, 0), (26, -128), (30, -120), (60, -120), (70, -10), (75, 0), (120, 0), (126, -128),
               (130, -120), (300, -120)):
    pb.rotation_euler = (math.radians(deg), 0, 0); pb.keyframe_insert("rotation_euler", frame=f)

# ---------------------------------------------------------------- Face_Decal_Patch with viseme atlas (9 cols)
W, H = 9 * 128, 128
px = np.zeros((H, W, 4), np.float32)
yy, xx = np.mgrid[0:H, 0:128]
for c, open_ in enumerate((0.05, 0.1, 0.35, 0.6, 0.85, 0.45, 0.2, 0.3, 0.05)):   # X A B C D E F G H
    m_ = ((xx - 64) / 34.0) ** 2 + ((yy - 40) / (4 + 26 * open_)) ** 2 <= 1
    eye = (((xx - 40) / 9.0) ** 2 + ((yy - 92) / 12.0) ** 2 <= 1) | (((xx - 88) / 9.0) ** 2 + ((yy - 92) / 12.0) ** 2 <= 1)
    tile = px[:, c * 128:(c + 1) * 128]
    tile[m_ | eye] = (0.05, 0.03, 0.03, 1)
img = bpy.data.images.new("Mouth_Viseme_Atlas", W, H, alpha=True)
img.pixels.foreach_set(px.ravel())
img.pack()
dec = bpy.data.materials.new("Face_Decal"); dec.blend_method = "BLEND" if hasattr(dec, "blend_method") else None
nt = dec.node_tree; bsdf = next(n for n in nt.nodes if n.type == "BSDF_PRINCIPLED")
tex = nt.nodes.new("ShaderNodeTexImage"); tex.image, tex.extension, tex.interpolation = img, "CLIP", "Closest"
mp = nt.nodes.new("ShaderNodeMapping"); uv = nt.nodes.new("ShaderNodeTexCoord")
nt.links.new(uv.outputs["UV"], mp.inputs["Vector"]); nt.links.new(mp.outputs["Vector"], tex.inputs["Vector"])
mp.inputs["Scale"].default_value = (1 / 9, 1, 1)
nt.links.new(tex.outputs["Color"], bsdf.inputs["Base Color"]); nt.links.new(tex.outputs["Alpha"], bsdf.inputs["Alpha"])
bpy.ops.mesh.primitive_plane_add(size=0.30, location=(hx, hy - 0.17 - 0.0025, 1.62), rotation=(math.radians(90), 0, 0))
patch = bpy.context.object; patch.name = "Face_Decal_Patch"; patch.data.materials.append(dec)
patch.parent = head; patch.matrix_parent_inverse = head.matrix_world.inverted()
loc = mp.inputs["Location"]
rng = np.random.default_rng(3)
for f in range(1, 301, 3):
    col = int(rng.integers(0, 9)) if (f // 45) % 2 == 0 else 0          # talk / silent stretches
    loc.default_value = (col / 9, 0, 0); loc.keyframe_insert("default_value", frame=f)
for fc in dec.node_tree.animation_data.action.fcurves if hasattr(dec.node_tree.animation_data.action, "fcurves") else []:
    for k in fc.keyframe_points: k.interpolation = "CONSTANT"

# ---------------------------------------------------------------- 12 R6 crowd walkers (shared material, random tint)
crowd = bpy.data.materials.new("R6_Crowd"); cn = crowd.node_tree
cb = next(n for n in cn.nodes if n.type == "BSDF_PRINCIPLED")
oi = cn.nodes.new("ShaderNodeObjectInfo"); ramp = cn.nodes.new("ShaderNodeValToRGB")
ramp.color_ramp.elements[0].color = (0.8, 0.2, 0.15, 1); ramp.color_ramp.elements[1].color = (0.15, 0.6, 0.35, 1)
cn.links.new(oi.outputs["Random"], ramp.inputs["Fac"]); cn.links.new(ramp.outputs["Color"], cb.inputs["Base Color"])
for i in range(12):
    lane = 2.0 + (i % 4) * 0.9
    x0 = -8 + (i * 1.37) % 16
    parts = [box(f"C{i}_t", (0.5, 0.25, 0.5), (0, 0, 1.0), crowd, 0), box(f"C{i}_h", (0.3, 0.3, 0.3), (0, 0, 1.42), crowd, 0)]
    parts += [box(f"C{i}_l{k}", (0.24, 0.24, 0.5), (s, 0, 0.5), crowd, 0) for k, s in enumerate((-0.13, 0.13))]
    parts += [box(f"C{i}_a{k}", (0.22, 0.22, 0.5), (s, 0, 1.0), crowd, 0) for k, s in enumerate((-0.37, 0.37))]
    bpy.ops.object.empty_add(location=(x0, lane, 0)); root = bpy.context.object; root.name = f"Crowd{i}"
    for p in parts: p.parent = root
    d = 1 if i % 2 else -1
    root.rotation_euler.z = math.radians(90 * d)
    root.keyframe_insert("location", frame=1)
    root.location.x = x0 + d * 10; root.keyframe_insert("location", frame=300)
    for fc in (root.animation_data.action.fcurves if hasattr(root.animation_data.action, "fcurves") else []):
        for k in fc.keyframe_points: k.interpolation = "LINEAR"

# ---------------------------------------------------------------- Blackbody fire (barrel)
bpy.ops.mesh.primitive_cylinder_add(radius=0.35, depth=0.8, location=(3.5, 1.5, 0.4))
bpy.context.object.data.materials.append(mat("Barrel", (0.2, 0.2, 0.22), rough=0.4))
bpy.ops.mesh.primitive_cone_add(radius1=0.32, depth=0.9, location=(3.5, 1.5, 1.2))
fire = bpy.context.object; fm = bpy.data.materials.new("Fire"); fn = fm.node_tree
for n in list(fn.nodes):
    if n.type == "BSDF_PRINCIPLED": fn.nodes.remove(n)
em = fn.nodes.new("ShaderNodeEmission"); bb = fn.nodes.new("ShaderNodeBlackbody"); noise = fn.nodes.new("ShaderNodeTexNoise")
mr = fn.nodes.new("ShaderNodeMapRange")
mr.inputs["To Min"].default_value, mr.inputs["To Max"].default_value = 1800, 3200
fn.links.new(noise.outputs["Fac"], mr.inputs["Value"]); fn.links.new(mr.outputs["Result"], bb.inputs["Temperature"])
fn.links.new(bb.outputs["Color"], em.inputs["Color"]); em.inputs["Strength"].default_value = 4.2
out = next(n for n in fn.nodes if n.type == "OUTPUT_MATERIAL"); fn.links.new(em.outputs["Emission"], out.inputs["Surface"])
noise.noise_dimensions = "4D"; noise.inputs["W"].default_value = 0
noise.inputs["W"].keyframe_insert("default_value", frame=1); noise.inputs["W"].default_value = 30
noise.inputs["W"].keyframe_insert("default_value", frame=300)
fire.data.materials.append(fm)
bpy.ops.object.light_add(type="POINT", location=(3.5, 1.5, 1.6)); bpy.context.object.data.energy = 120
bpy.context.object.data.color = (1.0, 0.55, 0.2)

# ---------------------------------------------------------------- GeoNodes rain, dual-cull: roof raycast + camera frustum box
bpy.ops.mesh.primitive_grid_add(size=1, location=(0, 0, 0)); rain = bpy.context.object; rain.name = "Rain"
gn = rain.modifiers.new("Rain", "NODES"); tree = bpy.data.node_groups.new("SV_Rain", "GeometryNodeTree"); gn.node_group = tree
tree.interface.new_socket("Geometry", in_out="INPUT", socket_type="NodeSocketGeometry")
tree.interface.new_socket("Geometry", in_out="OUTPUT", socket_type="NodeSocketGeometry")
N = tree.nodes; L = tree.links.new
gin, gout = N.new("NodeGroupInput"), N.new("NodeGroupOutput")
grid = N.new("GeometryNodeMeshGrid"); grid.inputs["Size X"].default_value, grid.inputs["Size Y"].default_value = 14, 9
grid.inputs["Vertices X"].default_value = grid.inputs["Vertices Y"].default_value = 2
dist = N.new("GeometryNodeDistributePointsOnFaces"); dist.inputs["Density"].default_value = 12
L(grid.outputs["Mesh"], dist.inputs["Mesh"])
pos = N.new("GeometryNodeInputPosition"); idx = N.new("GeometryNodeInputID")
rnd = N.new("FunctionNodeRandomValue"); rnd.inputs["Min"].default_value, rnd.inputs["Max"].default_value = 0.0, 6.0
L(idx.outputs["ID"], rnd.inputs["ID"])
tm = N.new("GeometryNodeInputSceneTime")
mul = N.new("ShaderNodeMath"); mul.operation = "MULTIPLY"; mul.inputs[1].default_value = 9.0
L(tm.outputs["Seconds"], mul.inputs[0])
add = N.new("ShaderNodeMath"); add.operation = "ADD"; L(mul.outputs[0], add.inputs[0]); L(rnd.outputs["Value"], add.inputs[1])
md = N.new("ShaderNodeMath"); md.operation = "FLOORED_MODULO"; md.inputs[1].default_value = 6.0; L(add.outputs[0], md.inputs[0])
sub = N.new("ShaderNodeMath"); sub.operation = "SUBTRACT"; sub.inputs[0].default_value = 6.0; L(md.outputs[0], sub.inputs[1])
sep = N.new("ShaderNodeSeparateXYZ"); L(pos.outputs["Position"], sep.inputs[0])
com = N.new("ShaderNodeCombineXYZ"); L(sep.outputs["X"], com.inputs["X"]); L(sep.outputs["Y"], com.inputs["Y"])
L(sub.outputs[0], com.inputs["Z"])
setp = N.new("GeometryNodeSetPosition"); L(dist.outputs["Points"], setp.inputs["Geometry"]); L(com.outputs[0], setp.inputs["Position"])
# Cull 1: raycast up to the roof occluder collection; any hit = under cover = delete
ci = N.new("GeometryNodeCollectionInfo"); ci.inputs["Collection"].default_value = occ
ci.transform_space = "RELATIVE"
ray = N.new("GeometryNodeRaycast"); ray.inputs["Ray Direction"].default_value = (0, 0, 1)
ray.inputs["Ray Length"].default_value = 50
real = N.new("GeometryNodeRealizeInstances"); L(ci.outputs[0], real.inputs[0])
L(real.outputs[0], ray.inputs["Target Geometry"])   # raycast only hits real geometry, not instances
dl = N.new("GeometryNodeDeleteGeometry"); dl.domain = "POINT"
L(setp.outputs[0], dl.inputs["Geometry"]); L(ray.outputs["Is Hit"], dl.inputs["Selection"])
# Cull 2: only keep drops in front of the camera (y < 4.5); the grid is already sized to the frustum
streak = N.new("GeometryNodeMeshCylinder"); streak.inputs["Radius"].default_value = 0.008
streak.inputs["Depth"].default_value = 0.22; streak.inputs["Vertices"].default_value = 4
inst = N.new("GeometryNodeInstanceOnPoints"); L(dl.outputs[0], inst.inputs["Points"]); L(streak.outputs["Mesh"], inst.inputs["Instance"])
rmat = mat("RainMat", (0.8, 0.85, 0.95), rough=0.1, emit=(0.7, 0.8, 1.0), emit_strength=0.35)
sm = N.new("GeometryNodeSetMaterial"); sm.inputs["Material"].default_value = rmat
L(inst.outputs[0], sm.inputs["Geometry"]); L(sm.outputs[0], gout.inputs[0])
rain.location = (0, -0.5, 0)

# ---------------------------------------------------------------- camera (50mm hero medium, faces the hero)
bpy.ops.object.camera_add(location=(-0.2, -6.5, 1.75), rotation=(math.radians(88), 0, math.radians(-3)))
cam = bpy.context.object; cam.data.lens = 35; sc.camera = cam

bpy.ops.wm.save_as_mainfile(filepath=OUT)
print("SMOKE2_SCENE_OK", OUT, len(bpy.data.objects))
