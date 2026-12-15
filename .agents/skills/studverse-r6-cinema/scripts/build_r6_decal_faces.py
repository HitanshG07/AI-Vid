#!/usr/bin/env python3
"""Generate a 48-face (8 emotions x 6 mouth visemes) Classic Roblox R6 2D Decal Pack.

Uses PyCairo for razor-sharp anti-aliased vector rendering on 512x512 transparent PNGs,
plus a UV-ready 8x6 atlas (3072x4096), manifest.json (with Blender UV + Rhubarb viseme map),
and a labeled contact sheet on a warm Roblox skin backdrop for quick visual approval.

Usage:
    python3 build_r6_decal_faces.py --out ./r6_decal_faces
"""

from __future__ import annotations

import argparse
import json
import math
from pathlib import Path

import cairo
from PIL import Image, ImageDraw, ImageFont

TILE = 512
INK = (0.04, 0.04, 0.04, 1.0)
WHITE = (0.99, 0.99, 0.99, 1.0)
RED_MOUTH = (0.96, 0.10, 0.08, 1.0)
DARK_MOUTH = (0.08, 0.06, 0.07, 1.0)
TONGUE_RED = (0.95, 0.18, 0.18, 1.0)
TEAR_BLUE = (0.35, 0.78, 1.0, 0.92)

EMOTIONS = [
    "neutral",
    "happy",
    "angry",
    "sad",
    "shocked",
    "void_awe",
    "strain",
    "smug",
]

MOUTHS = [
    "idle",       # Rhubarb X / resting emotion signature
    "closed",     # Rhubarb A / M-B-P / tense frown
    "open_mid",   # Rhubarb C / E-A open red arch
    "wide_smile", # Rhubarb B / E-I wide red grin
    "round_o",    # Rhubarb E-F / O-U surprise/vowel
    "shout_big",  # Rhubarb D / big scream / yell / impact
]

RHUBARB_TO_COL = {
    "X": 0,
    "A": 1,
    "B": 3,
    "C": 2,
    "D": 5,
    "E": 4,
    "F": 4,
    "G": 1,
    "H": 2,
}


def setup_ctx(surface: cairo.ImageSurface) -> cairo.Context:
    ctx = cairo.Context(surface)
    ctx.set_antialias(cairo.ANTIALIAS_BEST)
    ctx.set_line_cap(cairo.LINE_CAP_ROUND)
    ctx.set_line_join(cairo.LINE_JOIN_ROUND)
    ctx.scale(TILE, TILE)
    return ctx


def fill_and_stroke(ctx: cairo.Context, fill_rgba, stroke_rgba=INK, lw=0.030):
    if fill_rgba is not None:
        ctx.set_source_rgba(*fill_rgba)
        ctx.fill_preserve()
    if stroke_rgba is not None and lw > 0:
        ctx.set_source_rgba(*stroke_rgba)
        ctx.set_line_width(lw)
        ctx.stroke()
    else:
        ctx.new_path()


def draw_oval(ctx: cairo.Context, cx: float, cy: float, rx: float, ry: float):
    ctx.save()
    ctx.translate(cx, cy)
    ctx.scale(rx, ry)
    ctx.arc(0, 0, 1.0, 0, 2 * math.pi)
    ctx.restore()


# ---------------------------------------------------------------------------
# EYE + BROW RENDERERS (y centered around 0.34, x around 0.33 / 0.67)
# ---------------------------------------------------------------------------

