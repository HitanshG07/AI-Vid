"""Thumbnail: blushing Maya + Leo hero frame, shocked-Chloe inset, glowing headline (Shorts-safe)."""

from importlib import import_module

from PIL import Image, ImageDraw, ImageFilter, ImageFont, ImageOps

render = import_module("04_render")
output = render.EP / "output"
output.mkdir(exist_ok=True)
frame = int((render.EP / "audio" / "thumb_frame.txt").read_text().strip())
CHLOE_FRAME = 825  # shot 17 mid: Chloe's shocked face as the sweater turns grey
raw, chloe_raw = output / "_thumb_raw.png", output / "_thumb_chloe.png"
if not (raw.exists() and chloe_raw.exists()):
    render.render_frames({frame: raw, CHLOE_FRAME: chloe_raw}, percent=100)

img = Image.open(raw).convert("RGB")
img = ImageOps.autocontrast(img, cutoff=0.5)
W = img.width

# Shocked-Chloe inset in the empty snow at the bottom, clear of faces and the sign.
chloe = Image.open(chloe_raw).convert("RGB")
cw, ch = chloe.size
face = chloe.crop((int(cw * 0.42), int(ch * 0.29), int(cw * 0.74), int(ch * 0.50))).resize((440, 500))
card = ImageOps.expand(face, border=12, fill="#ffffff")
card = ImageOps.expand(card, border=6, fill="#e01b24")
glow = Image.new("RGBA", (card.width + 60, card.height + 60), (0, 0, 0, 0))
ImageDraw.Draw(glow).rectangle((30, 30, 30 + card.width, 30 + card.height), fill=(224, 27, 36, 230))
glow = glow.filter(ImageFilter.GaussianBlur(18))
layer = glow.copy()
layer.paste(card, (30, 30))
layer = layer.rotate(-6, expand=True, resample=Image.BICUBIC)
ix, iy = (W - layer.width) // 2, 1330
img.paste(layer, (ix, iy), layer)

draw = ImageDraw.Draw(img)
tag_font = ImageFont.truetype("arialbd.ttf", 62)
tag = "IT TURNED GREY!"
tw = draw.textlength(tag, font=tag_font)
tx, ty = ix + (layer.width - tw) / 2, iy - 10
draw.rounded_rectangle((tx - 14, ty - 6, tx + tw + 14, ty + 54), radius=14, fill="#e01b24")
draw.text((tx, ty), tag, font=tag_font, fill="#ffffff", stroke_width=4, stroke_fill="#000000")

# Headline with a warm gold glow behind it.
font = ImageFont.truetype("arialbd.ttf", 150)
rows = ((120, [("DEC 3RD", "#ffffff")]), (290, [("SOULMATE", "#ffd21f"), ("?!", "#ffffff")]))
halo = Image.new("L", img.size, 0)
hd = ImageDraw.Draw(halo)
for y, parts in rows:
    x = (W - draw.textlength("".join(t for t, _ in parts), font=font)) / 2
    hd.text((x, y), "".join(t for t, _ in parts), font=font, fill=255, stroke_width=30, stroke_fill=255)
halo = halo.filter(ImageFilter.GaussianBlur(28))
img = Image.composite(Image.new("RGB", img.size, "#ff9a1f"), img, halo.point(lambda v: int(v * 0.75)))
draw = ImageDraw.Draw(img)
for y, parts in rows:
    x = (W - draw.textlength("".join(t for t, _ in parts), font=font)) / 2
    for t, color in parts:
        draw.text((x, y), t, font=font, fill=color, stroke_width=14, stroke_fill="#000000")
        x += draw.textlength(t, font=font)
img.save(output / "thumbnail.jpg", quality=93)
