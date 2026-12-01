"""Stage 6b: Clean un-subtitled 1080x1920 waist-up thumbnail from Blender + bold top banner 'SHE NEVER LIED?!'."""
import json
import subprocess
import sys
import tempfile
from pathlib import Path
from PIL import Image, ImageDraw, ImageFont

EP = Path(__file__).resolve().parent.parent
V7 = EP.parent.parent / "blender_v7"
sys.path.insert(0, str(V7))
from engine import BLENDER_EXE  # noqa: E402


def main():
    words = json.loads((EP / "audio" / "words.json").read_text(encoding="utf-8"))
    blew_t = next(w["start"] for w in words if w["start"] >= 15.0 and w["word"].lower().strip(".,!?") == "blew")
    thumb_frame = round(blew_t * 24) + 11

    out_dir = EP / "output"
    out_dir.mkdir(exist_ok=True)
    out_jpg = out_dir / "thumbnail.jpg"

    with tempfile.TemporaryDirectory() as td:
        raw_png = Path(td) / "thumb.png"
        graded_png = Path(td) / "thumb_graded.png"
        expr = (
            f"import bpy; from mathutils import Vector; sc=bpy.context.scene; "
            f"sc.frame_set({thumb_frame}); "
            f"[ (o.animation_data_clear(), setattr(o,'hide_render',True)) for o in bpy.data.objects if o.name.startswith(('WindStreak_','WindLeaf_')) ]; "
            f"cam=bpy.data.objects['CAM_THUMB']; cam.data.lens=18; "
            f"cam.location=(-0.55, 16.0, 3.95); "
            f"cam.rotation_euler=(Vector((-0.20, 2.2, 3.95))-cam.location).to_track_quat('-Z','Y').to_euler(); "
            f"sc.camera=cam; sc.render.engine='BLENDER_EEVEE_NEXT'; "
            f"sc.render.resolution_percentage=100; sc.eevee.taa_render_samples=32; "
            f"sc.render.image_settings.file_format='PNG'; sc.render.image_settings.color_mode='RGB'; "
            f"sc.render.filepath={str(raw_png)!r}; "
            f"bpy.ops.render.render(write_still=True)"
        )
        subprocess.run(
            [BLENDER_EXE, "-b", str(EP / "scene.blend"), "--python-exit-code", "1", "--python-expr", expr],
            check=True,
        )
        subprocess.run(
            [
                "ffmpeg", "-y", "-loglevel", "error", "-i", str(raw_png),
                "-vf", "eq=contrast=1.15:brightness=0.03:saturation=1.30:gamma=1.02,unsharp=5:5:0.45:5:5:0.0",
                str(graded_png),
            ],
            check=True,
        )
        im = Image.open(graded_png).convert("RGBA")

    dr = ImageDraw.Draw(im)
    font_path = V7 / "assets_cache" / "v38_pack" / "fonts" / "LilitaOne-Regular.ttf"
    font = ImageFont.truetype(str(font_path) if font_path.exists() else "C:/Windows/Fonts/ariblk.ttf", 112)
    text = "SHE NEVER LIED?!"
    bbox = dr.textbbox((0, 0), text, font=font)
    tw, th = bbox[2] - bbox[0], bbox[3] - bbox[1]
    cx, cy = 540, 175
    pad_x, pad_y = 48, 28
    dr.rounded_rectangle(
        [cx - tw / 2 - pad_x, cy - th / 2 - pad_y, cx + tw / 2 + pad_x, cy + th / 2 + pad_y],
        radius=30, fill=(14, 16, 26, 232), outline=(255, 212, 48, 255), width=7,
    )
    dr.text((cx, cy - 4), text, font=font, fill=(255, 216, 48, 255), stroke_width=8, stroke_fill=(0, 0, 0, 255), anchor="mm")

    im.convert("RGB").save(out_jpg, quality=95)
    print(f"THUMBNAIL_OK: {out_jpg} (frame={thumb_frame})")


if __name__ == "__main__":
    main()