def draw_eyes(ctx: cairo.Context, emotion: str):
    lx, rx_pos, ey = 0.335, 0.665, 0.335

    if emotion == "neutral":
        # Classic Roblox crisp round dot eyes (Row 1 reference)
        for ex in (lx, rx_pos):
            draw_oval(ctx, ex, ey, 0.044, 0.046)
            fill_and_stroke(ctx, INK, None, 0)

    elif emotion == "happy":
        # Classic ^^ joyous caret/arch eyes (Row 2 reference + SensBlox bliss)
        ctx.set_source_rgba(*INK)
        ctx.set_line_width(0.032)
        for ex in (lx, rx_pos):
            ctx.move_to(ex - 0.072, ey + 0.055)
            ctx.curve_to(ex - 0.035, ey - 0.068, ex - 0.008, ey - 0.075, ex, ey - 0.075)
            ctx.curve_to(ex + 0.008, ey - 0.075, ex + 0.035, ey - 0.068, ex + 0.072, ey + 0.055)
            ctx.stroke()

    elif emotion == "angry":
        # Classic Roblox fierce furrowed brows + glossy eyes + cheek crease (Row 3 reference)
        for side, ex in ((-1, lx), (1, rx_pos)):
            # Oval black eye tilted slightly inward
            ctx.save()
            ctx.translate(ex, ey + 0.045)
            ctx.rotate(side * -0.10)
            draw_oval(ctx, 0, 0, 0.064, 0.095)
            fill_and_stroke(ctx, INK, None, 0)
            # Crisp white specular shine
            draw_oval(ctx, side * -0.022, -0.026, 0.022, 0.027)
            fill_and_stroke(ctx, WHITE, None, 0)
            ctx.restore()

            # Lower lid accent tick
            ctx.set_source_rgba(*INK)
            ctx.set_line_width(0.020)
            ctx.move_to(ex + side * 0.048, ey + 0.145)
            ctx.line_to(ex + side * 0.088, ey + 0.105)
            ctx.stroke()

            # Bold sharp furrowed brow slicing down toward center
            ctx.set_source_rgba(*INK)
            ctx.set_line_width(0.042)
            ctx.move_to(ex + side * 0.135, ey - 0.105)
            ctx.line_to(ex - side * 0.065, ey - 0.015)
            ctx.stroke()

    elif emotion == "sad":
        # Classic Roblox worried raised-inner brows + glossy eyes (Row 4 reference)
        for side, ex in ((-1, lx), (1, rx_pos)):
            # Glossy dark eye
            ctx.save()
            ctx.translate(ex, ey + 0.042)
            draw_oval(ctx, 0, 0, 0.068, 0.086)
            fill_and_stroke(ctx, INK, None, 0)
            draw_oval(ctx, side * -0.020, -0.022, 0.024, 0.028)
            fill_and_stroke(ctx, WHITE, None, 0)
            # Small lower glint
            draw_oval(ctx, side * 0.020, 0.032, 0.012, 0.014)
            fill_and_stroke(ctx, WHITE, None, 0)
            ctx.restore()

            # Thick tilted worried brow (higher near center, lower outside)
            ctx.set_source_rgba(*INK)
            ctx.set_line_width(0.044)
            ctx.move_to(ex + side * 0.125, ey - 0.025)
            ctx.line_to(ex - side * 0.060, ey - 0.095)
            ctx.stroke()

    elif emotion == "shocked":
        # SensBlox signature HUGE wide white cartoon eyes + tiny pinpoint pupils
        for side, ex in ((-1, lx + 0.028), (1, rx_pos - 0.028)):
            # Slight asymmetry makes cartoon shock 10x more expressive
            r_x = 0.118 if side == -1 else 0.108
            r_y = 0.126 if side == -1 else 0.116
            draw_oval(ctx, ex, ey + 0.020, r_x, r_y)
            fill_and_stroke(ctx, WHITE, INK, 0.026)
            # Tiny pinpoint pupil
            draw_oval(ctx, ex - side * 0.010, ey + 0.022, 0.022, 0.024)
            fill_and_stroke(ctx, INK, None, 0)
            # High raised startled brow arc
            ctx.set_source_rgba(*INK)
            ctx.set_line_width(0.022)
            ctx.move_to(ex - 0.065, ey - 0.145)
            ctx.curve_to(ex - 0.02, ey - 0.178, ex + 0.02, ey - 0.178, ex + 0.065, ey - 0.145)
            ctx.stroke()

    elif emotion == "void_awe":
        # SensBlox viral realization / jaw-drop hollow black eyes + dual crisp stars/shines
        for side, ex in ((-1, lx - 0.010), (1, rx_pos + 0.010)):
            draw_oval(ctx, ex, ey + 0.020, 0.104, 0.122)
            fill_and_stroke(ctx, INK, None, 0)
            # Main upper-left sparkle
            draw_oval(ctx, ex - 0.034, ey - 0.022, 0.032, 0.036)
            fill_and_stroke(ctx, WHITE, None, 0)
            # Secondary tiny lower-right sparkle
            draw_oval(ctx, ex + 0.032, ey + 0.056, 0.016, 0.018)
            fill_and_stroke(ctx, WHITE, None, 0)

    elif emotion == "strain":
        # SensBlox effort / hero push / Grandpa warning squinted determined eyes
        for side, ex in ((-1, lx), (1, rx_pos)):
            # Tight squinting > < / flat-topped determined eye
            ctx.save()
            ctx.move_to(ex - side * 0.080, ey + 0.045)
            ctx.line_to(ex + side * 0.095, ey + 0.005)
            ctx.curve_to(ex + side * 0.085, ey + 0.105, ex - side * 0.055, ey + 0.110, ex - side * 0.080, ey + 0.045)
            ctx.close_path()
            fill_and_stroke(ctx, WHITE, INK, 0.026)
            # Focused pupil tucked under brow
            draw_oval(ctx, ex - side * 0.012, ey + 0.055, 0.024, 0.024)
            fill_and_stroke(ctx, INK, None, 0)
            ctx.restore()

            # Heavy intense angled brow pressing down
            ctx.set_source_rgba(*INK)
            ctx.set_line_width(0.040)
            ctx.move_to(ex + side * 0.125, ey - 0.068)
            ctx.line_to(ex - side * 0.075, ey + 0.012)
            ctx.stroke()

    elif emotion == "smug":
        # Confident / cheeky / bully / proud half-lidded eyes
        for side, ex in ((-1, lx), (1, rx_pos)):
            # Half-lidded eye
            ctx.save()
            ctx.move_to(ex - 0.082, ey + 0.015)
            ctx.line_to(ex + 0.082, ey + 0.015)
            ctx.curve_to(ex + 0.078, ey + 0.105, ex - 0.078, ey + 0.105, ex - 0.082, ey + 0.015)
            ctx.close_path()
            fill_and_stroke(ctx, WHITE, INK, 0.025)
            draw_oval(ctx, ex + 0.014, ey + 0.052, 0.026, 0.028)
            fill_and_stroke(ctx, INK, None, 0)
            ctx.restore()

            # Asymmetric cocked brows (left low flat, right arched high)
            ctx.set_source_rgba(*INK)
            ctx.set_line_width(0.032)
            if side == -1:
                ctx.move_to(ex - 0.095, ey - 0.045)
                ctx.line_to(ex + 0.085, ey - 0.030)
            else:
                ctx.move_to(ex - 0.080, ey - 0.055)
                ctx.curve_to(ex - 0.010, ey - 0.125, ex + 0.040, ey - 0.125, ex + 0.095, ey - 0.065)
            ctx.stroke()


