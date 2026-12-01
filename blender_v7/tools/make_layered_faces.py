"""Draw an ORIGINAL classic-blocky face layer set (our own art, Pillow) for 3-layer lip-sync faces.
    python blender_v7/tools/make_layered_faces.py
Writes assets_cache/faces_layered/: eyes-*.png, mouth-*.png (transparent 1024x1024, same layout as the HD faces:
eyes ~25-45 % height, mouth ~62-80 %), plus pack.json. Re-run safe (overwrites).
"""
import json
from pathlib import Path

from PIL import Image, ImageDraw

OUT = Path(__file__).resolve().parent.parent / "assets_cache" / "faces_layered"
S = 1024
SS = 4                                   # supersample for smooth edges
INK, WHITE, MOUTH, TONGUE, TEETH = (20, 20, 20, 255), (255, 255, 255, 255), (60, 12, 16, 255), (200, 70, 80, 255), (250, 250, 250, 255)
EYE_X, EYE_Y = (0.36, 0.64), 0.37      # centre of each eye (fractions of the 1024 canvas)
MOUTH_C = (0.5, 0.71)


def canvas():
    im = Image.new("RGBA", (S * SS, S * SS), (0, 0, 0, 0))
    return im, ImageDraw.Draw(im)


def px(fx, fy):
    return fx * S * SS, fy * S * SS


def box(cx, cy, w, h):
    x, y = px(cx, cy)
    w, h = w * S * SS / 2, h * S * SS / 2
    return [x - w, y - h, x + w, y + h]


def save(im, name):
    im.resize((S, S), Image.LANCZOS).save(OUT / name)


