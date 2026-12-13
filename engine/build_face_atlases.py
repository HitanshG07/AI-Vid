"""Build face atlases (run in venvs/audio_cpu):  python engine/build_face_atlases.py
  assets/faces/Mouth_Viseme_Atlas_master.png  4608x1536 (9 cols X,A-H x 3 rows neutral/happy_excited/angry_tense)
  assets/faces/Mouth_Viseme_Atlas.png         2304x768 runtime
  assets/faces/Eyes_Brows_Atlas.png           2048x1024 (4x2: neutral happy angry sad / surprised worried smug blink)
Tiles are transparent with art kept inside UV [0.03, 0.97] of each cell (no bleed under CLIP sampling).
"""
from pathlib import Path

from PIL import Image, ImageDraw

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "assets" / "faces"
VISEMES = "XABCDEFGH"
MOODS = ("neutral", "happy_excited", "angry_tense")
INK, MOUTH, TEETH, TONGUE = (28, 22, 24, 255), (70, 22, 30, 255), (250, 250, 245, 255), (225, 105, 120, 255)

# viseme -> (width frac, open frac, roundness 0..1, teeth, tongue)
SHAPES = {"X": (0.42, 0.02, 0.0, False, False), "A": (0.40, 0.03, 0.0, False, False),
          "B": (0.46, 0.14, 0.1, True, False), "C": (0.50, 0.30, 0.2, True, False),
          "D": (0.56, 0.48, 0.3, True, True), "E": (0.36, 0.36, 0.8, False, True),
          "F": (0.22, 0.20, 1.0, False, False), "G": (0.44, 0.14, 0.1, True, False),
          "H": (0.46, 0.30, 0.3, True, True)}


def mouth_tile(t, vis, mood):
    im = Image.new("RGBA", (t, t), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    w, o, rnd, teeth, tongue = SHAPES[vis]
    cx, cy = t / 2, t * 0.5
    hw, hh = w * t / 2, max(o * t / 2, t * 0.012)
    lw = max(3, int(t * 0.028))
    curve = {"neutral": 0.0, "happy_excited": 0.10, "angry_tense": -0.08}[mood] * t
    if o < 0.05:                                         # closed: a single lip line with mood curve
        # y grows downward: curve > 0 sinks the middle (smile), curve < 0 lifts it (frown)
        pts = [(cx + hw * u, cy + curve * (1 - u * u)) for u in (i / 10 - 1 for i in range(21))]
        d.line(pts, fill=INK, width=lw, joint="curve")
        return im
    if mood == "angry_tense":
        hw *= 1.08; hh *= 0.8
    box = (cx - hw, cy - hh + curve * 0.3, cx + hw, cy + hh + curve * 0.6)
    if rnd > 0.6:
        d.ellipse(box, fill=MOUTH, outline=INK, width=lw)
    else:
        d.rounded_rectangle(box, radius=int(min(hw, hh) * (0.5 + rnd)), fill=MOUTH, outline=INK, width=lw)
    if teeth:
        d.rectangle((box[0] + lw * 2, box[1] + lw, box[2] - lw * 2, box[1] + lw + (box[3] - box[1]) * 0.25), fill=TEETH)
    if tongue:
        d.ellipse((cx - hw * 0.45, box[3] - (box[3] - box[1]) * 0.45, cx + hw * 0.45, box[3] - lw), fill=TONGUE)
    if vis == "G":                                        # F/V: upper teeth on lower lip
        d.line((box[0] + lw, box[3] - lw * 1.5, box[2] - lw, box[3] - lw * 1.5), fill=INK, width=lw)
    return im


def eyes_tile(t, expr):
    im = Image.new("RGBA", (t, t), (0, 0, 0, 0))
    d = ImageDraw.Draw(im)
    lw = max(6, int(t * 0.045))
    for side in (-1, 1):
        ex, ey = t / 2 + side * t * 0.22, t * 0.58
        rx, ry = t * 0.12, t * 0.175
        if expr == "blink":
            d.line((ex - rx, ey, ex + rx, ey), fill=INK, width=lw)
        elif expr == "happy":
            d.arc((ex - rx, ey - ry, ex + rx, ey + ry), 200, 340, fill=INK, width=lw)
        else:
            s = 1.25 if expr == "surprised" else 1.0
            d.ellipse((ex - rx * s, ey - ry * s, ex + rx * s, ey + ry * s), fill=INK)
            d.ellipse((ex - rx * 0.35 + rx * 0.2, ey - ry * 0.55, ex + rx * 0.25, ey - ry * 0.1), fill=(255, 255, 255, 255))
        # brows: (inner dz, outer dz) as fraction of t (negative = up)
        inner, outer = {"neutral": (0, 0), "happy": (-0.02, -0.02), "angry": (0.05, -0.03), "sad": (-0.05, 0.03),
                        "surprised": (-0.07, -0.07), "worried": (-0.06, 0.0), "smug": (0.0, -0.04) if side > 0 else (0.02, 0.02),
                        "blink": (0, 0)}[expr]
        by = t * 0.30
        d.line((ex - side * rx * 1.5, by + inner * t, ex + side * rx * 1.5, by + outer * t), fill=INK, width=int(lw * 1.4))
    return im


def sheet(cols, rows, tile, draw):
    im = Image.new("RGBA", (cols * tile, rows * tile), (0, 0, 0, 0))
    m = int(tile * 0.03)
    for r in range(rows):
        for c in range(cols):
            cell = draw(r, c).resize((tile - 2 * m, tile - 2 * m), Image.LANCZOS)
            im.paste(cell, (c * tile + m, r * tile + m))
    return im


def build():
    OUT.mkdir(parents=True, exist_ok=True)
    master = sheet(9, 3, 512, lambda r, c: mouth_tile(1024, VISEMES[c], MOODS[r]))
    master.save(OUT / "Mouth_Viseme_Atlas_master.png")
    master.resize((2304, 768), Image.LANCZOS).save(OUT / "Mouth_Viseme_Atlas.png")
    exprs = ("neutral", "happy", "angry", "sad", "surprised", "worried", "smug", "blink")
    sheet(4, 2, 512, lambda r, c: eyes_tile(1024, exprs[r * 4 + c])).save(OUT / "Eyes_Brows_Atlas.png")


def check():
    import numpy as np
    for name, size in (("Mouth_Viseme_Atlas_master.png", (4608, 1536)), ("Mouth_Viseme_Atlas.png", (2304, 768)),
                       ("Eyes_Brows_Atlas.png", (2048, 1024))):
        im = Image.open(OUT / name)
        assert im.size == size and im.mode == "RGBA", (name, im.size, im.mode)
        a = np.asarray(im)
        cols, rows = (9, 3) if "Mouth" in name else (4, 2)
        tw, th = size[0] // cols, size[1] // rows
        for r in range(rows):
            for c in range(cols):
                cell = a[r * th:(r + 1) * th, c * tw:(c + 1) * tw]
                assert cell[..., 3].max() > 0, f"{name} cell {r},{c} empty"
                m = int(tw * 0.03)
                edge = np.concatenate([cell[:m].ravel(), cell[-m:].ravel(), cell[:, :m].ravel(), cell[:, -m:].ravel()])
                assert edge.reshape(-1, 4)[:, 3].max() == 0, f"{name} cell {r},{c} bleeds past UV clamp"
        vis = a[a[..., 3] > 0][:, :3]
        assert vis.std() >= 8.0, f"{name} RGB std {vis.std():.1f} < 8"
    print("FACE_ATLASES_OK")


if __name__ == "__main__":
    build()
    check()