# ---------------------------------------------------------------------------
# MOUTH RENDERERS (centered at x=0.50, y around 0.65)
# ---------------------------------------------------------------------------

def draw_mouth(ctx: cairo.Context, emotion: str, mouth: str):
    mx, my = 0.50, 0.655

    if mouth == "idle":
        if emotion == "neutral":
            # Classic Roblox :3 cat/cute smile (Row 1 Col 1 reference)
            ctx.set_source_rgba(*INK)
            ctx.set_line_width(0.034)
            ctx.move_to(mx - 0.135, my - 0.042)
            ctx.curve_to(mx - 0.165, my + 0.085, mx - 0.025, my + 0.105, mx, my + 0.010)
            ctx.curve_to(mx + 0.025, my + 0.105, mx + 0.165, my + 0.085, mx + 0.135, my - 0.042)
            ctx.stroke()
        elif emotion == "happy":
            # Classic filled dark happy D-grin (Row 2 Col 1 reference)
            ctx.move_to(mx - 0.130, my - 0.040)
            ctx.line_to(mx + 0.130, my - 0.040)
            ctx.curve_to(mx + 0.110, my + 0.115, mx - 0.110, my + 0.115, mx - 0.130, my - 0.040)
            ctx.close_path()
            fill_and_stroke(ctx, INK, INK, 0.024)
        elif emotion == "angry":
            # Classic angry black arch shout/snarl (Row 3 Col 1 reference)
            ctx.move_to(mx - 0.095, my + 0.088)
            ctx.curve_to(mx - 0.105, my - 0.088, mx + 0.105, my - 0.088, mx + 0.095, my + 0.088)
            ctx.close_path()
            fill_and_stroke(ctx, INK, INK, 0.024)
        elif emotion == "sad":
            # Classic thick downturned :( frown (Row 4 Col 2 reference)
            ctx.set_source_rgba(*INK)
            ctx.set_line_width(0.036)
            ctx.move_to(mx - 0.105, my + 0.072)
            ctx.curve_to(mx - 0.080, my - 0.068, mx + 0.080, my - 0.068, mx + 0.105, my + 0.072)
            ctx.stroke()
        elif emotion == "shocked":
            # Tense flat worried line with slight wobble
            ctx.set_source_rgba(*INK)
            ctx.set_line_width(0.032)
            ctx.move_to(mx - 0.110, my + 0.015)
            ctx.curve_to(mx - 0.040, my - 0.025, mx + 0.040, my + 0.045, mx + 0.110, my + 0.005)
            ctx.stroke()
        elif emotion == "void_awe":
            # Quiet awestruck small open pill mouth (SensBlox Blue Line 01:00)
            ctx.move_to(mx - 0.078, my + 0.025)
            ctx.curve_to(mx - 0.078, my - 0.045, mx + 0.078, my - 0.045, mx + 0.078, my + 0.025)
            ctx.close_path()
            fill_and_stroke(ctx, WHITE, INK, 0.026)
        elif emotion == "strain":
            # Clenched gritted white teeth bar (SensBlox mud-wall pull)
            ctx.move_to(mx - 0.135, my - 0.045)
            ctx.curve_to(mx - 0.045, my - 0.070, mx + 0.045, my - 0.070, mx + 0.135, my - 0.045)
            ctx.line_to(mx + 0.125, my + 0.062)
            ctx.curve_to(mx + 0.040, my + 0.045, mx - 0.040, my + 0.045, mx - 0.125, my + 0.062)
            ctx.close_path()
            fill_and_stroke(ctx, WHITE, INK, 0.026)
            # Horizontal bite line + vertical teeth ticks
            ctx.set_source_rgba(*INK)
            ctx.set_line_width(0.016)
            ctx.move_to(mx - 0.125, my + 0.005)
            ctx.line_to(mx + 0.125, my + 0.005)
            for tx in (-0.065, 0.0, 0.065):
                ctx.move_to(mx + tx, my - 0.052)
                ctx.line_to(mx + tx, my + 0.052)
            ctx.stroke()
        elif emotion == "smug":
            # Asymmetric confident smirk
            ctx.set_source_rgba(*INK)
            ctx.set_line_width(0.034)
            ctx.move_to(mx - 0.105, my + 0.032)
            ctx.curve_to(mx - 0.010, my + 0.052, mx + 0.085, my + 0.015, mx + 0.135, my - 0.052)
            ctx.stroke()

    elif mouth == "closed":
        # Classic dark dome frown/closed-M mouth (Col 2 reference)
        if emotion in ("happy", "smug"):
            # Crisp smaller happy dark smile (Row 2 Col 2)
            ctx.move_to(mx - 0.112, my - 0.018)
            ctx.line_to(mx + 0.112, my - 0.018)
            ctx.curve_to(mx + 0.095, my + 0.075, mx - 0.095, my + 0.075, mx - 0.112, my - 0.018)
            ctx.close_path()
            fill_and_stroke(ctx, INK, INK, 0.022)
        else:
            # Classic thick black upward-curved dome (Row 1/3 Col 2)
            ctx.move_to(mx - 0.112, my + 0.042)
            ctx.curve_to(mx - 0.098, my - 0.052, mx + 0.098, my - 0.052, mx + 0.112, my + 0.042)
            ctx.close_path()
            fill_and_stroke(ctx, INK, INK, 0.022)

    elif mouth == "open_mid":
        # Classic bright red interior arch/D mouth (Col 3 reference)
        if emotion in ("happy", "smug"):
            ctx.move_to(mx - 0.115, my - 0.042)
            ctx.line_to(mx + 0.115, my - 0.042)
            ctx.curve_to(mx + 0.108, my + 0.108, mx - 0.108, my + 0.108, mx - 0.115, my - 0.042)
            ctx.close_path()
            fill_and_stroke(ctx, RED_MOUTH, INK, 0.032)
        else:
            ctx.move_to(mx - 0.115, my + 0.068)
            ctx.curve_to(mx - 0.115, my - 0.095, mx + 0.115, my - 0.095, mx + 0.115, my + 0.068)
            ctx.close_path()
            fill_and_stroke(ctx, RED_MOUTH, INK, 0.032)

    elif mouth == "wide_smile":
        # Wide horizontal red talking/grinning mouth (Col 4 reference)
        if emotion in ("sad", "scared", "shocked", "void_awe"):
            # Wide curved worried red mouth (Row 4 Col 4)
            ctx.move_to(mx - 0.175, my + 0.048)
            ctx.curve_to(mx - 0.135, my - 0.055, mx + 0.135, my - 0.055, mx + 0.175, my + 0.048)
            ctx.curve_to(mx + 0.110, my + 0.072, mx - 0.110, my + 0.072, mx - 0.175, my + 0.048)
            ctx.close_path()
            fill_and_stroke(ctx, RED_MOUTH, INK, 0.030)
        else:
            # Wide joyful / fierce red grin (Row 1/2/3 Col 4)
            ctx.move_to(mx - 0.185, my - 0.032)
            ctx.line_to(mx + 0.185, my - 0.032)
            ctx.curve_to(mx + 0.155, my + 0.088, mx - 0.155, my + 0.088, mx - 0.185, my - 0.032)
            ctx.close_path()
            fill_and_stroke(ctx, RED_MOUTH, INK, 0.030)

    elif mouth == "round_o":
        # Crisp circular / oval red O mouth (Col 5 reference)
        rx_m, ry_m = (0.082, 0.102) if emotion in ("shocked", "sad", "void_awe") else (0.064, 0.080)
        draw_oval(ctx, mx, my + 0.010, rx_m, ry_m)
        fill_and_stroke(ctx, RED_MOUTH, INK, 0.032)

    elif mouth == "shout_big":
        # High-drama screaming / yelling / laughing mouth (SensBlox climax + Row 2/4 Col 5)
        ctx.save()
        if emotion in ("happy", "smug"):
            # Huge laughing open mouth with red tongue
            ctx.move_to(mx - 0.165, my - 0.065)
            ctx.line_to(mx + 0.165, my - 0.065)
            ctx.curve_to(mx + 0.155, my + 0.155, mx - 0.155, my + 0.155, mx - 0.165, my - 0.065)
            ctx.close_path()
            ctx.set_source_rgba(*DARK_MOUTH)
            ctx.fill_preserve()
            ctx.clip()
            # Upper white teeth strip
            ctx.rectangle(mx - 0.18, my - 0.065, 0.36, 0.052)
            fill_and_stroke(ctx, WHITE, None, 0)
            # Red tongue dome at bottom
            draw_oval(ctx, mx, my + 0.125, 0.125, 0.085)
            fill_and_stroke(ctx, TONGUE_RED, None, 0)
            ctx.restore()
            # Re-stroke crisp outer border
            ctx.move_to(mx - 0.165, my - 0.065)
            ctx.line_to(mx + 0.165, my - 0.065)
            ctx.curve_to(mx + 0.155, my + 0.155, mx - 0.155, my + 0.155, mx - 0.165, my - 0.065)
            ctx.close_path()
            fill_and_stroke(ctx, None, INK, 0.032)
        else:
            # Huge terror / dramatic scream arch with teeth + tongue
            ctx.move_to(mx - 0.145, my + 0.125)
            ctx.curve_to(mx - 0.155, my - 0.130, mx + 0.155, my - 0.130, mx + 0.145, my + 0.125)
            ctx.curve_to(mx + 0.070, my + 0.150, mx - 0.070, my + 0.150, mx - 0.145, my + 0.125)
            ctx.close_path()
            ctx.set_source_rgba(*DARK_MOUTH)
            ctx.fill_preserve()
            ctx.clip()
            # Upper teeth arc
            ctx.rectangle(mx - 0.16, my - 0.125, 0.32, 0.068)
            fill_and_stroke(ctx, WHITE, None, 0)
            # Red tongue
            draw_oval(ctx, mx, my + 0.115, 0.115, 0.078)
            fill_and_stroke(ctx, TONGUE_RED, None, 0)
            ctx.restore()
            # Crisp outer stroke
            ctx.move_to(mx - 0.145, my + 0.125)
            ctx.curve_to(mx - 0.155, my - 0.130, mx + 0.155, my - 0.130, mx + 0.145, my + 0.125)
            ctx.curve_to(mx + 0.070, my + 0.150, mx - 0.070, my + 0.150, mx - 0.145, my + 0.125)
            ctx.close_path()
            fill_and_stroke(ctx, None, INK, 0.032)


