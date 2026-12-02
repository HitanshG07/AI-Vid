"""Stage the natural-speed dialogue, cameras and counter effects."""

import json
import math
import sys
from pathlib import Path

import bpy
from mathutils import Vector

EP = Path(__file__).resolve().parents[1]
V7 = EP.parents[1] / "blender_v7"
sys.path.insert(0, str(V7))
from engine import camera_helpers as camera, rig_helpers as rig
from engine import world_helpers as world

bpy.ops.wm.open_mainfile(filepath=str(EP / "cast.blend"))
scene = bpy.context.scene
audio = EP / "audio"
timing = json.loads((audio / "cuts.json").read_text())
words = json.loads((audio / "words.json").read_text())
start = [cut["frame"] for cut in timing["cuts"]]
end = start[1:] + [timing["end_frame"]]
scene.frame_end = end[-1] - 1
scene.render.fps = 24
scene.render.use_motion_blur = False


boy = bpy.data.objects["Boy_rig"]
lily = bpy.data.objects["Lily_rig"]
young_boy = bpy.data.objects["Young Boy_rig"]
young_lily = bpy.data.objects["Young Lily_rig"]


def place(arm, frame, xy, yaw=0, z=0):
    arm.location = (*xy, z)
    arm.rotation_euler.z = math.radians(yaw)
    for prop in ("location", "rotation_euler"):
        arm.keyframe_insert(prop, frame=frame)
    for curve in arm.animation_data.action.fcurves:
        if curve.data_path in ("location", "rotation_euler"):
            curve.keyframe_points[-1].interpolation = "CONSTANT"


pair = ((-2.52, 1), (2.52, 1))
stop = ((1.55, 0.7), (6.70, 0.7))
bench = ((-10.04, -1.36), (-5.67, -1.36))
for i, frame in enumerate(start):
    positions = pair if i in (0, 2) else stop
    wide = i in (0, 2, 6, 8)
    place(boy, frame, positions[0] if i != 1 else (-40, -10), -40 if wide else -22)
    place(lily, frame, positions[1] if i != 1 else (40, -10), 40 if wide else 20)
    place(young_boy, frame, bench[0] if i == 1 else (-38, -12), -36, -.70 if i == 1 else 0)
    place(young_lily, frame, bench[1] if i == 1 else (38, -12), 36, -.70 if i == 1 else 0)

for arm in (boy, lily, young_boy, young_lily):
    for i, frame in enumerate(start):
        rig.pose(arm, frame, bones={"Upperarm.L": (-4, 0, 0), "Upperarm.R": (-4, 0, 0),
                                   "Head": (2 if i in (2, 3) else -2, 0, 0)})

for arm in (young_boy, young_lily):
    for frame, angle in ((0, 0), (start[1], 88), (start[2], 0)):
        rig.pose(arm, frame, bones={"Upperleg.L": (angle, 0, 0), "Upperleg.R": (angle, 0, 0),
                                    "Lowerleg.L": (-angle, 0, 0), "Lowerleg.R": (-angle, 0, 0)},
                 interpolation="CONSTANT")

for offset, arm_angle, elbow in ((8, 12, -7), (16, 47, -18), (23, 62, -24),
                                 (31, 44, -17), (39, 58, -20), (53, -4, 0)):
    rig.pose(young_boy, start[1] + offset,
             bones={"Upperarm.R": (arm_angle, 0, -9), "Lowerarm.R": (elbow, 0, 0)})
rig.animate_wave(lily, start[2] + 7, start[2] + 29, swing_deg=13)
rig.pose(lily, start[2] + 42, bones={"Upperarm.R": (-4, 0, 0), "Lowerarm.R": (0, 0, 0)})
rig.pose(young_lily, start[1] + 10, bones={"Head": (9, -8, 0), "Upperarm.L": (25, 0, -7)})
rig.pose(young_lily, start[1] + 33, bones={"Head": (-3, -7, 0), "Upperarm.L": (0, 0, 0)})
rig.pose(lily, start[0], bones={"Head": (-3, -5, 0), "Upperarm.L": (-5, 0, 0)})
rig.pose(boy, start[0], bones={"Head": (-4, 13, 0), "Upperarm.R": (6, 0, 0)})
rig.pose(boy, start[2] + 26, bones={"Head": (15, 5, 0)})
rig.pose(lily, start[3] + 31, bones={"Head": (-4, -6, 0)})
rig.pose(lily, start[7] + 13, bones={"Head": (-8, 0, 0)})
rig.pose(boy, start[8] + 18, bones={"Head": (-4, 10, 0)})
for arm in (boy, lily, young_boy, young_lily):
    for curve in arm.animation_data.action.fcurves:
        if curve.data_path in ("location", "rotation_euler"):
            for key in curve.keyframe_points:
                key.interpolation = "CONSTANT"
