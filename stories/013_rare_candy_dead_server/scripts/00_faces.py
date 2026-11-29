"""Generate the Shopkeeper's original white eyes and pixel grin from the layered face masks."""
import json
from pathlib import Path
from PIL import Image, ImageDraw

EP = Path(__file__).resolve().parents[1]
SOURCE = EP.parents[1]/"blender_v7"/"assets_cache"/"faces_layered"
OUT = EP/"assets_cache"/"shop_face"
OUT.mkdir(parents=True, exist_ok=True)
pack = json.loads((SOURCE/"pack.json").read_text(encoding="utf-8"))
for group in ("eyes", "mouths"):
    pack[group] = {name:(SOURCE/file).as_posix() for name,file in pack[group].items()}

eyes = Image.open(SOURCE/"eyes-normal.png").convert("RGBA")
white = Image.new("RGBA", eyes.size, (255,255,255))
white.putalpha(eyes.getchannel("A"))
white.save(OUT/"eyes-white.png")
pack["eyes"]["white"] = "eyes-white.png"
sad = Image.open(SOURCE/"eyes-sad.png").convert("RGBA")
tinted = Image.new("RGBA",sad.size,(174,177,176))
tinted.putalpha(sad.getchannel("A"))
marks = Image.new("RGBA", sad.size)
draw = ImageDraw.Draw(marks)
left, top, right, bottom = sad.getchannel("A").getbbox()
span = right-left
for fraction, length in ((.16,.24),(.84,.31)):
    x = left+span*fraction
    y = bottom-2
    width = max(3,span*.025)
    drop = max(8,(bottom-top)*length)
    draw.rounded_rectangle((x-width,y,x+width,y+drop),radius=width,fill=(54,143,197,210))
    draw.line((x-width*.31,y+2,x-width*.31,y+drop*.65),fill=(191,239,255,232),width=2)
    draw.ellipse((x-2,y+drop-3,x+2,y+drop+1),fill=(124,206,249,220))
tinted = Image.alpha_composite(tinted,marks)
tinted.save(OUT/"eyes-tired.png")
pack["eyes"]["tired"] = "eyes-tired.png"
smile = Image.open(SOURCE/"mouth-smile.png").convert("RGBA")
bounds = smile.getchannel("A").getbbox()
crop = smile.crop(bounds)
wide = crop.resize((round(crop.width*1.62),round(crop.height*1.55)),Image.Resampling.LANCZOS)
fixed = Image.new("RGBA",smile.size)
fixed.paste(wide,(round((bounds[0]+bounds[2]-wide.width)/2),bounds[1]))
fixed.save(OUT/"mouth-frozen.png")
pack["mouths"]["frozen"] = "mouth-frozen.png"
(OUT/"pack.json").write_text(json.dumps(pack,indent=2),encoding="utf-8")
