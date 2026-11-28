"""QA: hair fit vs head (Front / 3-4 / Side for Sam and Toby). Run after 02_cast.py, with normal Python:
    python scripts/qa_hair_fit.py
Runs itself inside Blender to render, prints each hair's rig-space overhang past the head
(back/front, studs), then builds qa_stills/hair_fit_check.png. Never saves scene.blend.
"""
import math
import os
import subprocess
import sys

HERE = os.path.dirname(os.path.abspath(__file__))
EP = os.path.dirname(HERE)
OUT = os.path.join(EP, "qa_stills")
TMP = os.path.join(OUT, "_hairfit")
CAST = ("Sam", "Toby")
VIEWS = (("Front", 0), ("3-4", 40), ("Left", -90), ("Right", 90))


def render():
    sys.path.insert(0, HERE)
    import bpy
    from mathutils import Vector
    from _common import open_scene
    from engine import rig_helpers as rig

    open_scene()
    sc = bpy.context.scene
    sc.timeline_markers.clear()          # marker-bound cameras would override sc.camera
    for name in CAST:                    # rest pose: a keyed head turn would skew the side view + numbers
        arm = bpy.data.objects[f"{name}_rig"]
        if arm.animation_data:
            arm.animation_data.action = None
        for pb in arm.pose.bones:
            pb.location, pb.scale = (0, 0, 0), (1, 1, 1)
            pb.rotation_quaternion, pb.rotation_euler = (1, 0, 0, 0), (0, 0, 0)
    sc.frame_set(0)
    cam =bpy.data.objects.new("QA_HairCam", bpy.data.cameras.new("QA_HairCam"))
    sc.collection.objects.link(cam)
    cam.data.lens = 50
    sc.camera = cam
    r = sc.render
    r.resolution_x, r.resolution_y, r.resolution_percentage = 900, 640, 50
    os.makedirs(TMP, exist_ok=True)
    for name in CAST:
        arm = bpy.data.objects[f"{name}_rig"]
        hair = bpy.data.objects[f"{arm.name}_Hair"]
        hlo, hhi = rig._head_bounds(arm)
        to_rig = arm.matrix_world.inverted() @ hair.matrix_world
        ys = [(to_rig @ v.co).y for v in hair.data.vertices]
        print(f"[HAIR FIT] {name}: back overhang {hlo.y - min(ys):+.3f}  front overhang {max(ys) - hhi.y:+.3f}  "
              f"(head depth {hhi.y - hlo.y:.3f}, hair depth {max(ys) - min(ys):.3f})  "
              f"blocks_face={rig.hair_blocks_face(arm, hair)}")
        c = arm.matrix_world @ ((hlo + hhi) / 2)
        fwd = rig.forward(arm)
        right = (arm.matrix_world.to_3x3() @ Vector((1, 0, 0))).normalized()
        for label, ang in VIEWS:
            a = math.radians(ang)
            cam.location = c + (fwd * math.cos(a) + right * math.sin(a)) * 5.0 * arm.scale[0] \
                + Vector((0, 0, 0.25 * arm.scale[0]))
            cam.rotation_euler = (c - cam.location).to_track_quat("-Z", "Y").to_euler()
            r.filepath = os.path.join(TMP, f"{name}_{label}.png")
            bpy.ops.render.render(write_still=True)


def sheet():
    sys.path.insert(0, os.path.abspath(os.path.join(EP, "..", "..", "blender_v7")))
    from engine import BLENDER_EXE
    from PIL import Image, ImageDraw
    p = subprocess.run([BLENDER_EXE, "-b", "--factory-startup", "--python-exit-code", "1", "--python", __file__],
                       capture_output=True, text=True, encoding="utf-8", errors="replace")
    print("\n".join(l for l in p.stdout.splitlines() if l.startswith("[HAIR FIT]")))
    if p.returncode:
        sys.exit(p.stdout[-3000:] + p.stderr[-2000:])
    w, h, bar = 450, 320, 24
    im = Image.new("RGB", (w * len(VIEWS), (h + bar) * len(CAST)), (20, 20, 20))
    d = ImageDraw.Draw(im)
    for row, name in enumerate(CAST):
        for col, (label, _) in enumerate(VIEWS):
            tile = Image.open(os.path.join(TMP, f"{name}_{label}.png")).convert("RGB").resize((w, h))
            im.paste(tile, (col * w, row * (h + bar) + bar))
            d.text((col * w + 6, row * (h + bar) + 6), f"{name} - {label}", fill=(240, 200, 90))
    im.save(os.path.join(OUT, "hair_fit_check.png"))
    print("SHEET:", os.path.join(OUT, "hair_fit_check.png"))


if __name__ == "__main__":
    try:
        import bpy  # noqa: F401
        render()
    except ImportError:
        sheet()