walk_start, walk_end = end[2] - 38, end[2] - 4
walk_destination = (6.05, -0.85)
rig.animate_walk(lily, walk_start, walk_end, pair[1], walk_destination, bob=0.06)
for curve in lily.animation_data.action.fcurves:
    if curve.data_path == "location":
        for key in curve.keyframe_points:
            if round(key.co.x) == walk_end:
                key.interpolation = "CONSTANT"
rig.expression_schedule(young_lily, [(0, "sad"), (start[1] + 38, "happy")])
rig.expression_schedule(young_boy, [(0, "happy")])
rig.expression_schedule(boy, [(0, "sad"), (start[5], "heartbroken"), (start[6], "scared"),
                              (start[8], "happy")])
rig.expression_schedule(lily, [(0, "heartbroken"), (start[2], "sad"), (start[4], "heartbroken"), (start[6], "scared"),
                               (start[7] + 16, "happy")])
stay = next(row for row in words if row["word"].lower().strip(".") == "stay")
say = next(i for i, row in enumerate(words) if row["word"].lower() == "say")
rig.apply_lipsync(lily, str(audio / "mouth.json"), speaking=[
    (round(words[say]["start"] * 24), round(words[say + 1]["end"] * 24))])
rig.apply_lipsync(boy, str(audio / "mouth.json"), speaking=[
    (round(stay["start"] * 24), round(stay["end"] * 24))])


def box(name, position, dimensions, color):
    bpy.ops.mesh.primitive_cube_add(size=1, location=position)
    obj = bpy.context.object
    obj.name = name
    obj.dimensions = dimensions
    bpy.ops.object.transform_apply(location=False, rotation=False, scale=True)
    mat = bpy.data.materials.new(name)
    mat.diffuse_color = (*color, 1)
    obj.data.materials.append(mat)
    bevel = obj.modifiers.new("Rounded edges", "BEVEL")
    bevel.width = 0.08
    bevel.segments = 3
    return obj


case = box("Lily's suitcase", (8.67, 1.04, 0.85), (1.03, 0.68, 1.55), (0.07, 0.24, 0.34))
for x in (8.38, 8.96):
    box("Suitcase raised rib", (x, 1.393, .89), (.074, .12, 1.34), (.35, .55, .64))
    box("Suitcase wheel", (x, 1.04, .105), (.20, .25, .22), (.025, .033, .046))
handle = box("Suitcase grip", (8.67, 1.04, 2.22), (0.61, 0.19, 0.13), (0.05, 0.05, 0.07))
rails = [box("Suitcase handle rail", (x, 1.04, 1.91), (0.08, 0.08, 0.65), (0.36, 0.43, 0.46))
         for x in (8.46, 8.88)]
for part in (handle, *rails):
    part.keyframe_insert("location", frame=start[7] + 19)
    part.location.z -= 0.46
    part.keyframe_insert("location", frame=start[7] + 26)


def text(name, body, color, size, strength=4.25):
    curve = bpy.data.curves.new(name, "FONT")
    curve.body = body
    curve.align_x = "CENTER"
    curve.align_y = "CENTER"
    curve.size = size
    curve.extrude = 0.015
    font = Path("C:/Windows/Fonts/arialbd.ttf")
    if font.exists():
        curve.font = bpy.data.fonts.load(str(font), check_existing=True)
    ob = bpy.data.objects.new(name, curve)
    scene.collection.objects.link(ob)
    mat = bpy.data.materials.new(name)
    mat.use_nodes = True
    nodes = mat.node_tree.nodes
    emission = nodes.new("ShaderNodeEmission")
    emission.inputs["Color"].default_value = (*color, 1)
    emission.inputs["Strength"].default_value = strength
    mat.node_tree.links.new(emission.outputs[0], nodes.get("Material Output").inputs["Surface"])
    curve.materials.append(mat)
    return ob


