"""Gate-0.5 audit sheet: one row per shot, START / MID / END frames, each stamped with shot id, tag, timestamp and
the narration (the word spoken at that frame highlighted).

  venvs/audio_cpu/Scripts/python.exe V12V2/qa/gate05_audit_sheet.py <episode_dir>
Reads <ep>/build/manifest.json + <ep>/build/gate05_frames/s{id}_{START|MID|END}.jpg -> <ep>/qa/audit.jpg
"""
from __future__ import annotations

import json
import sys
from pathlib import Path

from PIL import Image, ImageDraw, ImageFont

FONT = Path(__file__).resolve().parents[2] / "assets" / "fonts" / "Montserrat-Bold.ttf"
CW, CH = 300, 533          # cell image (9:16)
BAND = 120                 # text band under each cell
TAGS = ("START", "MID", "END")


def ts(sec):
    return f"{int(sec // 60):02d}:{sec % 60:05.2f}"


def word_at(words, t):
    for i, (_w, a, b) in enumerate(words):
        if a <= t <= b:
            return i
    return None


def wrap(draw, tokens, font, width):
    """Greedy word wrap -> list of lines, each a list of (token_index, text)."""
    lines, cur, w = [], [], 0
    for i, tok in tokens:
        tw = draw.textlength(tok + " ", font=font)
        if cur and w + tw > width:
            lines.append(cur)
            cur, w = [], 0
        cur.append((i, tok))
        w += tw
    if cur:
        lines.append(cur)
    return lines


def build(ep: Path) -> Path:
    m = json.loads((ep / "build" / "manifest.json").read_text(encoding="utf-8"))
    frames_dir = ep / "build" / "gate05_frames"
    fps, words = m["fps"], m["words"]
    f_big, f_small = ImageFont.truetype(str(FONT), 22), ImageFont.truetype(str(FONT), 15)
    sheet = Image.new("RGB", (CW * 3, (CH + BAND) * len(m["shots"])), (18, 18, 22))
    d = ImageDraw.Draw(sheet)
    for r, s in enumerate(m["shots"]):
        fr = {"START": s["f0"], "MID": (s["f0"] + s["f1"]) // 2, "END": s["f1"]}
        shot_tokens = [(i, w[0]) for i, w in enumerate(words) if s["f0"] / fps - 0.05 <= w[1] <= (s["f1"] + 1) / fps]
        for c, tag in enumerate(TAGS):
            x, y = c * CW, r * (CH + BAND)
            p = frames_dir / f"s{s['id']}_{tag}.jpg"
            if p.exists():
                sheet.paste(Image.open(p).convert("RGB").resize((CW, CH)), (x, y))
            else:
                d.rectangle([x, y, x + CW - 1, y + CH - 1], outline=(200, 40, 40), width=3)
                d.text((x + 10, y + CH // 2), "MISSING", font=f_big, fill=(220, 60, 60))
            t = fr[tag] / fps
            hot = word_at(words, t)
            d.rectangle([x, y, x + CW, y + 34], fill=(0, 0, 0))
            d.text((x + 8, y + 5), f"S{s['id']} {tag}  {ts(t)}  f{fr[tag]}", font=f_big, fill=(255, 255, 255))
            ty = y + CH + 6
            for line in wrap(d, shot_tokens, f_small, CW - 16)[:6]:
                tx = x + 8
                for i, tok in line:
                    col = (255, 214, 0) if i == hot else (225, 225, 225)
                    d.text((tx, ty), tok, font=f_small, fill=col)
                    tx += d.textlength(tok + " ", font=f_small)
                ty += 19
            d.line([x, y, x, y + CH + BAND], fill=(60, 60, 70))
    out = ep / "qa" / "audit.jpg"
    out.parent.mkdir(exist_ok=True)
    sheet.save(out, quality=88)
    return out


if __name__ == "__main__":
    print("AUDIT ->", build(Path(sys.argv[1]).resolve()))