def eyes(kind):
    im, d = canvas()
    lw = int(0.012 * S * SS)
    for i, ex in enumerate(EYE_X):
        side = -1 if i == 0 else 1
        if kind == "blink":
            d.arc(box(ex, EYE_Y + 0.01, 0.10, 0.05), 200, 340, fill=INK, width=lw * 2)
            continue
        if kind == "heartbroken":
            # Glossy dark eyes with watery cyan-white lower rim highlight + pooling tears + streams
            d.ellipse(box(ex, EYE_Y, 0.080, 0.132), fill=INK)
            d.ellipse(box(ex - 0.014, EYE_Y - 0.036, 0.026, 0.036), fill=WHITE)
            d.arc(box(ex, EYE_Y + 0.016, 0.056, 0.072), 20, 160, fill=(140, 220, 255, 235), width=max(4, lw // 2))
            bx0, by = px(ex - 0.068, EYE_Y - 0.115)
            bx1, _ = px(ex + 0.068, EYE_Y - 0.115)
            # Steeply angled upturned inner sad eyebrows
            inner = (bx1, by - 0.040 * S * SS) if side < 0 else (bx0, by - 0.040 * S * SS)
            outer = (bx0, by + 0.032 * S * SS) if side < 0 else (bx1, by + 0.032 * S * SS)
            d.line([outer, inner], fill=INK, width=int(lw * 2.2))
            # Sky-blue tears pooling under the eye + tapered stream ending in a glistening teardrop
            tear_fill = (82, 188, 255, 245)
            tear_light = (155, 224, 255, 245)
            tear_edge = (28, 120, 215, 245)
            sx = ex + side * 0.012
            # Smooth tear stream polygon (wide glossy pool at eye bottom tapering gently into cheek drop)
            pts = [
                px(ex - 0.036, EYE_Y + 0.056),
                px(ex + 0.036, EYE_Y + 0.056),
                px(sx + 0.014, EYE_Y + 0.088),
                px(sx + 0.017, EYE_Y + 0.160),
                px(sx - 0.015, EYE_Y + 0.160),
                px(sx - 0.012, EYE_Y + 0.088),
            ]
            d.polygon(pts, fill=tear_fill)
            d.ellipse(box(ex, EYE_Y + 0.058, 0.076, 0.028), fill=tear_light, outline=tear_edge, width=max(4, lw // 4))
            d.ellipse(box(sx + 0.001, EYE_Y + 0.172, 0.044, 0.054), fill=tear_fill, outline=tear_edge, width=max(4, lw // 4))
            # Blend stream seamlessly into top of pool + bottom teardrop
            d.polygon(pts, fill=tear_fill)
            d.ellipse(box(ex, EYE_Y + 0.058, 0.070, 0.024), fill=tear_light)
            d.ellipse(box(sx + 0.001, EYE_Y + 0.172, 0.038, 0.048), fill=tear_fill)
            # Crisp glossy highlights on pool + cheek teardrop
            d.ellipse(box(ex - 0.014, EYE_Y + 0.056, 0.018, 0.010), fill=(250, 253, 255, 245))
            d.ellipse(box(sx - 0.006, EYE_Y + 0.168, 0.012, 0.018), fill=(250, 253, 255, 245))
            continue
        if kind == "wide":                                   # scared: big white eyes, small pupils
            d.ellipse(box(ex, EYE_Y, 0.13, 0.15), fill=WHITE, outline=INK, width=lw)
            d.ellipse(box(ex, EYE_Y + 0.005, 0.035, 0.04), fill=INK)
        else:
            d.ellipse(box(ex, EYE_Y, 0.075, 0.13), fill=INK)
            d.ellipse(box(ex - 0.012, EYE_Y - 0.035, 0.025, 0.035), fill=WHITE)   # catchlight
        bx0, by = px(ex - 0.06, EYE_Y - 0.11)
        bx1, _ = px(ex + 0.06, EYE_Y - 0.11)
        if kind == "angry":                                  # brows slope down toward the nose
            inner, outer = (bx1, by + 0.03 * S * SS) if side < 0 else (bx0, by + 0.03 * S * SS), (bx0, by - 0.01 * S * SS) if side < 0 else (bx1, by - 0.01 * S * SS)
            d.line([outer, inner], fill=INK, width=lw * 2)
        elif kind == "sad":
            inner, outer = (bx1, by - 0.02 * S * SS) if side < 0 else (bx0, by - 0.02 * S * SS), (bx0, by + 0.02 * S * SS) if side < 0 else (bx1, by + 0.02 * S * SS)
            d.line([outer, inner], fill=INK, width=lw * 2)
        else:
            d.arc([bx0, by - 0.02 * S * SS, bx1, by + 0.04 * S * SS], 200, 340, fill=INK, width=lw * 2)
    save(im, f"eyes-{kind}.png")


def mouth(kind):
    im, d = canvas()
    cx, cy = MOUTH_C
    lw = int(0.014 * S * SS)
    if kind == "closed":
        d.arc(box(cx, cy - 0.03, 0.26, 0.08), 20, 160, fill=INK, width=lw)
    elif kind == "smile":
        d.arc(box(cx, cy - 0.05, 0.32, 0.14), 15, 165, fill=INK, width=lw)
    elif kind == "sad":
        d.arc(box(cx, cy + 0.04, 0.24, 0.09), 200, 340, fill=INK, width=lw)
    elif kind == "s":                                        # teeth just parted
        d.rounded_rectangle(box(cx, cy, 0.22, 0.045), radius=int(0.02 * S * SS), fill=MOUTH, outline=INK, width=lw // 2)
        d.rectangle(box(cx, cy - 0.006, 0.18, 0.016), fill=TEETH)
    elif kind == "a":                                        # open, D-shape
        d.chord(box(cx, cy - 0.02, 0.24, 0.16), 0, 180, fill=MOUTH, outline=INK, width=lw // 2)
        d.chord(box(cx, cy + 0.035, 0.14, 0.05), 180, 360, fill=TONGUE)
        d.rectangle(box(cx, cy - 0.012, 0.2, 0.012), fill=TEETH)
    elif kind == "e":                                        # wide grin, teeth showing
        d.chord(box(cx, cy - 0.03, 0.32, 0.12), 0, 180, fill=MOUTH, outline=INK, width=lw // 2)
        d.rectangle(box(cx, cy - 0.022, 0.28, 0.02), fill=TEETH)
    elif kind == "o":                                        # round
        d.ellipse(box(cx, cy, 0.11, 0.13), fill=MOUTH, outline=INK, width=lw // 2)
        d.ellipse(box(cx, cy + 0.03, 0.06, 0.035), fill=TONGUE)
    elif kind == "wide":                                     # shout
        d.ellipse(box(cx, cy + 0.005, 0.26, 0.2), fill=MOUTH, outline=INK, width=lw // 2)
        d.chord(box(cx, cy + 0.06, 0.16, 0.07), 180, 360, fill=TONGUE)
        d.rectangle(box(cx, cy - 0.075, 0.18, 0.018), fill=TEETH)
    save(im, f"mouth-{kind}.png")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    eye_kinds = ("normal", "blink", "wide", "angry", "sad", "heartbroken")
    mouth_kinds = ("closed", "smile", "sad", "s", "a", "e", "o", "wide")
    for k in eye_kinds:
        eyes(k)
    for k in mouth_kinds:
        mouth(k)
    pack = {
        "credit": "Original AI-Vid art, generated by blender_v7/tools/make_layered_faces.py",
        "size": S,
        "eyes": {k: f"eyes-{k}.png" for k in eye_kinds},
        "mouths": {k: f"mouth-{k}.png" for k in mouth_kinds},
        "decals": {},
        # expression -> [eyes, resting mouth, decal]; talking replaces the mouth per frame
        "faces": {"neutral": ["normal", "closed", None], "happy": ["normal", "smile", None],
                  "sad": ["sad", "sad", None], "heartbroken": ["heartbroken", "sad", None],
                  "scared": ["wide", "o", None], "angry": ["angry", "closed", None]},
        # resting mouth per expression for the 'closed' talk slot; open shapes shared
        "talk": {"shapes": ["closed", "s", "a", "e", "o", "wide"],
                 "rest": {"neutral": "closed", "happy": "smile", "sad": "sad", "heartbroken": "sad", "scared": "s", "angry": "closed"}},
    }
    (OUT / "pack.json").write_text(json.dumps(pack, indent=1), encoding="utf-8")
    print(f"FACES {len(eye_kinds)} eyes + {len(mouth_kinds)} mouths -> {OUT}")


if __name__ == "__main__":
    main()