gold = (1, 0.47, 0.025)
amber = (1, 0.20, 0.045)
blue = (0.20, 0.72, 1)
labels = [(boy, text("One word", "1", amber, 0.98), (0, 2, 3, 5)),
          (boy, text("Zero words", "0", amber, 0.98), (6,)),
          (boy, text("Boy infinity", "∞", gold, 1.24), (6, 8)),
          (lily, text("Lily words", "99", blue, 0.95), (0, 2, 3, 4, 6)),
          (lily, text("Lily infinity", "∞", gold, 1.24), (6, 7, 8))]
for value in ("12", "5", "1"):
    labels.append((young_boy, text("Flashback " + value, value, amber, 0.82), (1,)))


def pill(cam):
    width, tall, radius = 4.6, .89, .40
    vertices = []
    for cx, cy, angle in ((width / 2 - radius, tall / 2 - radius, 0),
                          (-width / 2 + radius, tall / 2 - radius, 90),
                          (-width / 2 + radius, -tall / 2 + radius, 180),
                          (width / 2 - radius, -tall / 2 + radius, 270)):
        for n in range(10):
            rad = math.radians(angle + n * 10)
            vertices.append((cx + radius * math.cos(rad), cy + radius * math.sin(rad), 0))
    mesh = bpy.data.meshes.new("Rounded navy banner")
    mesh.from_pydata(vertices, [], [tuple(range(len(vertices)))])
    mesh.update()
    banner = bpy.data.objects.new(mesh.name, mesh)
    scene.collection.objects.link(banner)
    mat = bpy.data.materials.new("Banner navy")
    mat.use_nodes = True
    mat.node_tree.nodes["Principled BSDF"].inputs["Base Color"].default_value = (.005, .014, .045, 1)
    mesh.materials.append(mat)
    banner.location = cam.matrix_world @ Vector((0, 2.85, -11.14))
    banner.rotation_euler = cam.rotation_euler
    return banner


def visibility(ob, frame, state):
    ob.hide_render = not state
    ob.keyframe_insert("hide_render", frame=frame)


shots = [(boy, lily), (young_boy, young_lily), (boy, lily), (lily,), (lily,),
         (boy,), (boy, lily), (lily,), (boy, lily)]
offsets = (0, 0, 0, -12, -14, 15, 0, -14, 0)
for i, (frame, actors) in enumerate(zip(start, shots)):
    scene.frame_set(frame)
    cam = camera.make_camera(f"{i + 1:02d} " + actors[0].name)
    if len(actors) == 2:
        camera.frame_group(cam, actors, lens=31, margin=1.04, height=3.75 if i != 1 else 2.20)
        if i == 0:
            camera.look_at(cam, (0, 1, 3.72))
    else:
        close = i in (4, 5, 7)
        camera.frame_shot(cam, actors[0], "closeup" if close else "medium",
                          side_deg=offsets[i], dist_scale=1.48 if i == 7 else (1.30 if close else 1.18))
        aim = rig.head_world(actors[0]) + Vector((0, 0, 0.22 if close else -0.52))
        if i == 3:
            cam.location += Vector((.25, 3.3, .14))
            aim += Vector((.47, 0, -.72))
        elif i == 7:
            aim += Vector((0.25, 0, -0.40))
        camera.look_at(cam, aim)
    cam.data.dof.use_dof = True
    cam.data.dof.aperture_fstop = 2.8
    focus = sum((rig.head_world(actor) for actor in actors), Vector()) / len(actors)
    cam.data.dof.focus_distance = (focus - cam.location).length
    camera.cut_to(cam, frame)
    for arm, label, visible_shots in labels:
        boost = 1.40 if i in (0, 6, 8) else 1.0
        point = rig.head_world(arm) + Vector((0, 0, (1.56 if boost > 1 else 1.42) * arm.scale.z))
        label.location = point
        label.scale = (boost,) * 3
        label.rotation_euler = (cam.location - point).to_track_quat("Z", "Y").to_euler()
        for field in ("location", "rotation_euler", "scale"):
            label.keyframe_insert(field, frame=frame)
            for curve in label.animation_data.action.fcurves:
                if curve.data_path == field:
                    curve.keyframe_points[-1].interpolation = "CONSTANT"
        visible = i in visible_shots
        if i == 1 and label.name.startswith("Flashback"):
            visible = label.data.body == "12"
        if i == 6 and "infinity" in label.name:
            visible = False
        visibility(label, frame, visible)
    if i == 0:
        hook = text("Opening hook", "1 WORD LEFT?!", (1, .73, .10), .65, strength=1.45)
        hook.visible_shadow = False
        bpy.context.view_layer.update()
        banner = pill(cam)
        hook.location = cam.matrix_world @ Vector((0, 2.82, -11))
        hook.rotation_euler = cam.rotation_euler
        for item in (hook, banner):
            visibility(item, 0, True)
            visibility(item, min(72, end[0] - 1), False)

