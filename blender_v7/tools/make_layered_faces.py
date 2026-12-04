"""Draw an ORIGINAL classic-blocky face layer set (our own art, Pillow) for 3-layer lip-sync faces.
    python blender_v7/tools/make_layered_faces.py
Writes assets_cache/faces_layered/: eyes-*.png, mouth-*.png, decal-*.png (V7.3 2D emotions) (transparent 1024x1024, same layout as the HD faces:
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


def decal(kind):
    """V7.3 2D emotion overlays (drawn over eyes/mouth, one active at a time). Never use 3D tear meshes."""
    im, d = canvas()
    lw = int(0.012 * S * SS)
    if kind == "tears_blue":                                 # crisp sky-blue streams under both eyes
        fill, edge, hi = (82, 188, 255, 245), (28, 120, 215, 255), (250, 253, 255, 250)
        for ex in EYE_X:
            pts = [px(ex - 0.020, EYE_Y + 0.075), px(ex + 0.020, EYE_Y + 0.075), px(ex + 0.026, EYE_Y + 0.20),
                   px(ex - 0.026, EYE_Y + 0.20)]
            d.polygon(pts, fill=fill, outline=edge)
            d.ellipse(box(ex, EYE_Y + 0.215, 0.060, 0.070), fill=fill, outline=edge, width=max(4, lw // 3))
            d.ellipse(box(ex - 0.010, EYE_Y + 0.205, 0.016, 0.022), fill=hi)
    elif kind == "blush_heavy":                              # big rosy cheeks + hatch lines
        for ex in EYE_X:
            d.ellipse(box(ex + (0.04 if ex > 0.5 else -0.04), 0.555, 0.17, 0.085), fill=(255, 95, 120, 150))
            for k in range(3):
                x0, y0 = px(ex - 0.05 + k * 0.035 + (0.04 if ex > 0.5 else -0.04), 0.535)
                x1, y1 = px(ex - 0.07 + k * 0.035 + (0.04 if ex > 0.5 else -0.04), 0.575)
                d.line([(x0, y0), (x1, y1)], fill=(220, 40, 70, 230), width=lw)
    elif kind == "sweat_drop":                               # one big anime sweat drop on the temple
        cx, cy, k = 0.79, 0.43, 1.4      # outer temple / upper cheek, BELOW the bangs line; 1.4x for phone screens
        d.polygon([px(cx, cy - 0.09 * k), px(cx + 0.045 * k, cy + 0.01 * k), px(cx - 0.045 * k, cy + 0.01 * k)],
                  fill=(150, 215, 255, 250))
        d.ellipse(box(cx, cy + 0.02 * k, 0.095 * k, 0.085 * k), fill=(150, 215, 255, 250), outline=(30, 110, 205, 255), width=lw)
        d.ellipse(box(cx - 0.015 * k, cy + 0.01 * k, 0.022 * k, 0.03 * k), fill=(255, 255, 255, 255))
    elif kind == "angry_vein":                               # red cross-popping vein mark, upper forehead corner
        cx, cy, r = 0.80, 0.27, 0.075 * 1.4    # outer temple below the bangs line, 1.4x
        for sx, sy in ((-1, -1), (1, -1), (-1, 1), (1, 1)):
            d.arc(box(cx + sx * r * 0.9, cy + sy * r * 0.9, r * 1.4, r * 1.4),
                  {(-1, -1): 0, (1, -1): 90, (-1, 1): 270, (1, 1): 180}[(sx, sy)],
                  {(-1, -1): 90, (1, -1): 180, (-1, 1): 360, (1, 1): 270}[(sx, sy)], fill=(225, 30, 40, 255), width=lw * 2)
    elif kind == "stitched_grin":                            # creepy wide stitched smile (horror beats)
        cx, cy = MOUTH_C
        d.arc(box(cx, cy - 0.06, 0.52, 0.16), 10, 170, fill=INK, width=lw)
        import math
        for k in range(9):
            th = math.radians(25 + k * 16.25)
            x, yy = cx + 0.26 * math.cos(th), cy - 0.06 + 0.08 * math.sin(th)
            x0, y0 = px(x, yy - 0.03)
            x1, y1 = px(x, yy + 0.03)
            d.line([(x0, y0), (x1, y1)], fill=INK, width=lw // 2)
    save(im, f"decal-{kind}.png")


DECAL_KINDS = ("tears_blue", "blush_heavy", "sweat_drop", "angry_vein", "stitched_grin")


def anime_eyes(kind):
    """V7.4 anime eye layers (~1.8x the classic eye, white sclera, glossy pupils) for phone-screen emotion."""
    im, d = canvas()
    lw = int(0.012 * S * SS)
    for i, ex in enumerate(EYE_X):
        side = -1 if i == 0 else 1
        if kind in ("happy", "closed"):                      # ^ ^ arcs (happy) / peaceful closed arcs
            a0, a1 = (200, 340) if kind == "happy" else (20, 160)
            d.arc(box(ex, EYE_Y + (0.02 if kind == "happy" else -0.02), 0.15, 0.10), a0, a1, fill=INK, width=lw * 2)
            continue
        w, h = 0.135, 0.20
        d.ellipse(box(ex, EYE_Y, w, h), fill=WHITE, outline=INK, width=lw)
        if kind == "terror":                                 # tiny contracted pinpoint pupils
            d.ellipse(box(ex, EYE_Y + 0.01, 0.028, 0.034), fill=INK)
        else:                                                # big glossy dark pupil + 2 catchlights
            d.ellipse(box(ex + side * 0.004, EYE_Y + 0.012, 0.095, 0.15), fill=(25, 22, 40, 255))
            d.ellipse(box(ex + side * 0.004, EYE_Y + 0.035, 0.07, 0.07), fill=(70, 60, 110, 255))
            d.ellipse(box(ex - 0.022, EYE_Y - 0.035, 0.036, 0.046), fill=WHITE)
            d.ellipse(box(ex + 0.02, EYE_Y + 0.045, 0.016, 0.02), fill=WHITE)
        bx0, by = px(ex - 0.07, EYE_Y - 0.15)
        bx1, _ = px(ex + 0.07, EYE_Y - 0.15)
        lift = -0.03 if kind == "terror" else 0.0
        d.arc([bx0, by + lift * S * SS - 0.02 * S * SS, bx1, by + lift * S * SS + 0.04 * S * SS], 200, 340, fill=INK,
              width=lw * 2)
    save(im, f"eyes-anime_{kind}.png")


def dread_decal():
    """Dark blue-purple forehead shadow fading down + vertical anime dread lines (horror/shock twists)."""
    im = Image.new("RGBA", (S, S), (0, 0, 0, 0))
    px_ = im.load()
    for y in range(int(S * 0.32)):
        a = int(190 * (1 - y / (S * 0.32)) ** 1.4)
        for x in range(int(S * 0.08), int(S * 0.92)):
            px_[x, y] = (40, 30, 90, a)
    d = ImageDraw.Draw(im)
    for k in range(7):
        x = int(S * (0.25 + k * 0.083))
        d.line([(x, int(S * 0.03)), (x, int(S * (0.15 + 0.05 * (k % 2))))], fill=(20, 15, 50, 230), width=int(S * 0.012))
    im.save(OUT / "decal-dread_shadow.png")


ANIME_EYES = ("normal", "happy", "closed", "terror")


def main():
    OUT.mkdir(parents=True, exist_ok=True)
    eye_kinds = ("normal", "blink", "wide", "angry", "sad", "heartbroken")
    mouth_kinds = ("closed", "smile", "sad", "s", "a", "e", "o", "wide")
    for k in eye_kinds:
        eyes(k)
    for k in mouth_kinds:
        mouth(k)
    for k in DECAL_KINDS:
        decal(k)
    for k in ANIME_EYES:
        anime_eyes(k)
    dread_decal()
    pack = {
        "credit": "Original AI-Vid art, generated by blender_v7/tools/make_layered_faces.py",
        "size": S,
        "eyes": {**{k: f"eyes-{k}.png" for k in eye_kinds}, **{f"anime_{k}": f"eyes-anime_{k}.png" for k in ANIME_EYES}},
        "mouths": {k: f"mouth-{k}.png" for k in mouth_kinds},
        "decals": {**{k: f"decal-{k}.png" for k in DECAL_KINDS}, "dread_shadow": "decal-dread_shadow.png"},
        # expression -> [eyes, resting mouth, decal]; talking replaces the mouth per frame
        "faces": {"neutral": ["normal", "closed", None], "happy": ["normal", "smile", None],
                  "sad": ["sad", "sad", None], "heartbroken": ["heartbroken", "sad", None],
                  "scared": ["wide", "o", None], "angry": ["angry", "closed", None],
                  "crying": ["sad", "sad", "tears_blue"], "flustered": ["wide", "s", "blush_heavy"],
                  "nervous": ["normal", "s", "sweat_drop"], "furious": ["angry", "wide", "angry_vein"],
                  "creepy": ["wide", "closed", "stitched_grin"],
                  "anime_neutral": ["anime_normal", "closed", None], "anime_happy": ["anime_happy", "smile", None],
                  "anime_scared": ["anime_terror", "o", None], "anime_dread": ["anime_terror", "s", "dread_shadow"],
                  "anime_peaceful": ["anime_closed", "smile", None]},
        # resting mouth per expression for the 'closed' talk slot; open shapes shared
        "talk": {"shapes": ["closed", "s", "a", "e", "o", "wide"],
                 "rest": {"neutral": "closed", "happy": "smile", "sad": "sad", "heartbroken": "sad", "scared": "s", "angry": "closed",
                          "crying": "sad", "flustered": "s", "nervous": "s", "furious": "closed", "creepy": "closed",
                          "anime_neutral": "closed", "anime_happy": "smile", "anime_scared": "o", "anime_dread": "s",
                          "anime_peaceful": "smile"}},
    }
    (OUT / "pack.json").write_text(json.dumps(pack, indent=1), encoding="utf-8")
    print(f"FACES {len(eye_kinds)} eyes + {len(mouth_kinds)} mouths + {len(DECAL_KINDS)} decals -> {OUT}")


if __name__ == "__main__":
    main()
