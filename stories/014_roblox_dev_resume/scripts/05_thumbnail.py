"""Render a clean, uncropped 1080x1920 thumbnail: 4-character high-rise office composition + bold PIL typography."""
import math
import subprocess
import sys
from pathlib import Path

EP = Path(__file__).resolve().parents[1]
RAW_PNG = EP / "output" / "_thumb_raw.png"
OUT_JPG = EP / "output" / "thumbnail.jpg"


def composite_text():
    """Overlay crisp bold YouTube Shorts thumbnail typography onto the rendered Blender frame."""
    from PIL import Image, ImageDraw, ImageFont

    im = Image.open(RAW_PNG).convert("RGBA")
    W, H = im.size  # 1080 x 1920

    # Top navy gradient covering upper safe zone
    grad = Image.new("RGBA", (W, H), (0, 0, 0, 0))
    gdr = ImageDraw.Draw(grad)
    for y in range(0, 620):
        alpha = int(175 * (1.0 - y / 620.0) ** 1.35)
        gdr.line([(0, y), (W, y)], fill=(12, 20, 36, alpha))
    im = Image.alpha_composite(im, grad)

    dr = ImageDraw.Draw(im)
    try:
        font_badge = ImageFont.truetype("arialbd.ttf", 40)
        font_big = ImageFont.truetype("arialbd.ttf", 116)
        font_huge = ImageFont.truetype("arialbd.ttf", 124)
    except OSError:
        font_badge = font_big = font_huge = ImageFont.load_default()

    # Lowered into YouTube Shorts safe zone so top crop never hides the badge
    badge_text = "ROBLOX INTERVIEW"
    bbox = dr.textbbox((0, 0), badge_text, font=font_badge)
    bw, bh = bbox[2] - bbox[0], bbox[3] - bbox[1]
    bx0, by0 = (W - bw) // 2 - 30, 175
    bx1, by1 = (W + bw) // 2 + 30, by0 + bh + 28
    dr.rounded_rectangle((bx0 + 4, by0 + 6, bx1 + 4, by1 + 6), radius=18, fill=(0, 0, 0, 180))
    dr.rounded_rectangle((bx0, by0, bx1, by1), radius=18, fill=(215, 28, 28, 255), outline=(255, 255, 255, 255), width=4)
    dr.text((W // 2, (by0 + by1) // 2), badge_text, font=font_badge, fill=(255, 255, 255, 255), anchor="mm")

    def draw_stroked_center(y_pos, text, font, fill_col, stroke_w=11):
        dr.text((W // 2 + 6, y_pos + 10), text, font=font, fill=(0, 0, 0, 220), anchor="mm",
                stroke_width=stroke_w, stroke_fill=(0, 0, 0, 220))
        dr.text((W // 2, y_pos), text, font=font, fill=fill_col, anchor="mm",
                stroke_width=stroke_w, stroke_fill=(10, 12, 18, 255))

    draw_stroked_center(325, "LIED ON", font_big, (255, 255, 255, 255), stroke_w=11)
    draw_stroked_center(452, "EVERY LINE", font_huge, (255, 220, 25, 255), stroke_w=12)

    im.convert("RGB").save(OUT_JPG, quality=95)
    RAW_PNG.unlink(missing_ok=True)
    print("THUMBNAIL_OK", OUT_JPG)


def render_blender_frame():
    import bpy
    from mathutils import Vector

    sys.path[:0] = [str(EP.parents[1] / "blender_v7"), str(EP / "scripts")]
    from engine import camera_helpers as camera
    from engine import rig_helpers as rig

    scene = bpy.context.scene
    frame = 10
    scene.frame_set(frame)

    applicant = bpy.data.objects["Applicant_rig"]
    interviewer1 = bpy.data.objects["Interviewer1_rig"]
    interviewer2 = bpy.data.objects["Interviewer2_rig"]
    marcus = bpy.data.objects["Marcus_rig"]

    for actor in (applicant, interviewer1, interviewer2, marcus):
        actor.animation_data_clear()

    # Clear foreground sightlines
    for hide_name in ("Chair_Applicant", "Marcus_Chair_Jacket", "Applicant_Paper", "Applicant_Paper_Title"):
        if hide_name in bpy.data.objects:
            bpy.data.objects[hide_name].hide_render = True

    # 1) Applicant on left-foreground, angled toward center, smug thumbs-up tucked cleanly inside frame
    applicant.location = (-2.05, -2.55, 0.0)
    applicant.rotation_euler = (0, 0, math.radians(-145))
    rig.pose(applicant, frame, bones={
        "Upperleg.R": (0, 0, 0), "Upperleg.L": (0, 0, 0),
        "Lowerleg.R": (0, 0, 0), "Lowerleg.L": (0, 0, 0),
        "Uppertorso": (-4, 0, 0), "Head": (4, -14, 0),
        "Upperarm.R": (8, 0, -6), "Lowerarm.R": (-20, 0, 0),
        "Upperarm.L": (62, 0, 4), "Lowerarm.L": (-64, 0, 0),
    })
    rig.mouth_schedule(applicant, [(frame, "smile")])
    rig.eyes_schedule(applicant, [(frame, "normal")])

    # 2) Marcus on right-foreground, angled toward center, deadpan in red PIZZA gear holding pizza box
    marcus.location = (2.05, -2.55, 0.0)
    marcus.rotation_euler = (0, 0, math.radians(145))
    rig.pose(marcus, frame, bones={
        "Upperleg.R": (0, 0, 0), "Upperleg.L": (0, 0, 0),
        "Lowerleg.R": (0, 0, 0), "Lowerleg.L": (0, 0, 0),
        "Uppertorso": (0, 0, 0), "Head": (2, 14, 0),
        "Upperarm.R": (46, 0, -2), "Lowerarm.R": (-38, 0, 0),
        "Upperarm.L": (46, 0, 2), "Lowerarm.L": (-38, 0, 0),
    })
    rig.eyes_schedule(marcus, [(frame, "normal")])
    rig.mouth_schedule(marcus, [(frame, "closed")])

    # 3) Shocked Interviewer 1 & furious Interviewer 2 centered behind the conference table (unobstructed!)
    interviewer1.location = (-1.10, 1.55, 0.35)
    interviewer1.rotation_euler = (0, 0, math.radians(176))
    rig.pose(interviewer1, frame, bones={
        "Upperleg.R": (0, 0, 0), "Upperleg.L": (0, 0, 0),
        "Lowerleg.R": (0, 0, 0), "Lowerleg.L": (0, 0, 0),
        "Uppertorso": (10, 0, 0), "Head": (0, 4, 0),
        "Upperarm.R": (56, 0, -6), "Lowerarm.R": (-28, 0, 0),
        "Upperarm.L": (32, 0, 10), "Lowerarm.L": (-28, 0, 0),
    })
    rig.eyes_schedule(interviewer1, [(frame, "wide")])
    rig.mouth_schedule(interviewer1, [(frame, "o")])

    interviewer2.location = (1.10, 1.55, 0.35)
    interviewer2.rotation_euler = (0, 0, math.radians(184))
    rig.pose(interviewer2, frame, bones={
        "Upperleg.R": (0, 0, 0), "Upperleg.L": (0, 0, 0),
        "Lowerleg.R": (0, 0, 0), "Lowerleg.L": (0, 0, 0),
        "Uppertorso": (12, 0, 0), "Head": (-2, -4, 0),
        "Upperarm.R": (36, 0, -8), "Lowerarm.R": (-35, 0, 0),
        "Upperarm.L": (36, 0, 8), "Lowerarm.L": (-35, 0, 0),
    })
    rig.eyes_schedule(interviewer2, [(frame, "angry")])
    rig.mouth_schedule(interviewer2, [(frame, "wide")])

    for name in ("Pizza_Apron_Bib", "Pizza_Apron_Pocket", "Pizza_Cap_Crown", "Pizza_Cap_Brim",
                 "Pizza_Apron_Text", "Pizza_Cap_Text", "Pizza_Box", "Resume_Sheet"):
        ob = bpy.data.objects.get(name)
        if ob:
            ob.animation_data_clear()
            ob.scale = (1, 1, 1)

    for part in ("Torso", "Right Arm", "Left Arm"):
        nodes = rig.part(marcus, part).data.materials[0].node_tree
        for n in nodes.nodes:
            if n.type == "MIX_RGB":
                n.inputs[0].default_value = 1.0

    bpy.context.view_layer.update()
    pb = bpy.data.objects.get("Pizza_Box")
    if pb is not None:
        pb.parent = None
        fwd_m = rig.forward(marcus)
        pb.location = marcus.location + fwd_m * 1.25 + Vector((0, 0, 2.75))
        pb.rotation_euler = (math.radians(-16), 0, marcus.rotation_euler.z)

    rs = bpy.data.objects.get("Resume_Sheet")
    if rs is not None:
        rs.parent = None
        rs.location = Vector((-1.05, 0.65, 3.20))
        rs.rotation_euler = (math.radians(8), 0, math.radians(-6))

    scene.frame_set(frame)
    bpy.context.view_layer.update()

    # Frame characters cleanly in middle-lower 2/3 so lowered safe-zone title clears all hair
    cam = camera.make_camera("Thumbnail", lens=19)
    cam.location = (0.0, -12.6, 4.45)
    camera.look_at(cam, (0.0, -0.2, 4.55))
    cam.data.dof.use_dof = True
    cam.data.dof.focus_distance = (cam.location - Vector((0.0, -2.5, 4.2))).length
    cam.data.dof.aperture_fstop = 3.5

    for m in list(scene.timeline_markers):
        scene.timeline_markers.remove(m)
    scene.camera = cam

    scene.eevee.taa_render_samples = 32
    scene.render.resolution_x = 1080
    scene.render.resolution_y = 1920
    scene.render.resolution_percentage = 100
    scene.render.image_settings.file_format = "PNG"
    scene.render.filepath = str(RAW_PNG)
    bpy.ops.render.render(write_still=True)

    subprocess.run(["python", str(Path(__file__).resolve()), "--composite"], check=True)


if __name__ == "__main__":
    if "--composite" in sys.argv:
        composite_text()
    else:
        render_blender_frame()
