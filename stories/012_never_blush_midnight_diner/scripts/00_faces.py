"""Extend the original layered art with episode-local face variants."""
import json
import shutil
from pathlib import Path

from PIL import Image, ImageDraw

ep = Path(__file__).resolve().parents[1]
source = ep.parent.parent / "blender_v7" / "assets_cache" / "faces_layered"
target = ep / "assets_cache" / "faces_layered"
shutil.copytree(source, target, dirs_exist_ok=True)
pack = json.loads((target / "pack.json").read_text())

eyes = Image.open(target / "eyes-normal.png").convert("RGBA")
wink = eyes.copy()
draw = ImageDraw.Draw(wink)
draw.rectangle((512, 0, 1024, 1024), fill=(0, 0, 0, 0))
draw.arc((607, 334, 721, 425), 192, 348, fill=(36, 19, 31, 255), width=24)
wink.save(target / "eyes-wink.png")

blush = Image.new("RGBA", eyes.size)
draw = ImageDraw.Draw(blush)
for x in (295, 729):
    draw.ellipse((x-80,490,x+80,580), fill=(255,48,113,225))
    draw.line((x-27,548,x-12,521), fill=(255,174,195,255), width=8)
    draw.line((x+10,551,x+25,524), fill=(255,174,195,255), width=8)
blush.save(target / "blush.png")

# The lips themselves define each aperture. Individual stitches are anchored
# to the changing upper and lower contours instead of covering the opening.
profiles = {
    "closed": (284,0,1.0), "s": (279,28,1.5), "e": (300,69,1.4),
    "o": (236,133,3.4), "a": (277,153,2.2), "wide": (296,176,1.7),
}
ink = (36,9,22,255)
lining = (89,28,48,255)
thread = (48,11,28,255)
thread_light = (177,78,104,255)
for label,(half_width,opening,power) in profiles.items():
    art = Image.new("RGBA",eyes.size)
    draw = ImageDraw.Draw(art)

    def lips(u):
        center = 728 - 106*u*u
        spread = opening*max(0,1-u*u)**power
        return (round(center-.42*spread),round(center+.58*spread))

    upper, lower = [], []
    for i in range(101):
        u = i/50-1
        x = round(512+u*half_width)
        top,bottom = lips(u)
        upper.append((x,top))
        lower.append((x,bottom))
    draw.polygon(upper+lower[::-1],fill=(24,7,19,255))
    if opening >= 65:
        # A muted reflection along the inner lower lip defines the dark cavity.
        inner = [(x,y-7) for x,y in lower[27:74]]
        draw.line(inner,fill=(104,33,53,255),width=11)
    draw.line(upper,fill=lining if opening else ink,width=18 if opening else 26,joint="curve")
    if opening:
        draw.line(lower,fill=ink,width=20,joint="curve")
    for u in (-.89,-.71,-.53,-.35,-.17,0,.17,.35,.53,.71,.89):
        x = round(512+u*half_width)
        top,bottom = lips(u)
        if bottom-top <= 14:
            draw.line((x-4,top-24,x+4,bottom+24),fill=thread,width=14)
            draw.line((x-4,top-19,x-2,top-10),fill=thread_light,width=4)
        else:
            draw.line((x-5,top-25,x+2,top+10),fill=thread,width=13)
            draw.line((x-4,top-20,x-2,top-10),fill=thread_light,width=4)
            draw.line((x-2,bottom-9,x+5,bottom+25),fill=thread,width=13)
            draw.line((x+1,bottom+6,x+4,bottom+16),fill=thread_light,width=4)
    filename = f"stitched-{label}.png"
    art.save(target/filename)
    pack["mouths"][f"stitched_{label}"] = filename
    if label == "closed":
        art.save(target/"stitched_grin.png")

smug = Image.new("RGBA",eyes.size)
draw = ImageDraw.Draw(smug)
for x,y in ((359,330),(665,315)):
    draw.arc((x-41,y-24,x+41,y+39),197,338,fill=(46,22,30,255),width=14)
    draw.ellipse((x-21,370,x+21,430),fill=(43,23,30,255))
    draw.ellipse((x-13,373,x-3,385),fill=(255,242,228,255))
    draw.line((x-39,371,x+39,361),fill=(43,23,30,255),width=13)
smug.save(target/"eyes-smug.png")
pack["eyes"]["wink"] = "eyes-wink.png"
pack["eyes"]["smug"] = "eyes-smug.png"
pack["faces"]["wink"] = ["wink", "smile", None]
pack["faces"]["stitched_grin"] = ["wide", "stitched_closed", None]
pack["decals"] = {"blush": "blush.png", "stitched_grin": "stitched_grin.png"}
(target / "pack.json").write_text(json.dumps(pack, indent=2))
