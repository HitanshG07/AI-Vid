"""Thumbnail: un-subtitled 1080x1920 Blender frame (shot 24: glowing Eli + 1,000, Vance under red 000 with
dread_shadow) + headline in the top safe zone. Run with normal Python after 03."""
import json
import sys
from pathlib import Path

EP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(EP.parents[1]))
from PIL import Image, ImageDraw, ImageFont  # noqa: E402
from blender_v7.engine import render_helpers as rh  # noqa: E402

cuts = json.loads((EP / "audio" / "cuts.json").read_text())["cuts"]
frame = cuts[23]["frame"] + 20
tmp = EP / "qa_stills" / "_thumb"
tmp.mkdir(parents=True, exist_ok=True)
rh._blender(EP / "scene.blend", mode="frames", out=str(tmp), pct=100, samples=32, frames=[frame], engine="EEVEE")
im = Image.open(tmp / f"f{frame:05d}.png").convert("RGB")
d = ImageDraw.Draw(im)
font = ImageFont.truetype("arialbd.ttf", 96)
text = "KINDNESS: 0 → 1,000?!"
font = ImageFont.truetype("seguisb.ttf", 92) if d.textlength(text, font=font) > 1000 else font
w = d.textlength(text, font=font)
x, y = (im.width - w) / 2, 250
d.rounded_rectangle((x - 40, y - 30, x + w + 40, y + 140), radius=60, fill=(10, 20, 60))
d.text((x, y), text, font=font, fill=(255, 210, 40), stroke_width=4, stroke_fill=(0, 0, 0))
(EP / "output").mkdir(exist_ok=True)
im.save(EP / "output" / "thumbnail.jpg", quality=92)
print("THUMBNAIL", EP / "output" / "thumbnail.jpg")