def render_tile(emotion: str, mouth: str) -> Image.Image:
    surface = cairo.ImageSurface(cairo.FORMAT_ARGB32, TILE, TILE)
    ctx = setup_ctx(surface)
    draw_eyes(ctx, emotion)
    draw_mouth(ctx, emotion, mouth)
    buf = surface.get_data()
    # Cairo ARGB32 on little-endian is BGRA premultiplied; unpremultiply cleanly via PIL
    img = Image.frombuffer("RGBA", (TILE, TILE), bytes(buf), "raw", "BGRa", 0, 1).convert("RGBA")
    return img


def build_pack(out_dir: Path):
    indiv_dir = out_dir / "pngs"
    indiv_dir.mkdir(parents=True, exist_ok=True)

    rows = len(EMOTIONS)
    cols = len(MOUTHS)
    atlas = Image.new("RGBA", (cols * TILE, rows * TILE), (0, 0, 0, 0))

    # Preview contact sheet on warm classic Roblox peach/tan head backdrop
    cell = 220
    pad_left = 150
    pad_top = 80
    sheet_w = pad_left + cols * cell + 30
    sheet_h = pad_top + rows * cell + 30
    sheet = Image.new("RGB", (sheet_w, sheet_h), (235, 200, 165))
    draw = ImageDraw.Draw(sheet)
    try:
        font_hdr = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 22)
        font_lbl = ImageFont.truetype("/usr/share/fonts/truetype/dejavu/DejaVuSans-Bold.ttf", 20)
    except Exception:
        font_hdr = ImageFont.load_default()
        font_lbl = font_hdr

    # Header column labels
    for c, m in enumerate(MOUTHS):
        cx = pad_left + c * cell + cell // 2
        draw.text((cx, 32), m.upper(), fill=(35, 25, 20), font=font_hdr, anchor="mm")

    manifest = {
        "format": "studverse_r6_decal_pack_v1",
        "tile_px": TILE,
        "rows": rows,
        "cols": cols,
        "emotions": EMOTIONS,
        "mouths": MOUTHS,
        "rhubarb_to_col": RHUBARB_TO_COL,
        "faces": {},
    }

    for r, emo in enumerate(EMOTIONS):
        cy = pad_top + r * cell + cell // 2
        draw.text((18, cy), emo.upper(), fill=(35, 25, 20), font=font_lbl, anchor="lm")
        for c, mouth in enumerate(MOUTHS):
            tile = render_tile(emo, mouth)
            fname = f"{emo}_{mouth}.png"
            tile.save(indiv_dir / fname, "PNG")
            atlas.paste(tile, (c * TILE, r * TILE))

            thumb = tile.resize((cell - 20, cell - 20), Image.Resampling.LANCZOS)
            sheet.paste(thumb, (pad_left + c * cell + 10, pad_top + r * cell + 10), thumb)

            # Blender UV offset (origin bottom-left: v=0 is bottom row, v=1 is top row)
            u_min = c / cols
            v_min = (rows - 1 - r) / rows
            manifest["faces"][f"{emo}_{mouth}"] = {
                "file": f"pngs/{fname}",
                "row": r,
                "col": c,
                "emotion": emo,
                "mouth": mouth,
                "uv_offset": [round(u_min, 6), round(v_min, 6)],
                "uv_scale": [round(1.0 / cols, 6), round(1.0 / rows, 6)],
            }

    atlas.save(out_dir / "r6_decal_atlas_8x6.png", "PNG")
    sheet.save(out_dir / "r6_decal_faces_sheet.png", "PNG")
    (out_dir / "manifest.json").write_text(json.dumps(manifest, indent=2), encoding="utf-8")
    print(f"Generated {rows * cols} R6 decal faces in {out_dir}")


if __name__ == "__main__":
    ap = argparse.ArgumentParser()
    ap.add_argument("--out", type=Path, required=True)
    args = ap.parse_args()
    build_pack(args.out)
