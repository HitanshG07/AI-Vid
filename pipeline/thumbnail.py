"""Hero thumbnail: one frame via Cycles OptiX 128 spp (never used for animation), teaser text overlay.
    python pipeline/thumbnail.py stories/<dir> [shot_index]
Picks the most expressive close-up (angry/happy speaker) unless a shot is given -> output/thumbnail.jpg (1080x1920)."""
import json
import subprocess
import sys
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))
from engine import BLENDER_ARGS, BLENDER_EXE  # noqa: E402

BL = r'''
import bpy, sys
a = sys.argv[sys.argv.index("--") + 1:]
sc = bpy.context.scene
cam = bpy.data.objects[a[1]]
sc.frame_set(int(a[0])); sc.camera = cam
sc.render.engine = "CYCLES"
prefs = bpy.context.preferences.addons["cycles"].preferences
prefs.compute_device_type = "OPTIX"; prefs.get_devices()
for dev in prefs.devices:
    dev.use = dev.type == "OPTIX"
sc.cycles.device = "GPU"; sc.cycles.samples = 128; sc.cycles.use_denoising = True
if hasattr(sc.cycles, "texture_use_cache"):
    sc.cycles.texture_use_cache = True                     # .tx tiled texture cache (5.2)
sc.render.use_motion_blur = False
for ob in bpy.data.objects:                                # thumbnail = clean hero frame, no rain streaks over the face
    if ob.name.startswith("SV_Rain"):
        ob.hide_render = True
sc.render.resolution_percentage = 100
sc.render.image_settings.file_format = "PNG"
sc.render.filepath = a[2]
bpy.ops.render.render(write_still=True)
print("THUMB_RENDER_OK", [d.name for d in prefs.devices if d.use])
'''


def pick(comp, frames_dir=None):
    """Most expressive speaking close-up whose rendered EEVEE frame passes the Stage 3 thumbnail face check."""
    cands = [s for s in comp["shots"] if s["type"] == "close_up" and s.get("speaker") and s["emotion"] != "neutral"]
    cands.sort(key=lambda s: -((s["emotion"] == "angry_tense") * 2 + ("slam_table" in s["acting"] or "point_accuse" in s["acting"])))
    if frames_dir:
        import cv2
        sys.path.insert(0, str(ROOT / "pipeline"))
        from stage3_pixel_audio_qa import ANALYSIS, T, face_metrics
        for s in cands:
            im = cv2.imread(str(Path(frames_dir) / f"f{(s['start'] + s['end']) // 2:05d}.png"))
            if im is None:
                continue
            im = cv2.resize(im, ANALYSIS); h, w = im.shape[:2]
            fm = face_metrics(im[int(h * 0.2):int(h * 0.6), int(w * 0.2):int(w * 0.8)])
            if fm["canny_pct"] >= T["face_canny"] and fm["blackhat_p98"] >= T["blackhat_p98"]:
                return s
    return cands[0] if cands else comp["shots"][0]


def main(story_dir, shot=None):
    from PIL import Image, ImageDraw, ImageFont
    d = Path(story_dir).resolve()
    comp = json.loads((d / "compiled.json").read_text(encoding="utf-8"))
    story = json.loads((d / "story.json").read_text(encoding="utf-8"))
    s = comp["shots"][int(shot) - 1] if shot else pick(comp, d / "output" / "frames")
    frame = (s["start"] + s["end"]) // 2
    raw = d / "output" / "thumb_raw.png"
    script = d / "output" / "_thumb_bl.py"; script.write_text(BL, encoding="utf-8")
    r = subprocess.run([BLENDER_EXE, *BLENDER_ARGS, "-b", str(d / "scene.blend"), "--python", str(script), "--",
                        str(frame), f"Cam{s['index']:02d}", str(raw)], capture_output=True, text=True)
    if "THUMB_RENDER_OK" not in r.stdout:
        sys.exit(f"THUMB_FAIL\n{(r.stdout + r.stderr)[-2000:]}")
    dev = r.stdout.split("THUMB_RENDER_OK", 1)[1].strip().splitlines()[0]
    im = Image.open(raw).convert("RGB")
    dr = ImageDraw.Draw(im)
    text = story.get("teaser") or story["title"]
    try:
        font = ImageFont.truetype("arialbd.ttf", 118)
    except OSError:
        font = ImageFont.load_default()
    box = dr.textbbox((0, 0), text, font=font)
    x = (im.width - (box[2] - box[0])) // 2
    y = int(im.height * 0.80)
    dr.text((x, y), text, font=font, fill=(255, 225, 40), stroke_width=10, stroke_fill=(15, 15, 15))
    out = d / "output" / "thumbnail.jpg"
    im.save(out, quality=92)
    print(f"THUMB_OK {out} shot {s['index']} frame {frame} devices {dev}")


if __name__ == "__main__":
    main(*sys.argv[1:])