lily_counter = bpy.data.objects["Lily words"]
for frame in range(walk_start, walk_end + 1):
    scene.frame_set(frame)
    lily_counter.location = rig.head_world(lily) + Vector((0, 0, 1.42))
    lily_counter.keyframe_insert("location", frame=frame)
visibility(lily_counter, walk_end - 8, False)

for name, frame, state in (
    ("Flashback 12", start[1] + 24, False), ("Flashback 5", start[1] + 24, True),
    ("Flashback 5", start[1] + 52, False), ("Flashback 1", start[1] + 52, True),
    ("One word", round(stay["end"] * 24), False), ("Zero words", round(stay["end"] * 24), True),
    ("Zero words", start[6] + 13, False), ("Lily words", start[6] + 13, False),
    ("Boy infinity", start[6] + 13, True), ("Lily infinity", start[6] + 13, True),
):
    visibility(bpy.data.objects[name], frame, state)

reveal = start[6] + 13
bpy.ops.mesh.primitive_ico_sphere_add(subdivisions=1, radius=1)
sample = bpy.context.object
spark_mesh = sample.data
spark_mesh.materials.append(bpy.data.objects["Boy infinity"].data.materials[0])
bpy.data.objects.remove(sample, do_unlink=True)
for birth, targets, lifetime, spread in ((reveal, (boy, lily), 30, 1.55),
                                          (start[7], (lily,), 44, 1.03),
                                          (start[8], (boy, lily), 55, 1.40)):
    scene.frame_set(birth)
    for arm in targets:
        origin = rig.head_world(arm) + Vector((0, -.13, 1.55))
        for n in range(14):
            angle = n * math.tau / 14
            direction = Vector((math.cos(angle), .24 * math.sin(n * 2.4),
                                .12 + abs(math.sin(angle * 2.5)) * .54))
            spark = bpy.data.objects.new(f"{arm.name} gold sparkle {birth} {n + 1}", spark_mesh)
            scene.collection.objects.link(spark)
            spark.scale = (.041 + (n % 3) * .014,) * 3
            spark.location = origin + direction * (.34 + (n % 4) * .13)
            born = birth + n % 7
            spark.keyframe_insert("location", frame=born)
            spark.location = origin + direction * (spread + (n % 4) * .16) + Vector((0, 0, 1.11))
            spark.keyframe_insert("location", frame=birth + lifetime)
            visibility(spark, 0, False)
            visibility(spark, born, True)
            visibility(spark, birth + lifetime, False)

scene.use_nodes = True
tree = scene.node_tree
layers = tree.nodes.get("Render Layers")
composite = tree.nodes.get("Composite")
glare = tree.nodes.new("CompositorNodeGlare")
glare.glare_type, glare.quality, glare.threshold, glare.size = "FOG_GLOW", "HIGH", 1.8, 8
tree.links.new(layers.outputs["Image"], glare.inputs["Image"])
tree.links.new(glare.outputs["Image"], composite.inputs["Image"])

camera.assert_no_key_on_cuts()
scene.frame_set(0)
world.assert_nothing_packed()
bpy.ops.wm.save_as_mainfile(filepath=str(EP / "scene.blend"))
