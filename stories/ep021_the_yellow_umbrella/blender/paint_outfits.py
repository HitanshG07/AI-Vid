"""Paint 585x559 classic Roblox outfit templates for ep021 (run inside Blender; numpy only).
Victor: charcoal suit + white shirt + red tie + gold watch (left wrist). Clara: brown rain coat (set 01), navy boss blazer (set 02).
Arm bottoms stay transparent so bake_outfit_with_skin() shows skin hands. Owner-approved new assets 2026-12-16."""
import sys
from pathlib import Path
import bpy
import numpy as np

ROOT = Path(__file__).resolve().parents[3]
sys.path.insert(0, str(ROOT))
from engine.rig_helpers import TEMPLATE, TW, TH  # noqa: E402

OUT = ROOT / "assets" / "outfits"


def hexc(h):
    h = h.lstrip("#"); return np.array([int(h[i:i + 2], 16) / 255 for i in (0, 2, 4)] + [1.0])


def canvas():
    return np.zeros((TH, TW, 4), dtype=np.float32)          # top-left origin; flipped on save


def fill(img, rect, col, x0=0, y0=0, x1=None, y1=None):
    x, y, w, h = rect
    img[y + y0:y + (h if y1 is None else y1), x + x0:x + (w if x1 is None else x1)] = col


def save(img, name):
    im = bpy.data.images.new(name, TW, TH, alpha=True)
    im.pixels.foreach_set(np.flipud(img).ravel())
    im.filepath_raw = str(OUT / f"{name}.png"); im.file_format = "PNG"; im.save()
    print("PAINTED", OUT / f"{name}.png")


def shirt(base, front_fn, cuff=None, watch_left=None, hand_px=18):
    img = canvas()
    for region in ("torso", "right", "left"):
        for side, rect in TEMPLATE[region].items():
            fill(img, rect, base)
            if region != "torso":
                if side == "D":
                    img[rect[1]:rect[1] + rect[3], rect[0]:rect[0] + rect[2]] = 0           # palm: skin
                elif side != "U":
                    fill(img, rect, 0, y0=rect[3] - hand_px)                              # hand: skin
                    if cuff is not None:
                        fill(img, rect, cuff, y0=rect[3] - hand_px - 5, y1=rect[3] - hand_px)
                    if watch_left is not None and region == "left":
                        fill(img, rect, watch_left, y0=rect[3] - hand_px - 9, y1=rect[3] - hand_px - 4)
    front_fn(img, TEMPLATE["torso"]["F"])
    return img


def pants(base, shoe, top_band=None):
    img = canvas()
    for region in ("right", "left"):
        for side, rect in TEMPLATE[region].items():
            fill(img, rect, base)
            if side == "D":
                fill(img, rect, shoe)
            elif side != "U":
                fill(img, rect, shoe, y0=rect[3] - 12)
                fill(img, rect, shoe * 0.6 + 0.4 * hexc("#FFFFFF"), y0=rect[3] - 3) if top_band == "sole" else None
    for side, rect in TEMPLATE["torso"].items():                                     # belt band on torso bottom
        if side in ("F", "B", "L", "R"):
            fill(img, rect, base * 0.7, y0=rect[3] - 10)
    return img


def suit_front(img, r):
    x, y, w, h = r; cx = x + w // 2
    for yy in range(48):                                    # white shirt V
        half = max(1, 22 - yy * 22 // 48)
        img[y + yy, cx - half:cx + half] = hexc("#F2F2F2")
    img[y + 4:y + 60, cx - 4:cx + 4] = hexc("#B0202A")        # red tie
    img[y + 56:y + 64, cx - 6:cx + 6] = hexc("#B0202A")
    img[y + 2:y + 8, cx - 5:cx + 5] = hexc("#8A1820")          # knot
    for yy in range(56):                                    # lapel edges
        off = 22 - yy * 22 // 56
        img[y + yy, cx - off - 3:cx - off] = hexc("#1E2125"); img[y + yy, cx + off:cx + off + 3] = hexc("#1E2125")
    for by in (72, 92):
        img[y + by:y + by + 5, cx - 2:cx + 3] = hexc("#15171A")   # buttons
    img[y + 20:y + 24, x + 92:x + 112] = hexc("#F2F2F2")        # pocket square


def coat_front(img, r):
    x, y, w, h = r; cx = x + w // 2
    img[y:y + 14, x + 30:x + w - 30] = hexc("#9C7350")          # collar
    img[y:h + y, cx - 1:cx + 2] = hexc("#4E3422")               # placket
    for by in (30, 55, 80, 105):
        img[y + by:y + by + 6, cx + 6:cx + 12] = hexc("#3A2618")
    img[y + 60:y + 64, x + 8:x + 40] = hexc("#5E3F2A"); img[y + 60:y + 64, x + w - 40:x + w - 8] = hexc("#5E3F2A")  # pockets
    img[y + 66:y + 72, x:x + w] = hexc("#5E3F2A")               # belt


def blazer_front(img, r):
    x, y, w, h = r; cx = x + w // 2
    for yy in range(52):                                    # white blouse V
        half = max(1, 20 - yy * 20 // 52)
        img[y + yy, cx - half:cx + half] = hexc("#F4F1EA")
    for yy in range(60):
        off = 20 - yy * 20 // 60
        img[y + yy, cx - off - 4:cx - off] = hexc("#141C30"); img[y + yy, cx + off:cx + off + 4] = hexc("#141C30")
    img[y + 18:y + 26, x + 26:x + 34] = hexc("#D4A93A")        # gold brooch
    for by in (70, 92):
        img[y + by:y + by + 5, cx - 2:cx + 3] = hexc("#D4A93A")


save(pants(hexc("#1F2A3F"), hexc("#E4E6EA"), top_band="sole"), "021_Leo_pants_navy")   # dark navy + white/grey sneakers
