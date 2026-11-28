"""Draw original Roblox outfit fronts on 585x559 shirt templates."""
from pathlib import Path
from PIL import Image, ImageDraw

root = Path(__file__).resolve().parents[1]/"assets_cache"/"outfits"
root.mkdir(parents=True,exist_ok=True)
for name,base,accent in (
    ("server","#167f7c","#fff1d7"),
    ("clara","#c3355d","#f5b1b3"),
    ("waiter","#20232d","#fbf4e7"),
):
    im = Image.new("RGBA",(585,559))
    d = ImageDraw.Draw(im)
    for x,y,w,h in ((231,74,128,128),(427,74,128,128),(165,74,64,128),(361,74,64,128),
                      (231,8,128,64),(231,204,128,64)):
        d.rectangle((x,y,x+w-1,y+h-1),fill=base)
    if name == "server":
        d.polygon([(255,74),(269,74),(269,111),(321,111),(321,74),(335,74),(335,202),(255,202)],fill=accent)
        d.rounded_rectangle((278,143,315,174),4,outline="#b98173",width=3)
        d.rectangle((335,98,352,110),fill="#f3b8ca")
    elif name == "clara":
        d.polygon([(258,74),(295,129),(332,74)],fill=accent)
        d.line((294,123,294,202),fill=accent,width=7)
        for y in (134,153,171,190):
            d.ellipse((291,y,296,y+5),fill="#fff4dd")
        d.ellipse((323,126,333,136),fill="#8a152c")
        d.ellipse((334,123,344,133),fill="#8a152c")
        d.line((328,125,334,114,339,124),fill="#346654",width=2)
    else:
        d.polygon([(260,74),(330,74),(307,202),(283,202)],fill=accent)
        d.polygon([(271,91),(294,101),(319,92),(319,110),(294,103),(271,111)],fill=base)
        d.line((295,116,295,201),fill="#c5b9b2",width=2)
        for y in (126,146,165,184):
            d.ellipse((292,y,297,y+5),fill=base)
    for x,y,w,h in (
        *((x,355,64,128) for x in (19,85,151,217,308,374,440,506)),
        (217,289,64,64),(217,485,64,64),(308,289,64,64),(308,485,64,64),
    ):
        d.rectangle((x,y,x+w-1,y+h-1),fill=base)
        if h == 128 and name != "waiter":
            d.rectangle((x,y+int(h*.65),x+w-1,y+int(h*.74)),fill=accent)
            d.rectangle((x,y+int(h*.75),x+w-1,y+h-1),fill="#eac19f")
    im.save(root/f"{name}.png")
